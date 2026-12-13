import numpy as np
import pandas as pd
import pytest
from synth_release import make_records

from steerprint.analysis.evaluate import (
    BASES,
    TASKS,
    cap,
    contributor_set,
    eval_set,
    feasible,
    run_evaluation,
    task_frame,
)
from steerprint.analysis.load import frames


def test_cap_keeps_smallest_ids_per_agent_and_class():
    df = pd.DataFrame({"id": [f"e_{i:03d}" for i in range(60)][::-1], "agent_id": "a", "steering_mode": "operator"})
    out = cap(df)
    assert len(out) == 50 and list(out["id"]) == [f"e_{i:03d}" for i in range(50)]


def test_sets_and_task_frames():
    fr = frames(make_records(n_repos_per_class=3, eps_per_agent=4))
    head = eval_set(fr, "first_output")
    assert len(head) == 36 and not head["contributor"].any()
    assert len(contributor_set(fr)) == 39
    sub, y = task_frame(head, "unattended_vs_human")
    assert sorted(set(y)) == ["human", "unattended"] and len(sub) == 36
    sub, y = task_frame(head, "operator_vs_third_party")
    assert sorted(set(y)) == ["operator", "third_party"] and len(sub) == 24
    sub, y = task_frame(head, "matched_issue_comment")
    assert len(sub) == 24
    assert TASKS == ("three_way", "unattended_vs_human", "operator_vs_third_party", "matched_issue_comment")


def test_feasibility():
    y = np.array(["a"] * 12 + ["b"] * 12, dtype=object)
    groups = np.array([f"r{i % 6}" for i in range(12)] + [f"s{i % 6}" for i in range(12)], dtype=object)
    assert feasible(y, groups)
    assert not feasible(y[:12], groups[:12])
    assert not feasible(np.array(["a"] * 12 + ["b"] * 3, dtype=object), groups[:15])


def test_run_evaluation_on_small_synthetic():
    res = run_evaluation(frames(make_records(n_repos_per_class=8, eps_per_agent=6)), n_boot=20)
    m = res["metrics"]
    assert set(m) == set(BASES)
    tw = m["first_output"]["three_way"]
    assert tw["status"] == "ok" and tw["classes"] == ["operator", "third_party", "unattended"]
    assert 0.0 < tw["rows"]["majority"]["point"] <= 1 / 3 + 1e-9
    assert m["first_output"]["unattended_vs_human"]["rows"]["hgb_T"]["point"] > 0.8
    assert len(tw["rows"]) == 8 and tw["rows"]["hgb_T"]["n_repos"] == 24
    assert res["claim"]["tier"] == "D" and res["claim"]["counts"]["unattended"] == {"episodes": 48, "repos": 8}
    assert "counts_run_start" in res["claim"]
    assert [b["j"] for b in res["early_curve"]] == ["1", "2", "3", "5", "10", "20+"]
    assert res["early_curve"][-1]["n"] == 0
    assert set(res["lopo"]) == {"claude_code", "codex"}
    assert res["sensitivity"]["contributor"]["three_way"]["status"] == "ok"
    assert res["sensitivity"]["basis_switch"]["three_way"]["status"] == "ok"
