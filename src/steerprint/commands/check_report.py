"""steerprint check-report [FILE]: check the built report PDF (or its Markdown) against spec 8.1."""

from __future__ import annotations

import argparse
from pathlib import Path

from steerprint.report.checks import run_check


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("file", nargs="?", default="report/build/report.pdf")


def run(args: argparse.Namespace) -> int:
    return run_check("check-report", Path(args.file), final=False)
