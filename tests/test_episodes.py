from steerprint import store
from steerprint.episodes import action_time_for, build_episodes, in_headline, in_runstart
from steerprint.timeutil import parse_ts

REPO = "acme/app"
CLAUDE = ".github/workflows/claude.yml"
NIGHTLY = ".github/workflows/nightly.yml"
PARSED = {
    "product": "claude_code",
    "triggers": ["schedule", "issue_comment"],
    "has_cron": True,
    "hosted_runner": True,
    "explicit_write": True,
    "perms_unspecified": False,
    "uses_secrets": True,
    "outsider_triggerable": True,
}


def run(run_id, path, event, created, started, updated, trig="maint", trig_type="User", conclusion="success", attempt=1):
    return {
        "run_id": run_id, "repo": REPO, "path": path, "event": event, "conclusion": conclusion,
        "run_attempt": attempt, "triggering_login": trig, "triggering_type": trig_type, "actor_login": trig,
        "created_at": created, "run_started_at": started, "updated_at": updated,
        "collected_at": "2026-12-13T21:00:00Z",
    }


def comment(cid, number, login, created, updated=None, role="NONE", user_type="User"):
    return {
        "kind": "issue", "comment_id": cid, "repo": REPO, "number": number, "created_at": created,
        "updated_at": updated or created, "author_login": login, "author_type": user_type,
        "author_association": role,
    }


def build_db(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    for path in (CLAUDE, NIGHTLY):
        store.upsert_workflow_hit(conn, REPO, path, "Organization", "q", "2026-12-13T20:00:00Z")
        store.save_parse(conn, REPO, path, PARSED)
    store.mark_repo_fetch(conn, REPO, "Organization", "2026-12-13T21:00:00Z", venue_truncated=False, commits_truncated=False)
    store.set_meta(conn, "collector_started_at", "2026-12-03T12:00:00Z")
    store.upsert_runs(conn, [
        run(101, CLAUDE, "schedule", "2026-12-01T00:17:00Z", "2026-12-01T00:17:30Z", "2026-12-01T00:20:00Z"),
        run(102, CLAUDE, "issue_comment", "2026-12-02T10:00:05Z", "2026-12-02T10:00:06Z", "2026-12-02T10:04:00Z"),
        run(103, CLAUDE, "issue_comment", "2026-12-03T22:00:02Z", "2026-12-03T22:00:03Z", "2026-12-03T22:02:00Z", trig="stranger"),
        run(104, CLAUDE, "issue_comment", "2026-12-03T23:00:02Z", "2026-12-03T23:00:03Z", "2026-12-03T23:01:00Z", trig="contrib"),
        run(105, CLAUDE, "issue_comment", "2026-12-03T23:30:00Z", "2026-12-03T23:30:01Z", "2026-12-03T23:31:00Z", trig="dependabot[bot]", trig_type="Bot"),
        run(106, CLAUDE, "issue_comment", "2026-12-03T23:40:00Z", "2026-12-03T23:40:00Z", "2026-12-03T23:40:01Z", conclusion="skipped"),
        run(107, CLAUDE, "schedule", "2026-12-03T23:41:00Z", "2026-12-03T23:41:00Z", "2026-12-03T23:42:00Z", attempt=2),
        run(108, CLAUDE, "push", "2026-12-03T23:45:00Z", "2026-12-03T23:45:01Z", "2026-12-03T23:46:00Z"),
        run(109, NIGHTLY, "schedule", "2026-12-04T00:59:50Z", "2026-12-04T01:00:00Z", "2026-12-04T01:08:00Z"),
        run(110, NIGHTLY, "schedule", "2026-12-04T01:04:50Z", "2026-12-04T01:05:00Z", "2026-12-04T01:13:00Z"),
    ])
    store.upsert_threads(conn, [
        {"repo": REPO, "number": n, "is_pr": 0, "created_at": "2026-11-20T00:00:00Z", "author_login": "someone",
         "author_type": "User", "author_association": "NONE"}
        for n in (5, 7, 8, 9, 10, 11)
    ])
    store.upsert_comments(conn, [
        comment(1, 7, "maint", "2026-12-02T10:00:03Z", role="OWNER"),
        comment(2, 8, "stranger", "2026-12-03T22:00:00Z", role="NONE"),
        comment(3, 10, "contrib", "2026-12-03T23:00:00Z", role="CONTRIBUTOR"),
        comment(10, 5, "claude[bot]", "2026-12-01T00:18:00Z", user_type="Bot"),
        comment(11, 9, "claude[bot]", "2026-12-02T10:00:15Z", user_type="Bot"),
        comment(12, 7, "claude[bot]", "2026-12-02T10:00:20Z", "2026-12-02T10:03:30Z", user_type="Bot"),
        comment(13, 8, "claude[bot]", "2026-12-03T22:00:30Z", user_type="Bot"),
        comment(14, 10, "claude[bot]", "2026-12-03T23:00:40Z", user_type="Bot"),
        comment(15, 11, "claude[bot]", "2026-12-04T01:06:00Z", user_type="Bot"),
        comment(16, 8, "dependabot[bot]", "2026-12-03T22:00:31Z", user_type="Bot"),
    ])
    return conn


def test_labels_links_and_flags(tmp_path):
    eps = {e.run_id: e for e in build_episodes(build_db(tmp_path))}
    assert set(eps) == {101, 102, 103, 104, 105, 108, 109, 110}

    assert eps[101].steering_mode == "unattended" and eps[101].role_basis == "event"
    assert eps[101].first_output.kind == "issue_comment"
    assert eps[101].first_output.action_at == parse_ts("2026-12-01T00:18:00Z")
    assert eps[101].agent_login == "claude[bot]"
    assert eps[101].owner_type == "Organization" and eps[101].product == "claude_code"

    assert (eps[102].steering_mode, eps[102].role, eps[102].role_basis) == ("operator", "OWNER", "trigger_object")
    assert eps[102].trigger_thread == 7
    assert eps[102].first_output.number == 7
    assert eps[102].first_output.action_at == parse_ts("2026-12-02T10:03:30Z")
    assert len(eps[102].outputs) == 2
    assert eps[102].steering_confidence == 0.90

    assert eps[103].steering_mode == "third_party" and eps[103].captured_live is True
    assert eps[101].captured_live is False
    assert eps[103].first_output.ref == "13"

    assert eps[104].contributor is True and eps[104].steering_mode == "third_party"
    assert eps[105].exclusion_reason == "bot_trigger" and eps[105].steering_mode == "unlabelled"
    assert eps[108].steering_mode == "automation"
    assert eps[109].link_ambiguous and eps[110].link_ambiguous

    assert sorted(e.run_id for e in eps.values() if in_headline(e)) == [101, 102, 103]
    assert sorted(e.run_id for e in eps.values() if in_runstart(e)) == [101, 102, 103, 109, 110]
    assert action_time_for(eps[102], "run_start") == parse_ts("2026-12-02T10:00:06Z")
    assert action_time_for(eps[102], "first_output") == parse_ts("2026-12-02T10:03:30Z")
    assert action_time_for(eps[105], "first_output") is None


def test_cutoff_drops_later_runs(tmp_path):
    eps = build_episodes(build_db(tmp_path), cutoff="2026-12-02T00:00:00Z")
    assert [e.run_id for e in eps] == [101]


def test_unfetched_venue_counts_as_truncated(tmp_path):
    conn = build_db(tmp_path)
    conn.execute("DELETE FROM repos")
    conn.commit()
    eps = build_episodes(conn)
    assert all(e.venue_truncated for e in eps)
    assert not any(in_headline(e) or in_runstart(e) for e in eps)


def test_commit_truncation_alone_keeps_headline(tmp_path):
    conn = build_db(tmp_path)
    store.mark_repo_fetch(conn, REPO, None, "2026-12-13T22:00:00Z", venue_truncated=False, commits_truncated=True)
    eps = {e.run_id: e for e in build_episodes(conn)}
    assert eps[101].commits_truncated is True
    assert in_headline(eps[101])
