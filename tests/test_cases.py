import json

from steerprint import cli
from steerprint.release.cases import case_lines, headline_sample, load_cases, packet_markdown


def case(i, mode, owner="Organization", headline=True):
    return {
        "episode_id": f"e_{i:04d}", "repo": f"org{i}/repo{i}", "run_id": 1000 + i, "owner_kind": owner,
        "product": "claude_code", "steering_mode": mode, "trigger_event": "schedule" if mode == "unattended" else "issue_comment",
        "trigger_role": None if mode == "unattended" else ("OWNER" if mode == "operator" else "NONE"),
        "role_basis": "event" if mode == "unattended" else "trigger_object", "contributor": False,
        "in_headline": headline, "run_started_at": "2026-12-01T00:00:00Z", "first_output_at": "2026-12-01T00:01:00Z",
        "run_url": f"https://github.com/org{i}/repo{i}/actions/runs/{1000 + i}",
        "trigger_url": None if mode == "unattended" else f"https://github.com/org{i}/repo{i}/issues/1",
        "first_output_url": f"https://github.com/org{i}/repo{i}/issues/1#issuecomment-{i}",
    }


def cases():
    out = []
    for i in range(30):
        out.append(case(i, ("unattended", "operator", "third_party")[i % 3], owner="User" if i % 5 == 0 else "Organization"))
    out.append(case(99, "automation", headline=False))
    return out


def test_sample_is_seeded_org_only_and_per_class():
    picked = headline_sample(cases(), per_class=5, seed=0, org_only=True)
    assert len(picked) == 15
    assert all(c["owner_kind"] == "Organization" and c["in_headline"] for c in picked)
    assert sorted({c["steering_mode"] for c in picked}) == ["operator", "third_party", "unattended"]
    assert picked == headline_sample(list(reversed(cases())), per_class=5, seed=0, org_only=True)


def test_case_lines_and_packet_text():
    lines = case_lines(case(1, "operator"))
    assert lines[0] == "episode: e_0001" and "run: https://github.com/org1/repo1/actions/runs/1001" in lines
    md = packet_markdown([case(1, "operator"), case(2, "third_party")])
    assert md.startswith("# CONFIDENTIAL")
    assert "sprints@apartresearch.com" in md and "not for publication" in md
    assert md.count("## Case ") == 2


def test_commands(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("STEERPRINT_HOME", str(tmp_path))
    private = tmp_path / "data" / "private"
    private.mkdir(parents=True)
    with (private / "cases.jsonl").open("w", encoding="utf-8") as fh:
        for c in cases():
            fh.write(json.dumps(c) + "\n")
    assert len(load_cases(private / "cases.jsonl")) == 31
    assert cli.main(["verify-case", "e_0004"]) == 0
    assert cli.main(["verify-case", "e_9999"]) == 1
    assert cli.main(["packet"]) == 0
    out = capsys.readouterr().out
    assert "trigger: https://github.com/org4/repo4/issues/1" in out
    assert "packet: written" in out and "(15 cases)" in out
    assert (private / "verification_packet.md").read_text(encoding="utf-8").count("## Case ") == 15
