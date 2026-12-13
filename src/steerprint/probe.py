"""Workflow content fetch + parse, and the one-call activity probe (spec 3.2, 3.3)."""

from __future__ import annotations

import base64
import sqlite3
from urllib.parse import quote

from steerprint.github import GitHubClient
from steerprint.store import save_parse, save_probe
from steerprint.timeutil import now_iso
from steerprint.workflow_parse import parse_workflow

# Hits from a "cron" discovery term go first: scheduled (unattended) workflows are the scarcest class.
CRON_FIRST = "CASE WHEN query LIKE '%cron%' THEN 0 ELSE 1 END"


def workflow_basename(path: str) -> str:
    """The workflow file name, URL-quoted, as the runs endpoint expects it."""
    return quote(path.rsplit("/", 1)[-1])


def parse_pending(client: GitHubClient, conn: sqlite3.Connection, limit: int) -> int:
    """Fetch and parse up to `limit` unparsed workflow files. Returns the number processed."""
    rows = conn.execute(
        "SELECT repo, path FROM workflows WHERE parsed = 0 "
        f"ORDER BY {CRON_FIRST}, discovered_at, repo, path LIMIT ?",
        (limit,),
    ).fetchall()
    for row in rows:
        res = client.get(f"/repos/{row['repo']}/contents/{quote(row['path'])}")
        info = None
        if res is not None and isinstance(res[0], dict) and res[0].get("encoding") == "base64":
            text = base64.b64decode(res[0].get("content", "")).decode("utf-8", errors="replace")
            info = parse_workflow(text)
        save_parse(conn, row["repo"], row["path"], info.as_store_dict() if info is not None else None)
    return len(rows)


def probe_pending(client: GitHubClient, conn: sqlite3.Connection, limit: int, window_start: str) -> int:
    """One call per agent workflow: count successful runs since window_start. Returns the number probed."""
    rows = conn.execute(
        "SELECT repo, path FROM workflows WHERE parsed = 1 AND product IS NOT NULL AND probed_at IS NULL "
        f"ORDER BY {CRON_FIRST}, discovered_at, repo, path LIMIT ?",
        (limit,),
    ).fetchall()
    for row in rows:
        res = client.get(
            f"/repos/{row['repo']}/actions/workflows/{workflow_basename(row['path'])}/runs",
            {"status": "success", "created": f">={window_start}", "per_page": 1},
        )
        total = int(res[0].get("total_count", 0)) if res is not None else 0
        save_probe(conn, row["repo"], row["path"], total, now_iso())
    return len(rows)
