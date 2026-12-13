"""A small private store shared by the release tests (the collector's episode fixture plus commits)."""

from steerprint import store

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
    store.upsert_commits(conn, [
        {"repo": REPO, "sha": "a" * 40, "committed_at": "2026-12-02T09:00:00Z", "author_login": "maint",
         "committer_login": "maint"},
        {"repo": REPO, "sha": "b" * 40, "committed_at": "2026-11-25T00:00:00Z", "author_login": "maint",
         "committer_login": "github-actions[bot]"},
    ])
    return conn
