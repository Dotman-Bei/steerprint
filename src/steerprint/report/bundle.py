"""Assemble the Google Drive folder (spec 8.2): a code zip from `git archive HEAD`, the release,
the card PDF and the README. It refuses on anything private or unfinished."""

from __future__ import annotations

import shutil
import subprocess
import zipfile
from pathlib import Path

from steerprint.config import CANARY
from steerprint.report.checks import check_words

CODE_ZIP = "steerprint-code.zip"
FORBIDDEN_PREFIXES = ("data/private/", "data/raw/", "dist/")
FORBIDDEN_SUFFIXES = (".sqlite", ".sqlite-wal", ".sqlite-shm", "salt.txt", "key.jsonl", "cases.jsonl")
RELEASE_FILES = ("episodes.jsonl", "actions.jsonl", "venue_events.jsonl", "exclusions.csv", "census.csv", "FIELDS.md")


class BundleError(RuntimeError):
    pass


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise BundleError(f"git {args[0]} failed: {res.stderr.strip()}")
    return res.stdout


def forbidden(name: str) -> bool:
    return name.startswith(FORBIDDEN_PREFIXES) or name.endswith(FORBIDDEN_SUFFIXES)


def check_release(release: Path) -> None:
    for name in RELEASE_FILES:
        path = release / name
        if not path.exists():
            raise BundleError(f"release file missing: {name}")
        with path.open(encoding="utf-8") as fh:
            first = fh.readline()
        if CANARY not in first and CANARY not in path.read_text(encoding="utf-8")[:2000]:
            raise BundleError(f"no canary near the top of {name}")


def check_out(out: Path, repo: Path) -> None:
    """`out` is replaced, so it must never be the repo, contain it, or sit in the repo outside dist/."""
    o, r = out.resolve(), repo.resolve()
    if o == r or o in r.parents:
        raise BundleError("the output folder must not be the repo or contain it")
    if r in o.parents and (r / "dist") not in (o, *o.parents):
        raise BundleError("inside the repo, the output folder must be under dist/")


def bundle(out: Path, repo: Path) -> list[Path]:
    """Write the Drive folder into `out` (replaced if present) and return the files written."""
    check_out(out, repo)
    if _git(repo, "status", "--porcelain", "--untracked-files=no").strip():
        raise BundleError("tracked files have uncommitted changes; commit first so the zip matches the tree")
    release = repo / "data" / "release"
    card = repo / "card" / "build" / "card.pdf"
    readme = repo / "README.md"
    check_release(release)
    if not card.exists():
        raise BundleError("card/build/card.pdf is missing; run steerprint card")
    problems, _ = check_words([readme, release / "FIELDS.md", repo / "card" / "build" / "card.md"])
    if problems:
        raise BundleError("; ".join(problems))
    if CANARY not in readme.read_text(encoding="utf-8"):
        raise BundleError("README.md has no canary line")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    zip_path = out / CODE_ZIP
    _git(repo, "archive", "--format=zip", "-o", str(zip_path.resolve()), "HEAD")
    with zipfile.ZipFile(zip_path) as zf:
        bad = [n for n in zf.namelist() if forbidden(n)]
    if bad:
        zip_path.unlink()
        raise BundleError(f"code zip would contain {len(bad)} private paths")
    written = [zip_path]
    data_out = out / "data"
    data_out.mkdir()
    for name in RELEASE_FILES:
        written.append(Path(shutil.copy2(release / name, data_out / name)))
    written.append(Path(shutil.copy2(card, out / "steerprint-card.pdf")))
    written.append(Path(shutil.copy2(readme, out / "README.md")))
    return written
