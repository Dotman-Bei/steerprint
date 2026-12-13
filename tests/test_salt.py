from pathlib import Path

import pytest

from steerprint import cli
from steerprint.salt import init_salt, load_salt, salt_path, salt_present


def test_init_once_and_load(tmp_path):
    p = tmp_path / "private" / "salt.txt"
    assert init_salt(p) == p
    text = p.read_text(encoding="ascii").strip()
    assert len(text) == 64 and all(c in "0123456789abcdef" for c in text)
    assert salt_present(p)
    assert len(load_salt(p)) == 32
    with pytest.raises(FileExistsError):
        init_salt(p)
    assert p.read_text(encoding="ascii").strip() == text


def test_malformed_salt(tmp_path):
    p = tmp_path / "salt.txt"
    p.write_text("not-hex\n", encoding="ascii")
    assert not salt_present(p)
    with pytest.raises(ValueError) as err:
        load_salt(p)
    assert "not-hex" not in str(err.value)
    assert not salt_present(tmp_path / "missing.txt")


def test_command_never_prints_the_salt(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("STEERPRINT_HOME", str(tmp_path))
    assert cli.main(["init-salt"]) == 0
    out = capsys.readouterr().out
    secret = salt_path().read_text(encoding="ascii").strip()
    assert "salt: created at" in out and secret not in out
    assert cli.main(["init-salt"]) == 1
    assert "not overwritten" in capsys.readouterr().out
    assert salt_path() == tmp_path.resolve() / "data" / "private" / "salt.txt"


def test_private_dir_is_git_ignored():
    assert "data/private/" in Path(".gitignore").read_text(encoding="utf-8").splitlines()
