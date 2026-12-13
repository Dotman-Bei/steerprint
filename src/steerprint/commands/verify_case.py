"""steerprint verify-case EPISODE_ID: print a released case's public URLs (the user's own tool)."""

from __future__ import annotations

import argparse

from steerprint.config import private_dir
from steerprint.release.cases import case_lines, load_cases


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("episode_id")


def run(args: argparse.Namespace) -> int:
    path = private_dir() / "cases.jsonl"
    if not path.exists():
        print("verify-case: no data/private/cases.jsonl; run steerprint release first")
        return 1
    for case in load_cases(path):
        if case["episode_id"] == args.episode_id:
            for line in case_lines(case):
                print(line)
            return 0
    print(f"verify-case: {args.episode_id} not found")
    return 1
