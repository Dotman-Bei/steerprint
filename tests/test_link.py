import math

from steerprint.link import (
    BotIndex,
    BotObject,
    RunWindow,
    action_time,
    choose_agent_login,
    is_ambiguous,
    link_run,
    make_window,
)

AGENT = ("o/r", ".github/workflows/claude.yml")


def bo(kind, ref, number, login, created, updated=None):
    return BotObject(kind, ref, number, login, float(created), None if updated is None else float(updated))


def test_make_window():
    w = make_window(1, AGENT, 100.0, 90.0, 400.0)
    assert (w.start, w.end) == (100.0, 520.0)
    w2 = make_window(2, AGENT, None, 90.0, None)
    assert (w2.start, w2.end) == (90.0, 210.0)


def test_action_time_placeholder_rule():
    edited_in_run = bo("issue_comment", "1", 7, "claude[bot]", 105, 300)
    assert action_time(edited_in_run, 520.0) == 300.0
    edited_after_run = bo("issue_comment", "2", 7, "claude[bot]", 105, 9000)
    assert action_time(edited_after_run, 520.0) == 105.0
    never_edited = bo("review_comment", "3", 7, "claude[bot]", 105, 105)
    assert action_time(never_edited, 520.0) == 105.0
    opened = bo("pr_opened", "9", 9, "claude[bot]", 110, 300)
    assert action_time(opened, 520.0) == 110.0


def test_bot_index_window_is_inclusive():
    idx = BotIndex([bo("commit", "c", None, "claude[bot]", 300), bo("commit", "a", None, "claude[bot]", 100)])
    assert [o.ref for o in idx.in_window(100.0, 300.0)] == ["a", "c"]
    assert idx.in_window(101.0, 299.0) == []


def test_choose_agent_login():
    windows = [RunWindow(i, AGENT, i * 1000.0, i * 1000.0 + 200.0) for i in range(1, 6)]
    objs = [bo("issue_comment", f"c{i}", 1, "claude[bot]", i * 1000 + 50) for i in (1, 2, 3)]
    objs += [bo("issue_comment", f"g{i}", 1, "github-actions[bot]", i * 1000 + 60) for i in (1, 2, 3)]
    objs += [bo("issue_comment", "x", 1, "zeta[bot]", 4050)]
    assert choose_agent_login(windows, BotIndex(objs)) == "claude[bot]"
    single = [bo("issue_comment", "x", 1, "zeta[bot]", 4050)]
    assert choose_agent_login(windows, BotIndex(single)) is None
    few = [RunWindow(1, AGENT, 1000.0, 1200.0)]
    assert choose_agent_login(few, BotIndex([bo("issue_comment", "y", 1, "acme-ai[bot]", 1100)])) == "acme-ai[bot]"
    three = [RunWindow(i, AGENT, i * 1000.0, i * 1000.0 + 200.0) for i in (1, 2, 3)]
    assert choose_agent_login(three, BotIndex([bo("issue_comment", "z", 1, "acme-ai[bot]", 1100)])) is None


def test_link_run_prefers_trigger_thread_and_uses_action_time():
    w = RunWindow(1, AGENT, 100.0, 520.0)
    objs = [
        bo("issue_comment", "other", 9, "claude[bot]", 110),
        bo("issue_comment", "mine", 7, "claude[bot]", 120, 300),
        bo("issue_comment", "foreign", 7, "github-actions[bot]", 105),
        bo("issue_comment", "late", 7, "claude[bot]", 600),
    ]
    outputs, first = link_run(w, "claude[bot]", BotIndex(objs), trigger_thread=7)
    assert [o.ref for o in outputs] == ["other", "mine"]
    assert first.ref == "mine" and first.action_at == 300.0
    outputs, first = link_run(w, "claude[bot]", BotIndex(objs), trigger_thread=None)
    assert first.ref == "other" and first.action_at == 110.0
    assert link_run(w, None, BotIndex(objs), trigger_thread=7) == ([], None)


def test_link_run_respects_cut():
    w = RunWindow(1, AGENT, 100.0, 520.0)
    objs = [bo("issue_comment", "mine", 7, "claude[bot]", 120, 300), bo("commit", "c1", None, "claude[bot]", 200)]
    outputs, first = link_run(w, "claude[bot]", BotIndex(objs), trigger_thread=7, cut=250.0)
    assert [o.ref for o in outputs] == ["c1"]
    assert first.ref == "c1"
    assert link_run(w, "claude[bot]", BotIndex(objs), trigger_thread=7, cut=math.inf)[1].ref == "mine"


def test_is_ambiguous():
    w1 = RunWindow(1, AGENT, 100.0, 500.0)
    w2 = RunWindow(2, ("o/r", ".github/workflows/nightly.yml"), 400.0, 900.0)
    outputs, first = link_run(w1, "claude[bot]", BotIndex([bo("issue_comment", "a", 1, "claude[bot]", 450)]), None)
    assert is_ambiguous(first, 1, [w1, w2]) is True
    outputs, first = link_run(w1, "claude[bot]", BotIndex([bo("issue_comment", "b", 1, "claude[bot]", 150)]), None)
    assert is_ambiguous(first, 1, [w1, w2]) is False
