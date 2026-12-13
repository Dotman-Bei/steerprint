from steerprint import store
from steerprint.release.leakscan import raw_tokens, scan_paths, scan_text, tokens


def db(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    store.upsert_workflow_hit(conn, "Acme-Corp/widget", ".github/workflows/claude.yml", "Organization", "q", "2026-12-13T20:00:00Z")
    store.upsert_runs(conn, [{
        "run_id": 12345678901, "repo": "Acme-Corp/widget", "path": ".github/workflows/claude.yml", "event": "schedule",
        "conclusion": "success", "run_attempt": 1, "triggering_login": "Alice-Dev", "triggering_type": "User",
        "actor_login": "claude[bot]", "created_at": "2026-12-01T00:00:00Z", "run_started_at": "2026-12-01T00:00:01Z",
        "updated_at": "2026-12-01T00:01:00Z", "collected_at": "2026-12-01T00:05:00Z",
    }])
    store.upsert_comments(conn, [{
        "kind": "issue", "comment_id": 987654321, "repo": "Acme-Corp/widget", "number": 3,
        "created_at": "2026-12-01T00:00:30Z", "updated_at": "2026-12-01T00:00:30Z", "author_login": "bob",
        "author_type": "User", "author_association": "NONE",
    }])
    store.upsert_commits(conn, [{
        "repo": "Acme-Corp/widget", "sha": "c" * 40, "committed_at": "2026-12-01T00:00:00Z",
        "author_login": "Alice-Dev", "committer_login": "web-flow",
    }])
    return conn


def test_tokens_keep_paths_and_bot_logins():
    assert tokens('{"source": "github/r_ab12", "agent_login": "claude[bot]"}') == [
        "source", "github/r_ab12", "agent_login", "claude[bot]",
    ]


def test_raw_tokens_from_store(tmp_path):
    raw = raw_tokens(db(tmp_path))
    assert raw.full_names == {"acme-corp/widget"}
    assert raw.names == {"acme-corp", "widget"}
    assert "alice-dev" in raw.logins and "web-flow" in raw.logins
    assert "bob" not in raw.logins and "claude[bot]" not in raw.logins
    assert raw.ids == {"12345678901", "987654321", "c" * 40}


def test_scan_finds_each_category_without_echoing_tokens(tmp_path):
    raw = raw_tokens(db(tmp_path))
    text = "\n".join([
        '{"repo": "acme-corp/widget"}',
        '{"owner": "ACME-CORP"}',
        '{"who": "alice-dev"}',
        '{"run": 12345678901}',
        '{"ok": "e_0011aabbccddeeff", "agent_login": "claude[bot]", "n": 3}',
    ])
    hits = scan_text(text, raw, exempt=set(), file="episodes.jsonl")
    assert [(h.line, h.category) for h in hits] == [(1, "full_name"), (2, "repo_part"), (3, "login"), (4, "raw_id")]
    assert all("acme" not in repr(h).lower() and "alice" not in repr(h).lower() for h in hits)


def test_exempt_vocabulary_and_digits(tmp_path):
    raw = raw_tokens(db(tmp_path))
    assert scan_text("widget widget", raw, exempt={"widget"}) == []
    assert [h.category for h in scan_text("acme-corp/widget", raw, exempt={"acme-corp/widget"})] == ["full_name"]
    raw.logins.add("2026")
    assert scan_text("year 2026", raw, exempt=set()) == []


def test_scan_paths_walks_files_and_folders(tmp_path):
    raw = raw_tokens(db(tmp_path))
    rel = tmp_path / "release"
    rel.mkdir()
    (rel / "a.jsonl").write_text('{"x": "clean"}\n', encoding="utf-8")
    (rel / "b.csv").write_text("# canary\nwidget,1\n", encoding="utf-8")
    hits = scan_paths([rel], raw, exempt=set())
    assert [(h.file.endswith("b.csv"), h.line, h.category) for h in hits] == [(True, 2, "repo_part")]
