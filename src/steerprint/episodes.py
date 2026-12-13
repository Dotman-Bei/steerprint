"""Episodes: executed agent runs with steering labels and linked outputs (spec 2, 3.4, 3.5, 5.1)."""

from __future__ import annotations

import math
import sqlite3
from collections import defaultdict
from dataclasses import dataclass

from steerprint.config import EXCLUDED_BOTS, HEADLINE_CLASSES, HUMAN_TRIGGER_EVENTS, WINDOW_START
from steerprint.label import AuthoredObject, is_bot, role_lookup, steering_confidence, steering_for
from steerprint.link import (
    BotIndex,
    BotObject,
    Output,
    RunWindow,
    choose_agent_login,
    is_ambiguous,
    link_run,
    make_window,
)
from steerprint.store import get_meta
from steerprint.timeutil import parse_ts


@dataclass
class Episode:
    run_id: int
    repo: str
    path: str
    owner_type: str | None
    product: str
    event: str
    conclusion: str
    triggering_login: str | None
    role: str | None
    role_basis: str  # event | trigger_object | fallback | none
    steering_mode: str  # unattended | operator | third_party | automation | unlabelled
    contributor: bool
    exclusion_reason: str | None  # None | bot_trigger | role_unknown | mannequin
    steering_confidence: float
    run_created_at: float
    run_started_at: float
    run_updated_at: float
    trigger_thread: int | None
    agent_login: str | None
    outputs: list[Output]
    first_output: Output | None
    link_ambiguous: bool
    venue_truncated: bool
    commits_truncated: bool
    collected_at: float
    captured_live: bool


def _ts(s: str | None) -> float | None:
    return parse_ts(s) if s else None


def _bot_login(login: str | None, user_type: str | None) -> str | None:
    if login is None or not is_bot(login, user_type):
        return None
    low = login.lower()
    return None if low in EXCLUDED_BOTS else low


def _authored(conn: sqlite3.Connection, repo: str) -> list[AuthoredObject]:
    rows = conn.execute(
        "SELECT author_login, created_at, author_association, number FROM threads "
        "WHERE repo = ? AND author_login IS NOT NULL "
        "UNION ALL SELECT author_login, created_at, author_association, number FROM comments "
        "WHERE repo = ? AND author_login IS NOT NULL",
        (repo, repo),
    ).fetchall()
    objs = [AuthoredObject(r[0].lower(), parse_ts(r[1]), r[2], r[3]) for r in rows]
    objs.sort(key=lambda o: o.created_at)
    return objs


def _bot_objects(conn: sqlite3.Connection, repo: str, cut: float) -> list[BotObject]:
    out: list[BotObject] = []
    for r in conn.execute(
        "SELECT kind, comment_id, number, created_at, updated_at, author_login, author_type FROM comments WHERE repo = ?",
        (repo,),
    ):
        login = _bot_login(r["author_login"], r["author_type"])
        created = parse_ts(r["created_at"])
        if login is None or created > cut:
            continue
        kind = "issue_comment" if r["kind"] == "issue" else "review_comment"
        out.append(BotObject(kind, str(r["comment_id"]), r["number"], login, created, _ts(r["updated_at"])))
    for r in conn.execute(
        "SELECT number, is_pr, created_at, author_login, author_type FROM threads WHERE repo = ?", (repo,)
    ):
        login = _bot_login(r["author_login"], r["author_type"])
        created = parse_ts(r["created_at"])
        if login is None or created > cut:
            continue
        kind = "pr_opened" if r["is_pr"] else "issue_opened"
        out.append(BotObject(kind, str(r["number"]), r["number"], login, created, None))
    for r in conn.execute(
        "SELECT sha, committed_at, author_login, committer_login FROM commits WHERE repo = ?", (repo,)
    ):
        login = _bot_login(r["committer_login"], None) or _bot_login(r["author_login"], None)
        created = parse_ts(r["committed_at"])
        if login is None or created > cut:
            continue
        out.append(BotObject("commit", r["sha"], None, login, created, None))
    return out


def build_episodes(conn: sqlite3.Connection, cutoff: str | None = None) -> list[Episode]:
    cut = parse_ts(cutoff) if cutoff else math.inf
    started_meta = get_meta(conn, "collector_started_at")
    started = parse_ts(started_meta) if started_meta else math.inf
    workflows = {
        (r["repo"], r["path"]): (r["product"], r["owner_type"])
        for r in conn.execute("SELECT repo, path, product, owner_type FROM workflows WHERE product IS NOT NULL")
    }
    repo_rows = {
        r["repo"]: r
        for r in conn.execute("SELECT repo, owner_type, venue_truncated, commits_truncated FROM repos")
    }
    runs_by_repo: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for r in conn.execute(
        "SELECT * FROM runs WHERE conclusion IN ('success', 'failure') AND COALESCE(run_attempt, 1) = 1 "
        "AND created_at >= ? ORDER BY repo, created_at, run_id",
        (WINDOW_START,),
    ):
        if (r["repo"], r["path"]) in workflows and parse_ts(r["created_at"]) <= cut:
            runs_by_repo[r["repo"]].append(r)

    episodes: list[Episode] = []
    for repo in sorted(runs_by_repo):
        runs = runs_by_repo[repo]
        authored = _authored(conn, repo)
        index = BotIndex(_bot_objects(conn, repo, cut))
        windows: dict[int, RunWindow] = {
            r["run_id"]: make_window(
                r["run_id"], (repo, r["path"]), _ts(r["run_started_at"]), parse_ts(r["created_at"]), _ts(r["updated_at"])
            )
            for r in runs
        }
        all_windows = list(windows.values())
        by_agent: dict[tuple[str, str], list[RunWindow]] = defaultdict(list)
        for w in all_windows:
            by_agent[w.agent].append(w)
        logins = {agent: choose_agent_login(ws, index) for agent, ws in by_agent.items()}
        repo_row = repo_rows.get(repo)
        venue_truncated = True if repo_row is None else bool(repo_row["venue_truncated"])
        commits_truncated = True if repo_row is None else bool(repo_row["commits_truncated"])

        for r in runs:
            created = parse_ts(r["created_at"])
            event = r["event"]
            if event in HUMAN_TRIGGER_EVENTS:
                role, role_basis, trigger_thread = role_lookup(r["triggering_login"], created, authored)
            else:
                role, role_basis, trigger_thread = None, "event", None
            mode, contributor, reason = steering_for(event, role, r["triggering_login"], r["triggering_type"])
            window = windows[r["run_id"]]
            agent = (repo, r["path"])
            outputs, first = link_run(window, logins[agent], index, trigger_thread, cut)
            product, wf_owner = workflows[agent]
            owner_type = repo_row["owner_type"] if repo_row is not None and repo_row["owner_type"] else wf_owner
            episodes.append(
                Episode(
                    run_id=int(r["run_id"]),
                    repo=repo,
                    path=r["path"],
                    owner_type=owner_type,
                    product=product,
                    event=event,
                    conclusion=r["conclusion"],
                    triggering_login=r["triggering_login"],
                    role=role,
                    role_basis=role_basis,
                    steering_mode=mode,
                    contributor=contributor,
                    exclusion_reason=reason,
                    steering_confidence=steering_confidence(mode, event, role_basis),
                    run_created_at=created,
                    run_started_at=window.start,
                    run_updated_at=_ts(r["updated_at"]) or window.start,
                    trigger_thread=trigger_thread,
                    agent_login=logins[agent],
                    outputs=outputs,
                    first_output=first,
                    link_ambiguous=first is not None and is_ambiguous(first, int(r["run_id"]), all_windows),
                    venue_truncated=venue_truncated,
                    commits_truncated=commits_truncated,
                    collected_at=parse_ts(r["collected_at"]),
                    captured_live=created > started,
                )
            )
    return episodes


def in_headline(ep: Episode) -> bool:
    return (
        ep.steering_mode in HEADLINE_CLASSES
        and not ep.contributor
        and ep.exclusion_reason is None
        and ep.first_output is not None
        and not ep.link_ambiguous
        and not ep.venue_truncated
    )


def in_runstart(ep: Episode) -> bool:
    return (
        ep.steering_mode in HEADLINE_CLASSES
        and not ep.contributor
        and ep.exclusion_reason is None
        and not ep.venue_truncated
    )


def action_time_for(ep: Episode, basis: str) -> float | None:
    if basis == "first_output":
        return ep.first_output.action_at if ep.first_output is not None else None
    if basis == "run_start":
        return ep.run_started_at
    raise ValueError(f"unknown time basis: {basis}")
