"""steerprint bundle [--out DIR]: assemble the Drive folder (code zip, release, card, README)."""

from __future__ import annotations

import argparse
from pathlib import Path

from steerprint.config import home
from steerprint.report.bundle import BundleError, bundle
from steerprint.report.render import rel_dir


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--out", default="dist/drive")


def run(args: argparse.Namespace) -> int:
    out = Path(args.out)
    try:
        files = bundle(out, home())
    except BundleError as exc:
        print(f"bundle: FAIL {exc}")
        return 1
    print(f"bundle: written {rel_dir(out, Path.cwd())} ({len(files)} files)")
    return 0
