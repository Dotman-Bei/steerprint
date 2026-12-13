"""steerprint leak-scan PATH [PATH ...]: scan files or folders for raw identities (spec 7.3)."""

from __future__ import annotations

import argparse
from pathlib import Path

from steerprint.config import raw_db_path
from steerprint.release.export import vocabulary
from steerprint.release.leakscan import raw_tokens, scan_paths
from steerprint.store import connect


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("paths", nargs="+")


def run(args: argparse.Namespace) -> int:
    conn = connect(raw_db_path())
    try:
        raw = raw_tokens(conn)
    finally:
        conn.close()
    paths = [Path(p) for p in args.paths]
    hits = scan_paths(paths, raw, vocabulary())
    if hits:
        print(f"leak-scan: {len(hits)} hits")
        for hit in hits[:50]:
            print(f"leak-scan: {Path(hit.file).name}:{hit.line} {hit.category}")
        return 1
    print(f"leak-scan: clean ({len(paths)} paths)")
    return 0
