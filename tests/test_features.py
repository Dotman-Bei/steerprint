import math

import numpy as np
import pandas as pd
import pytest

from steerprint.analysis.features import T_FEATURES, build_features, grid_lock
from steerprint.analysis.load import frames
from steerprint.timeutil import fmt_ts, parse_ts

T0 = parse_ts("2026-11-20T00:00:00Z")  # a Friday
WEEK = math.log1p(7 * 86400)


def ep(eid, agent, repo, t, truncated=False):
    return {"id": eid, "agent_id": agent, "repo_id": repo, "steering_mode": "unattended", "first_output_at": fmt_ts(t),
            "run_started_at": fmt_ts(t - 60), "commits_truncated": truncated, "in_headline": True, "in_runstart": True}


def ven(vid, repo, t, kind, thread_kind=None, opened=None, role=None):
    return {"id": vid, "repo_id": repo, "timestamp": fmt_ts(t), "kind": kind, "thread_id": None if kind == "commit" else "t",
            "thread_kind": thread_kind, "thread_opened_at": fmt_ts(opened) if opened is not None else None,
            "author_association": role}


def feats(episodes, venue, target=None):
    fr = frames({"episodes": episodes, "venue_events": venue})
    times = pd.Series({e["id"]: parse_ts(e["first_output_at"]) for e in episodes})
    return build_features(fr, times, target)


def test_grid_lock_values():
    periodic = np.array([T0 + i * 3600.0 for i in range(6)])
    assert grid_lock(periodic) == pytest.approx(1 - 1 / math.sqrt(6))
    assert grid_lock(periodic[:2]) == 0.0
    rng = np.random.default_rng(0)
    assert grid_lock(T0 + rng.uniform(0, 7 * 86400, 6)) < 0.5


def test_venue_derived_features():
    venue = [
        ven("v1", "r1", T0, "issue_opened", "issue", T0, "NONE"),
        ven("v2", "r1", T0 + 3000, "issue_comment", "issue", T0, "OWNER"),
        ven("v3", "r1", T0 + 3500, "review_comment", "pr", T0 + 1000, "MEMBER"),
        ven("c1", "r1", T0 - 3600, "commit"),
    ]
    f = feats([ep("e1", "a1", "r1", T0 + 3600)], venue).loc["e1"]
    assert f["gap_prev_human"] == pytest.approx(math.log1p(100))
    assert f["n_human_10m"] == pytest.approx(math.log1p(2)) and f["n_human_24h"] == pytest.approx(math.log1p(3))
    assert f["prev_thread_age"] == pytest.approx(math.log1p(2600))
    assert (f["prev_is_opening"], f["prev_in_pr"], f["prev_role_operator"], f["prev_role_known"]) == (0.0, 1.0, 1.0, 1.0)
    assert f["hour_sin"] == pytest.approx(math.sin(2 * math.pi / 24)) and f["hour_cos"] == pytest.approx(math.cos(2 * math.pi / 24))
    assert f["weekend"] == 0.0 and f["n_hist"] == 0.0 and f["position"] == 1.0
    assert f["gap_prev_action"] == pytest.approx(WEEK) and f["grid_lock"] == 0.0
    assert math.isnan(f["cadence_cv"]) and math.isnan(f["reactivity"]) and math.isnan(f["hour_conc"])
    assert f["maint_gap"] == pytest.approx(math.log1p(7200)) and f["maint_hour_share"] == 0.0


def test_no_venue_and_truncated_commits():
    f = feats([ep("e2", "a2", "r2", T0 + 3600, truncated=True)], []).loc["e2"]
    assert f["gap_prev_human"] == pytest.approx(WEEK) and f["prev_thread_age"] == pytest.approx(WEEK)
    assert f["n_human_10m"] == 0.0 and f["n_human_24h"] == 0.0
    for col in ("prev_is_opening", "prev_in_pr", "prev_role_operator", "prev_role_known", "maint_hour_share", "maint_gap"):
        assert math.isnan(f[col]), col


def test_agent_history_and_target_order():
    episodes = [ep(f"h{k}", "ah", "rh", T0 + k * 3600) for k in range(5)]
    episodes.append(ep("w", "aw", "rw", parse_ts("2026-11-21T12:00:00Z")))
    out = feats(episodes, [], target=["h4", "h0", "h1", "w", "missing"])
    assert list(out.index) == ["h4", "h0", "h1", "w"]
    assert set(T_FEATURES) <= set(out.columns)
    h4, h0, h1 = out.loc["h4"], out.loc["h0"], out.loc["h1"]
    assert (h4["n_hist"], h4["position"]) == (4.0, 5.0)
    assert h4["gap_prev_action"] == pytest.approx(math.log1p(3600))
    assert h4["grid_lock"] == pytest.approx(1 - 1 / math.sqrt(5)) and h4["cadence_cv"] == pytest.approx(0.0)
    assert (h0["n_hist"], h0["position"]) == (0.0, 1.0) and math.isnan(h0["hour_conc"])
    assert h1["hour_conc"] == pytest.approx(math.cos(math.radians(7.5))) and math.isnan(h1["cadence_cv"])
    assert out.loc["w", "weekend"] == 1.0


def test_reactivity_share():
    venue = [ven("v1", "rr", T0 + 1000, "issue_comment", "issue", T0, "NONE"),
             ven("v2", "rr", T0 + 5000, "issue_comment", "issue", T0, "NONE")]
    episodes = [ep("r1", "ar", "rr", T0 + 1100), ep("r2", "ar", "rr", T0 + 3000), ep("r3", "ar", "rr", T0 + 5200)]
    out = feats(episodes, venue)
    assert out.loc["r3", "reactivity"] == pytest.approx(0.5)
    assert out.loc["r2", "reactivity"] == pytest.approx(1.0)
