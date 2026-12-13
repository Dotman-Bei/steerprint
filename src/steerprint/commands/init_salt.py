"""steerprint init-salt: create data/private/salt.txt once. Prints the path, never the salt."""

from __future__ import annotations

import argparse

from steerprint.salt import init_salt, salt_path


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.description = "Create the pseudonymisation salt once (refuses to overwrite)."


def run(args: argparse.Namespace) -> int:
    path = salt_path()
    try:
        init_salt(path)
    except FileExistsError:
        print(f"salt: already present at {path} (not overwritten)")
        return 1
    print(f"salt: created at {path}")
    return 0
