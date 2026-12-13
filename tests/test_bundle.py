import subprocess
import zipfile

import pytest

from steerprint.cli import main
from steerprint.config import CANARY
from steerprint.report.bundle import CODE_ZIP, RELEASE_FILES, BundleError, bundle, forbidden


def git(repo, *args):
    subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "data" / "release").mkdir(parents=True)
    (root / "data" / "private").mkdir(parents=True)
    (root / "card" / "build").mkdir(parents=True)
    (root / ".gitignore").write_text("data/private/\ndata/raw/\ndist/\n", encoding="utf-8")
    (root / "README.md").write_text(f"<!-- stamp -->\n{CANARY}\n# Steerprint\n", encoding="utf-8")
    (root / "src.py").write_text("print('hi')\n", encoding="utf-8")
    for name in RELEASE_FILES:
        first = f'{{"canary": "{CANARY}"}}\n' if name.endswith(".jsonl") else f"# {CANARY}\n"
        (root / "data" / "release" / name).write_text(first, encoding="utf-8")
    (root / "data" / "private" / "salt.txt").write_text("00" * 32, encoding="utf-8")
    (root / "card" / "build" / "card.pdf").write_bytes(b"%PDF-1.4 fake")
    (root / "card" / "build" / "card.md").write_text("pseudonymised\n", encoding="utf-8")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    return root


def test_bundle_writes_the_drive_folder_without_private_files(repo, tmp_path):
    files = bundle(tmp_path / "drive", repo)
    names = sorted(p.relative_to(tmp_path / "drive").as_posix() for p in files)
    assert names == sorted([CODE_ZIP, "README.md", "steerprint-card.pdf"] + [f"data/{n}" for n in RELEASE_FILES])
    with zipfile.ZipFile(tmp_path / "drive" / CODE_ZIP) as zf:
        listed = zf.namelist()
    assert "src.py" in listed and not any(n.startswith("data/private") for n in listed)
    assert forbidden("data/raw/steerprint.sqlite") and forbidden("x/key.jsonl") and not forbidden("src.py")


def test_bundle_refuses_dirty_tree_missing_canary_and_banned_word(repo, tmp_path):
    with pytest.raises(BundleError, match="must not be the repo"):
        bundle(repo, repo)
    with pytest.raises(BundleError, match="must not be the repo"):
        bundle(tmp_path, repo)
    with pytest.raises(BundleError, match="under dist/"):
        bundle(repo / "data", repo)
    assert (repo / "src.py").exists() and (repo / "data" / "release" / "FIELDS.md").exists()
    (repo / "src.py").write_text("print('changed')\n", encoding="utf-8")
    with pytest.raises(BundleError, match="uncommitted"):
        bundle(tmp_path / "drive", repo)
    git(repo, "checkout", "--", "src.py")
    (repo / "data" / "release" / "census.csv").write_text("group,n\n", encoding="utf-8")
    git(repo, "commit", "-q", "-am", "no canary")
    with pytest.raises(BundleError, match="census.csv"):
        bundle(tmp_path / "drive", repo)
    (repo / "data" / "release" / "census.csv").write_text(f"# {CANARY}\n", encoding="utf-8")
    (repo / "card" / "build" / "card.md").write_text("anonymised\n", encoding="utf-8")
    git(repo, "commit", "-q", "-am", "banned word")
    with pytest.raises(BundleError, match="anonymised"):
        bundle(tmp_path / "drive", repo)


def test_bundle_command(repo, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("STEERPRINT_HOME", str(repo))
    monkeypatch.chdir(tmp_path)
    assert main(["bundle", "--out", "drive"]) == 0
    assert capsys.readouterr().out.strip() == "bundle: written drive (9 files)"
