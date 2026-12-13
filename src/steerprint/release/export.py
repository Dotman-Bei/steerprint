"""Write, scan and publish the release (spec 7.1-7.3). Publishes only after a clean leak scan."""

from __future__ import annotations

import csv
import json
import shutil
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from steerprint.config import CANARY, HUMAN_TRIGGER_EVENTS, OPERATOR_ROLES, PUBLIC_BOT_LOGINS, THIRD_PARTY_ROLES
from steerprint.release.census import FLAGS, build_census
from steerprint.release.fields import FIELDS_MD
from steerprint.release.leakscan import Hit, raw_tokens, scan_paths, tokens
from steerprint.release.pseudo import KeyRecorder, make_pseudo
from steerprint.release.records import ACTOR_TYPE_BASIS, RELEASED_MODES, build_records
from steerprint.timeutil import parse_ts
from steerprint.yardstick import BANDS

RELEASE_FILES = ("episodes.jsonl", "actions.jsonl", "venue_events.jsonl", "exclusions.csv", "census.csv", "FIELDS.md")
GUARD_S = 300
FIXED_VALUES = (
    "claude_code", "codex", "gemini_cli", "opencode", "Organization", "User", "issue", "pr",
    "issue_comment", "review_comment", "issue_opened", "pr_opened", "commit", "event", "trigger_object",
    "fallback", "none", "not_established", "acting", "unlabelled", "bot_trigger", "role_unknown", "mannequin",
    "schedule", "workflow_dispatch", "push", "workflow_run", "CONTRIBUTOR", "MANNEQUIN", "almost certain",
    "group", "all", "n_workflows", "n_active", "exclusion_reason", "n_episodes", "n_repos", "true", "false", "null",
)


@dataclass
class ReleaseResult:
    ok: bool
    counts: dict[str, int] = field(default_factory=dict)
    hits: list[Hit] = field(default_factory=list)


def too_early(cutoff: str, now: float) -> bool:
    return now < parse_ts(cutoff) + GUARD_S


def vocabulary() -> set[str]:
    words: set[str] = set(tokens(FIELDS_MD)) | set(tokens(ACTOR_TYPE_BASIS)) | set(tokens(CANARY))
    for values in (RELEASED_MODES, HUMAN_TRIGGER_EVENTS, OPERATOR_ROLES, THIRD_PARTY_ROLES, FIXED_VALUES):
        for v in values:
            words.update(tokens(v))
    for _, label in BANDS:
        words.update(tokens(label))
    words.update(f"share_{f}" for f in FLAGS)
    words.update(PUBLIC_BOT_LOGINS)
    return {w.lower() for w in words}


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write("# " + CANARY + "\n")
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run_release(conn: sqlite3.Connection, cutoff: str, salt: bytes, out_dir: Path, private: Path) -> ReleaseResult:
    recorder = KeyRecorder(make_pseudo(salt))
    cases: list[dict[str, Any]] = []
    rec = build_records(conn, cutoff, recorder, cases_out=cases)
    census = build_census(conn)
    tmp = out_dir.with_name(out_dir.name + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    _write_jsonl(tmp / "episodes.jsonl", rec["episodes"])
    _write_jsonl(tmp / "actions.jsonl", rec["actions"])
    _write_jsonl(tmp / "venue_events.jsonl", rec["venue_events"])
    _write_csv(tmp / "exclusions.csv", rec["exclusions"], ["exclusion_reason", "n_episodes", "n_repos"])
    _write_csv(tmp / "census.csv", census, ["group", "n_workflows", "n_active"] + [f"share_{f}" for f in FLAGS])
    (tmp / "FIELDS.md").write_text(FIELDS_MD, encoding="utf-8", newline="\n")
    counts = {
        "episodes": len(rec["episodes"]),
        "actions": len(rec["actions"]),
        "venue_events": len(rec["venue_events"]),
        "exclusions": len(rec["exclusions"]),
        "census": len(census),
    }
    hits = scan_paths([tmp], raw_tokens(conn), vocabulary())
    if hits:
        shutil.rmtree(tmp)
        return ReleaseResult(False, counts, hits)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    tmp.rename(out_dir)
    recorder.write(private / "key.jsonl")
    _write_jsonl(private / "cases.jsonl", sorted(cases, key=lambda c: c["episode_id"]))
    return ReleaseResult(True, counts, [])
