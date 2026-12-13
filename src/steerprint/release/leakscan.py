"""Leak scan (spec 7.3): fail the release if any raw identity from the private store appears.

Hits report file, line and category only, never the matching token."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from steerprint.config import PUBLIC_BOT_LOGINS

TOKEN_SPLIT = re.compile(r"[^A-Za-z0-9_.\-\[\]/]+")
MIN_PART = 4
MIN_ID_DIGITS = 6


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN_SPLIT.split(text) if t]


@dataclass
class RawTokens:
    full_names: set[str] = field(default_factory=set)
    names: set[str] = field(default_factory=set)
    logins: set[str] = field(default_factory=set)
    ids: set[str] = field(default_factory=set)


@dataclass(frozen=True)
class Hit:
    file: str
    line: int
    category: str


def raw_tokens(conn: sqlite3.Connection) -> RawTokens:
    raw = RawTokens()
    repos: set[str] = set()
    for table in ("workflows", "repos", "runs", "threads", "comments", "commits"):
        repos.update(r[0] for r in conn.execute(f"SELECT DISTINCT repo FROM {table}") if r[0])
    for repo in repos:
        low = repo.lower()
        raw.full_names.add(low)
        for part in low.split("/"):
            if len(part) >= MIN_PART:
                raw.names.add(part)
    login_sql = (
        "SELECT triggering_login FROM runs UNION SELECT actor_login FROM runs "
        "UNION SELECT author_login FROM threads UNION SELECT author_login FROM comments "
        "UNION SELECT author_login FROM commits UNION SELECT committer_login FROM commits"
    )
    for (login,) in conn.execute(login_sql):
        if login and len(login) >= MIN_PART and login.lower() not in PUBLIC_BOT_LOGINS:
            raw.logins.add(login.lower())
    for (rid,) in conn.execute("SELECT run_id FROM runs UNION SELECT comment_id FROM comments"):
        if rid is not None and len(str(rid)) >= MIN_ID_DIGITS:
            raw.ids.add(str(rid))
    for (sha,) in conn.execute("SELECT sha FROM commits"):
        if sha:
            raw.ids.add(sha.lower())
    return raw


def _category(tok: str, raw: RawTokens, exempt: set[str]) -> str | None:
    low = tok.lower()
    if low in raw.full_names:
        return "full_name"
    if low in raw.ids:
        return "raw_id"
    if low.isdigit() or low in exempt:
        return None
    if low in raw.names:
        return "repo_part"
    if low in raw.logins:
        return "login"
    return None


def scan_text(text: str, raw: RawTokens, exempt: set[str], file: str = "") -> list[Hit]:
    exempt_low = {e.lower() for e in exempt}
    hits: list[Hit] = []
    for n, line in enumerate(text.splitlines(), start=1):
        for tok in tokens(line):
            cat = _category(tok, raw, exempt_low)
            if cat is not None:
                hits.append(Hit(file, n, cat))
                break
    return hits


def scan_paths(paths: list[Path], raw: RawTokens, exempt: set[str]) -> list[Hit]:
    files: list[Path] = []
    for p in paths:
        files.extend(sorted(f for f in p.rglob("*") if f.is_file()) if p.is_dir() else [p])
    hits: list[Hit] = []
    for f in files:
        hits.extend(scan_text(f.read_text(encoding="utf-8", errors="replace"), raw, exempt, str(f)))
    return hits
