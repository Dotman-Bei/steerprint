"""Private per-case tools (spec 7.4): verify-case output and the confidential verification packet."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from steerprint.config import CANARY, HEADLINE_CLASSES


def load_cases(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def headline_sample(cases: list[dict[str, Any]], per_class: int, seed: int, org_only: bool) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    picked: list[dict[str, Any]] = []
    for cls in HEADLINE_CLASSES:
        pool = sorted(
            (c for c in cases
             if c["in_headline"] and c["steering_mode"] == cls and (not org_only or c["owner_kind"] == "Organization")),
            key=lambda c: c["episode_id"],
        )
        picked.extend(rng.sample(pool, min(per_class, len(pool))))
    return picked


def case_lines(case: dict[str, Any]) -> list[str]:
    return [
        f"episode: {case['episode_id']}",
        f"repo: {case['repo']} ({case['owner_kind']})",
        f"label: {case['steering_mode']} (event {case['trigger_event']}, role {case['trigger_role']}, basis {case['role_basis']})",
        f"product: {case['product']}",
        f"run started: {case['run_started_at']}; first output: {case['first_output_at']}",
        f"run: {case['run_url']}",
        f"trigger: {case['trigger_url'] or 'none (schedule, dispatch or repository event)'}",
        f"first output: {case['first_output_url'] or 'none linked'}",
    ]


def packet_markdown(cases: list[dict[str, Any]]) -> str:
    parts = [
        "# CONFIDENTIAL: Steerprint verification packet",
        "",
        "For the Apart Research organisers (sprints@apartresearch.com) only; not for publication.",
        "It links released pseudonymised episodes to their public GitHub pages so a judge can check the",
        "label: open the run (its event and triggering account) and the trigger object (the account's",
        "role badge), then compare the first output's time with the released first_output_at.",
        "",
        CANARY,
        "",
    ]
    for n, case in enumerate(cases, start=1):
        parts.append(f"## Case {n}")
        parts.extend(f"- {line}" for line in case_lines(case))
        parts.append("")
    return "\n".join(parts)
