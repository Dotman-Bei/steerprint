"""steerprint analyze [--release DIR] [--out DIR] [--n-boot N]: rerun every result offline."""

from __future__ import annotations

import argparse
from pathlib import Path

from steerprint.analysis.analyze import analyze
from steerprint.config import release_dir, results_dir


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--release", default=None)
    parser.add_argument("--out", default=None)
    parser.add_argument("--n-boot", type=int, default=1000)


def run(args: argparse.Namespace) -> int:
    release = Path(args.release) if args.release else release_dir()
    out = Path(args.out) if args.out else results_dir()
    if not (release / "episodes.jsonl").exists():
        print(f"analyze: no release at {release}; run steerprint release first")
        return 1
    summary = analyze(release, out, n_boot=args.n_boot)
    print(f"analyze: tier {summary['tier']}")
    print(f"analyze: written {out}")
    return 0
