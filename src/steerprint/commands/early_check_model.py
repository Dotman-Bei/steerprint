"""steerprint early-check-model: operator-vs-third-party separability on the live store (aggregates only)."""

from __future__ import annotations

import argparse
import json

from steerprint.analysis.early_model import separability
from steerprint.config import raw_db_path, results_dir
from steerprint.release.pseudo import identity_pseudo
from steerprint.release.records import build_records
from steerprint.store import connect


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--n-boot", type=int, default=200)


def run(args: argparse.Namespace) -> int:
    conn = connect(raw_db_path())
    try:
        records = build_records(conn, None, identity_pseudo)
    finally:
        conn.close()
    res = separability(records, n_boot=args.n_boot)
    for cls, c in res["counts"].items():
        print(f"{cls}: {c['episodes']} episodes in {c['repos']} repos (first-output headline set)")
    op = res["operator_vs_third_party"]
    if op["status"] == "ok":
        for row in ("gap_threshold", "hgb_T"):
            s = op["rows"][row]
            print(f"operator vs third party, {row}: balanced accuracy {s['point']:.3f} (95% CI {s['ci'][0]:.3f}-{s['ci'][1]:.3f})")
    else:
        print("operator vs third party: insufficient data for a grouped 5-fold estimate")
    out = results_dir() / "early_check_model.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2, default=float) + "\n", encoding="utf-8")
    print("early-check-model: written results/early_check_model.json")
    return 0
