"""Deep fetch: runs of agent workflows, and each repo's public venue (spec 3.3).

Stores ids, timestamps, logins, user types, roles and numbers only: never bodies or titles.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from steerprint.config import PROBE_MIN_SUCCESS_RUNS, WINDOW_START
from steerprint.github import GitHubClient
from steerprint.probe import workflow_basename
from steerprint.store import (
    mark_repo_fetch,
    set_workflow_fetched,
    upsert_comments,
    upsert_commits,
    upsert_runs,
    upsert_threads,
)
from steerprint.timeutil import fmt_ts, norm_ts, parse_ts

EXECUTED = ("success", "failure")
RUNS_MAX_PAGES = 10
ISSUES_MAX_PAGES = 10
ISSUE_COMMENTS_MAX_PAGES = 30
REVIEW_COMMENTS_MAX_PAGES = 10
COMMITS_MAX_PAGES = 5


def _user(user: Any) -> tuple[str | None, str | None]:
    if not isinstance(user, dict):
        return None, None
    return user.get("login"), user.get("type")


def _number_from_url(url: str | None) -> int | None:
    if not url:
        return None
    tail = url.rstrip("/").rsplit("/", 1)[-1]
    return int(tail) if tail.isdigit() else None


def run_row(item: dict[str, Any], repo: str, path: str, collected_at: str) -> dict[str, Any] | None:
    """A runs-table row, or None while the run is still in progress (no conclusion)."""
    if item.get("conclusion") is None:
        return None
    trig_login, trig_type = _user(item.get("triggering_actor"))
    actor_login, _ = _user(item.get("actor"))
    return {
        "run_id": int(item["id"]),
        "repo": repo,
        "path": path,
        "event": item.get("event") or "",
        "conclusion": item.get("conclusion"),
        "run_attempt": int(item.get("run_attempt") or 1),
        "triggering_login": trig_login,
        "triggering_type": trig_type,
        "actor_login": actor_login,
        "created_at": norm_ts(item["created_at"]),
        "run_started_at": norm_ts(item.get("run_started_at")),
        "updated_at": norm_ts(item.get("updated_at")),
        "collected_at": collected_at,
    }


def fetch_runs(client: GitHubClient, conn: sqlite3.Connection, repo: str, path: str, since: str, now: str) -> int:
    """Store completed runs created since `since`. Returns the number of NEW executed runs."""
    items, _ = client.get_all(
        f"/repos/{repo}/actions/workflows/{workflow_basename(path)}/runs",
        {"created": f">={since}"},
        item_key="workflow_runs",
        max_pages=RUNS_MAX_PAGES,
    )
    rows = [r for r in (run_row(i, repo, path, now) for i in items) if r is not None]
    executed = [r for r in rows if r["conclusion"] in EXECUTED]
    others = [r for r in rows if r["conclusion"] not in EXECUTED]
    new_executed = upsert_runs(conn, executed)
    upsert_runs(conn, others)
    last = max((r["created_at"] for r in executed), default=None)
    set_workflow_fetched(conn, repo, path, now, last)
    return new_executed


def fetch_venue(
    client: GitHubClient, conn: sqlite3.Connection, repo: str, owner_type: str | None, since: str, now: str
) -> None:
    listing = {"since": since, "sort": "updated", "direction": "asc"}
    issues, t_issues = client.get_all(f"/repos/{repo}/issues", {"state": "all", **listing}, max_pages=ISSUES_MAX_PAGES)
    comments, t_comments = client.get_all(f"/repos/{repo}/issues/comments", listing, max_pages=ISSUE_COMMENTS_MAX_PAGES)
    reviews, t_reviews = client.get_all(f"/repos/{repo}/pulls/comments", listing, max_pages=REVIEW_COMMENTS_MAX_PAGES)
    commits, t_commits = client.get_all(f"/repos/{repo}/commits", {"since": since}, max_pages=COMMITS_MAX_PAGES)

    thread_rows = []
    for it in issues:
        if "number" not in it or not it.get("created_at"):
            continue
        login, utype = _user(it.get("user"))
        thread_rows.append(
            {
                "repo": repo,
                "number": int(it["number"]),
                "is_pr": int("pull_request" in it),
                "created_at": norm_ts(it["created_at"]),
                "author_login": login,
                "author_type": utype,
                "author_association": it.get("author_association"),
            }
        )
    upsert_threads(conn, thread_rows)

    comment_rows = []
    for kind, source, url_key in (("issue", comments, "issue_url"), ("review", reviews, "pull_request_url")):
        for c in source:
            if "id" not in c or not c.get("created_at"):
                continue
            login, utype = _user(c.get("user"))
            comment_rows.append(
                {
                    "kind": kind,
                    "comment_id": int(c["id"]),
                    "repo": repo,
                    "number": _number_from_url(c.get(url_key)),
                    "created_at": norm_ts(c["created_at"]),
                    "updated_at": norm_ts(c.get("updated_at")),
                    "author_login": login,
                    "author_type": utype,
                    "author_association": c.get("author_association"),
                }
            )
    upsert_comments(conn, comment_rows)

    commit_rows = []
    for c in commits:
        date = ((c.get("commit") or {}).get("committer") or {}).get("date")
        if not c.get("sha") or not date:
            continue
        commit_rows.append(
            {
                "repo": repo,
                "sha": c["sha"],
                "committed_at": norm_ts(date),
                "author_login": _user(c.get("author"))[0],
                "committer_login": _user(c.get("committer"))[0],
            }
        )
    upsert_commits(conn, commit_rows)

    mark_repo_fetch(
        conn,
        repo,
        owner_type,
        now,
        venue_truncated=t_issues or t_comments or t_reviews,
        commits_truncated=t_commits,
    )


def venue_since(fetched_until: str | None) -> str:
    """Resume point: one hour before the last fetch, never before WINDOW_START."""
    if fetched_until is None:
        return WINDOW_START
    return max(WINDOW_START, fmt_ts(parse_ts(fetched_until) - 3600))


def fetch_pending(client: GitHubClient, conn: sqlite3.Connection, limit: int, now: str) -> int:
    """Deep-fetch up to `limit` queued agent workflows (>= 3 successful runs, never fetched)."""
    rows = conn.execute(
        "SELECT w.repo, w.path, w.owner_type, r.venue_fetched_until FROM workflows w "
        "LEFT JOIN repos r ON r.repo = w.repo "
        "WHERE w.product IS NOT NULL AND w.success_runs_window >= ? AND w.fetched_until IS NULL "
        "ORDER BY w.success_runs_window DESC, w.repo, w.path LIMIT ?",
        (PROBE_MIN_SUCCESS_RUNS, limit),
    ).fetchall()
    done_repos: set[str] = set()
    for row in rows:
        fetch_runs(client, conn, row["repo"], row["path"], WINDOW_START, now)
        if row["repo"] not in done_repos:
            fetch_venue(client, conn, row["repo"], row["owner_type"], venue_since(row["venue_fetched_until"]), now)
            done_repos.add(row["repo"])
    return len(rows)
