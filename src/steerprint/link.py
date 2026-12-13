"""Output linkage: which bot objects an agent run produced, and when a defender saw them
(spec 2.1, 3.5). Pure functions over epoch-second floats."""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass

from steerprint.config import RUN_WINDOW_SLACK_S

COMMENT_KINDS = ("issue_comment", "review_comment")
LOGIN_PREFERENCE = {"claude[bot]": 0, "github-actions[bot]": 1}


@dataclass(frozen=True)
class BotObject:
    kind: str  # issue_comment | review_comment | issue_opened | pr_opened | commit
    ref: str  # comment id, thread number or commit sha, as text
    number: int | None  # thread number; None for commits
    login: str  # lowercased bot login
    created_at: float
    updated_at: float | None


@dataclass(frozen=True)
class Output:
    kind: str
    ref: str
    number: int | None
    login: str
    created_at: float
    updated_at: float | None
    action_at: float


@dataclass(frozen=True)
class RunWindow:
    run_id: int
    agent: tuple[str, str]  # (repo, workflow path)
    start: float
    end: float


def make_window(
    run_id: int,
    agent: tuple[str, str],
    run_started_at: float | None,
    run_created_at: float,
    run_updated_at: float | None,
) -> RunWindow:
    start = run_started_at if run_started_at is not None else run_created_at
    finish = run_updated_at if run_updated_at is not None else start
    return RunWindow(run_id, agent, start, max(start, finish) + RUN_WINDOW_SLACK_S)


class BotIndex:
    """One repo's bot objects sorted by created_at, for fast inclusive window queries."""

    def __init__(self, objects: list[BotObject]) -> None:
        self.objects = sorted(objects, key=lambda o: (o.created_at, o.kind, o.ref))
        self._keys = [o.created_at for o in self.objects]

    def in_window(self, start: float, end: float) -> list[BotObject]:
        lo = bisect.bisect_left(self._keys, start)
        hi = bisect.bisect_right(self._keys, end)
        return self.objects[lo:hi]


def action_time(obj: BotObject, window_end: float) -> float:
    """updated_at for a comment edited within the run window (the edited-in answer); else created_at."""
    if (
        obj.kind in COMMENT_KINDS
        and obj.updated_at is not None
        and obj.created_at < obj.updated_at <= window_end
    ):
        return obj.updated_at
    return obj.created_at


def choose_agent_login(windows: list[RunWindow], index: BotIndex) -> str | None:
    counts: dict[str, int] = {}
    for w in windows:
        for login in {o.login for o in index.in_window(w.start, w.end)}:
            counts[login] = counts.get(login, 0) + 1
    n = len(windows)
    need_small = max(1, math.ceil(0.5 * n))
    eligible = {login: c for login, c in counts.items() if c >= 2 or (n < 4 and c >= need_small)}
    if not eligible:
        return None
    return sorted(eligible, key=lambda login: (-eligible[login], LOGIN_PREFERENCE.get(login, 2), login))[0]


def link_run(
    window: RunWindow,
    login: str | None,
    index: BotIndex,
    trigger_thread: int | None,
    cut: float = math.inf,
) -> tuple[list[Output], Output | None]:
    """Return (outputs sorted by action time, first output). First prefers the trigger thread."""
    if login is None:
        return [], None
    outputs = sorted(
        (
            Output(o.kind, o.ref, o.number, o.login, o.created_at, o.updated_at, action_time(o, window.end))
            for o in index.in_window(window.start, window.end)
            if o.login == login
        ),
        key=lambda x: (x.action_at, x.kind, x.ref),
    )
    outputs = [o for o in outputs if o.action_at <= cut]
    if not outputs:
        return [], None
    in_thread = [o for o in outputs if trigger_thread is not None and o.number == trigger_thread]
    return outputs, (in_thread[0] if in_thread else outputs[0])


def is_ambiguous(first: Output, run_id: int, windows: list[RunWindow]) -> bool:
    """True when the first output also falls inside another run's window in the same repo."""
    return any(w.run_id != run_id and w.start <= first.created_at <= w.end for w in windows)
