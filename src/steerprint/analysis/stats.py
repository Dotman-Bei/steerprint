"""Corpus statistics (spec 6.2): counts, link rate, capture latency and lags. Aggregates only."""

from __future__ import annotations

from typing import Any

import numpy as np

from steerprint.analysis.evaluate import eval_set
from steerprint.analysis.load import Frames
from steerprint.analysis.tiers import class_counts


def _counts(series) -> dict[str, int]:
    return {str(k): int(v) for k, v in series.fillna("none").astype(str).value_counts().sort_index().items()}


def corpus_stats(fr: Frames) -> dict[str, Any]:
    ep = fr.episodes
    linked = ep["t_first"].notna()
    live = ep["captured_live"] & linked
    lags: dict[str, dict[str, float]] = {}
    for (product, mode), g in ep[linked].groupby(["product", "steering_mode"]):
        lags.setdefault(str(product), {})[str(mode)] = float(np.median(g["t_first"] - g["t_runstart"]))
    return {
        "n_episodes": int(len(ep)),
        "n_repos": int(ep["repo_id"].nunique()),
        "n_agents": int(ep["agent_id"].nunique()),
        "n_actions": int(len(fr.actions)),
        "n_venue_events": int(len(fr.venue)),
        "by_class": _counts(ep["steering_mode"]),
        "by_product": _counts(ep["product"]),
        "by_event": _counts(ep["trigger_event"]),
        "by_role": _counts(ep["trigger_role"]),
        "headline": class_counts(eval_set(fr, "first_output")),
        "headline_by_product": _counts(eval_set(fr, "first_output")["product"]),
        "runstart": class_counts(eval_set(fr, "run_start")),
        "link_rate": float(linked.mean()) if len(ep) else None,
        "capture_latency_s_median": float(np.median(ep.loc[live, "t_collected"] - ep.loc[live, "t_first"])) if live.any() else None,
        "lag_run_start_to_action_s_median": lags,
        "exclusions": fr.exclusions,
    }
