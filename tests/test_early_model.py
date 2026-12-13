import json

from fixture_store import build_db
from synth_release import make_records

from steerprint import cli
from steerprint.analysis.early_model import separability


def test_separability_on_synthetic():
    res = separability(make_records(n_repos_per_class=8, eps_per_agent=6), n_boot=20)
    assert res["counts"]["operator"] == {"episodes": 48, "repos": 8}
    op = res["operator_vs_third_party"]
    assert op["status"] == "ok" and set(op["rows"]) == {"gap_threshold", "hgb_T"}


def test_command_on_tiny_store(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("STEERPRINT_HOME", str(tmp_path))
    conn = build_db(tmp_path)
    conn.close()
    (tmp_path / "data" / "raw").mkdir(parents=True)
    (tmp_path / "s.sqlite").rename(tmp_path / "data" / "raw" / "steerprint.sqlite")
    assert cli.main(["early-check-model"]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert out[-1] == "early-check-model: written results/early_check_model.json"
    assert not any("acme" in line for line in out)
    data = json.loads((tmp_path / "results" / "early_check_model.json").read_text(encoding="utf-8"))
    assert data["operator_vs_third_party"]["status"] == "insufficient"
    assert data["counts"]["unattended"]["episodes"] == 1
