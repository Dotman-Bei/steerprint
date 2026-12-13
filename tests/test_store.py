from steerprint import store

WF = ".github/workflows/a.yml"


def run(run_id, **kw):
    row = {
        "run_id": run_id,
        "repo": "o/r",
        "path": WF,
        "event": "schedule",
        "conclusion": "success",
        "run_attempt": 1,
        "triggering_login": "alice",
        "triggering_type": "User",
        "actor_login": "alice",
        "created_at": "2026-12-01T00:00:00Z",
        "run_started_at": "2026-12-01T00:00:01Z",
        "updated_at": "2026-12-01T00:05:00Z",
        "collected_at": "2026-12-13T20:00:00Z",
    }
    row.update(kw)
    return row


def test_schema_and_meta(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"workflows", "repos", "runs", "threads", "comments", "commits", "search_progress", "meta"} <= names
    assert store.get_meta(conn, "k") is None
    store.set_meta(conn, "k", "v1")
    store.set_meta(conn, "k", "v2")
    assert store.get_meta(conn, "k") == "v2"


def test_workflow_hit_parse_probe(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    assert store.upsert_workflow_hit(conn, "o/r", WF, "Organization", "q", "2026-12-13T20:00:00Z") is True
    assert store.upsert_workflow_hit(conn, "o/r", WF, "Organization", "q", "2026-12-13T20:00:00Z") is False
    store.save_parse(
        conn,
        "o/r",
        WF,
        {
            "product": "claude_code",
            "triggers": ["schedule"],
            "has_cron": True,
            "hosted_runner": True,
            "explicit_write": False,
            "perms_unspecified": True,
            "uses_secrets": True,
            "outsider_triggerable": False,
        },
    )
    store.save_probe(conn, "o/r", WF, 12, "2026-12-13T20:01:00Z")
    row = conn.execute("SELECT * FROM workflows").fetchone()
    assert row["parsed"] == 1 and row["product"] == "claude_code" and row["has_cron"] == 1
    assert row["triggers"] == '["schedule"]'
    assert row["success_runs_window"] == 12


def test_save_parse_none_marks_not_agent(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    store.upsert_workflow_hit(conn, "o/r", WF, None, "q", "2026-12-13T20:00:00Z")
    store.save_parse(conn, "o/r", WF, None)
    row = conn.execute("SELECT parsed, product FROM workflows").fetchone()
    assert (row["parsed"], row["product"]) == (1, None)


def test_runs_insert_once_keeps_first_collected_at(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    assert store.upsert_runs(conn, [run(1), run(2)]) == 2
    assert store.upsert_runs(conn, [run(1, collected_at="2026-12-14T01:00:00Z")]) == 0
    assert conn.execute("SELECT collected_at FROM runs WHERE run_id = 1").fetchone()[0] == "2026-12-13T20:00:00Z"


def test_comment_keeps_earliest_edit(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    base = {
        "kind": "issue",
        "comment_id": 5,
        "repo": "o/r",
        "number": 3,
        "created_at": "2026-12-01T00:00:10Z",
        "author_login": "claude[bot]",
        "author_type": "Bot",
        "author_association": "NONE",
    }
    store.upsert_comments(conn, [{**base, "updated_at": "2026-12-01T00:00:10Z"}])
    store.upsert_comments(conn, [{**base, "updated_at": "2026-12-01T00:03:00Z"}])
    store.upsert_comments(conn, [{**base, "updated_at": "2026-12-05T09:00:00Z"}])
    assert conn.execute("SELECT updated_at FROM comments").fetchone()[0] == "2026-12-01T00:03:00Z"


def test_repo_flags_are_sticky(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    store.mark_repo_fetch(conn, "o/r", "User", "2026-12-13T20:00:00Z", venue_truncated=True, commits_truncated=False)
    store.mark_repo_fetch(conn, "o/r", None, "2026-12-13T21:00:00Z", venue_truncated=False, commits_truncated=True)
    row = conn.execute("SELECT * FROM repos").fetchone()
    assert (row["venue_truncated"], row["commits_truncated"], row["owner_type"]) == (1, 1, "User")
    assert row["venue_fetched_until"] == "2026-12-13T21:00:00Z"


def test_workflow_fetched_keeps_latest_run(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    store.upsert_workflow_hit(conn, "o/r", WF, None, "q", "2026-12-13T20:00:00Z")
    store.set_workflow_fetched(conn, "o/r", WF, "2026-12-13T20:00:00Z", "2026-12-05T00:00:00Z")
    store.set_workflow_fetched(conn, "o/r", WF, "2026-12-13T20:30:00Z", None)
    store.set_workflow_fetched(conn, "o/r", WF, "2026-12-13T21:00:00Z", "2026-12-01T00:00:00Z")
    row = conn.execute("SELECT fetched_until, last_run_at FROM workflows").fetchone()
    assert (row["fetched_until"], row["last_run_at"]) == ("2026-12-13T21:00:00Z", "2026-12-05T00:00:00Z")


def test_threads_and_commits_upsert(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    thread = {
        "repo": "o/r",
        "number": 7,
        "is_pr": 0,
        "created_at": "2026-12-01T00:00:00Z",
        "author_login": "bob",
        "author_type": "User",
        "author_association": "NONE",
    }
    store.upsert_threads(conn, [thread])
    store.upsert_threads(conn, [{**thread, "author_association": "CONTRIBUTOR"}])
    assert conn.execute("SELECT author_association FROM threads").fetchone()[0] == "CONTRIBUTOR"
    commit = {
        "repo": "o/r",
        "sha": "abc",
        "committed_at": "2026-12-01T00:00:00Z",
        "author_login": "bob",
        "committer_login": "web-flow",
    }
    store.upsert_commits(conn, [commit, commit])
    assert conn.execute("SELECT COUNT(*) FROM commits").fetchone()[0] == 1
