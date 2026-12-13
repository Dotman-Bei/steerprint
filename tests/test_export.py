import json

from fixture_store import build_db

from steerprint import cli
from steerprint.config import CANARY
from steerprint.release.census import build_census
from steerprint.release.export import RELEASE_FILES, run_release, too_early, vocabulary
from steerprint.release.fields import FIELDS_MD
from steerprint.timeutil import parse_ts

SALT = b"\x01" * 32


def test_census_aggregates_only(tmp_path):
    rows = build_census(build_db(tmp_path), min_per_product=2)
    assert [r["group"] for r in rows] == ["all", "claude_code"]
    assert rows[0]["n_workflows"] == 2 and rows[0]["share_has_cron"] == 1.0 and rows[0]["share_perms_unspecified"] == 0.0
    assert "repo" not in rows[0] and "path" not in rows[0]


def test_release_writes_canary_everywhere_and_private_files(tmp_path):
    conn = build_db(tmp_path)
    out, private = tmp_path / "release", tmp_path / "private"
    res = run_release(conn, "2026-12-13T21:00:00Z", SALT, out, private)
    assert res.ok and res.hits == []
    assert res.counts == {"episodes": 7, "actions": 7, "venue_events": 10, "exclusions": 1, "census": 1}
    assert sorted(p.name for p in out.iterdir()) == sorted(RELEASE_FILES)
    assert not (tmp_path / "release.tmp").exists()
    for name in ("episodes.jsonl", "actions.jsonl", "venue_events.jsonl"):
        lines = (out / name).read_text(encoding="utf-8").splitlines()
        assert lines and all(json.loads(line)["canary"] == CANARY for line in lines)
    for name in ("census.csv", "exclusions.csv"):
        assert (out / name).read_text(encoding="utf-8").splitlines()[0] == "# " + CANARY
    assert (out / "FIELDS.md").read_text(encoding="utf-8").startswith(CANARY)
    text = "".join((out / n).read_text(encoding="utf-8") for n in RELEASE_FILES).lower()
    assert "acme" not in text and "stranger" not in text and "someone" not in text
    assert "anonymised" not in FIELDS_MD.lower() and "anonymized" not in FIELDS_MD.lower()
    assert (private / "key.jsonl").exists() and len((private / "cases.jsonl").read_text(encoding="utf-8").splitlines()) == 7


def test_release_refuses_on_a_leak(tmp_path, monkeypatch):
    conn = build_db(tmp_path)
    import steerprint.release.export as export

    real = export.build_records

    def leaky(*args, **kwargs):
        rec = real(*args, **kwargs)
        rec["episodes"][0]["product"] = "acme/app"
        return rec

    monkeypatch.setattr(export, "build_records", leaky)
    out = tmp_path / "release"
    res = run_release(conn, "2026-12-13T21:00:00Z", SALT, out, tmp_path / "private")
    assert not res.ok and [h.category for h in res.hits] == ["full_name"]
    assert not out.exists() and not (tmp_path / "release.tmp").exists()
    assert not (tmp_path / "private" / "key.jsonl").exists()


def test_time_guard_and_vocabulary():
    cutoff = "2026-12-14T04:00:00Z"
    assert too_early(cutoff, parse_ts(cutoff) + 299)
    assert not too_early(cutoff, parse_ts(cutoff) + 300)
    vocab = vocabulary()
    assert {"opencode", "claude_code", "operator", "third_party", "issue_comment", "steering_mode"} <= vocab


def test_commands_report_counts_only(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("STEERPRINT_HOME", str(tmp_path))
    conn = build_db(tmp_path)
    conn.close()
    (tmp_path / "data" / "raw").mkdir(parents=True)
    (tmp_path / "s.sqlite").rename(tmp_path / "data" / "raw" / "steerprint.sqlite")
    (tmp_path / "data" / "private").mkdir(parents=True)
    (tmp_path / "data" / "private" / "salt.txt").write_text("01" * 32 + "\n", encoding="ascii")
    assert cli.main(["release", "--cutoff", "2099-01-01T00:00:00Z"]) == 2
    assert cli.main(["release", "--cutoff", "now"]) == 0
    assert cli.main(["leak-scan", str(tmp_path / "data" / "release")]) == 0
    out = capsys.readouterr().out
    assert "release: written" in out and "leak-scan: clean" in out
    assert "01" * 32 not in out and "acme" not in out
