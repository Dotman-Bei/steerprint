import httpx

from steerprint import store
from steerprint.collect import loop, repoll, status_lines
from steerprint.discover import DiscoveryConfig
from steerprint.github import GitHubClient
from steerprint.timeutil import parse_ts


def empty_handler(request):
    if request.url.path == "/search/code":
        return httpx.Response(200, json={"items": []})
    if request.url.path.endswith("/runs"):
        return httpx.Response(200, json={"total_count": 0, "workflow_runs": []})
    return httpx.Response(200, json=[])


def client():
    return GitHubClient("t", transport=httpx.MockTransport(empty_handler), sleep=lambda s: None, clock=lambda: 0.0)


def test_repoll_respects_cap_and_recency(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    for i in range(5):
        repo = f"o/r{i}"
        store.upsert_workflow_hit(conn, repo, ".github/workflows/a.yml", "User", "q", "2026-12-13T20:00:00Z")
        store.set_workflow_fetched(conn, repo, ".github/workflows/a.yml", "2026-12-13T20:00:00Z", f"2026-12-1{i}T00:00:00Z")
    store.upsert_workflow_hit(conn, "o/old", ".github/workflows/a.yml", "User", "q", "2026-12-13T20:00:00Z")
    store.set_workflow_fetched(conn, "o/old", ".github/workflows/a.yml", "2026-12-13T20:00:00Z", "2026-11-20T00:00:00Z")
    c = client()
    assert repoll(c, conn, now=parse_ts("2026-12-13T21:00:00Z"), max_calls=3) == 0
    assert c.calls == 3
    polled = [
        r["repo"]
        for r in conn.execute("SELECT repo FROM workflows WHERE fetched_until = '2026-12-13T21:00:00Z' ORDER BY repo")
    ]
    assert polled == ["o/r2", "o/r3", "o/r4"]


def test_loop_one_cycle_sets_meta(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    cfg = DiscoveryConfig(("a",), ("size:<1000",), 1)
    sleeps = []
    assert loop(client(), conn, cfg, clock=lambda: parse_ts("2026-12-13T21:00:00Z"), sleep=sleeps.append, max_cycles=2) == 2
    assert store.get_meta(conn, "collector_started_at") == "2026-12-13T21:00:00Z"
    assert store.get_meta(conn, "heartbeat") == "2026-12-13T21:00:00Z"
    assert sleeps == [60.0]


def test_status_lines(tmp_path):
    conn = store.connect(tmp_path / "s.sqlite")
    lines, ok = status_lines(conn, salt_ok=True, now=parse_ts("2026-12-13T21:00:00Z"))
    assert lines[0] == "collector: never ran" and ok is False
    store.set_meta(conn, "heartbeat", "2026-12-13T20:50:00Z")
    lines, ok = status_lines(conn, salt_ok=True, now=parse_ts("2026-12-13T21:00:00Z"))
    assert lines[0] == "collector: running" and lines[1] == "salt: present" and ok is True
    lines, ok = status_lines(conn, salt_ok=False, now=parse_ts("2026-12-13T21:00:00Z"))
    assert lines[1] == "salt: missing" and ok is False
    lines, ok = status_lines(conn, salt_ok=True, now=parse_ts("2026-12-13T21:30:00Z"))
    assert lines[0] == "collector: stale" and ok is False
