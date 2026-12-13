"""steerprint check-final [FILE]: the check-report checks plus the label-audit sentence, on the
PDF exported from Apart's Google Docs template."""

from __future__ import annotations

import argparse
from pathlib import Path

from steerprint.report.checks import run_check


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("file", nargs="?", default="report/final/steerprint-report.pdf")


def run(args: argparse.Namespace) -> int:
    return run_check("check-final", Path(args.file), final=True)
