"""Pseudonymisation salt (spec 7.1). Written once at ~21:00 by the user's init-salt step.

Only the program reads it. It is never printed, logged or committed, and error messages never
contain it.
"""

from __future__ import annotations

import re
import secrets
from pathlib import Path

from steerprint.config import private_dir

_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def salt_path() -> Path:
    return private_dir() / "salt.txt"


def init_salt(path: Path) -> Path:
    if path.exists():
        raise FileExistsError(f"salt already exists at {path}; refusing to overwrite")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(secrets.token_hex(32) + "\n", encoding="ascii")
    return path


def salt_present(path: Path) -> bool:
    try:
        return bool(_HEX64.match(path.read_text(encoding="ascii").strip()))
    except (OSError, UnicodeDecodeError):
        return False


def load_salt(path: Path) -> bytes:
    text = path.read_text(encoding="ascii").strip()
    if not _HEX64.match(text):
        raise ValueError(f"malformed salt file at {path}")
    return bytes.fromhex(text)
