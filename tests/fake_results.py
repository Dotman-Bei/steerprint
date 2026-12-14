"""A complete, hand-made results/ folder in the shapes `steerprint analyze` and `audit-score` write.
Used by the report, card and bundle tests; the numbers are fixed and mean nothing.

With all_ok=True (the default, as the real analysis does) every task is scored even when the tier
is C or D, because the analysis marks a task feasible at 5 repos and 10 episodes per class; the
report must then hide what the tier may not claim. all_ok=False marks the thin tasks insufficient."""

from __future__ import annotations

import base64
import json
from pathlib import Path

# A valid 1x1 PNG, so the HTML has real images to load.
PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)
ROWS = ("majority", "gap_threshold", "lr_T", "hgb_T", "hgb_TS", "hgb_TSC", "role_lookup", "hgb_TSCR")
TASKS = ("three_way", "unattended_vs_human", "operator_vs_third_party", "matched_issue_comment")
TIER_TEXT = {
    "A": "Three-way steering attribution from timing",
    "B": "Timing tells unattended from human-triggered runs; which human triggered a run is a measured null, with its interval",
    "C": "Unattended vs human-triggered runs; operator vs third party is described only, with no accuracy claim",
    "D": "The corpus plus descriptive timing contrasts; no held-out accuracy claim",
}
HEADLINE_TASK = {"A": "three_way", "B": "unattended_vs_human", "C": "unattended_vs_human", "D": None}
CLASSES = {
    "three_way": ["operator", "third_party", "unattended"],
    "unattended_vs_human": ["human", "unattended"],
    "operator_vs_third_party": ["operator", "third_party"],
    "matched_issue_comment": ["operator", "third_party"],
}


def _row(point: float, k: int) -> dict:
    return {
        "point": point, "ci": [round(point - 0.06, 6), round(point + 0.05, 6)], "macro_f1": point - 0.02,
        "brier": 0.4, "recall": {}, "n_episodes": 480, "n_repos": 96, "chance": 1.0 / k,
    }


def _task(task: str, base: float, ok: bool = True) -> dict:
    if not ok:
        return {"status": "insufficient", "n_episodes": 12, "n_repos": 3}
    classes = CLASSES[task]
    k = len(classes)
    rows = {r: _row(min(0.99, base + 0.03 * i), k) for i, r in enumerate(ROWS)}
    rows["majority"] = _row(0.9 / k, k)
    for r in rows.values():
        r["recall"] = {c: r["point"] for c in classes}
    return {"status": "ok", "classes": classes, "rows": rows}


def results_payload(tier: str = "A", audit: bool = True, all_ok: bool = True) -> dict[str, object]:
    thin = tier in ("C", "D")
    counts = {
        "unattended": {"episodes": 1210, "repos": 64},
        "operator": {"episodes": 640 if not thin else 120, "repos": 41 if not thin else 14},
        "third_party": {"episodes": 210 if not thin else 60, "repos": 27 if not thin else 9},
    }
    counts["human"] = {
        "episodes": counts["operator"]["episodes"] + counts["third_party"]["episodes"],
        "repos": counts["operator"]["repos"] + counts["third_party"]["repos"],
    }
    if tier == "D":
        counts["unattended"] = {"episodes": 90, "repos": 12}
    op_ci_low = {"A": 0.58, "B": 0.47}.get(tier)
    claim = {
        "tier": tier, "headline": TIER_TEXT[tier], "headline_task": HEADLINE_TASK[tier], "counts": counts,
        "minimums": {"repos": 25, "episodes": 150}, "op_vs_tp_ci_low": op_ci_low, "counts_run_start": counts,
    }
    op_ok = all_ok or tier in ("A", "B")
    metrics = {
        basis: {
            "three_way": _task("three_way", 0.62 + shift, ok=op_ok),
            "unattended_vs_human": _task("unattended_vs_human", 0.80 + shift, ok=all_ok or tier != "D"),
            "operator_vs_third_party": _task("operator_vs_third_party", 0.55 + shift, ok=op_ok),
            "matched_issue_comment": _task("matched_issue_comment", 0.52 + shift, ok=op_ok),
        }
        for basis, shift in (("first_output", 0.0), ("run_start", 0.04))
    }
    early = [
        {"j": j, "n": n, "point": p, "ci": ([p - 0.08, p + 0.07] if n >= 30 else None)}
        for j, n, p in (("1", 96, 0.51), ("2", 90, 0.55), ("3", 88, 0.58), ("5", 80, 0.6), ("10", 60, 0.63), ("20+", 25, 0.66))
    ]
    if not op_ok:
        early = [{"j": j, "n": 0, "point": None, "ci": None} for j in ("1", "2", "3", "5", "10", "20+")]
    lopo = {
        "claude_code": {"status": "ok", **_row(0.58, 3)},
        "codex": {"status": "insufficient", "n_episodes": 31},
    }
    if op_ok:
        evasion = {
            "status": "ok",
            "e1": {
                "D_minutes": [0, 2, 5, 10, 30, 60, 120, 240],
                "hgb_T": {
                    "ba": [0.62, 0.6, 0.57, 0.52, 0.45, 0.4, 0.36, 0.34],
                    "ci": [[0.56, 0.67]] * 8,
                    "recall_unattended": [0.9, 0.85, 0.7, 0.55, 0.36, 0.3, 0.28, 0.27],
                },
                "groups": {g: {"ba": [0.5] * 8} for g in ("reactivity", "schedule", "diurnal")},
            },
            "e2": {"ba": 0.55, "ci": [0.5, 0.6], "recall_unattended": 0.6, "share_deferred": 0.58, "mean_deferral_min": 312.5},
            "e3": {"ba": 0.41, "ci": [0.36, 0.47], "recall_unattended": 0.2, "share_dropped": 0.12, "mean_delay_min": 95.0},
            "cost": {"chance": 1 / 3, "recall_crossing_minutes": 28.4, "ci_crossing_minutes": 61.0},
        }
    else:
        evasion = {"status": "insufficient", "n_episodes": 40}
    binary_ok = all_ok or tier != "D"
    if binary_ok:
        evasion_binary = {
            "status": "ok", "task": "unattended_vs_human",
            "e1": {
                "D_minutes": [0, 2, 5, 10, 30, 60, 120, 240],
                "hgb_T": {
                    "ba": [0.86, 0.85, 0.83, 0.8, 0.72, 0.64, 0.57, 0.53],
                    "ci": [[0.8, 0.9], [0.79, 0.9], [0.77, 0.88], [0.74, 0.85], [0.66, 0.78], [0.58, 0.7], [0.51, 0.63], [0.47, 0.59]],
                    "recall_unattended": [0.92, 0.9, 0.86, 0.8, 0.66, 0.52, 0.45, 0.4],
                },
                "groups": {g: {"ba": [0.6] * 8} for g in ("reactivity", "schedule", "diurnal")},
            },
            "e2": {"ba": 0.78, "ci": [0.72, 0.83], "recall_unattended": 0.7, "share_deferred": 0.4, "mean_deferral_min": 280.0},
            "e3": {"ba": 0.61, "ci": [0.55, 0.67], "recall_unattended": 0.3, "share_dropped": 0.2, "mean_delay_min": 120.0},
            "cost": {"chance": 0.5, "recall_crossing_minutes": 82.5, "ci_crossing_minutes": 120.0},
        }
    else:
        evasion_binary = {"status": "insufficient", "n_episodes": 40}
    sensitivity = {
        "contributor": {t: _task(t, 0.6, ok=op_ok) for t in ("three_way", "operator_vs_third_party")},
        "basis_switch": {t: _task(t, 0.66, ok=op_ok) for t in ("three_way", "operator_vs_third_party")},
        "platform_log_upper_bound": "metrics.json: run_start",
    }
    corpus = {
        "n_episodes": 4210, "n_repos": 388, "n_agents": 431, "n_actions": 9120, "n_venue_events": 88210,
        "by_class": {"automation": 820, "operator": 1310, "third_party": 640, "unattended": 1440},
        "by_product": {"claude_code": 3500, "codex": 410, "gemini_cli": 210, "opencode": 90},
        "headline_by_product": {"claude_code": 1700, "codex": 100, "opencode": 10},
        "by_event": {"issue_comment": 1500, "issues": 700, "schedule": 1440, "workflow_dispatch": 300, "push": 270},
        "by_role": {"MEMBER": 300, "NONE": 500, "OWNER": 900, "none": 2510},
        "headline": counts, "runstart": counts, "link_rate": 0.71, "capture_latency_s_median": 412.0,
        "lag_run_start_to_action_s_median": {"claude_code": {"operator": 95.0, "third_party": 101.0, "unattended": 140.0}},
        "exclusions": [{"exclusion_reason": "bot_trigger", "n_episodes": 310, "n_repos": 41},
                       {"exclusion_reason": "role_unknown", "n_episodes": 52, "n_repos": 19}],
    }
    census = [
        {"group": "all", "n_workflows": 5120, "n_active": 1210, "share_has_cron": 0.21, "share_hosted_runner": 0.97,
         "share_explicit_write": 0.44, "share_perms_unspecified": 0.31, "share_uses_secrets": 0.93,
         "share_outsider_triggerable": 0.38},
        {"group": "claude_code", "n_workflows": 4300, "n_active": 1000, "share_has_cron": 0.18, "share_hosted_runner": 0.98,
         "share_explicit_write": 0.47, "share_perms_unspecified": 0.29, "share_uses_secrets": 0.95,
         "share_outsider_triggerable": 0.41},
    ]
    out: dict[str, object] = {
        "claim.json": claim, "metrics.json": metrics, "early_curve.json": early, "lopo.json": lopo,
        "evasion.json": evasion, "sensitivity.json": sensitivity, "corpus_stats.json": corpus, "census.json": census,
        "evasion_binary.json": evasion_binary,
        "figures.json": {"fig1": {"classes": ["unattended", "operator"] if thin else ["unattended", "operator", "third_party"]}},
    }
    if audit:
        out["label_audit.json"] = {
            "n_checked": 30, "n_correct": 27, "n_wrong": 2, "n_unclear": 1, "error_rate": 2 / 29,
            "error_ci": [0.019, 0.22], "n_ai_checked": 29, "n_head_commit_traced": 4,
            "per_class": {c: {"n_checked": 10, "n_correct": 9, "n_wrong": 1, "n_unclear": 0, "error_rate": 0.1,
                              "error_ci": [0.018, 0.40]} for c in ("unattended", "operator", "third_party")},
        }
    return out


def write_fake_results(folder: Path, tier: str = "A", audit: bool = True, all_ok: bool = True) -> Path:
    """Write every results/*.json file plus the four figures into `folder`; return `folder`."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, payload in results_payload(tier, audit, all_ok).items():
        (folder / name).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    figs = folder / "figures"
    figs.mkdir(exist_ok=True)
    for name in ("fig1_timeline.png", "fig2_ablation.png", "fig3_early_curve.png", "fig4_evasion.png"):
        (figs / name).write_bytes(PNG_1X1)
    (figs / "fig1_timeline.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>\n', encoding="utf-8")
    return folder
