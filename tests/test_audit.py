import csv
import json

import pytest

from steerprint import cli
from steerprint.release.audit import AUDIT_COLUMNS, score, wilson, write_sample


def case(i, mode):
    return {
        "episode_id": f"e_{i:04d}", "repo": f"o{i}/r{i}", "run_id": i, "owner_kind": "User", "product": "codex",
        "steering_mode": mode, "trigger_event": "issue_comment", "trigger_role": "OWNER", "role_basis": "trigger_object",
        "contributor": False, "in_headline": True, "run_started_at": "2026-12-01T00:00:00Z",
        "first_output_at": "2026-12-01T00:01:00Z", "run_url": f"https://github.com/o{i}/r{i}/actions/runs/{i}",
        "trigger_url": None, "first_output_url": None,
    }


CASES = [case(i, ("unattended", "operator", "third_party")[i % 3]) for i in range(60)]


def fill(path, verdicts):
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for row, v in zip(rows, verdicts):
        row["verdict"] = v
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=AUDIT_COLUMNS)
        w.writeheader()
        w.writerows(rows)


def test_wilson_interval():
    lo, hi = wilson(1, 30)
    assert lo == pytest.approx(0.0059, abs=1e-3) and hi == pytest.approx(0.1667, abs=1e-3)
    assert wilson(0, 0) == (0.0, 1.0)


def test_sample_then_score(tmp_path):
    path = tmp_path / "label_audit.csv"
    assert write_sample(CASES, path, n=30, force=False) == 30
    fill(path, ["correct"] * 27 + ["wrong", "unclear", ""])
    with pytest.raises(FileExistsError):
        write_sample(CASES, path, n=30, force=False)
    res = score(path)
    assert (res["n_checked"], res["n_correct"], res["n_wrong"], res["n_unclear"]) == (29, 27, 1, 1)
    assert res["error_rate"] == pytest.approx(1 / 28)
    assert set(res["per_class"]) == {"unattended", "operator", "third_party"}
    assert "e_" not in json.dumps(res) and "github.com" not in json.dumps(res)



def test_score_counts_ai_checked_rows_and_head_commit_traces(tmp_path):
    path = tmp_path / "label_audit.csv"
    write_sample(CASES, path, n=30, force=False)
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    notes = ["AI-checked: role traced through the run's head commit"] * 3 + ["AI-checked: badge matches"] * 20
    notes += ["AI-checked: traced through the head commit, still ambiguous", "own check"]
    verdicts = ["correct"] * 23 + ["unclear", "correct"]
    for row, v, n in zip(rows, verdicts, notes):
        row["verdict"], row["note"] = v, n
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=AUDIT_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    res = score(path)
    assert (res["n_checked"], res["n_correct"], res["n_unclear"]) == (25, 24, 1)
    assert res["n_ai_checked"] == 24 and res["n_head_commit_traced"] == 3
    assert "badge matches" not in json.dumps(res) and "still ambiguous" not in json.dumps(res)

def test_commands(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("STEERPRINT_HOME", str(tmp_path))
    private = tmp_path / "data" / "private"
    private.mkdir(parents=True)
    with (private / "cases.jsonl").open("w", encoding="utf-8") as fh:
        for c in CASES:
            fh.write(json.dumps(c) + "\n")
    assert cli.main(["audit-sample"]) == 0
    assert cli.main(["audit-score"]) == 1
    fill(private / "label_audit.csv", ["correct"] * 30)
    assert cli.main(["audit-score"]) == 0
    assert json.loads((tmp_path / "results" / "label_audit.json").read_text(encoding="utf-8"))["n_checked"] == 30
    out = capsys.readouterr().out
    assert "audit-sample: written" in out and "audit-score: written" in out and "(n_checked=30)" in out
