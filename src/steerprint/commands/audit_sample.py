"""steerprint audit-sample [--n 30] [--force]: write data/private/label_audit.csv for the user."""

from __future__ import annotations

import argparse

from steerprint.config import private_dir
from steerprint.release.audit import write_sample
from steerprint.release.cases import load_cases


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--n", type=int, default=30)
    parser.add_argument("--force", action="store_true")


def run(args: argparse.Namespace) -> int:
    cases_path = private_dir() / "cases.jsonl"
    if not cases_path.exists():
        print("audit-sample: no data/private/cases.jsonl; run steerprint release first")
        return 1
    out = private_dir() / "label_audit.csv"
    try:
        n = write_sample(load_cases(cases_path), out, n=args.n, force=args.force)
    except FileExistsError:
        print("audit-sample: refused, the sheet already has verdicts (use --force to replace it)")
        return 1
    print(f"audit-sample: written {out} ({n} episodes)")
    return 0
