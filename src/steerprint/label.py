"""Role lookup and steering labels from the platform's recorded trigger (spec 2.2, 2.3, 3.4). Pure."""

from __future__ import annotations

from dataclasses import dataclass

from steerprint.config import (
    CONTRIBUTOR_ROLE,
    HUMAN_TRIGGER_EVENTS,
    OPERATOR_ROLES,
    ROLE_LOOKAHEAD_S,
    ROLE_LOOKBACK_S,
    THIRD_PARTY_ROLES,
)


@dataclass(frozen=True)
class AuthoredObject:
    """An issue, PR or comment in one repo: who wrote it (lowercased), when, their role, its thread."""

    login: str
    created_at: float
    author_association: str | None
    number: int | None


def is_bot(login: str | None, user_type: str | None) -> bool:
    return user_type == "Bot" or (login or "").lower().endswith("[bot]")


def role_lookup(
    triggering_login: str | None, run_created_at: float, objects: list[AuthoredObject]
) -> tuple[str | None, str, int | None]:
    """Return (role, role_basis, trigger_thread).

    trigger_object: the triggering actor's latest object within [created - 600 s, created + 5 s].
    fallback: else their most recent object at or before run_created_at (no thread).
    none: no object by that login.
    """
    if not triggering_login:
        return None, "none", None
    login = triggering_login.lower()
    mine = [o for o in objects if o.login == login]
    window = [
        o for o in mine if run_created_at - ROLE_LOOKBACK_S <= o.created_at <= run_created_at + ROLE_LOOKAHEAD_S
    ]
    if window:
        best = max(window, key=lambda o: o.created_at)
        return best.author_association, "trigger_object", best.number
    before = [o for o in mine if o.created_at <= run_created_at]
    if before:
        best = max(before, key=lambda o: o.created_at)
        return best.author_association, "fallback", None
    return None, "none", None


def steering_for(
    event: str, role: str | None, triggering_login: str | None, triggering_type: str | None
) -> tuple[str, bool, str | None]:
    """Return (steering_mode, contributor, exclusion_reason)."""
    if event == "schedule":
        return "unattended", False, None
    if event == "workflow_dispatch":
        if is_bot(triggering_login, triggering_type):
            return "unlabelled", False, "bot_trigger"
        return "operator", False, None
    if event in HUMAN_TRIGGER_EVENTS:
        if is_bot(triggering_login, triggering_type):
            return "unlabelled", False, "bot_trigger"
        if role is None:
            return "unlabelled", False, "role_unknown"
        if role in OPERATOR_ROLES:
            return "operator", False, None
        if role in THIRD_PARTY_ROLES:
            return "third_party", False, None
        if role == CONTRIBUTOR_ROLE:
            return "third_party", True, None
        if role == "MANNEQUIN":
            return "unlabelled", False, "mannequin"
        return "unlabelled", False, "role_unknown"
    return "automation", False, None


def steering_confidence(steering_mode: str, event: str, role_basis: str) -> float:
    """Probability that the platform-derived steering label is right (spec 2.3)."""
    if steering_mode == "unlabelled":
        return 0.0
    if event in ("schedule", "workflow_dispatch") or steering_mode == "automation":
        return 0.95
    if role_basis == "trigger_object":
        return 0.90
    if role_basis == "fallback":
        return 0.75
    return 0.0


def actor_type_for(steering_mode: str) -> int | None:
    """Sprint actor type encoding steering closeness only (spec 2.3). Never 1, 4, 5 or 6."""
    return {"unattended": 2, "operator": 3, "third_party": 3, "automation": 3}.get(steering_mode)
