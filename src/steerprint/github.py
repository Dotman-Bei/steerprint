"""Read-only GitHub REST client (spec 3.6): GET only, a strict path allowlist, rate-limit aware.

Never logs or stores the token. Never touches logs, artifacts, secrets, jobs or attempts.
"""

from __future__ import annotations

import re
import subprocess
import time
from collections.abc import Callable
from typing import Any

import httpx

API_BASE = "https://api.github.com"
_NEXT_LINK = re.compile(r'<([^>]+)>;\s*rel="next"')
_REPO_LISTS = frozenset({"issues", "issues/comments", "pulls/comments", "commits"})
_WORKFLOW_RUNS = re.compile(r"^actions/workflows/[^/]+/runs$")


class ForbiddenPathError(ValueError):
    """Raised for any request outside the collector's read-only allowlist."""


def token_from_gh() -> str:
    """Return the token of the user's logged-in gh CLI. Hold it in memory only."""
    out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True)
    return out.stdout.strip()


def next_link(link_header: str | None) -> str | None:
    if not link_header:
        return None
    match = _NEXT_LINK.search(link_header)
    return match.group(1) if match else None


def is_allowed(url: str) -> bool:
    """True only for the endpoint shapes the collector needs (relative or absolute URL).

    An absolute URL must point at api.github.com, so the token is never sent to another host.
    """
    parsed = httpx.URL(url)
    if parsed.host not in ("", "api.github.com"):
        return False
    path = parsed.path
    if path in ("/search/code", "/rate_limit"):
        return True
    segs = [s for s in path.split("/") if s]
    if len(segs) >= 3 and segs[0] == "repos":
        rest = "/".join(segs[3:])
    elif len(segs) >= 2 and segs[0] == "repositories":
        rest = "/".join(segs[2:])
    else:
        return False
    if rest == "" or rest in _REPO_LISTS:
        return True
    if rest.startswith("contents/.github/workflows/"):
        return True
    return bool(_WORKFLOW_RUNS.match(rest))


class GitHubClient:
    def __init__(
        self,
        token: str,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.time,
        search_min_interval: float = 6.5,
        max_retries: int = 5,
    ) -> None:
        self._http = httpx.Client(
            base_url=API_BASE,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "steerprint-research-collector",
            },
            transport=transport,
            timeout=30.0,
        )
        self._sleep = sleep
        self._clock = clock
        self._search_min_interval = search_min_interval
        self._last_search = float("-inf")
        self._max_retries = max_retries
        self.calls = 0

    def __repr__(self) -> str:
        return "GitHubClient(token=<hidden>)"

    def _wait_for_reset(self, headers: httpx.Headers) -> None:
        reset = float(headers.get("x-ratelimit-reset", "0"))
        self._sleep(max(1.0, reset - self._clock() + 2.0))

    def get(self, path: str, params: dict[str, Any] | None = None) -> tuple[Any, httpx.Headers] | None:
        """GET one URL. Returns (json, headers), or None for 404/409/410/422/451, a plain 403, or exhausted retries."""
        if not is_allowed(path):
            raise ForbiddenPathError(path)
        is_search = httpx.URL(path).path == "/search/code"
        for attempt in range(self._max_retries + 1):
            if is_search:
                wait = self._last_search + self._search_min_interval - self._clock()
                if wait > 0:
                    self._sleep(wait)
                self._last_search = self._clock()
            try:
                resp = self._http.get(path, params=params)
            except httpx.TransportError:
                self._sleep(min(60.0, 2.0**attempt))
                continue
            self.calls += 1
            if resp.status_code == 200:
                if resp.headers.get("x-ratelimit-remaining") == "0":
                    self._wait_for_reset(resp.headers)
                return resp.json(), resp.headers
            if resp.status_code in (403, 429):
                retry_after = resp.headers.get("retry-after")
                if retry_after is not None:
                    self._sleep(float(retry_after) + 1.0)
                elif resp.headers.get("x-ratelimit-remaining") == "0":
                    self._wait_for_reset(resp.headers)
                elif resp.status_code == 403 and "rate limit" not in resp.text.lower():
                    return None
                else:
                    self._sleep(60.0)
                continue
            if resp.status_code >= 500:
                self._sleep(min(60.0, 2.0**attempt))
                continue
            return None
        return None

    def get_all(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        item_key: str | None = None,
        max_pages: int = 10,
    ) -> tuple[list[Any], bool]:
        """Follow rel="next" links. Returns (items, truncated); truncated means max_pages stopped it."""
        query: dict[str, Any] = {"per_page": 100, **(params or {})}
        items: list[Any] = []
        url: str | None = path
        first = True
        pages = 0
        while url is not None:
            res = self.get(url, query if first else None)
            first = False
            if res is None:
                break
            body, headers = res
            page_items = body.get(item_key, []) if item_key else body
            items.extend(page_items)
            pages += 1
            url = next_link(headers.get("link"))
            if url is not None and pages >= max_pages:
                return items, True
        return items, False
