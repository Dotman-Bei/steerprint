import json
import re

import pytest

from steerprint.release.pseudo import PREFIXES, KeyRecorder, identity_pseudo, make_pseudo, pseudonym
from steerprint.yardstick import words

SALT = b"\x01" * 32


def test_yardstick_bands_and_edges():
    assert words(0.0) == "remote chance"
    assert words(0.074) == "remote chance"
    assert words(0.075) == "highly unlikely"
    assert words(0.10) == "highly unlikely"
    assert words(0.30) == "unlikely"
    assert words(0.50) == "realistic possibility"
    assert words(0.75) == "likely"
    assert words(0.90) == "highly likely"
    assert words(0.925) == "almost certain"
    assert words(0.95) == "almost certain"
    assert words(1.0) == "almost certain"
    with pytest.raises(ValueError):
        words(1.5)
    with pytest.raises(ValueError):
        words(float("nan"))


def test_pseudonym_format_and_determinism():
    p = pseudonym(SALT, "r", "acme/app")
    assert re.fullmatch(r"r_[0-9a-f]{16}", p)
    assert p == pseudonym(SALT, "r", "acme/app")
    assert p != pseudonym(b"\x02" * 32, "r", "acme/app")
    assert p != pseudonym(SALT, "a", "acme/app")
    assert PREFIXES == ("r", "a", "u", "t", "e", "o")


def test_pseudonym_rejects_bad_input():
    with pytest.raises(ValueError):
        pseudonym(SALT, "x", "acme/app")
    with pytest.raises(ValueError):
        pseudonym(b"", "r", "acme/app")
    with pytest.raises(ValueError):
        make_pseudo(b"")


def test_identity_and_made_pseudo():
    assert identity_pseudo("e", "101") == "e_101"
    with pytest.raises(ValueError):
        identity_pseudo("z", "1")
    pseudo = make_pseudo(SALT)
    assert pseudo("u", "maint") == pseudonym(SALT, "u", "maint")


def test_key_recorder_writes_sorted_jsonl(tmp_path):
    rec = KeyRecorder(make_pseudo(SALT))
    a = rec("r", "acme/app")
    b = rec("u", "maint")
    rec("r", "acme/app")
    out = tmp_path / "private" / "key.jsonl"
    assert rec.write(out) == 2
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [r["pseudonym"] for r in rows] == sorted([a, b])
    assert {(r["prefix"], r["value"]) for r in rows} == {("r", "acme/app"), ("u", "maint")}
