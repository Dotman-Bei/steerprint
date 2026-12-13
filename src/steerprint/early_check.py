"""The ~21:45 counts check (spec 3.7 part 1). Output is aggregates only: safe to commit."""

from __future__ import annotations

import sqlite3
import statistics
from collections import defaultdict
from typing import Any

from steerprint.config import (
    CAP_PER_AGENT_CLASS,
    EARLY_MIN_EPISODES,
    EARLY_MIN_REPOS,
    HEADLINE_CLASSES,
    HEADLINE_TIME_BASIS,
    PROBE_MIN_SUCCESS_RUNS,
)
from steerprint.episodes import Episode, build_episodes, in_headline, in_runstart

BASES = {"first_output": in_headline, "run_start": in_runstart}
TIER_RANK = {"AB": 0, "C": 1, "D": 2}


def capped(episodes: list[Episode], cap: int) -> list[Episode]:
    """At most `cap` episodes per (agent, class): the smallest run ids as text."""
    groups: dict[tuple[str, str, str], list[Episode]] = defaultdict(list)
    for e in episodes:
        groups[(e.repo, e.path, e.steering_mode)].append(e)
    out: list[Episode] = []
    for key in sorted(groups):
        out.extend(sorted(groups[key], key=lambda e: str(e.run_id))[:cap])
    return out


def class_counts(episodes: list[Episode], basis: str, cap: int = CAP_PER_AGENT_CLASS) -> dict[str, dict[str, int]]:
    member = BASES[basis]
    chosen = capped([e for e in episodes if member(e)], cap)
    counts: dict[str, dict[str, int]] = {}
    for cls in HEADLINE_CLASSES:
        group = [e for e in chosen if e.steering_mode == cls]
        counts[cls] = {"episodes": len(group), "repos": len({e.repo for e in group})}
    human = [e for e in chosen if e.steering_mode in ("operator", "third_party")]
    counts["human"] = {"episodes": len(human), "repos": len({e.repo for e in human})}
    return counts


def tier_from_counts(counts: dict[str, dict[str, int]], min_repos: int, min_episodes: int) -> str:
    def ok(c: dict[str, int]) -> bool:
        return c["repos"] >= min_repos and c["episodes"] >= min_episodes

    if all(ok(counts[c]) for c in HEADLINE_CLASSES):
        return "AB"
    if ok(counts["unattended"]) and ok(counts["human"]):
        return "C"
    return "D"


def median_lag(episodes: list[Episode]) -> dict[str, dict[str, float]]:
    """Median seconds from run start to the first output's action time, headline set, by product and class."""
    lags: dict[tuple[str, str], list[float]] = defaultdict(list)
    for e in episodes:
        if in_headline(e) and e.first_output is not None:
            lags[(e.product, e.steering_mode)].append(e.first_output.action_at - e.run_started_at)
    out: dict[str, dict[str, float]] = defaultdict(dict)
    for (product, cls), values in sorted(lags.items()):
        out[product][cls] = float(statistics.median(values))
    return dict(out)


def early_check(conn: sqlite3.Connection, now: str) -> dict[str, Any]:
    episodes = build_episodes(conn)
    counts = {basis: class_counts(episodes, basis) for basis in BASES}
    tiers = {basis: tier_from_counts(counts[basis], EARLY_MIN_REPOS, EARLY_MIN_EPISODES) for basis in BASES}
    queued = int(
        conn.execute(
            "SELECT COUNT(*) FROM workflows WHERE product IS NOT NULL AND success_runs_window >= ?",
            (PROBE_MIN_SUCCESS_RUNS,),
        ).fetchone()[0]
    )
    fetched = int(
        conn.execute(
            "SELECT COUNT(*) FROM workflows WHERE product IS NOT NULL AND fetched_until IS NOT NULL"
        ).fetchone()[0]
    )
    factor = max(1.0, queued / fetched) if fetched else 1.0
    projected = {
        basis: {cls: {k: round(v * factor) for k, v in c.items()} for cls, c in counts[basis].items()}
        for basis in BASES
    }
    lag = median_lag(episodes)
    under = [f"{product}/{cls}" for product, by_cls in lag.items() for cls, v in by_cls.items() if v < 30.0]
    return {
        "generated_at": now,
        "headline_time_basis": HEADLINE_TIME_BASIS,
        "minimums": {"repos": EARLY_MIN_REPOS, "episodes": EARLY_MIN_EPISODES},
        "counts": counts,
        "provisional_tier": tiers,
        "needs_user_decision": TIER_RANK[tiers["first_output"]] > TIER_RANK[tiers["run_start"]],
        "projection_factor": round(factor, 3),
        "projected": projected,
        "median_lag_s": lag,
        "lag_under_30s": under,
        "workflows": {"queued": queued, "fetched": fetched},
        "episodes_total": len(episodes),
    }


def summary_lines(report: dict[str, Any]) -> list[str]:
    lines = [f"early check at {report['generated_at']} (headline basis: {report['headline_time_basis']})"]
    for basis in ("first_output", "run_start"):
        parts = ", ".join(
            f"{cls} {c['episodes']} eps / {c['repos']} repos" for cls, c in report["counts"][basis].items()
        )
        lines.append(f"{basis}: {parts}; provisional tier {report['provisional_tier'][basis]}")
    lines.append(f"projection factor x{report['projection_factor']} (crude: queued / fetched workflows)")
    for product, by_cls in report["median_lag_s"].items():
        lines.append(
            f"median run-start-to-action lag, {product}: "
            + ", ".join(f"{cls} {v:.0f}s" for cls, v in by_cls.items())
        )
    if report["lag_under_30s"]:
        lines.append("ATTENTION: median lag under 30 s for " + ", ".join(report["lag_under_30s"]))
    if report["needs_user_decision"]:
        lines.append(
            "ATTENTION: first-output basis gives a worse tier than run-start; "
            "ask the user before changing the headline basis"
        )
    return lines
