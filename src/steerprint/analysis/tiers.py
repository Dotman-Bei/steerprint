"""Claim tiers (spec 4): the headline follows the data mechanically."""

from __future__ import annotations

from typing import Any

import pandas as pd

from steerprint.config import HEADLINE_CLASSES, MIN_EPISODES, MIN_REPOS

TIER_TEXT = {
    "A": "Three-way steering attribution from timing",
    "B": "Timing tells unattended from human-triggered runs; which human triggered a run is a measured null, with its interval",
    "C": "Unattended vs human-triggered runs; operator vs third party is described only, with no accuracy claim",
    "D": "The corpus plus descriptive timing contrasts; no held-out accuracy claim",
}
HEADLINE_TASK: dict[str, str | None] = {"A": "three_way", "B": "unattended_vs_human", "C": "unattended_vs_human", "D": None}


def class_counts(df: pd.DataFrame) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for cls in HEADLINE_CLASSES:
        sub = df[df["steering_mode"] == cls]
        out[cls] = {"episodes": int(len(sub)), "repos": int(sub["repo_id"].nunique())}
    hum = df[df["steering_mode"].isin(["operator", "third_party"])]
    out["human"] = {"episodes": int(len(hum)), "repos": int(hum["repo_id"].nunique())}
    return out


def claim_tier(
    counts: dict[str, dict[str, int]],
    op_vs_tp_ci_low: float | None,
    min_repos: int = MIN_REPOS,
    min_episodes: int = MIN_EPISODES,
) -> dict[str, Any]:
    def meets(key: str) -> bool:
        c = counts.get(key, {"episodes": 0, "repos": 0})
        return c["repos"] >= min_repos and c["episodes"] >= min_episodes

    if all(meets(c) for c in HEADLINE_CLASSES):
        tier = "A" if op_vs_tp_ci_low is not None and op_vs_tp_ci_low > 0.5 else "B"
    elif meets("unattended") and meets("human"):
        tier = "C"
    else:
        tier = "D"
    return {
        "tier": tier,
        "headline": TIER_TEXT[tier],
        "headline_task": HEADLINE_TASK[tier],
        "counts": counts,
        "minimums": {"repos": min_repos, "episodes": min_episodes},
        "op_vs_tp_ci_low": op_vs_tp_ci_low,
    }
