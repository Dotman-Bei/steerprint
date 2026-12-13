"""steerprint release --cutoff <ISO|now> [--out DIR]: write the pseudonymised release (spec 7)."""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from steerprint.config import private_dir, raw_db_path, release_dir
from steerprint.release.export import run_release, too_early
from steerprint.salt import load_salt, salt_path
from steerprint.store import connect
from steerprint.timeutil import norm_ts, now_iso


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--cutoff", required=True, help="ISO-8601 UTC time, or 'now'")
    parser.add_argument("--out", default=None, help="output folder (default data/release)")


def run(args: argparse.Namespace) -> int:
    if args.cutoff == "now":
        cutoff = now_iso()
    else:
        cutoff = norm_ts(args.cutoff)
        if too_early(cutoff, time.time()):
            print(f"release: refused, now is before cutoff {cutoff} plus 5 minutes")
            return 2
    out = Path(args.out) if args.out else release_dir()
    conn = connect(raw_db_path())
    try:
        res = run_release(conn, cutoff, load_salt(salt_path()), out, private_dir())
    finally:
        conn.close()
    counts = " ".join(f"{k}={v}" for k, v in res.counts.items())
    print(f"release: cutoff {cutoff} {counts}")
    if not res.ok:
        print(f"leak-scan: {len(res.hits)} hits; nothing published")
        for hit in res.hits[:50]:
            print(f"leak-scan: {Path(hit.file).name}:{hit.line} {hit.category}")
        return 3
    print("leak-scan: clean")
    print(f"release: written {out}")
    return 0
