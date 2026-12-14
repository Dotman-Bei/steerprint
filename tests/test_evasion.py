import numpy as np
import pandas as pd
import pytest
from synth_release import T0, make_records

from steerprint.analysis.evasion import D_MINUTES, busiest_start, e1_shift, e2_shift, e3_shift, first_crossing, run_evasion
from steerprint.analysis.features import EMPTY_VENUE, RepoVenue
from steerprint.analysis.load import frames

HOUR = 3600.0


def venue_at(times):
    t = np.sort(np.asarray(times, dtype=float))
    z = np.zeros(len(t))
    return {"r": RepoVenue(t, z, z, z, z, z, np.array([], dtype=float))}


def test_e1_shift():
    times = pd.Series({"a": T0, "b": T0 + 100, "c": T0 + 200})
    same, dropped, cost = e1_shift(times, ["a", "b"], 0, np.random.default_rng(0))
    assert same.equals(times) and dropped == set() and cost["n"] == 2
    moved, _, _ = e1_shift(times, ["a", "b"], 10, np.random.default_rng(0))
    assert (moved[["a", "b"]] - times[["a", "b"]]).between(0, 600).all() and moved["c"] == times["c"]


def test_e2_defers_outside_busiest_hours():
    assert busiest_start(np.array([9] * 5 + [10] * 5)) == 1
    assert busiest_start(np.array([], dtype=int)) == 0
    venue = venue_at([T0 + 9 * HOUR + i for i in range(5)] + [T0 + 10 * HOUR + i for i in range(5)])
    times = pd.Series({"in": T0 + 5 * HOUR, "out": T0 + 12 * HOUR})
    repo_of = pd.Series({"in": "r", "out": "r"})
    new, dropped, cost = e2_shift(times, ["in", "out"], repo_of, venue, np.random.default_rng(0))
    assert new["in"] == times["in"] and dropped == set()
    assert T0 + 86400 + HOUR <= new["out"] < T0 + 86400 + HOUR + 1800
    assert cost["n"] == 2 and len(cost["delays"]) == 1


def test_e3_mimics_or_drops():
    venue = venue_at([T0 + 1000])
    times = pd.Series({"x": T0 + 500, "y": T0 + 2000})
    repo_of = pd.Series({"x": "r", "y": "r"})
    new, dropped, cost = e3_shift(times, ["x", "y"], repo_of, venue, np.random.default_rng(0))
    assert T0 + 1030 <= new["x"] <= T0 + 1300 and dropped == {"y"} and "y" not in new.index
    assert cost["n"] == 2 and cost["dropped"] == 1
    _, dropped2, _ = e3_shift(times, ["x"], pd.Series({"x": "none"}), {}, np.random.default_rng(0))
    assert dropped2 == {"x"} and EMPTY_VENUE.t.size == 0


def test_first_crossing():
    assert first_crossing([0, 2, 5, 10], [0.9, 0.6, 0.3, 0.1], 1 / 3) == pytest.approx(2 + (0.6 - 1 / 3) / 0.3 * 3)
    assert first_crossing([0, 2], [0.9, 0.8], 1 / 3) is None
    assert first_crossing([0, 2], [0.2, 0.1], 1 / 3) == 0


def test_run_evasion_small():
    res = run_evasion(frames(make_records(n_repos_per_class=8, eps_per_agent=6)), n_boot=10)
    assert res["status"] == "ok"
    e1 = res["e1"]
    assert e1["D_minutes"] == list(D_MINUTES) and len(e1["hgb_T"]["ba"]) == len(D_MINUTES)
    assert set(e1["groups"]) == {"reactivity", "schedule", "diurnal"}
    assert e1["hgb_T"]["recall_unattended"][0] > 0.8
    assert 0.0 <= res["e2"]["share_deferred"] <= 1.0 and 0.0 <= res["e3"]["share_dropped"] <= 1.0
    assert set(res["cost"]) == {"chance", "recall_crossing_minutes", "ci_crossing_minutes"}


def test_run_evasion_binary_task():
    res = run_evasion(frames(make_records(n_repos_per_class=8, eps_per_agent=6)), n_boot=10, task="unattended_vs_human")
    assert res["status"] == "ok" and res["task"] == "unattended_vs_human"
    assert res["cost"]["chance"] == 0.5
    assert len(res["e1"]["hgb_T"]["recall_unattended"]) == len(D_MINUTES)
    assert res["e1"]["hgb_T"]["recall_unattended"][0] > 0.8
    assert run_evasion(frames(make_records(n_repos_per_class=8, eps_per_agent=6)), n_boot=10)["task"] == "three_way"

