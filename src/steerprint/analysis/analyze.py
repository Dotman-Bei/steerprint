"""One command, offline, deterministic (spec 6.1): release in, results/*.json and figures out."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from steerprint.analysis.evaluate import run_evaluation
from steerprint.analysis.evasion import run_evasion
from steerprint.analysis.features import venue_index
from steerprint.analysis.figures import CLASSES, make_figures, select_window
from steerprint.analysis.load import frames, read_release
from steerprint.analysis.stats import corpus_stats

RESULT_FILES = (
    "claim.json", "metrics.json", "early_curve.json", "lopo.json", "evasion.json",
    "sensitivity.json", "corpus_stats.json", "census.json", "evasion_binary.json", "figures.json",
)


def clean(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [clean(v) for v in obj.tolist()]
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        x = float(obj)
        return None if math.isnan(x) or math.isinf(x) else round(x, 6)
    return obj


def _write(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(clean(obj), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def analyze(release: Path, out: Path, n_boot: int = 1000) -> dict[str, Any]:
    fr = frames(read_release(release))
    venue = venue_index(fr.venue)
    ev = run_evaluation(fr, n_boot, venue)
    evasion = run_evasion(fr, n_boot, venue)
    # Added after the freeze: the same E1-E3 on the binary task, for tiers that may not score three-way.
    evasion_binary = run_evasion(fr, n_boot, venue, task="unattended_vs_human")
    picks = select_window(fr)["picks"]
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "claim.json": ev["claim"],
        "metrics.json": ev["metrics"],
        "early_curve.json": ev["early_curve"],
        "lopo.json": ev["lopo"],
        "evasion.json": evasion,
        "sensitivity.json": ev["sensitivity"],
        "corpus_stats.json": corpus_stats(fr),
        "census.json": fr.census,
        "evasion_binary.json": evasion_binary,
        "figures.json": {"fig1": {"classes": [c for c in CLASSES if c in picks]}},
    }
    for name in RESULT_FILES:
        _write(out / name, payload[name])
    figures = make_figures(
        fr, {"metrics": ev["metrics"], "claim": ev["claim"], "early_curve": ev["early_curve"], "evasion": evasion,
             "evasion_binary": evasion_binary},
        out / "figures",
    )
    return {"tier": ev["claim"]["tier"], "files": list(RESULT_FILES), "figures": [p.name for p in figures]}
