"""Load the release into pandas frames (spec 6.1). Only released, pseudonymised fields are read."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from steerprint.timeutil import parse_ts

EPISODE_COLUMNS = [
    "id", "timestamp", "agent_id", "repo_id", "owner_kind", "product", "agent_login", "steering_mode",
    "steering_confidence", "trigger_event", "trigger_role", "role_basis", "contributor", "exclusion_reason",
    "run_created_at", "run_started_at", "first_output_at", "first_output_created_at", "n_outputs",
    "link_ambiguous", "venue_truncated", "commits_truncated", "collected_at", "captured_live",
    "in_headline", "in_runstart",
]
BOOL_COLUMNS = ["contributor", "link_ambiguous", "venue_truncated", "commits_truncated", "captured_live", "in_headline", "in_runstart"]
ACTION_COLUMNS = ["id", "episode_id", "agent_id", "repo_id", "timestamp", "created_at", "updated_at", "kind", "thread_id"]
VENUE_COLUMNS = [
    "id", "repo_id", "timestamp", "kind", "thread_id", "thread_kind", "thread_opened_at", "actor_id", "author_association",
]


@dataclass
class Frames:
    episodes: pd.DataFrame
    actions: pd.DataFrame
    venue: pd.DataFrame
    exclusions: list[dict[str, Any]] = field(default_factory=list)
    census: list[dict[str, Any]] = field(default_factory=list)


def _epoch(col: pd.Series) -> pd.Series:
    vals = [parse_ts(s) if isinstance(s, str) and s else np.nan for s in col]
    return pd.Series(vals, index=col.index, dtype=float)


def _num(v: Any) -> Any:
    if v is None or v == "":
        return None
    for cast in (int, float):
        try:
            return cast(v)
        except (TypeError, ValueError):
            pass
    return v


def read_release(folder: Path) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for name in ("episodes", "actions", "venue_events"):
        path = folder / f"{name}.jsonl"
        out[name] = (
            [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
            if path.exists() else []
        )
    for name in ("exclusions", "census"):
        path = folder / f"{name}.csv"
        if not path.exists():
            out[name] = []
            continue
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("#")]
        out[name] = [{k: _num(v) for k, v in row.items()} for row in csv.DictReader(lines)]
    return out


def frames(records: dict[str, list[dict[str, Any]]]) -> Frames:
    ep = pd.DataFrame(records.get("episodes", []), columns=EPISODE_COLUMNS)
    for col in BOOL_COLUMNS:
        ep[col] = pd.Series([v is True or v == 1 for v in ep[col]], index=ep.index, dtype=bool)
    ep["t_first"] = _epoch(ep["first_output_at"])
    ep["t_runstart"] = _epoch(ep["run_started_at"])
    ep["t_collected"] = _epoch(ep["collected_at"])
    act = pd.DataFrame(records.get("actions", []), columns=ACTION_COLUMNS)
    act["t"] = _epoch(act["timestamp"])
    ven = pd.DataFrame(records.get("venue_events", []), columns=VENUE_COLUMNS)
    ven["t"] = _epoch(ven["timestamp"])
    ven["t_thread"] = _epoch(ven["thread_opened_at"])
    exclusions = [{k: v for k, v in row.items() if k != "canary"} for row in records.get("exclusions", [])]
    census = [{k: v for k, v in row.items() if k != "canary"} for row in records.get("census", [])]
    return Frames(ep, act, ven, exclusions, census)
