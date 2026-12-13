"""steerprint packet [--per-class 5]: write the confidential verification packet (spec 7.4)."""

from __future__ import annotations

import argparse

from steerprint.config import private_dir
from steerprint.release.cases import headline_sample, load_cases, packet_markdown


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--per-class", type=int, default=5)


def run(args: argparse.Namespace) -> int:
    path = private_dir() / "cases.jsonl"
    if not path.exists():
        print("packet: no data/private/cases.jsonl; run steerprint release first")
        return 1
    picked = headline_sample(load_cases(path), per_class=args.per_class, seed=0, org_only=True)
    out = private_dir() / "verification_packet.md"
    out.write_text(packet_markdown(picked), encoding="utf-8", newline="\n")
    print(f"packet: written {out} ({len(picked)} cases)")
    return 0
