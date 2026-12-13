import httpx

from steerprint import store
from steerprint.fetch import fetch_pending, fetch_runs, fetch_venue, run_row, venue_since
from steerprint.github import GitHubClient

RUNS = [
    {"id": 11, "event": "schedule", "conclusion": "success", "run_attempt": 1,
     "triggering_actor": {"login": "maint", "type": "User"}, "actor": {"login": "maint", "type": "User"},
     "created_at": "2026-12-01T00:17:00Z", "run_started_at": "2026-12-01T00:17:30Z", "updated_at": "2026-12-01T00:20:00Z"},
    {"id": 12, "event": "issue_comment", "conclusion": "skipped", "run_attempt": 1,
     "triggering_actor": {"login": "bob", "type": "User"}, "actor": {"login": "bob", "type": "User"},
     "created_at": "2026-12-01T01:00:00Z", "run_started_at": "2026-12-01T01:00:00Z", "updated_at": "2026-12-01T01:00:01Z"},
    {"id": 13, "event": "issues", "conclusion": None, "run_attempt": 1,
     "triggering_actor": None, "actor": None,
     "created_at": "2026-12-01T02:00:00Z", "run_started_at": "2026-12-01T02:00:00Z", "updated_at": "2026-12-01T02:00:01Z"},
]


def handler(request):
    path = request.url.path
    if path.endswith("/actions/workflows/claude.yml/runs"):
        return httpx.Response(200, json={"total_count": 3, "workflow_runs": RUNS})
    if path == "/repos/o/r/issues":
        return httpx.Response(200, json=[
            {"number": 7, "created_at": "2026-11-30T10:00:00Z", "user": {"login": "bob", "type": "User"}, "author_association": "NONE"},
            {"number": 8, "created_at": "2026-11-30T11:00:00+01:00", "user": {"login": "claude[bot]", "type": "Bot"},
             "author_association": "NONE", "pull_request": {"url": "x"}},
        ])
    if path == "/repos/o/r/issues/comments":
        return httpx.Response(200, json=[
            {"id": 501, "issue_url": "https://api.github.com/repos/o/r/issues/7", "created_at": "2026-12-01T00:00:00Z",
             "updated_at": "2026-12-01T00:00:00Z", "user": {"login": "maint", "type": "User"}, "author_association": "OWNER"},
        ])
    if path == "/repos/o/r/pulls/comments":
        return httpx.Response(200, json=[
            {"id": 601, "pull_request_url": "https://api.github.com/repos/o/r/pulls/8", "created_at": "2026-12-01T00:05:00Z",
             "updated_at": "2026-12-01T00:06:00Z", "user": None, "author_association": "NONE"},
        ])
    if path in ("/repos/o/r/commits", "/repositories/1/commits"):
        page = int(request.url.params.get("page", "1"))
        return httpx.Response(
            200,
            json=[{"sha": f"s{page}", "commit": {"committer": {"date": "2026-12-01T00:00:00Z"}},
                   "author": {"login": "maint"}, "committer": {"login": "web-flow"}}],
            headers={"link": f'<https://api.github.com/repositories/1/commits?page={page + 1}>; rel="next"'},
        )
    return httpx.Response(404, json={})


def client():
    return GitHubClient("t", transport=httpx.MockTransport(handler), sleep=lambda s: None, clock=lambda: 0.0)


def test_run_row_skips_in_progress_and_normalises():
    assert run_row(RUNS[2], "o/r", ".github/workflows/claude.yml", "2026-12-13T20:00:00Z") is None
    row = run_row(RUNS[0], "o/r", ".github/workflows/claude.yml", "2026-12-13T20:00:00Z")
    assert row["run_id"] == 11 and row["triggering_login"] == "maint" and row["run_attempt"] == 1
    assert row["created_at"] == "2026-12-01T00:17:00Z"


def test_fetch_runs_counts_new_executed_only(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    store.upsert_workflow_hit(conn, "o/r", ".github/workflows/claude.yml", "User", "q", "2026-12-13T20:00:00Z")
    assert fetch_runs(client(), conn, "o/r", ".github/workflows/claude.yml", "2026-11-13T00:00:00Z", "2026-12-13T20:00:00Z") == 1
    assert fetch_runs(client(), conn, "o/r", ".github/workflows/claude.yml", "2026-11-13T00:00:00Z", "2026-12-13T20:05:00Z") == 0
    assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 2
    row = conn.execute("SELECT fetched_until, last_run_at FROM workflows").fetchone()
    assert (row["fetched_until"], row["last_run_at"]) == ("2026-12-13T20:05:00Z", "2026-12-01T00:17:00Z")


def test_fetch_venue_rows_and_commit_truncation_only(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    fetch_venue(client(), conn, "o/r", "User", "2026-11-13T00:00:00Z", "2026-12-13T20:00:00Z")
    threads = {r["number"]: r for r in conn.execute("SELECT * FROM threads")}
    assert threads[7]["is_pr"] == 0 and threads[8]["is_pr"] == 1
    assert threads[8]["created_at"] == "2026-11-30T10:00:00Z"
    comments = {(r["kind"], r["comment_id"]): r for r in conn.execute("SELECT * FROM comments")}
    assert comments[("issue", 501)]["number"] == 7 and comments[("issue", 501)]["author_association"] == "OWNER"
    assert comments[("review", 601)]["number"] == 8 and comments[("review", 601)]["author_login"] is None
    assert conn.execute("SELECT COUNT(*) FROM commits").fetchone()[0] == 5
    repo = conn.execute("SELECT * FROM repos").fetchone()
    assert (repo["venue_truncated"], repo["commits_truncated"]) == (0, 1)
    assert repo["venue_fetched_until"] == "2026-12-13T20:00:00Z"


def test_venue_since():
    assert venue_since(None) == "2026-11-13T00:00:00Z"
    assert venue_since("2026-12-13T20:00:00Z") == "2026-12-13T19:00:00Z"
    assert venue_since("2026-11-13T00:30:00Z") == "2026-11-13T00:00:00Z"


def test_fetch_pending_only_active_agents(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    for repo, success in (("o/r", 5), ("o/quiet", 1)):
        store.upsert_workflow_hit(conn, repo, ".github/workflows/claude.yml", "User", "q", "2026-12-13T20:00:00Z")
        store.save_parse(conn, repo, ".github/workflows/claude.yml", {
            "product": "claude_code", "triggers": ["schedule"], "has_cron": True, "hosted_runner": True,
            "explicit_write": False, "perms_unspecified": True, "uses_secrets": False, "outsider_triggerable": False})
        store.save_probe(conn, repo, ".github/workflows/claude.yml", success, "2026-12-13T20:00:00Z")
    assert fetch_pending(client(), conn, limit=10, now="2026-12-13T20:10:00Z") == 1
    fetched = [r["repo"] for r in conn.execute("SELECT repo FROM workflows WHERE fetched_until IS NOT NULL")]
    assert fetched == ["o/r"]
    assert conn.execute("SELECT COUNT(*) FROM repos").fetchone()[0] == 1
