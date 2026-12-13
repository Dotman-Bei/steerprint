"""Private SQLite raw store (spec 3.3, 9.1). Never released; lives under data/raw/ (git-ignored).

Holds ids, timestamps, logins, user types, roles and numbers only: no bodies, titles, logs or
workflow text.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS workflows (
    repo TEXT NOT NULL,
    path TEXT NOT NULL,
    owner_type TEXT,
    query TEXT,
    discovered_at TEXT NOT NULL,
    parsed INTEGER NOT NULL DEFAULT 0,
    product TEXT,
    triggers TEXT,
    has_cron INTEGER,
    hosted_runner INTEGER,
    explicit_write INTEGER,
    perms_unspecified INTEGER,
    uses_secrets INTEGER,
    outsider_triggerable INTEGER,
    success_runs_window INTEGER,
    probed_at TEXT,
    fetched_until TEXT,
    last_run_at TEXT,
    PRIMARY KEY (repo, path)
);
CREATE TABLE IF NOT EXISTS repos (
    repo TEXT PRIMARY KEY,
    owner_type TEXT,
    venue_fetched_until TEXT,
    venue_truncated INTEGER NOT NULL DEFAULT 0,
    commits_truncated INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS runs (
    run_id INTEGER PRIMARY KEY,
    repo TEXT NOT NULL,
    path TEXT NOT NULL,
    event TEXT NOT NULL,
    conclusion TEXT,
    run_attempt INTEGER,
    triggering_login TEXT,
    triggering_type TEXT,
    actor_login TEXT,
    created_at TEXT NOT NULL,
    run_started_at TEXT,
    updated_at TEXT,
    collected_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_by_repo ON runs (repo, created_at);
CREATE TABLE IF NOT EXISTS threads (
    repo TEXT NOT NULL,
    number INTEGER NOT NULL,
    is_pr INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    author_login TEXT,
    author_type TEXT,
    author_association TEXT,
    PRIMARY KEY (repo, number)
);
CREATE TABLE IF NOT EXISTS comments (
    kind TEXT NOT NULL,
    comment_id INTEGER NOT NULL,
    repo TEXT NOT NULL,
    number INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT,
    author_login TEXT,
    author_type TEXT,
    author_association TEXT,
    PRIMARY KEY (kind, comment_id)
);
CREATE INDEX IF NOT EXISTS comments_by_repo ON comments (repo, created_at);
CREATE TABLE IF NOT EXISTS commits (
    repo TEXT NOT NULL,
    sha TEXT NOT NULL,
    committed_at TEXT NOT NULL,
    author_login TEXT,
    committer_login TEXT,
    PRIMARY KEY (repo, sha)
);
CREATE TABLE IF NOT EXISTS search_progress (
    term TEXT NOT NULL,
    shard TEXT NOT NULL,
    next_page INTEGER NOT NULL,
    done INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (term, shard)
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

PARSE_FLAGS = (
    "has_cron",
    "hosted_runner",
    "explicit_write",
    "perms_unspecified",
    "uses_secrets",
    "outsider_triggerable",
)
RUN_COLS = (
    "run_id",
    "repo",
    "path",
    "event",
    "conclusion",
    "run_attempt",
    "triggering_login",
    "triggering_type",
    "actor_login",
    "created_at",
    "run_started_at",
    "updated_at",
    "collected_at",
)
THREAD_COLS = ("repo", "number", "is_pr", "created_at", "author_login", "author_type", "author_association")
COMMENT_COLS = (
    "kind",
    "comment_id",
    "repo",
    "number",
    "created_at",
    "updated_at",
    "author_login",
    "author_type",
    "author_association",
)
COMMIT_COLS = ("repo", "sha", "committed_at", "author_login", "committer_login")


def _placeholders(cols: tuple[str, ...]) -> str:
    return ", ".join("?" for _ in cols)


def connect(path: Path | str) -> sqlite3.Connection:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p, timeout=60.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def upsert_workflow_hit(
    conn: sqlite3.Connection, repo: str, path: str, owner_type: str | None, query: str, discovered_at: str
) -> bool:
    cur = conn.execute(
        "INSERT OR IGNORE INTO workflows (repo, path, owner_type, query, discovered_at) VALUES (?, ?, ?, ?, ?)",
        (repo, path, owner_type, query, discovered_at),
    )
    conn.commit()
    return cur.rowcount == 1


def save_parse(conn: sqlite3.Connection, repo: str, path: str, parsed: dict[str, Any] | None) -> None:
    if parsed is None:
        conn.execute("UPDATE workflows SET parsed = 1, product = NULL WHERE repo = ? AND path = ?", (repo, path))
    else:
        conn.execute(
            "UPDATE workflows SET parsed = 1, product = ?, triggers = ?, has_cron = ?, hosted_runner = ?, "
            "explicit_write = ?, perms_unspecified = ?, uses_secrets = ?, outsider_triggerable = ? "
            "WHERE repo = ? AND path = ?",
            (
                parsed["product"],
                json.dumps(list(parsed["triggers"])),
                *(int(bool(parsed[flag])) for flag in PARSE_FLAGS),
                repo,
                path,
            ),
        )
    conn.commit()


def save_probe(conn: sqlite3.Connection, repo: str, path: str, success_runs: int, probed_at: str) -> None:
    conn.execute(
        "UPDATE workflows SET success_runs_window = ?, probed_at = ? WHERE repo = ? AND path = ?",
        (success_runs, probed_at, repo, path),
    )
    conn.commit()


def upsert_runs(conn: sqlite3.Connection, rows: list[dict[str, Any]]) -> int:
    """Insert runs not seen before; keep the first-seen row (and its collected_at). Returns rows inserted."""
    before = conn.total_changes
    conn.executemany(
        f"INSERT OR IGNORE INTO runs ({', '.join(RUN_COLS)}) VALUES ({_placeholders(RUN_COLS)})",
        [tuple(r[c] for c in RUN_COLS) for r in rows],
    )
    conn.commit()
    return conn.total_changes - before


def upsert_threads(conn: sqlite3.Connection, rows: list[dict[str, Any]]) -> None:
    conn.executemany(
        f"INSERT INTO threads ({', '.join(THREAD_COLS)}) VALUES ({_placeholders(THREAD_COLS)}) "
        "ON CONFLICT(repo, number) DO UPDATE SET is_pr = excluded.is_pr, "
        "author_association = excluded.author_association",
        [tuple(r[c] for c in THREAD_COLS) for r in rows],
    )
    conn.commit()


def upsert_comments(conn: sqlite3.Connection, rows: list[dict[str, Any]]) -> None:
    """Keep the earliest edit time after creation, so a later edit never hides the in-run edit."""
    conn.executemany(
        f"INSERT INTO comments ({', '.join(COMMENT_COLS)}) VALUES ({_placeholders(COMMENT_COLS)}) "
        "ON CONFLICT(kind, comment_id) DO UPDATE SET "
        "author_association = excluded.author_association, "
        "updated_at = CASE "
        "WHEN comments.updated_at IS NULL OR comments.updated_at <= comments.created_at THEN excluded.updated_at "
        "WHEN excluded.updated_at IS NULL OR excluded.updated_at <= excluded.created_at THEN comments.updated_at "
        "ELSE MIN(comments.updated_at, excluded.updated_at) END",
        [tuple(r[c] for c in COMMENT_COLS) for r in rows],
    )
    conn.commit()


def upsert_commits(conn: sqlite3.Connection, rows: list[dict[str, Any]]) -> None:
    conn.executemany(
        f"INSERT OR IGNORE INTO commits ({', '.join(COMMIT_COLS)}) VALUES ({_placeholders(COMMIT_COLS)})",
        [tuple(r[c] for c in COMMIT_COLS) for r in rows],
    )
    conn.commit()


def mark_repo_fetch(
    conn: sqlite3.Connection,
    repo: str,
    owner_type: str | None,
    fetched_until: str,
    venue_truncated: bool,
    commits_truncated: bool,
) -> None:
    """Record a venue fetch. Truncation flags are sticky: once set they stay set."""
    conn.execute(
        "INSERT INTO repos (repo, owner_type, venue_fetched_until, venue_truncated, commits_truncated) "
        "VALUES (?, ?, ?, ?, ?) ON CONFLICT(repo) DO UPDATE SET "
        "owner_type = COALESCE(excluded.owner_type, repos.owner_type), "
        "venue_fetched_until = excluded.venue_fetched_until, "
        "venue_truncated = MAX(repos.venue_truncated, excluded.venue_truncated), "
        "commits_truncated = MAX(repos.commits_truncated, excluded.commits_truncated)",
        (repo, owner_type, fetched_until, int(venue_truncated), int(commits_truncated)),
    )
    conn.commit()


def set_workflow_fetched(
    conn: sqlite3.Connection, repo: str, path: str, fetched_until: str, last_run_at: str | None
) -> None:
    """Set fetched_until; raise last_run_at only when the new value is later."""
    conn.execute(
        "UPDATE workflows SET fetched_until = ?, last_run_at = CASE "
        "WHEN ? IS NULL THEN last_run_at "
        "WHEN last_run_at IS NULL OR ? > last_run_at THEN ? "
        "ELSE last_run_at END WHERE repo = ? AND path = ?",
        (fetched_until, last_run_at, last_run_at, last_run_at, repo, path),
    )
    conn.commit()


def get_meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return None if row is None else str(row[0])


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    conn.commit()
