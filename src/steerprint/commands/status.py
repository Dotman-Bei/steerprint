"""steerprint status [--require-running]: collector heartbeat, salt presence and queue counts."""

from __future__ import annotations

import argparse
import time

from steerprint import store
from steerprint.collect import status_lines
from steerprint.config import raw_db_path
from steerprint.salt import salt_path, salt_present


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--require-running", action="store_true", help="exit 1 unless running with a salt")


def run(args: argparse.Namespace) -> int:
    salt_ok = salt_present(salt_path())
    db = raw_db_path()
    if not db.exists():
        print("collector: never ran")
        print(f"salt: {'present' if salt_ok else 'missing'}")
        return 1 if args.require_running else 0
    lines, ok = status_lines(store.connect(db), salt_ok, time.time())
    print("\n".join(lines))
    return 0 if ok or not args.require_running else 1
