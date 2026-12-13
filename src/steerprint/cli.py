"""`steerprint <command>`. Each command is a module in steerprint.commands exposing
add_arguments(parser) and run(args) -> int, so new commands need no edit here."""

from __future__ import annotations

import argparse
import importlib
import pkgutil
import sys

from steerprint import commands


def available() -> list[str]:
    return sorted(m.name.replace("_", "-") for m in pkgutil.iter_modules(commands.__path__))


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print("usage: steerprint <command> [options]")
        print("commands: " + ", ".join(available()))
        return 0
    name = args[0]
    module_name = "steerprint.commands." + name.replace("-", "_")
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        if exc.name == module_name:
            print(f"unknown command: {name}", file=sys.stderr)
            return 2
        raise
    parser = argparse.ArgumentParser(prog=f"steerprint {name}")
    module.add_arguments(parser)
    return int(module.run(parser.parse_args(args[1:])))
