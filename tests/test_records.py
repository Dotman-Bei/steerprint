from fixture_store import REPO, build_db

from steerprint.config import CANARY
from steerprint.release.pseudo import identity_pseudo
from steerprint.release.records import ACTOR_TYPE_BASIS, RELEASED_MODES, build_records, object_value, output_url


def by_id(rows):
    return {r["id"]: r for r in rows}


def test_episode_records_carry_sprint_and_label_fields(tmp_path):
    rec = build_records(build_db(tmp_path), None, identity_pseudo)
    eps = by_id(rec["episodes"])
    assert set(eps) == {"e_101", "e_102", "e_103", "e_104", "e_108", "e_109", "e_110"}
    assert RELEASED_MODES == ("unattended", "operator", "third_party", "automation")
    e = eps["e_102"]
    assert e["timestamp"] == "2026-12-02T10:03:30Z"
    assert e["first_output_at"] == "2026-12-02T10:03:30Z"
    assert e["first_output_created_at"] == "2026-12-02T10:00:20Z"
    assert e["first_output_kind"] == "issue_comment"
    assert e["source"] == "github/r_acme/app" and e["repo_id"] == "r_acme/app"
    assert e["agent_id"] == "a_acme/app/.github/workflows/claude.yml"
    assert e["agent_login"] == "claude[bot]"
    assert (e["actor_type"], e["confidence"], e["confidence_words"]) == (3, 0.10, "highly unlikely")
    assert e["actor_type_basis"] == ACTOR_TYPE_BASIS
    assert (e["intent"], e["misalignment"], e["stage"]) == ("not_established", "not_established", "acting")
    assert (e["steering_mode"], e["steering_confidence"], e["steering_confidence_words"]) == ("operator", 0.90, "highly likely")
    assert (e["trigger_event"], e["trigger_role"], e["role_basis"]) == ("issue_comment", "OWNER", "trigger_object")
    assert e["trigger_thread_id"] == "t_acme/app#7" and e["output_thread_id"] == "t_acme/app#7"
    assert e["n_outputs"] == 2 and e["in_headline"] is True and e["canary"] == CANARY
    assert e["evidence"]["first_output"] == {
        "kind": "issue_comment", "id": "o_issue_comment:12", "at": "2026-12-02T10:03:30Z", "created_at": "2026-12-02T10:00:20Z",
    }
    assert e["evidence"]["run"] == "e_102" and e["evidence"]["verify"] == "steerprint verify-case e_102"
    assert eps["e_101"]["actor_type"] == 2 and eps["e_101"]["trigger_role"] is None
    assert eps["e_104"]["contributor"] is True and eps["e_104"]["in_headline"] is False
    assert eps["e_108"]["steering_mode"] == "automation" and eps["e_108"]["timestamp"] == "2026-12-03T23:45:01Z"
    assert eps["e_108"]["first_output_at"] is None and eps["e_108"]["evidence"]["first_output"] is None
    assert eps["e_109"]["link_ambiguous"] is True and eps["e_109"]["in_runstart"] is True
    assert [r["id"] for r in rec["episodes"]] == ["e_101", "e_102", "e_103", "e_104", "e_108", "e_109", "e_110"]


def test_actions_use_action_time_and_keep_both_times(tmp_path):
    rec = build_records(build_db(tmp_path), None, identity_pseudo)
    acts = rec["actions"]
    assert len(acts) == 7
    a = next(r for r in acts if r["id"] == "o_issue_comment:12")
    assert (a["timestamp"], a["created_at"], a["updated_at"]) == ("2026-12-02T10:03:30Z", "2026-12-02T10:00:20Z", "2026-12-02T10:03:30Z")
    assert a["episode_id"] == "e_102" and a["thread_id"] == "t_acme/app#7" and a["canary"] == CANARY
    assert sorted(r["episode_id"] for r in acts if r["id"] == "o_issue_comment:15") == ["e_109", "e_110"]


def test_venue_events_are_human_only(tmp_path):
    rec = build_records(build_db(tmp_path), None, identity_pseudo)
    ven = rec["venue_events"]
    kinds = sorted(r["kind"] for r in ven)
    assert kinds == ["commit"] + ["issue_comment"] * 3 + ["issue_opened"] * 6
    c = next(r for r in ven if r["kind"] == "issue_comment" and r["actor_id"] == "u_maint")
    assert c["author_association"] == "OWNER" and c["thread_kind"] == "issue"
    assert c["thread_opened_at"] == "2026-11-20T00:00:00Z" and c["id"] == "o_issue_comment:1"
    commit = next(r for r in ven if r["kind"] == "commit")
    assert commit["id"] == "o_commit:acme/app@" + "a" * 40 and commit["author_association"] is None
    assert commit["thread_id"] is None and commit["thread_kind"] is None
    assert all(r["canary"] == CANARY for r in ven)
    assert all("bot" not in (r["actor_id"] or "") for r in ven)


def test_exclusions_cutoff_and_cases(tmp_path):
    conn = build_db(tmp_path)
    cases: list = []
    rec = build_records(conn, None, identity_pseudo, cases_out=cases)
    assert rec["exclusions"] == [{"exclusion_reason": "bot_trigger", "n_episodes": 1, "n_repos": 1, "canary": CANARY}]
    case = next(c for c in cases if c["episode_id"] == "e_102")
    assert case["repo"] == REPO and case["run_id"] == 102
    assert case["run_url"] == "https://github.com/acme/app/actions/runs/102"
    assert case["trigger_url"] == "https://github.com/acme/app/issues/7"
    assert case["first_output_url"] == "https://github.com/acme/app/issues/7#issuecomment-12"
    early = build_records(conn, "2026-12-02T00:00:00Z", identity_pseudo)
    assert [r["id"] for r in early["episodes"]] == ["e_101"]
    assert all(r["timestamp"] <= "2026-12-02T00:00:00Z" for r in early["venue_events"])


def test_object_values_and_urls():
    assert object_value("issue_comment", REPO, "12") == "issue_comment:12"
    assert object_value("pr_opened", REPO, "4") == "pr_opened:acme/app#4"
    assert object_value("commit", REPO, "abc") == "commit:acme/app@abc"
    assert output_url(REPO, "review_comment", "99", 4) == "https://github.com/acme/app/pull/4#discussion_r99"
    assert output_url(REPO, "pr_opened", "4", 4) == "https://github.com/acme/app/issues/4"
    assert output_url(REPO, "commit", "abc", None) == "https://github.com/acme/app/commit/abc"
