"""The four figures (spec 6.2, 6.3). Matplotlib with the Agg backend; no network, no display."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from steerprint.analysis.evaluate import eval_set  # noqa: E402
from steerprint.analysis.features import DAY  # noqa: E402
from steerprint.analysis.load import Frames  # noqa: E402

COLORS = {"unattended": "#0072B2", "operator": "#E69F00", "third_party": "#CC79A7", "human": "#555555"}
CLASSES = ("unattended", "operator", "third_party")
ROW_LABELS = {
    "majority": "Majority", "gap_threshold": "Gap threshold", "lr_T": "LR (T)", "hgb_T": "HGB (T)",
    "hgb_TS": "HGB (T+S)", "hgb_TSC": "HGB (T+S+C)", "role_lookup": "Role lookup", "hgb_TSCR": "HGB (T+S+C+R)",
}


def _dt(x: float) -> datetime:
    return datetime.fromtimestamp(float(x), tz=UTC)


def _note(ax, text: str) -> None:
    ax.text(0.5, 0.5, text, ha="center", va="center", transform=ax.transAxes, fontsize=10, color="#333333", wrap=True)
    ax.set_xticks([])
    ax.set_yticks([])


def select_window(fr: Frames) -> dict[str, Any]:
    hs = eval_set(fr, "first_output")
    org = hs[hs["owner_kind"] == "Organization"]
    if org.empty:
        return {"start": None, "end": None, "d": None, "picks": {}}
    cutoff = float(hs["t_first"].max())
    best: dict[str, Any] | None = None
    for d in range(22):
        end = cutoff - d * DAY
        start = end - 7 * DAY
        w = org[(org["t_first"] > start) & (org["t_first"] <= end)]
        picks: dict[str, dict[str, Any]] = {}
        for cls in CLASSES:
            counts = w[w["steering_mode"] == cls].groupby("agent_id").size()
            counts = counts[counts >= 3]
            if len(counts):
                ranked = sorted(counts.items(), key=lambda kv: (-int(kv[1]), str(kv[0])))
                agent, n = ranked[0]
                repo = str(w.loc[w["agent_id"] == agent, "repo_id"].iloc[0])
                picks[cls] = {"agent_id": str(agent), "repo_id": repo, "n": int(n)}
        score = min((picks[c]["n"] if c in picks else 0) for c in CLASSES)
        if best is None or score > best["score"]:
            best = {"score": score, "d": d, "start": start, "end": end, "picks": picks}
    assert best is not None
    return {"start": best["start"], "end": best["end"], "d": best["d"], "picks": best["picks"]}


def _headline_text(results: dict[str, Any]) -> str:
    claim = results.get("claim", {})
    task = claim.get("headline_task")
    lines = [f"Claim tier {claim.get('tier', '?')}"]
    m = results.get("metrics", {}).get("first_output", {}).get(task or "", {})
    if task and m.get("status") == "ok":
        s = m["rows"]["hgb_T"]
        lines.append(f"{task.replace('_', ' ')}:")
        lines.append(f"balanced accuracy {s['point']:.2f}")
        lines.append(f"95% CI {s['ci'][0]:.2f}-{s['ci'][1]:.2f}")
    else:
        lines.append("no held-out accuracy claim")
    cost = results.get("evasion", {}).get("cost", {})
    minutes = cost.get("recall_crossing_minutes")
    if claim.get("tier") in ("A", "B") and results.get("evasion", {}).get("status") == "ok":
        lines.append("evasion cost:")
        lines.append(f"~{minutes:.0f} min random delay" if minutes is not None else "> 240 min random delay")
    return "\n".join(lines)


def _fig1(fr: Frames, results: dict[str, Any], out_dir: Path) -> list[Path]:
    fig = plt.figure(figsize=(10, 4.2))
    grid = fig.add_gridspec(3, 4)
    sel = select_window(fr)
    for row, cls in enumerate(CLASSES):
        ax = fig.add_subplot(grid[row, :3])
        pick = sel["picks"].get(cls)
        if pick is None:
            _note(ax, f"{cls.replace('_', ' ')}: no organisation-owned agent with 3+ headline episodes")
            continue
        acts = fr.actions[(fr.actions["agent_id"] == pick["agent_id"]) & (fr.actions["t"] > sel["start"]) & (fr.actions["t"] <= sel["end"])]
        hum = fr.venue[(fr.venue["repo_id"] == pick["repo_id"]) & (fr.venue["kind"] != "commit")
                       & (fr.venue["t"] > sel["start"]) & (fr.venue["t"] <= sel["end"])]
        ax.vlines([_dt(t) for t in acts["t"]], 0.35, 1.0, color=COLORS[cls], linewidth=1.4)
        ax.scatter([_dt(t) for t in hum["t"]], np.full(len(hum), 0.15), s=8, color=COLORS["human"])
        ax.set_ylim(0, 1.1)
        ax.set_yticks([])
        ax.set_ylabel(cls.replace("_", " "), rotation=0, ha="right", va="center", color=COLORS[cls], fontsize=9)
        ax.set_xlim(_dt(sel["start"]), _dt(sel["end"]))
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        if row < 2:
            ax.set_xticklabels([])
        ax.tick_params(axis="x", labelsize=8)
    side = fig.add_subplot(grid[:, 3])
    side.axis("off")
    side.text(0.02, 0.95, _headline_text(results), va="top", fontsize=9, family="sans-serif")
    side.text(0.02, 0.1, "ticks: agent outputs\ndots: human events", va="bottom", fontsize=8, color=COLORS["human"])
    fig.suptitle("Who is steering? Agent outputs by recorded trigger (pseudonymised agents)", fontsize=11)
    fig.tight_layout()
    paths = [out_dir / "fig1_timeline.png", out_dir / "fig1_timeline.svg"]
    fig.savefig(paths[0], dpi=200)
    fig.savefig(paths[1])
    plt.close(fig)
    return paths


def _fig2(results: dict[str, Any], out_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(7, 3.6))
    m = results.get("metrics", {}).get("first_output", {}).get("three_way", {})
    if m.get("status") == "ok":
        rows = list(m["rows"])
        pts = [m["rows"][r]["point"] for r in rows]
        lo = [p - m["rows"][r]["ci"][0] for p, r in zip(pts, rows)]
        hi = [m["rows"][r]["ci"][1] - p for p, r in zip(pts, rows)]
        ax.barh(range(len(rows)), pts, xerr=[lo, hi], color=COLORS["unattended"], alpha=0.85, capsize=3)
        ax.set_yticks(range(len(rows)), [ROW_LABELS.get(r, r) for r in rows], fontsize=8)
        ax.axvline(1 / 3, color=COLORS["human"], linestyle="--", linewidth=1)
        ax.invert_yaxis()
        ax.set_xlim(0, 1)
        ax.set_xlabel("three-way balanced accuracy (95% repo-bootstrap CI); dashed: chance")
    else:
        _note(ax, "three-way task: insufficient data")
    fig.tight_layout()
    path = out_dir / "fig2_ablation.png"
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def _fig3(results: dict[str, Any], out_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(6, 3.2))
    pts = [b for b in results.get("early_curve", []) if b.get("point") is not None]
    if pts:
        xs = range(len(pts))
        ax.plot(list(xs), [b["point"] for b in pts], marker="o", color=COLORS["unattended"])
        for i, b in zip(xs, pts):
            if b.get("ci"):
                ax.vlines(i, b["ci"][0], b["ci"][1], color=COLORS["unattended"], alpha=0.5)
        ax.set_xticks(list(xs), [f"j={b['j']}\nn={b['n']}" for b in pts], fontsize=8)
        ax.axhline(1 / 3, color=COLORS["human"], linestyle="--", linewidth=1)
        ax.set_ylim(0, 1)
        ax.set_ylabel("three-way balanced accuracy")
        ax.set_title("Early partial activity: the agent's j-th action", fontsize=10)
    else:
        _note(ax, "early-activity curve: insufficient data")
    fig.tight_layout()
    path = out_dir / "fig3_early_curve.png"
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def _fig4(results: dict[str, Any], out_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    ev = results.get("evasion", {})
    if ev.get("status") != "ok":
        ev = results.get("evasion_binary", {})
    if ev.get("status") == "ok":
        e1 = ev["e1"]
        xs = e1["D_minutes"]
        ax.plot(xs, e1["hgb_T"]["ba"], marker="o", color="#000000", label="HGB (T), all timing features")
        styles = {"reactivity": COLORS["operator"], "schedule": COLORS["unattended"], "diurnal": COLORS["third_party"]}
        for name, color in styles.items():
            ax.plot(xs, e1["groups"][name]["ba"], marker=".", color=color, label=f"{name} only")
        if ev.get("task", "three_way") != "three_way":
            ax.plot(xs, e1["hgb_T"]["recall_unattended"], marker="o", linestyle=":", color="#009E73",
                    label="HGB (T) recall, unattended")
        ax.axhline(ev["cost"]["chance"], color=COLORS["human"], linestyle="--", linewidth=1, label="chance")
        ax.set_xscale("symlog", linthresh=2)
        ax.set_xticks(xs, [str(x) for x in xs], fontsize=8)
        ax.set_xlim(-0.3, max(xs) * 1.1)
        ax.set_ylim(0, 1)
        ax.set_xlabel("E1: random delay up to D minutes added to every agent action")
        task = ev.get("task", "three_way")
        ax.set_ylabel("three-way balanced accuracy" if task == "three_way" else "unattended vs human\nbalanced accuracy")
        ax.legend(fontsize=7, frameon=False)
    else:
        _note(ax, "evasion curves: insufficient data")
    fig.tight_layout()
    path = out_dir / "fig4_evasion.png"
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def make_figures(fr: Frames, results: dict[str, Any], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "sans-serif", "svg.hashsalt": "steerprint", "svg.fonttype": "none"})
    paths = _fig1(fr, results, out_dir)
    paths += [_fig2(results, out_dir), _fig3(results, out_dir), _fig4(results, out_dir)]
    return paths
