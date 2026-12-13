import base64

import httpx

from steerprint import store
from steerprint.github import GitHubClient
from steerprint.probe import parse_pending, probe_pending, workflow_basename

AGENT_YAML = """
on:
  schedule:
    - cron: '0 * * * *'
jobs:
  a:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
"""


def handler(request):
    path = request.url.path
    if path == "/repos/o/agent/contents/.github/workflows/claude.yml":
        content = base64.b64encode(AGENT_YAML.encode()).decode()
        return httpx.Response(200, json={"encoding": "base64", "content": content[:20] + "\n" + content[20:]})
    if path == "/repos/o/agent/actions/workflows/claude.yml/runs":
        assert request.url.params["status"] == "success"
        assert request.url.params["created"] == ">=2026-11-13T00:00:00Z"
        assert request.url.params["per_page"] == "1"
        return httpx.Response(200, json={"total_count": 7, "workflow_runs": []})
    return httpx.Response(404, json={})


def test_workflow_basename():
    assert workflow_basename(".github/workflows/claude.yml") == "claude.yml"
    assert workflow_basename(".github/workflows/my flow.yml") == "my%20flow.yml"


def test_parse_then_probe(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    store.upsert_workflow_hit(conn, "o/agent", ".github/workflows/claude.yml", "User", "q", "2026-12-13T20:00:00Z")
    store.upsert_workflow_hit(conn, "o/gone", ".github/workflows/x.yml", "User", "q", "2026-12-13T20:00:01Z")
    client = GitHubClient("t", transport=httpx.MockTransport(handler), sleep=lambda s: None, clock=lambda: 0.0)
    assert parse_pending(client, conn, limit=10) == 2
    rows = {r["repo"]: r for r in conn.execute("SELECT * FROM workflows")}
    assert rows["o/agent"]["product"] == "claude_code" and rows["o/agent"]["has_cron"] == 1
    assert rows["o/gone"]["parsed"] == 1 and rows["o/gone"]["product"] is None
    assert probe_pending(client, conn, limit=10, window_start="2026-11-13T00:00:00Z") == 1
    row = conn.execute("SELECT success_runs_window, probed_at FROM workflows WHERE repo = 'o/agent'").fetchone()
    assert row["success_runs_window"] == 7 and row["probed_at"] is not None
    assert parse_pending(client, conn, limit=10) == 0
    assert probe_pending(client, conn, limit=10, window_start="2026-11-13T00:00:00Z") == 0
