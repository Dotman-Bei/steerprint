"""steerprint collect [--once|--loop]: run the read-only collector (default: loop until stopped)."""

from __future__ import annotations

import argparse

from steerprint import store
from steerprint.collect import loop
from steerprint.config import discovery_config_path, raw_db_path
from steerprint.discover import load_discovery_config
from steerprint.github import GitHubClient, token_from_gh


def add_arguments(parser: argparse.ArgumentParser) -> None:
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="run one cycle and exit")
    mode.add_argument("--loop", action="store_true", help="run until stopped (default)")


def run(args: argparse.Namespace) -> int:
    client = GitHubClient(token_from_gh())
    conn = store.connect(raw_db_path())
    cfg = load_discovery_config(discovery_config_path())
    loop(client, conn, cfg, max_cycles=1 if args.once else None)
    return 0
