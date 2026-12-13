"""steerprint check-words [FILE ...]: fail if a public text says 'anonymised' (spec 7.1)."""

from __future__ import annotations

import argparse
from pathlib import Path

from steerprint.report.checks import check_words

DEFAULT_FILES = ("README.md", "card/build/card.md", "report/build/report.md", "data/release/FIELDS.md")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("files", nargs="*", default=list(DEFAULT_FILES))


def run(args: argparse.Namespace) -> int:
    paths = [Path(f) for f in args.files]
    problems, skipped = check_words(paths)
    for s in skipped:
        print(f"check-words: skipped {Path(s).as_posix()} (missing)")
    for p in problems:
        print(f"check-words: FAIL {p}")
    if problems:
        return 1
    print(f"check-words: PASS ({len(paths) - len(skipped)} files)")
    return 0
