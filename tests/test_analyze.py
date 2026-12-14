import json
import socket

import pytest
from synth_release import make_records, write_release

from steerprint import cli
from steerprint.analysis.analyze import RESULT_FILES, analyze, clean


@pytest.fixture
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise RuntimeError("network access attempted")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def test_end_to_end_meets_minimums_without_network(tmp_path, no_network):
    write_release(make_records(n_repos_per_class=26, eps_per_agent=6), tmp_path / "release")
    summary = analyze(tmp_path / "release", tmp_path / "results", n_boot=30)
    assert summary["tier"] in ("A", "B")
    for name in RESULT_FILES:
        assert (tmp_path / "results" / name).exists(), name
    for fig in ("fig1_timeline.png", "fig1_timeline.svg", "fig2_ablation.png", "fig3_early_curve.png", "fig4_evasion.png"):
        assert (tmp_path / "results" / "figures" / fig).exists(), fig
    metrics = json.loads((tmp_path / "results" / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["first_output"]["unattended_vs_human"]["rows"]["hgb_T"]["point"] > 0.8
    claim = json.loads((tmp_path / "results" / "claim.json").read_text(encoding="utf-8"))
    assert claim["counts"]["unattended"] == {"episodes": 156, "repos": 26}
    binary = json.loads((tmp_path / "results" / "evasion_binary.json").read_text(encoding="utf-8"))
    assert binary["status"] == "ok" and binary["task"] == "unattended_vs_human" and binary["cost"]["chance"] == 0.5
    figs = json.loads((tmp_path / "results" / "figures.json").read_text(encoding="utf-8"))
    assert figs["fig1"]["classes"] == ["unattended", "operator", "third_party"]
    stats = json.loads((tmp_path / "results" / "corpus_stats.json").read_text(encoding="utf-8"))
    assert sum(stats["headline_by_product"].values()) == sum(c["episodes"] for k, c in claim["counts"].items() if k != "human")
    census = json.loads((tmp_path / "results" / "census.json").read_text(encoding="utf-8"))
    assert census[0]["group"] == "all" and census[0]["n_workflows"] == 78


def test_deterministic_and_cli(tmp_path, no_network, capsys):
    write_release(make_records(n_repos_per_class=8, eps_per_agent=6), tmp_path / "release")
    analyze(tmp_path / "release", tmp_path / "a", n_boot=10)
    analyze(tmp_path / "release", tmp_path / "b", n_boot=10)
    for name in RESULT_FILES:
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes(), name
    assert clean({"x": float("nan"), "y": 1.23456789, "z": [float("inf")]}) == {"x": None, "y": 1.234568, "z": [None]}
    code = cli.main(["analyze", "--release", str(tmp_path / "release"), "--out", str(tmp_path / "c"), "--n-boot", "10"])
    assert code == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[-2] == "analyze: tier D" and lines[-1].startswith("analyze: written ")
