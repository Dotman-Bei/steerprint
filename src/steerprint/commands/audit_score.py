"""steerprint audit-score: score the user's label audit into results/label_audit.json."""

from __future__ import annotations

import argparse
import json

from steerprint.config import private_dir, results_dir
from steerprint.release.audit import score


def add_arguments(parser: argparse.ArgumentParser) -> None:
    del parser


def run(args: argparse.Namespace) -> int:
    del args
    sheet = private_dir() / "label_audit.csv"
    if not sheet.exists():
        print("audit-score: no data/private/label_audit.csv; run steerprint audit-sample first")
        return 1
    res = score(sheet)
    if res["n_checked"] == 0:
        print("audit-score: no verdicts yet")
        return 1
    out = results_dir() / "label_audit.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(f"audit-score: written results/label_audit.json (n_checked={res['n_checked']})")
    return 0
