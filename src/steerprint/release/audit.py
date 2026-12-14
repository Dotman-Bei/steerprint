"""Label audit (spec 6.5): a seeded sample to check against the public run pages, and its error rate."""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

from steerprint.config import HEADLINE_CLASSES
from steerprint.release.cases import headline_sample

AUDIT_COLUMNS = (
    "episode_id", "steering_mode", "trigger_event", "trigger_role", "role_basis",
    "run_url", "trigger_url", "first_output_url", "verdict", "note",
)
VERDICTS = ("correct", "wrong", "unclear")


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def write_sample(cases: list[dict[str, Any]], path: Path, n: int, force: bool) -> int:
    if path.exists() and not force and any((r.get("verdict") or "").strip() for r in _read(path)):
        raise FileExistsError(f"{path} already has verdicts; use --force to replace it")
    picked = headline_sample(cases, per_class=n // len(HEADLINE_CLASSES), seed=1, org_only=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=AUDIT_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for c in picked:
            writer.writerow({**{k: c.get(k) for k in AUDIT_COLUMNS[:-2]}, "verdict": "", "note": ""})
    return len(picked)


def _summary(rows: list[dict[str, str]]) -> dict[str, Any]:
    verdicts = [(r.get("verdict") or "").strip().lower() for r in rows]
    n_correct, n_wrong, n_unclear = (verdicts.count(v) for v in VERDICTS)
    decided = n_correct + n_wrong
    lo, hi = wilson(n_wrong, decided)
    return {
        "n_checked": n_correct + n_wrong + n_unclear,
        "n_correct": n_correct,
        "n_wrong": n_wrong,
        "n_unclear": n_unclear,
        "error_rate": n_wrong / decided if decided else None,
        "error_ci": [lo, hi],
    }


def score(path: Path) -> dict[str, Any]:
    rows = _read(path)
    res = _summary(rows)
    res["per_class"] = {cls: _summary([r for r in rows if r["steering_mode"] == cls]) for cls in HEADLINE_CLASSES}
    checked = [r for r in rows if (r.get("verdict") or "").strip().lower() in VERDICTS]
    notes = [((r.get("verdict") or "").strip().lower(), (r.get("note") or "").strip().lower()) for r in checked]
    # Who checked each row is recorded in its note: rows a Claude session checked start "AI-checked".
    res["n_ai_checked"] = sum(n.startswith("ai-checked") for _, n in notes)
    res["n_head_commit_traced"] = sum(v in ("correct", "wrong") and "head commit" in n for v, n in notes)
    return res
