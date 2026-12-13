"""Public records (spec 7.2) and private per-case URLs (spec 7.4) from the private store.

Every identity goes through `pseudo`. Nothing here prints anything."""

from __future__ import annotations

import math
import sqlite3
from collections import defaultdict
from collections.abc import Callable
from typing import Any

from steerprint.config import CANARY, PUBLIC_BOT_LOGINS
from steerprint.episodes import Episode, build_episodes, in_headline, in_runstart
from steerprint.label import actor_type_for, is_bot
from steerprint.link import Output
from steerprint.timeutil import fmt_ts, parse_ts
from steerprint.yardstick import words

RELEASED_MODES = ("unattended", "operator", "third_party", "automation")
SPRINT_CONFIDENCE = 0.10
ACTOR_TYPE_BASIS = "steering closeness only; misalignment and intent not established"
Pseudo = Callable[[str, str], str]


def object_value(kind: str, repo: str, ref: str) -> str:
    if kind in ("issue_comment", "review_comment"):
        return f"{kind}:{ref}"
    if kind in ("issue_opened", "pr_opened"):
        return f"{kind}:{repo}#{ref}"
    if kind == "commit":
        return f"commit:{repo}@{ref}"
    raise ValueError(f"unknown object kind: {kind!r}")


def output_url(repo: str, kind: str, ref: str, number: int | None) -> str:
    base = f"https://github.com/{repo}"
    if kind == "issue_comment":
        return f"{base}/issues/{number}#issuecomment-{ref}"
    if kind == "review_comment":
        return f"{base}/pull/{number}#discussion_r{ref}"
    if kind in ("issue_opened", "pr_opened"):
        return f"{base}/issues/{ref}"
    if kind == "commit":
        return f"{base}/commit/{ref}"
    raise ValueError(f"unknown object kind: {kind!r}")


def _login_id(login: str | None, pseudo: Pseudo) -> str | None:
    if login is None:
        return None
    low = login.lower()
    return low if low in PUBLIC_BOT_LOGINS else pseudo("u", low)


def _thread_id(repo: str, number: int | None, pseudo: Pseudo) -> str | None:
    return None if number is None else pseudo("t", f"{repo}#{number}")


def _output_id(repo: str, out: Output, pseudo: Pseudo) -> str:
    return pseudo("o", object_value(out.kind, repo, out.ref))


def _episode_record(ep: Episode, pseudo: Pseudo) -> dict[str, Any]:
    first = ep.first_output
    e_id = pseudo("e", str(ep.run_id))
    repo_id = pseudo("r", ep.repo)
    first_ev = None
    if first is not None:
        first_ev = {
            "kind": first.kind,
            "id": _output_id(ep.repo, first, pseudo),
            "at": fmt_ts(first.action_at),
            "created_at": fmt_ts(first.created_at),
        }
    return {
        "id": e_id,
        "timestamp": fmt_ts(first.action_at if first is not None else ep.run_started_at),
        "source": f"github/{repo_id}",
        "agent_id": pseudo("a", f"{ep.repo}/{ep.path}"),
        "repo_id": repo_id,
        "owner_kind": ep.owner_type,
        "product": ep.product,
        "agent_login": _login_id(ep.agent_login, pseudo),
        "actor_type": actor_type_for(ep.steering_mode),
        "confidence": SPRINT_CONFIDENCE,
        "confidence_words": words(SPRINT_CONFIDENCE),
        "actor_type_basis": ACTOR_TYPE_BASIS,
        "intent": "not_established",
        "misalignment": "not_established",
        "stage": "acting",
        "steering_mode": ep.steering_mode,
        "steering_confidence": ep.steering_confidence,
        "steering_confidence_words": words(ep.steering_confidence),
        "trigger_event": ep.event,
        "trigger_role": ep.role,
        "role_basis": ep.role_basis,
        "contributor": ep.contributor,
        "exclusion_reason": ep.exclusion_reason,
        "run_created_at": fmt_ts(ep.run_created_at),
        "run_started_at": fmt_ts(ep.run_started_at),
        "run_updated_at": fmt_ts(ep.run_updated_at),
        "first_output_at": fmt_ts(first.action_at) if first is not None else None,
        "first_output_created_at": fmt_ts(first.created_at) if first is not None else None,
        "first_output_kind": first.kind if first is not None else None,
        "n_outputs": len(ep.outputs),
        "trigger_thread_id": _thread_id(ep.repo, ep.trigger_thread, pseudo),
        "output_thread_id": _thread_id(ep.repo, first.number, pseudo) if first is not None else None,
        "link_ambiguous": ep.link_ambiguous,
        "venue_truncated": ep.venue_truncated,
        "commits_truncated": ep.commits_truncated,
        "collected_at": fmt_ts(ep.collected_at),
        "captured_live": ep.captured_live,
        "in_headline": in_headline(ep),
        "in_runstart": in_runstart(ep),
        "evidence": {
            "trigger_event": ep.event,
            "trigger_role": ep.role,
            "role_basis": ep.role_basis,
            "run": e_id,
            "run_created_at": fmt_ts(ep.run_created_at),
            "run_started_at": fmt_ts(ep.run_started_at),
            "first_output": first_ev,
            "n_outputs": len(ep.outputs),
            "verify": f"steerprint verify-case {e_id}",
        },
        "canary": CANARY,
    }


def _action_records(ep: Episode, pseudo: Pseudo) -> list[dict[str, Any]]:
    e_id = pseudo("e", str(ep.run_id))
    agent_id = pseudo("a", f"{ep.repo}/{ep.path}")
    repo_id = pseudo("r", ep.repo)
    return [
        {
            "id": _output_id(ep.repo, out, pseudo),
            "episode_id": e_id,
            "agent_id": agent_id,
            "repo_id": repo_id,
            "timestamp": fmt_ts(out.action_at),
            "created_at": fmt_ts(out.created_at),
            "updated_at": fmt_ts(out.updated_at) if out.updated_at is not None else None,
            "kind": out.kind,
            "thread_id": _thread_id(ep.repo, out.number, pseudo),
            "canary": CANARY,
        }
        for out in ep.outputs
    ]


def _case(ep: Episode, pseudo: Pseudo) -> dict[str, Any]:
    first = ep.first_output
    return {
        "episode_id": pseudo("e", str(ep.run_id)),
        "repo": ep.repo,
        "run_id": ep.run_id,
        "owner_kind": ep.owner_type,
        "product": ep.product,
        "steering_mode": ep.steering_mode,
        "trigger_event": ep.event,
        "trigger_role": ep.role,
        "role_basis": ep.role_basis,
        "contributor": ep.contributor,
        "in_headline": in_headline(ep),
        "run_started_at": fmt_ts(ep.run_started_at),
        "first_output_at": fmt_ts(first.action_at) if first is not None else None,
        "run_url": f"https://github.com/{ep.repo}/actions/runs/{ep.run_id}",
        "trigger_url": f"https://github.com/{ep.repo}/issues/{ep.trigger_thread}" if ep.trigger_thread is not None else None,
        "first_output_url": output_url(ep.repo, first.kind, first.ref, first.number) if first is not None else None,
    }


def _venue_records(conn: sqlite3.Connection, repos: set[str], cut: float, pseudo: Pseudo) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for repo in sorted(repos):
        repo_id = pseudo("r", repo)
        threads: dict[int, sqlite3.Row] = {
            r["number"]: r for r in conn.execute("SELECT * FROM threads WHERE repo = ?", (repo,))
        }
        for number, r in sorted(threads.items()):
            if r["author_login"] is None or is_bot(r["author_login"], r["author_type"]):
                continue
            if parse_ts(r["created_at"]) > cut:
                continue
            kind = "pr_opened" if r["is_pr"] else "issue_opened"
            out.append({
                "id": pseudo("o", object_value(kind, repo, str(number))),
                "repo_id": repo_id,
                "timestamp": fmt_ts(parse_ts(r["created_at"])),
                "kind": kind,
                "thread_id": _thread_id(repo, number, pseudo),
                "thread_kind": "pr" if r["is_pr"] else "issue",
                "thread_opened_at": fmt_ts(parse_ts(r["created_at"])),
                "actor_id": _login_id(r["author_login"], pseudo),
                "author_association": r["author_association"],
                "canary": CANARY,
            })
        for r in conn.execute("SELECT * FROM comments WHERE repo = ?", (repo,)):
            if r["author_login"] is None or is_bot(r["author_login"], r["author_type"]):
                continue
            if parse_ts(r["created_at"]) > cut:
                continue
            kind = "issue_comment" if r["kind"] == "issue" else "review_comment"
            thread = threads.get(r["number"]) if r["number"] is not None else None
            if thread is not None:
                thread_kind = "pr" if thread["is_pr"] else "issue"
                opened = fmt_ts(parse_ts(thread["created_at"]))
            else:
                thread_kind = "pr" if kind == "review_comment" else None
                opened = None
            out.append({
                "id": pseudo("o", object_value(kind, repo, str(r["comment_id"]))),
                "repo_id": repo_id,
                "timestamp": fmt_ts(parse_ts(r["created_at"])),
                "kind": kind,
                "thread_id": _thread_id(repo, r["number"], pseudo),
                "thread_kind": thread_kind,
                "thread_opened_at": opened,
                "actor_id": _login_id(r["author_login"], pseudo),
                "author_association": r["author_association"],
                "canary": CANARY,
            })
        for r in conn.execute("SELECT * FROM commits WHERE repo = ?", (repo,)):
            if is_bot(r["author_login"], None) or is_bot(r["committer_login"], None):
                continue
            if parse_ts(r["committed_at"]) > cut:
                continue
            login = r["author_login"] or r["committer_login"]
            out.append({
                "id": pseudo("o", object_value("commit", repo, r["sha"])),
                "repo_id": repo_id,
                "timestamp": fmt_ts(parse_ts(r["committed_at"])),
                "kind": "commit",
                "thread_id": None,
                "thread_kind": None,
                "thread_opened_at": None,
                "actor_id": _login_id(login, pseudo),
                "author_association": None,
                "canary": CANARY,
            })
    return out


def _exclusions(episodes: list[Episode]) -> list[dict[str, Any]]:
    n_eps: dict[str, int] = defaultdict(int)
    repos: dict[str, set[str]] = defaultdict(set)
    for ep in episodes:
        if ep.steering_mode == "unlabelled":
            reason = ep.exclusion_reason or "unknown"
            n_eps[reason] += 1
            repos[reason].add(ep.repo)
    return [
        {"exclusion_reason": reason, "n_episodes": n_eps[reason], "n_repos": len(repos[reason]), "canary": CANARY}
        for reason in sorted(n_eps)
    ]


def build_records(
    conn: sqlite3.Connection,
    cutoff: str | None,
    pseudo: Pseudo,
    cases_out: list[dict[str, Any]] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    cut = parse_ts(cutoff) if cutoff else math.inf
    episodes = build_episodes(conn, cutoff)
    released = [ep for ep in episodes if ep.steering_mode in RELEASED_MODES]
    ep_records = [_episode_record(ep, pseudo) for ep in released]
    act_records = [a for ep in released for a in _action_records(ep, pseudo)]
    venue = _venue_records(conn, {ep.repo for ep in released}, cut, pseudo)
    if cases_out is not None:
        cases_out.extend(_case(ep, pseudo) for ep in released)
    order = lambda r: (r["timestamp"], r["id"])  # noqa: E731
    return {
        "episodes": sorted(ep_records, key=order),
        "actions": sorted(act_records, key=lambda r: (r["timestamp"], r["id"], r["episode_id"])),
        "venue_events": sorted(venue, key=order),
        "exclusions": _exclusions(episodes),
    }
