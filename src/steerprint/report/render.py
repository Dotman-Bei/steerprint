"""Render the report and card from results/*.json (spec 6.4, 8.1): every number in the prose
comes from a results field through the Jinja template; nothing is typed by hand."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import jinja2
import markdown

from steerprint.config import CANARY
from steerprint.yardstick import words

REQUIRED_RESULTS = (
    "claim", "metrics", "early_curve", "lopo", "evasion", "sensitivity", "corpus_stats", "census",
)
OPTIONAL_RESULTS = ("label_audit", "evasion_binary", "figures")
PRODUCT_LABELS = {"claude_code": "Claude Code", "codex": "Codex", "gemini_cli": "Gemini CLI", "opencode": "opencode"}
ROW_LABELS = {
    "majority": "Majority", "gap_threshold": "Gap threshold", "lr_T": "LR (T)", "hgb_T": "HGB (T)",
    "hgb_TS": "HGB (T+S)", "hgb_TSC": "HGB (T+S+C)", "role_lookup": "Role lookup (leaky)",
    "hgb_TSCR": "HGB (T+S+C+R, leaky)",
}
TASK_LABELS = {
    "three_way": "three-way (unattended / operator / third party)",
    "unattended_vs_human": "unattended vs human-triggered",
    "operator_vs_third_party": "operator vs third party",
    "matched_issue_comment": "operator vs third party, issue comments only",
}
TASK_ORDER = ("three_way", "unattended_vs_human", "operator_vs_third_party", "matched_issue_comment")
# Which tasks a tier may score (spec 4): C scores only unattended vs human; D scores nothing.
SCORED_TASKS: dict[str, tuple[str, ...]] = {
    "A": TASK_ORDER, "B": TASK_ORDER, "C": ("unattended_vs_human",), "D": (),
}
FIGURES = {
    "fig1": "fig1_timeline.png", "fig2": "fig2_ablation.png", "fig3": "fig3_early_curve.png",
    "fig4": "fig4_evasion.png",
}
SPRINT_CONFIDENCE = 0.10


def load_results(folder: Path) -> dict[str, Any]:
    """Read results/<name>.json for every required name (missing -> FileNotFoundError) and the
    optional ones (missing -> None)."""
    out: dict[str, Any] = {}
    for name in REQUIRED_RESULTS + OPTIONAL_RESULTS:
        path = folder / f"{name}.json"
        if not path.exists():
            if name in OPTIONAL_RESULTS:
                out[name] = None
                continue
            raise FileNotFoundError(f"missing results file: {path.name}")
        out[name] = json.loads(path.read_text(encoding="utf-8"))
    return out


def fmt_num(x: Any, nd: int = 2) -> str:
    if x is None:
        return "n/a"
    return f"{float(x):.{nd}f}"


def fmt_pct(x: Any, nd: int = 0) -> str:
    if x is None:
        return "n/a"
    return f"{100.0 * float(x):.{nd}f}%"


def fmt_ci(ci: Any, nd: int = 2) -> str:
    if not ci or ci[0] is None or ci[1] is None:
        return "(no interval)"
    return f"[{float(ci[0]):.{nd}f}, {float(ci[1]):.{nd}f}]"


def fmt_int(n: Any) -> str:
    if n is None:
        return "n/a"
    return f"{int(n):,}"


def fmt_min(x: Any) -> str:
    if x is None:
        return "not reached"
    return f"{float(x):.0f} minutes"


def yard(p: Any) -> str:
    return "n/a" if p is None else words(float(p))


def _cell(task_res: dict[str, Any], row: str) -> str:
    if task_res.get("status") != "ok":
        return "–"
    r = task_res["rows"].get(row)
    if not r or r.get("point") is None:
        return "–"
    return f"{fmt_num(r['point'])} {fmt_ci(r.get('ci'))}"


def results_table(metrics_basis: dict[str, Any], scored: tuple[str, ...] = TASK_ORDER) -> dict[str, Any]:
    """The results table for one time basis over the `scored` tasks: headers, one row per model
    row, the counts row, and the whole table as Markdown (`md`, empty when no task is scored)."""
    tasks = [t for t in TASK_ORDER if t in metrics_basis and t in scored]
    if not tasks:
        return {"headers": [], "rows": [], "n": [], "md": ""}
    rows = [{"label": ROW_LABELS[r], "cells": [_cell(metrics_basis[t], r) for t in tasks]} for r in ROW_LABELS]
    ns = []
    for t in tasks:
        res = metrics_basis[t]
        if res.get("status") == "ok":
            h = res["rows"]["hgb_T"]
            ns.append(f"{fmt_int(h['n_episodes'])} / {fmt_int(h['n_repos'])}")
        else:
            ns.append(f"insufficient ({fmt_int(res.get('n_episodes'))} / {fmt_int(res.get('n_repos'))})")
    headers = [TASK_LABELS[t] for t in tasks]
    lines = ["| Row | " + " | ".join(headers) + " |", "|" + "---|" * (len(tasks) + 1)]
    lines += ["| " + r["label"] + " | " + " | ".join(r["cells"]) + " |" for r in rows]
    lines.append("| Episodes / repos | " + " | ".join(ns) + " |")
    return {"headers": headers, "rows": rows, "n": ns, "md": "\n".join(lines)}


def _task_view(res: dict[str, Any] | None) -> dict[str, Any]:
    if not res or res.get("status") != "ok":
        return {"ok": False, "n_episodes": (res or {}).get("n_episodes"), "n_repos": (res or {}).get("n_repos")}
    rows = res["rows"]
    return {
        "ok": True,
        "classes": res["classes"],
        "chance": rows["hgb_T"]["chance"],
        "rows": rows,
        "hgb": rows["hgb_T"],
        "gap": rows["gap_threshold"],
        "majority": rows["majority"],
        "lr": rows["lr_T"],
        "ts": rows["hgb_TS"],
        "tsc": rows["hgb_TSC"],
        "role": rows["role_lookup"],
        "leaky": rows["hgb_TSCR"],
    }


def above_chance(view: dict[str, Any]) -> bool:
    """True when a scored task's HGB (T) interval lies wholly above chance."""
    if not view.get("ok"):
        return False
    ci = view["hgb"].get("ci")
    return bool(ci) and ci[0] is not None and ci[0] > view["chance"]


def intervals_overlap(a: Any, b: Any) -> bool:
    """True when two [low, high] intervals share any point."""
    if not a or not b or None in (a[0], a[1], b[0], b[1]):
        return False
    return a[1] >= b[0] and b[1] >= a[0]


def product_mix(counts: dict[str, int] | None) -> dict[str, Any] | None:
    """Products by episode count, largest first, with each one's share of the total."""
    if not counts:
        return None
    total = sum(counts.values())
    items = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    parts = [f"{PRODUCT_LABELS.get(k, k)} {fmt_int(v)} ({fmt_pct(v / total, 1)})" for k, v in items]
    return {"total": total, "text": _join(parts)}


def _join(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


FIG1_AGENT = {"unattended": "a scheduled agent", "operator": "an operator-triggered agent",
              "third_party": "a third-party-triggered agent"}
NUMBER_WORDS = {1: "one", 2: "two", 3: "three"}


def fig1_caption(classes: list[str] | None) -> dict[str, Any] | None:
    """Which recorded-trigger agents Figure 1 shows, and which class had no qualifying agent."""
    if classes is None:
        return None
    shown = [c for c in FIG1_AGENT if c in classes]
    missing = [FIG1_AGENT[c].split(" ", 1)[1] for c in FIG1_AGENT if c not in classes]
    return {
        "n": NUMBER_WORDS.get(len(shown), str(len(shown))),
        "shown": _join([FIG1_AGENT[c] for c in shown]) if shown else "",
        "missing": ("no " + _join(missing) + " qualified") if missing else "",
    }


def lag_rows(corpus: dict[str, Any]) -> list[dict[str, Any]]:
    """Median seconds from run start to first output, per product, for the three headline classes."""
    out = []
    for product, by_mode in sorted((corpus.get("lag_run_start_to_action_s_median") or {}).items()):
        out.append({"product": product, **{m: by_mode.get(m) for m in ("unattended", "operator", "third_party")}})
    return out


def build_context(res: dict[str, Any], fig_dir: str) -> dict[str, Any]:
    """Everything the report and card templates may use. `fig_dir` is the figures folder as a
    path relative to the rendered HTML, with forward slashes. Only the tasks the claim tier may
    score (`SCORED_TASKS`) appear as scored; the rest look insufficient to the templates."""
    claim = res["claim"]
    tier = claim["tier"]
    scored = SCORED_TASKS[tier]
    fo = {t: v for t, v in res["metrics"]["first_output"].items() if t in scored}
    rs = {t: v for t, v in res["metrics"]["run_start"].items() if t in scored}
    task = claim["headline_task"] if claim["headline_task"] in scored else None
    three_scored = "three_way" in scored
    binary = res.get("evasion_binary") or {"status": "insufficient"}
    if three_scored:
        ev = res["evasion"]
    elif "unattended_vs_human" in scored and binary.get("status") == "ok":
        ev = binary  # the binary evasion run, added after the freeze for tiers that may not score three-way
    else:
        ev = {"status": "not_scored"}
    early = res["early_curve"] if three_scored else []
    census = res["census"] or []
    corpus = res["corpus_stats"]
    audit = res.get("label_audit")
    lopo = [
        {"product": p, "point": v.get("point"), "ci": v.get("ci"), "ok": v.get("status") == "ok",
         "n": v.get("n_episodes")}
        for p, v in sorted(res["lopo"].items())
    ] if three_scored else []
    head = _task_view(fo.get(task)) if task else {"ok": False}
    optp = _task_view(fo.get("operator_vs_third_party"))
    ev_ok = ev.get("status") == "ok"
    ctx: dict[str, Any] = {
        "canary": CANARY,
        "tier": tier,
        "scored": list(scored),
        "three_scored": three_scored,
        "headline": claim["headline"],
        "task": task,
        "task_label": TASK_LABELS.get(task, "none") if task else "none",
        "counts": claim["counts"],
        "counts_run_start": claim.get("counts_run_start", {}),
        "minimums": claim["minimums"],
        "op_ci_low": claim.get("op_vs_tp_ci_low"),
        "head": head,
        "head_above": above_chance(head),
        "head_runstart": _task_view(rs.get(task)) if task else {"ok": False},
        "three": _task_view(fo.get("three_way")),
        "uvh": _task_view(fo.get("unattended_vs_human")),
        "optp": optp,
        "optp_above": above_chance(optp),
        "matched": _task_view(fo.get("matched_issue_comment")),
        "table_first": results_table(fo, scored),
        "table_runstart": results_table(rs, scored),
        "early": early,
        "early_ok": any(b.get("point") is not None for b in early),
        "lopo": lopo,
        "lopo_ok": any(x["ok"] for x in lopo),
        "ev": ev,
        "ev_ok": ev_ok,
        "ev_binary": ev_ok and ev.get("task") == "unattended_vs_human",
        "head_gap_overlap": bool(head.get("ok")) and intervals_overlap(head["hgb"].get("ci"), head["gap"].get("ci")),
        "fig1": fig1_caption(((res.get("figures") or {}).get("fig1") or {}).get("classes")),
        "mix_all": product_mix(corpus.get("by_product")),
        "mix_headline": product_mix(corpus.get("headline_by_product")),
        "ev_cross": ev["cost"]["recall_crossing_minutes"] if ev_ok else None,
        "sens_contrib": {k: _task_view(v if k in scored else None) for k, v in res["sensitivity"]["contributor"].items()},
        "sens_basis": {k: _task_view(v if k in scored else None) for k, v in res["sensitivity"]["basis_switch"].items()},
        "lag_rows": lag_rows(corpus),
        "corpus": corpus,
        "exclusions": corpus.get("exclusions", []),
        "census_all": next((r for r in census if r.get("group") == "all"), None),
        "census_rows": census,
        "audit": audit,
        "audit_decided": (audit["n_correct"] + audit["n_wrong"]) if audit else None,
        "sprint_confidence": SPRINT_CONFIDENCE,
        "sprint_words": words(SPRINT_CONFIDENCE),
        "figs": {k: f"{fig_dir}/{v}" for k, v in FIGURES.items()},
    }
    return ctx


def make_env(template_dir: Path) -> jinja2.Environment:
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(template_dir)),
        undefined=jinja2.StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters.update(num=fmt_num, pct=fmt_pct, ci=fmt_ci, int=fmt_int, minutes=fmt_min, words=yard)
    return env


def render_template(template: Path, ctx: dict[str, Any]) -> str:
    return make_env(template.parent).get_template(template.name).render(**ctx)


def md_to_html(md_text: str, title: str, css: str) -> str:
    body = markdown.markdown(md_text, extensions=["tables", "attr_list", "md_in_html", "sane_lists"])
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        f"<title>{title}</title>\n<style>\n{css}\n</style>\n</head>\n<body>\n{body}\n</body>\n</html>\n"
    )


def rel_dir(target: Path, start: Path) -> str:
    return Path(os.path.relpath(target.resolve(), start.resolve())).as_posix()


def render_document(template: Path, css: Path, results: Path, out_dir: Path, stem: str, title: str) -> tuple[Path, Path]:
    """Render `<stem>.md` and `<stem>.html` into `out_dir`; figures are linked, not copied."""
    out_dir.mkdir(parents=True, exist_ok=True)
    ctx = build_context(load_results(results), rel_dir(results / "figures", out_dir))
    md_text = render_template(template, ctx)
    md_path = out_dir / f"{stem}.md"
    html_path = out_dir / f"{stem}.html"
    md_path.write_text(md_text, encoding="utf-8")
    html_path.write_text(md_to_html(md_text, title, css.read_text(encoding="utf-8")), encoding="utf-8")
    return md_path, html_path
