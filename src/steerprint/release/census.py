"""Precursor census (spec 5.7): aggregate shares over parsed agent workflows. Never per workflow."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from typing import Any

from steerprint.config import PROBE_MIN_SUCCESS_RUNS

FLAGS = ("has_cron", "hosted_runner", "explicit_write", "perms_unspecified", "uses_secrets", "outsider_triggerable")


def _row(group: str, rows: list[sqlite3.Row]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "group": group,
        "n_workflows": len(rows),
        "n_active": sum(1 for r in rows if (r["success_runs_window"] or 0) >= PROBE_MIN_SUCCESS_RUNS),
    }
    for flag in FLAGS:
        vals = [int(r[flag]) for r in rows if r[flag] is not None]
        out[f"share_{flag}"] = round(sum(vals) / len(vals), 4) if vals else None
    return out


def build_census(conn: sqlite3.Connection, min_per_product: int = 10) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT product, success_runs_window, " + ", ".join(FLAGS)
        + " FROM workflows WHERE parsed = 1 AND product IS NOT NULL ORDER BY product"
    ).fetchall()
    by_product: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for r in rows:
        by_product[r["product"]].append(r)
    out = [_row("all", rows)]
    out.extend(_row(p, rs) for p, rs in sorted(by_product.items()) if len(rs) >= min_per_product)
    return out
