"""Sharded code-search discovery of agent workflow files (spec 3.1). Resumable per (term, shard)."""

from __future__ import annotations

import sqlite3
import tomllib
from dataclasses import dataclass
from pathlib import Path

from steerprint.github import GitHubClient
from steerprint.store import upsert_workflow_hit


@dataclass(frozen=True)
class DiscoveryConfig:
    terms: tuple[str, ...]
    shards: tuple[str, ...]
    max_pages: int


def load_discovery_config(path: Path) -> DiscoveryConfig:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    return DiscoveryConfig(tuple(data["terms"]), tuple(data["shards"]), int(data["max_pages"]))


def is_workflow_path(path: str) -> bool:
    prefix = ".github/workflows/"
    if not path.startswith(prefix):
        return False
    name = path[len(prefix) :]
    return "/" not in name and name.endswith((".yml", ".yaml"))


def _progress(conn: sqlite3.Connection, term: str, shard: str) -> tuple[int, bool]:
    row = conn.execute(
        "SELECT next_page, done FROM search_progress WHERE term = ? AND shard = ?", (term, shard)
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO search_progress (term, shard, next_page, done) VALUES (?, ?, 1, 0)", (term, shard)
        )
        conn.commit()
        return 1, False
    return int(row["next_page"]), bool(row["done"])


def discover_step(
    client: GitHubClient, conn: sqlite3.Connection, cfg: DiscoveryConfig, pages: int, now: str
) -> int:
    """Fetch up to `pages` code-search pages in (term, shard) priority order. Returns new workflows."""
    new = 0
    pages_left = pages
    for term in cfg.terms:
        for shard in cfg.shards:
            next_page, done = _progress(conn, term, shard)
            while not done and pages_left > 0:
                res = client.get(
                    "/search/code",
                    {"q": f"{term} path:.github/workflows {shard}", "per_page": 100, "page": next_page},
                )
                pages_left -= 1
                items = res[0].get("items", []) if res is not None else []
                for hit in items:
                    path = hit.get("path", "")
                    repository = hit.get("repository") or {}
                    full_name = repository.get("full_name")
                    if full_name and is_workflow_path(path):
                        owner_type = (repository.get("owner") or {}).get("type")
                        if upsert_workflow_hit(conn, full_name, path, owner_type, term, now):
                            new += 1
                next_page += 1
                done = res is None or len(items) < 100 or next_page > cfg.max_pages
                conn.execute(
                    "UPDATE search_progress SET next_page = ?, done = ? WHERE term = ? AND shard = ?",
                    (next_page, int(done), term, shard),
                )
                conn.commit()
            if pages_left <= 0:
                return new
    return new


def discovery_exhausted(conn: sqlite3.Connection, cfg: DiscoveryConfig) -> bool:
    for term in cfg.terms:
        for shard in cfg.shards:
            row = conn.execute(
                "SELECT done FROM search_progress WHERE term = ? AND shard = ?", (term, shard)
            ).fetchone()
            if row is None or not row["done"]:
                return False
    return True
