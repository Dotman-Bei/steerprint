"""HMAC-SHA256 pseudonyms (spec 7.1). The salt comes from steerprint.salt.load_salt and is never
printed. Pseudonyms are stable for one salt, so the same repo or person keeps one id across files."""

from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import Callable
from pathlib import Path

PREFIXES = ("r", "a", "u", "t", "e", "o")
Pseudo = Callable[[str, str], str]


def _check_prefix(prefix: str) -> None:
    if prefix not in PREFIXES:
        raise ValueError(f"unknown pseudonym prefix: {prefix!r}")


def pseudonym(salt: bytes, prefix: str, value: str) -> str:
    _check_prefix(prefix)
    if not salt:
        raise ValueError("empty salt")
    digest = hmac.new(salt, f"{prefix}:{value}".encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{prefix}_{digest[:16]}"


def identity_pseudo(prefix: str, value: str) -> str:
    """No hashing: for tests and the in-memory separability check only. Never used for a release."""
    _check_prefix(prefix)
    return f"{prefix}_{value}"


def make_pseudo(salt: bytes) -> Pseudo:
    if not salt:
        raise ValueError("empty salt")
    cache: dict[tuple[str, str], str] = {}

    def pseudo(prefix: str, value: str) -> str:
        key = (prefix, value)
        if key not in cache:
            cache[key] = pseudonym(salt, prefix, value)
        return cache[key]

    return pseudo


class KeyRecorder:
    """Wraps a pseudo function and remembers pseudonym -> (prefix, value) for the private key file."""

    def __init__(self, inner: Pseudo) -> None:
        self.inner = inner
        self.key: dict[str, tuple[str, str]] = {}

    def __call__(self, prefix: str, value: str) -> str:
        p = self.inner(prefix, value)
        self.key[p] = (prefix, value)
        return p

    def write(self, path: Path) -> int:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as fh:
            for p in sorted(self.key):
                prefix, value = self.key[p]
                fh.write(json.dumps({"pseudonym": p, "prefix": prefix, "value": value}, ensure_ascii=False) + "\n")
        return len(self.key)
