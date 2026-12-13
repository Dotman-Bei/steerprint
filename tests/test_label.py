from steerprint.label import (
    AuthoredObject,
    actor_type_for,
    is_bot,
    role_lookup,
    steering_confidence,
    steering_for,
)


def obj(login, t, role, number):
    return AuthoredObject(login, float(t), role, number)


OBJECTS = sorted(
    [
        obj("maint", 1000, "OWNER", 7),
        obj("maint", 5000, "OWNER", 9),
        obj("stranger", 4990, "NONE", 8),
    ],
    key=lambda o: o.created_at,
)


def test_is_bot():
    assert is_bot("claude[bot]", None)
    assert is_bot("Renovate[BOT]", None)
    assert is_bot("helper", "Bot")
    assert not is_bot("alice", "User")
    assert not is_bot(None, None)


def test_role_from_trigger_object_in_window():
    assert role_lookup("stranger", 5000.0, OBJECTS) == ("NONE", "trigger_object", 8)
    assert role_lookup("Maint", 5002.0, OBJECTS) == ("OWNER", "trigger_object", 9)


def test_role_window_edges():
    assert role_lookup("maint", 5600.0, OBJECTS) == ("OWNER", "trigger_object", 9)
    assert role_lookup("maint", 4995.0, OBJECTS) == ("OWNER", "trigger_object", 9)
    assert role_lookup("maint", 4994.0, OBJECTS) == ("OWNER", "fallback", None)


def test_role_fallback_and_unknown():
    assert role_lookup("maint", 9000.0, OBJECTS) == ("OWNER", "fallback", None)
    assert role_lookup("nobody", 9000.0, OBJECTS) == (None, "none", None)
    assert role_lookup(None, 9000.0, OBJECTS) == (None, "none", None)
    assert role_lookup("stranger", 100.0, OBJECTS) == (None, "none", None)


def test_steering_table():
    assert steering_for("schedule", None, "maint", "User") == ("unattended", False, None)
    assert steering_for("workflow_dispatch", None, "maint", "User") == ("operator", False, None)
    assert steering_for("workflow_dispatch", None, "github-actions[bot]", "Bot") == ("unlabelled", False, "bot_trigger")
    assert steering_for("issue_comment", "MEMBER", "m", "User") == ("operator", False, None)
    assert steering_for("issues", "FIRST_TIME_CONTRIBUTOR", "s", "User") == ("third_party", False, None)
    assert steering_for("pull_request_target", "NONE", "s", "User") == ("third_party", False, None)
    assert steering_for("issue_comment", "CONTRIBUTOR", "c", "User") == ("third_party", True, None)
    assert steering_for("issue_comment", "MANNEQUIN", "x", "User") == ("unlabelled", False, "mannequin")
    assert steering_for("issue_comment", None, "x", "User") == ("unlabelled", False, "role_unknown")
    assert steering_for("issue_comment", "OWNER", "dependabot[bot]", "Bot") == ("unlabelled", False, "bot_trigger")
    assert steering_for("push", None, "maint", "User") == ("automation", False, None)
    assert steering_for("workflow_run", None, "maint", "User") == ("automation", False, None)


def test_steering_confidence():
    assert steering_confidence("unattended", "schedule", "event") == 0.95
    assert steering_confidence("operator", "workflow_dispatch", "event") == 0.95
    assert steering_confidence("automation", "push", "event") == 0.95
    assert steering_confidence("operator", "issue_comment", "trigger_object") == 0.90
    assert steering_confidence("third_party", "issues", "fallback") == 0.75
    assert steering_confidence("unlabelled", "issue_comment", "none") == 0.0


def test_actor_type():
    assert actor_type_for("unattended") == 2
    assert actor_type_for("operator") == 3
    assert actor_type_for("third_party") == 3
    assert actor_type_for("automation") == 3
    assert actor_type_for("unlabelled") is None
