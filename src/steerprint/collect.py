"""The collection cycle and the live loop (spec 3.6).

Cycles run back to back, paced only by the rate limit. The 15-minute timer applies to the live
re-poll alone, capped at 1,000 calls an hour, taking the most recently active workflows first.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable

from steerprint.config import HEARTBEAT_STALE_S, REPOLL_INTERVAL_S, REPOLL_MAX_CALLS_PER_HOUR, WINDOW_START
from steerprint.discover import DiscoveryConfig, discover_step
from steerprint.fetch import fetch_pending, fetch_runs, fetch_venue, venue_since
from steerprint.github import GitHubClient
from steerprint.probe import parse_pending, probe_pending
from steerprint.store import get_meta, set_meta
from steerprint.timeutil import fmt_ts, parse_ts

REPOLL_CALLS_PER_ROUND = REPOLL_MAX_CALLS_PER_HOUR * REPOLL_INTERVAL_S // 3600
IDLE_SLEEP_S = 60.0


def repoll(client: GitHubClient, conn: sqlite3.Connection, now: float, max_calls: int) -> int:
    """Re-poll workflows active in the last 7 days, most recent first, within max_calls."""
    rows = conn.execute(
        "SELECT w.repo, w.path, w.owner_type, w.fetched_until, r.venue_fetched_until FROM workflows w "
        "LEFT JOIN repos r ON r.repo = w.repo "
        "WHERE w.last_run_at IS NOT NULL AND w.last_run_at >= ? "
        "ORDER BY w.last_run_at DESC, w.repo, w.path",
        (fmt_ts(now - 7 * 86400),),
    ).fetchall()
    start = client.calls
    stamp = fmt_ts(now)
    new_total = 0
    venue_done: set[str] = set()
    for row in rows:
        if client.calls - start >= max_calls:
            break
        new = fetch_runs(client, conn, row["repo"], row["path"], venue_since(row["fetched_until"]), stamp)
        new_total += new
        if new > 0 and row["repo"] not in venue_done and client.calls - start < max_calls:
            fetch_venue(client, conn, row["repo"], row["owner_type"], venue_since(row["venue_fetched_until"]), stamp)
            venue_done.add(row["repo"])
    return new_total


def run_cycle(
    client: GitHubClient, conn: sqlite3.Connection, cfg: DiscoveryConfig, now_fn: Callable[[], str]
) -> dict[str, int]:
    return {
        "discovered": discover_step(client, conn, cfg, pages=10, now=now_fn()),
        "parsed": parse_pending(client, conn, limit=100),
        "probed": probe_pending(client, conn, limit=100, window_start=WINDOW_START),
        "fetched": fetch_pending(client, conn, limit=40, now=now_fn()),
    }


def loop(
    client: GitHubClient,
    conn: sqlite3.Connection,
    cfg: DiscoveryConfig,
    *,
    clock: Callable[[], float] = time.time,
    sleep: Callable[[float], None] = time.sleep,
    max_cycles: int | None = None,
) -> int:
    if get_meta(conn, "collector_started_at") is None:
        set_meta(conn, "collector_started_at", fmt_ts(clock()))
    next_repoll = 0.0
    cycles = 0
    while max_cycles is None or cycles < max_cycles:
        calls_before = client.calls
        if clock() >= next_repoll:
            new = repoll(client, conn, now=clock(), max_calls=REPOLL_CALLS_PER_ROUND)
            next_repoll = clock() + REPOLL_INTERVAL_S
            print(f"repoll: {new} new executed runs", flush=True)
        stats = run_cycle(client, conn, cfg, now_fn=lambda: fmt_ts(clock()))
        set_meta(conn, "heartbeat", fmt_ts(clock()))
        print(f"cycle {cycles}: {stats} api_calls={client.calls}", flush=True)
        if client.calls == calls_before:
            sleep(IDLE_SLEEP_S)
        cycles += 1
    return cycles


def status_lines(conn: sqlite3.Connection, salt_ok: bool, now: float) -> tuple[list[str], bool]:
    heartbeat = get_meta(conn, "heartbeat")
    running = heartbeat is not None and now - parse_ts(heartbeat) <= HEARTBEAT_STALE_S
    state = "running" if running else ("stale" if heartbeat is not None else "never ran")

    def count(sql: str) -> int:
        return int(conn.execute(sql).fetchone()[0])

    lines = [
        f"collector: {state}",
        f"salt: {'present' if salt_ok else 'missing'}",
        f"workflows discovered: {count('SELECT COUNT(*) FROM workflows')}",
        f"agent workflows: {count('SELECT COUNT(*) FROM workflows WHERE product IS NOT NULL')}",
        f"queued or fetched: {count('SELECT COUNT(*) FROM workflows WHERE product IS NOT NULL AND success_runs_window >= 3')}",
        f"deep-fetched: {count('SELECT COUNT(*) FROM workflows WHERE fetched_until IS NOT NULL')}",
        "executed runs: " + str(count("SELECT COUNT(*) FROM runs WHERE conclusion IN ('success', 'failure')")),
    ]
    return lines, running and salt_ok
