from synth_release import make_records

from steerprint.analysis.figures import make_figures, select_window
from steerprint.analysis.load import frames
from steerprint.analysis.stats import corpus_stats


def fake_results():
    row = {"point": 0.8, "ci": [0.7, 0.9]}
    tw = {"status": "ok", "classes": ["operator", "third_party", "unattended"],
          "rows": {r: row for r in ("majority", "gap_threshold", "lr_T", "hgb_T", "hgb_TS", "hgb_TSC", "role_lookup", "hgb_TSCR")}}
    metrics = {"first_output": {"three_way": tw, "unattended_vs_human": tw, "operator_vs_third_party": {"status": "insufficient"}},
               "run_start": {"three_way": tw}}
    evasion = {"status": "ok", "e1": {"D_minutes": [0, 2, 5, 10, 30, 60, 120, 240],
               "hgb_T": {"ba": [0.8, 0.78, 0.7, 0.6, 0.5, 0.4, 0.35, 0.34], "ci": [[0.7, 0.9]] * 8,
                         "recall_unattended": [0.9, 0.8, 0.6, 0.4, 0.3, 0.2, 0.2, 0.1]},
               "groups": {g: {"ba": [0.6] * 8} for g in ("reactivity", "schedule", "diurnal")}},
               "cost": {"chance": 1 / 3, "recall_crossing_minutes": 12.5, "ci_crossing_minutes": None}}
    early = [{"j": j, "n": 40, "point": 0.7, "ci": [0.6, 0.8]} for j in ("1", "2", "3", "5", "10")] + [{"j": "20+", "n": 0, "point": None, "ci": None}]
    claim = {"tier": "B", "headline": "x", "headline_task": "unattended_vs_human"}
    return {"metrics": metrics, "claim": claim, "early_curve": early, "evasion": evasion}


def test_corpus_stats():
    fr = frames(make_records(n_repos_per_class=3, eps_per_agent=4))
    s = corpus_stats(fr)
    assert s["n_episodes"] == 39 and s["n_repos"] == 9 and s["n_agents"] == 9
    assert s["by_class"] == {"operator": 12, "third_party": 15, "unattended": 12}
    assert s["link_rate"] == 1.0 and s["headline"]["third_party"]["episodes"] == 12
    assert s["exclusions"] == [{"exclusion_reason": "bot_trigger", "n_episodes": 3, "n_repos": 2}]
    assert 30 <= s["lag_run_start_to_action_s_median"]["claude_code"]["operator"] <= 120


def test_select_window_picks_three_agents():
    sel = select_window(frames(make_records(n_repos_per_class=4, eps_per_agent=6)))
    assert set(sel["picks"]) == {"unattended", "operator", "third_party"}
    assert all(p["n"] >= 3 for p in sel["picks"].values())
    assert sel["end"] - sel["start"] == 7 * 86400


def test_make_figures_writes_all_files(tmp_path):
    fr = frames(make_records(n_repos_per_class=4, eps_per_agent=6))
    paths = make_figures(fr, fake_results(), tmp_path / "figures")
    names = sorted(p.name for p in paths)
    assert names == ["fig1_timeline.png", "fig1_timeline.svg", "fig2_ablation.png", "fig3_early_curve.png", "fig4_evasion.png"]
    assert all(p.stat().st_size > 1000 for p in paths)
    empty = make_figures(frames({}), {"metrics": {}, "claim": {"tier": "D", "headline_task": None}, "early_curve": [],
                                      "evasion": {"status": "insufficient"}}, tmp_path / "empty")
    assert len(empty) == 5
