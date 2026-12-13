"""Per-episode features from public timing only (spec 5.2). No login, bot name, workflow or product."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from steerprint.analysis.load import Frames
from steerprint.config import OPERATOR_ROLES

DAY = 86400.0
WEEK_GAP = math.log1p(7 * DAY)
HIST_MAX = 20
PERIODS_MIN = (5, 10, 15, 30, 60, 120, 180, 240, 360, 720, 1440)
HUMAN_KINDS = ("issue_opened", "pr_opened", "issue_comment", "review_comment")
OPENING_KINDS = ("issue_opened", "pr_opened")

T_FEATURES = [
    "gap_prev_human", "n_human_10m", "n_human_24h", "prev_thread_age", "hour_sin", "hour_cos", "weekend",
    "gap_prev_action", "n_hist", "grid_lock", "cadence_cv", "reactivity", "hour_conc",
]
S_FEATURES = ["prev_is_opening", "prev_in_pr"]
C_FEATURES = ["maint_hour_share", "maint_gap"]
R_FEATURES = ["prev_role_operator", "prev_role_known"]
ALL_FEATURES = T_FEATURES + S_FEATURES + C_FEATURES + R_FEATURES
GROUP_FEATURES = {
    "reactivity": ["gap_prev_human", "n_human_10m", "n_human_24h", "prev_thread_age"],
    "schedule": ["grid_lock", "cadence_cv", "gap_prev_action", "n_hist"],
    "diurnal": ["hour_sin", "hour_cos", "weekend", "hour_conc"],
}


@dataclass(frozen=True)
class RepoVenue:
    t: np.ndarray
    thread_t: np.ndarray
    opening: np.ndarray
    in_pr: np.ndarray
    role_op: np.ndarray
    role_known: np.ndarray
    commits: np.ndarray


EMPTY_VENUE = RepoVenue(*(np.array([], dtype=float) for _ in range(7)))


def venue_index(venue: pd.DataFrame) -> dict[str, RepoVenue]:
    out: dict[str, RepoVenue] = {}
    for repo, g in venue.groupby("repo_id", sort=True):
        human = g[g["kind"].isin(HUMAN_KINDS)].sort_values(["t", "id"])
        roles = list(human["author_association"])
        out[str(repo)] = RepoVenue(
            t=human["t"].to_numpy(dtype=float),
            thread_t=human["t_thread"].to_numpy(dtype=float),
            opening=human["kind"].isin(OPENING_KINDS).to_numpy(dtype=float),
            in_pr=np.array([1.0 if k == "pr" else (0.0 if k == "issue" else np.nan) for k in human["thread_kind"]], dtype=float),
            role_op=np.array([1.0 if r in OPERATOR_ROLES else 0.0 for r in roles], dtype=float),
            role_known=np.array([1.0 if isinstance(r, str) and r else 0.0 for r in roles], dtype=float),
            commits=np.sort(g.loc[g["kind"] == "commit", "t"].to_numpy(dtype=float)),
        )
    return out


def grid_lock(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n < 3:
        return 0.0
    best = 0.0
    for p in PERIODS_MIN:
        period = p * 60.0
        r = abs(np.mean(np.exp(2j * np.pi * np.mod(x, period) / period)))
        best = max(best, r - 1.0 / math.sqrt(n))
    return max(0.0, float(best))


def _cadence_cv(x: np.ndarray) -> float:
    if len(x) < 3:
        return float("nan")
    gaps = np.diff(np.sort(x))
    mean = gaps.mean()
    return float(gaps.std() / mean) if mean > 0 else float("nan")


def _hour_conc(x: np.ndarray) -> float:
    if len(x) < 2:
        return float("nan")
    return float(abs(np.mean(np.exp(2j * np.pi * np.mod(x, DAY) / DAY))))


def _reactivity(hist: np.ndarray, human_t: np.ndarray) -> float:
    if len(hist) == 0:
        return float("nan")
    hi = np.searchsorted(human_t, hist, side="left")
    lo = np.searchsorted(human_t, hist - 300.0, side="left")
    return float(np.mean((hi - lo) > 0))


def _one(t: float, agent_times: np.ndarray, v: RepoVenue, commits_truncated: bool) -> dict[str, float]:
    k = int(np.searchsorted(agent_times, t, side="left"))
    hist = agent_times[:k][-HIST_MAX:]
    x = np.append(hist, t)
    f: dict[str, float] = {}
    i = int(np.searchsorted(v.t, t, side="left")) - 1
    if i >= 0:
        f["gap_prev_human"] = math.log1p(t - v.t[i])
        tt = v.thread_t[i]
        f["prev_thread_age"] = WEEK_GAP if math.isnan(tt) else math.log1p(max(0.0, t - tt))
        f["prev_is_opening"] = float(v.opening[i])
        f["prev_in_pr"] = float(v.in_pr[i])
        f["prev_role_operator"] = float(v.role_op[i])
        f["prev_role_known"] = float(v.role_known[i])
    else:
        f["gap_prev_human"] = WEEK_GAP
        f["prev_thread_age"] = WEEK_GAP
        for col in S_FEATURES + R_FEATURES:
            f[col] = float("nan")
    f["n_human_10m"] = math.log1p(i + 1 - int(np.searchsorted(v.t, t - 600.0, side="left")))
    f["n_human_24h"] = math.log1p(i + 1 - int(np.searchsorted(v.t, t - DAY, side="left")))
    angle = 2 * math.pi * (t % DAY) / DAY
    f["hour_sin"] = math.sin(angle)
    f["hour_cos"] = math.cos(angle)
    f["weekend"] = 1.0 if (math.floor(t / DAY) + 3) % 7 >= 5 else 0.0
    f["gap_prev_action"] = math.log1p(t - hist[-1]) if len(hist) else WEEK_GAP
    f["n_hist"] = float(len(hist))
    f["grid_lock"] = grid_lock(x)
    f["cadence_cv"] = _cadence_cv(x)
    f["reactivity"] = _reactivity(hist, v.t)
    f["hour_conc"] = _hour_conc(x)
    if commits_truncated:
        f["maint_hour_share"] = float("nan")
        f["maint_gap"] = float("nan")
    else:
        c = v.commits
        hi = int(np.searchsorted(c, t, side="left"))
        lo = int(np.searchsorted(c, t - 30 * DAY, side="left"))
        window = c[lo:hi]
        if len(window):
            d = np.abs(np.mod(window, DAY) / 3600.0 - (t % DAY) / 3600.0) % 24.0
            f["maint_hour_share"] = float(np.mean(np.minimum(d, 24.0 - d) <= 1.0))
        else:
            f["maint_hour_share"] = float("nan")
        f["maint_gap"] = math.log1p(t - c[hi - 1]) if hi > 0 else WEEK_GAP
    f["position"] = float(k + 1)
    return f


def build_features(
    fr: Frames,
    times: pd.Series,
    target: list[str] | None = None,
    venue: dict[str, RepoVenue] | None = None,
) -> pd.DataFrame:
    times = times.dropna().astype(float)
    venue = venue_index(fr.venue) if venue is None else venue
    ep = fr.episodes.set_index("id")
    agents = ep["agent_id"].reindex(times.index)
    hist = {str(a): np.sort(s.to_numpy(dtype=float)) for a, s in times.groupby(agents)}
    ids = list(times.index) if target is None else [i for i in target if i in times.index]
    rows = []
    for eid in ids:
        rows.append(_one(
            float(times[eid]),
            hist[str(ep.at[eid, "agent_id"])],
            venue.get(str(ep.at[eid, "repo_id"]), EMPTY_VENUE),
            bool(ep.at[eid, "commits_truncated"]),
        ))
    return pd.DataFrame(rows, index=pd.Index(ids, name="id"), columns=ALL_FEATURES + ["position"], dtype=float)
