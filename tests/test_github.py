import httpx
import pytest

from steerprint.github import ForbiddenPathError, GitHubClient, is_allowed, next_link


def make_client(handler, sleeps):
    return GitHubClient(
        "test-token",
        transport=httpx.MockTransport(handler),
        sleep=sleeps.append,
        clock=lambda: 1000.0,
    )


def ok(json_body, headers=None):
    return httpx.Response(200, json=json_body, headers={"x-ratelimit-remaining": "4999", **(headers or {})})


def test_allowlist():
    assert is_allowed("/search/code")
    assert is_allowed("/repos/o/r")
    assert is_allowed("/repos/o/r/actions/workflows/claude.yml/runs")
    assert is_allowed("/repos/o/r/contents/.github/workflows/claude.yml")
    assert is_allowed("/repos/o/r/issues")
    assert is_allowed("/repos/o/r/issues/comments")
    assert is_allowed("/repos/o/r/pulls/comments")
    assert is_allowed("/repos/o/r/commits")
    assert is_allowed("https://api.github.com/repositories/42/issues/comments?page=2")
    assert not is_allowed("/repos/o/r/actions/runs/1/logs")
    assert not is_allowed("/repos/o/r/actions/artifacts")
    assert not is_allowed("/repos/o/r/actions/secrets")
    assert not is_allowed("/repos/o/r/actions/runs/1/jobs")
    assert not is_allowed("/repos/o/r/actions/runs/1/attempts/2")
    assert not is_allowed("/repos/o/r/contents/src/secret.py")
    assert not is_allowed("/user")


def test_forbidden_path_raises():
    client = make_client(lambda request: ok({}), [])
    with pytest.raises(ForbiddenPathError):
        client.get("/repos/o/r/actions/runs/1/logs")


def test_client_has_no_write_methods_and_hides_token():
    client = make_client(lambda request: ok({}), [])
    for name in ("post", "put", "patch", "delete"):
        assert not hasattr(client, name)
    assert "test-token" not in repr(client)


def test_get_returns_body_and_counts_calls():
    client = make_client(lambda request: ok({"a": 1}), [])
    body, headers = client.get("/repos/o/r")
    assert body == {"a": 1}
    assert client.calls == 1


def test_not_found_returns_none():
    client = make_client(lambda request: httpx.Response(404, json={}), [])
    assert client.get("/repos/o/r") is None


def test_primary_rate_limit_sleeps_until_reset():
    responses = [
        httpx.Response(
            403,
            json={"message": "API rate limit exceeded"},
            headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1100"},
        ),
        ok({"done": True}),
    ]
    sleeps = []
    client = make_client(lambda request: responses.pop(0), sleeps)
    body, _ = client.get("/repos/o/r")
    assert body == {"done": True}
    assert sleeps == [102.0]


def test_retry_after_is_obeyed():
    responses = [httpx.Response(429, json={}, headers={"retry-after": "5"}), ok({"x": 1})]
    sleeps = []
    client = make_client(lambda request: responses.pop(0), sleeps)
    assert client.get("/repos/o/r")[0] == {"x": 1}
    assert sleeps == [6.0]


def test_plain_403_is_not_retried():
    client = make_client(lambda request: httpx.Response(403, json={"message": "Resource not accessible"}), [])
    assert client.get("/repos/o/r") is None
    assert client.calls == 1


def test_next_link():
    header = (
        '<https://api.github.com/repositories/1/issues?page=2>; rel="next", '
        '<https://api.github.com/repositories/1/issues?page=5>; rel="last"'
    )
    assert next_link(header) == "https://api.github.com/repositories/1/issues?page=2"
    assert next_link(None) is None


def _paged_handler(total_pages):
    def handler(request):
        page = int(request.url.params.get("page", "1"))
        headers = {"x-ratelimit-remaining": "4999"}
        if page < total_pages:
            headers["link"] = f'<https://api.github.com/repositories/1/issues?per_page=100&page={page + 1}>; rel="next"'
        return httpx.Response(200, json=[{"page": page}], headers=headers)

    return handler


def test_get_all_follows_links():
    client = make_client(_paged_handler(3), [])
    items, truncated = client.get_all("/repos/o/r/issues", {"state": "all"}, max_pages=5)
    assert [i["page"] for i in items] == [1, 2, 3]
    assert truncated is False


def test_get_all_flags_truncation():
    client = make_client(_paged_handler(3), [])
    items, truncated = client.get_all("/repos/o/r/issues", max_pages=2)
    assert len(items) == 2
    assert truncated is True


def test_get_all_item_key():
    client = make_client(lambda request: ok({"total_count": 1, "workflow_runs": [{"id": 7}]}), [])
    items, truncated = client.get_all("/repos/o/r/actions/workflows/a.yml/runs", item_key="workflow_runs")
    assert items == [{"id": 7}]
    assert truncated is False


def test_search_calls_are_spaced():
    sleeps = []
    client = make_client(lambda request: ok({"items": []}), sleeps)
    client.get("/search/code", {"q": "x"})
    client.get("/search/code", {"q": "y"})
    assert sleeps == [6.5]
