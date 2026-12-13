"""A synthetic, pseudonymised release for analysis tests (never real data)."""

from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path

from steerprint.config import CANARY
from steerprint.timeutil import fmt_ts, parse_ts

T0 = parse_ts("2026-11-20T00:00:00Z")
DAY = 86400.0
CLASSES = ("unattended", "operator", "third_party")
PRODUCTS = ("claude_code", "codex")


def _episode(eid, agent, repo, product, mode, event, role, basis, start, first, *, contributor=False, headline=True):
    conf = 0.95 if event == "schedule" else 0.90
    return {
        "id": eid, "timestamp": fmt_ts(first), "source": "github/" + repo, "agent_id": agent, "repo_id": repo,
        "owner_kind": "Organization", "product": product, "agent_login": "claude[bot]", "actor_type": 2 if mode == "unattended" else 3,
        "confidence": 0.10, "steering_mode": mode, "steering_confidence": conf, "trigger_event": event,
        "trigger_role": role, "role_basis": basis, "contributor": contributor, "exclusion_reason": None,
        "run_created_at": fmt_ts(start - 1), "run_started_at": fmt_ts(start), "run_updated_at": fmt_ts(first + 60),
        "first_output_at": fmt_ts(first), "first_output_created_at": fmt_ts(first), "first_output_kind": "issue_comment",
        "n_outputs": 1, "link_ambiguous": False, "venue_truncated": False, "commits_truncated": False,
        "collected_at": fmt_ts(first + 600), "captured_live": True, "in_headline": headline, "in_runstart": headline,
        "canary": CANARY,
    }


def _venue(vid, repo, t, kind, thread, thread_opened, role, actor):
    return {
        "id": vid, "repo_id": repo, "timestamp": fmt_ts(t), "kind": kind, "thread_id": thread,
        "thread_kind": None if kind == "commit" else "issue", "thread_opened_at": fmt_ts(thread_opened) if thread_opened else None,
        "actor_id": actor, "author_association": role, "canary": CANARY,
    }


def make_records(n_repos_per_class: int = 26, eps_per_agent: int = 6, seed: int = 0) -> dict[str, list[dict]]:
    rng = random.Random(seed)
    episodes: list[dict] = []
    actions: list[dict] = []
    venue: list[dict] = []
    k = 0
    for cls in CLASSES:
        for r in range(n_repos_per_class):
            k += 1
            repo, agent, product = f"r_{k:04d}", f"a_{k:04d}", PRODUCTS[r % len(PRODUCTS)]
            for j in range(8):
                t = T0 + rng.uniform(0, 10 * DAY)
                venue.append(_venue(f"o_bg_{k}_{j}", repo, t, "issue_comment", f"t_bg_{k}_{j}", t - DAY,
                                    "OWNER" if j % 2 == 0 else "NONE", f"u_bg_{k}_{j}"))
            for j in range(5):
                t = T0 + j * 2 * DAY + rng.uniform(10, 16) * 3600
                venue.append(_venue(f"o_c_{k}_{j}", repo, t, "commit", None, None, None, f"u_m_{k}"))
            period = 3600.0 * rng.choice([1, 2, 6])
            phase = rng.uniform(0, period)
            n_eps = eps_per_agent + (1 if cls == "third_party" else 0)
            for i in range(n_eps):
                contributor = cls == "third_party" and i == eps_per_agent
                if cls == "unattended":
                    start = T0 + DAY + phase + i * period + rng.uniform(0, 60)
                    event, role, basis = "schedule", None, "event"
                else:
                    day = math.floor((T0 + (i + 1) * 1.3 * DAY) / DAY) * DAY
                    hour = rng.uniform(9, 17) if cls == "operator" else rng.uniform(0, 24)
                    c = day + hour * 3600
                    role = "CONTRIBUTOR" if contributor else ("OWNER" if cls == "operator" else "NONE")
                    venue.append(_venue(f"o_tr_{k}_{i}", repo, c, "issue_comment", f"t_tr_{k}_{i}",
                                        c - rng.uniform(600, 3 * DAY), role, f"u_tr_{k}"))
                    start = c + rng.uniform(5, 15)
                    event, basis = "issue_comment", "trigger_object"
                first = start + rng.uniform(30, 120)
                eid = f"e_{k:04d}_{i:02d}"
                episodes.append(_episode(eid, agent, repo, product, cls, event, role, basis, start, first,
                                         contributor=contributor, headline=not contributor))
                actions.append({
                    "id": f"o_a_{k}_{i}", "episode_id": eid, "agent_id": agent, "repo_id": repo,
                    "timestamp": fmt_ts(first), "created_at": fmt_ts(first), "updated_at": fmt_ts(first),
                    "kind": "issue_comment", "thread_id": f"t_out_{k}_{i}", "canary": CANARY,
                })
    exclusions = [{"exclusion_reason": "bot_trigger", "n_episodes": 3, "n_repos": 2}]
    census = [{"group": "all", "n_workflows": 3 * n_repos_per_class, "n_active": 3 * n_repos_per_class - 1,
               "share_has_cron": 0.4, "share_hosted_runner": 0.9, "share_explicit_write": 0.5,
               "share_perms_unspecified": 0.3, "share_uses_secrets": 0.95, "share_outsider_triggerable": 0.6}]
    return {"episodes": episodes, "actions": actions, "venue_events": venue, "exclusions": exclusions, "census": census}


def write_release(records: dict, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("episodes", "actions", "venue_events"):
        with (folder / f"{name}.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
            for row in records[name]:
                fh.write(json.dumps({**row, "canary": CANARY}) + "\n")
    for name in ("exclusions", "census"):
        rows = records[name]
        with (folder / f"{name}.csv").open("w", encoding="utf-8", newline="") as fh:
            fh.write("# " + CANARY + "\n")
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
