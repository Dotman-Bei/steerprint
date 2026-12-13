"""steerprint early-check [--out PATH]: counts for both time bases, provisional tier, lag medians."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from steerprint import store
from steerprint.config import raw_db_path
from steerprint.early_check import early_check, summary_lines
from steerprint.timeutil import now_iso


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--out", default="results/early_check.json")


def run(args: argparse.Namespace) -> int:
    report = early_check(store.connect(raw_db_path()), now_iso())
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("\n".join(summary_lines(report)))
    print(f"early-check: written {args.out}")
    return 0
