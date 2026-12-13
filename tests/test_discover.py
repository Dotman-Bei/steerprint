import httpx

from steerprint import store
from steerprint.discover import (
    DiscoveryConfig,
    discover_step,
    discovery_exhausted,
    is_workflow_path,
    load_discovery_config,
)
from steerprint.github import GitHubClient


def item(repo, path, owner_type="Organization"):
    return {"path": path, "repository": {"full_name": repo, "owner": {"type": owner_type}}}


def client_for(handler):
    return GitHubClient("t", transport=httpx.MockTransport(handler), sleep=lambda s: None, clock=lambda: 0.0)


def test_is_workflow_path():
    assert is_workflow_path(".github/workflows/claude.yml")
    assert is_workflow_path(".github/workflows/a.yaml")
    assert not is_workflow_path(".github/workflows/claude.yml.disabled")
    assert not is_workflow_path("docs/.github/workflows/a.yml")
    assert not is_workflow_path(".github/workflows/sub/a.yml")


def test_load_config(tmp_path):
    p = tmp_path / "d.toml"
    p.write_text('terms = ["a", "b"]\nshards = ["size:<1000"]\nmax_pages = 3\n', encoding="utf-8")
    assert load_discovery_config(p) == DiscoveryConfig(("a", "b"), ("size:<1000",), 3)


def test_discover_resumes_and_respects_budget(tmp_path):
    seen = []

    def handler(request):
        q = request.url.params["q"]
        page = int(request.url.params["page"])
        seen.append((q, page))
        if q.startswith("a ") and page == 1:
            items = [item(f"o/r{i}", ".github/workflows/x.yml") for i in range(100)]
        elif q.startswith("a ") and page == 2:
            items = [item("o/r0", ".github/workflows/x.yml"), item("o/z", ".github/workflows/x.yml.disabled")]
        else:
            items = [item("p/q", ".github/workflows/y.yml", "User")]
        return httpx.Response(200, json={"items": items})

    conn = store.connect(tmp_path / "s.sqlite")
    cfg = DiscoveryConfig(("a", "b"), ("size:<1000",), 10)
    client = client_for(handler)
    assert discover_step(client, conn, cfg, pages=1, now="2026-12-13T20:00:00Z") == 100
    assert not discovery_exhausted(conn, cfg)
    assert discover_step(client, conn, cfg, pages=5, now="2026-12-13T20:01:00Z") == 1
    assert seen == [
        ("a path:.github/workflows size:<1000", 1),
        ("a path:.github/workflows size:<1000", 2),
        ("b path:.github/workflows size:<1000", 1),
    ]
    assert discovery_exhausted(conn, cfg)
    row = conn.execute("SELECT owner_type, query FROM workflows WHERE repo = 'p/q'").fetchone()
    assert (row["owner_type"], row["query"]) == ("User", "b")


def test_failed_search_marks_shard_done(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    cfg = DiscoveryConfig(("a",), ("size:<1000",), 10)
    client = client_for(lambda request: httpx.Response(422, json={}))
    assert discover_step(client, conn, cfg, pages=3, now="2026-12-13T20:00:00Z") == 0
    assert discovery_exhausted(conn, cfg)
