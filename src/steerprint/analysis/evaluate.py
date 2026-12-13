"""Evaluation sets, out-of-fold results, early curve, LOPO and sensitivity (spec 5.1, 5.4, 5.6)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from steerprint.analysis.features import build_features, venue_index
from steerprint.analysis.load import Frames
from steerprint.analysis.metrics import balanced_accuracy, cluster_bootstrap, summarize
from steerprint.analysis.models import ROWS, fit_predict
from steerprint.analysis.tiers import claim_tier, class_counts
from steerprint.config import CAP_PER_AGENT_CLASS, HEADLINE_CLASSES

TASKS = ("three_way", "unattended_vs_human", "operator_vs_third_party", "matched_issue_comment")
BASES = ("first_output", "run_start")
N_SPLITS = 5
EARLY_BUCKETS = (("1", 1, 1), ("2", 2, 2), ("3", 3, 3), ("5", 5, 5), ("10", 10, 10), ("20+", 20, math.inf))
TIME_COLUMN = {"first_output": "t_first", "run_start": "t_runstart"}


def basis_times(fr: Frames, basis: str) -> pd.Series:
    ep = fr.episodes
    return pd.Series(ep[TIME_COLUMN[basis]].to_numpy(dtype=float), index=ep["id"].to_numpy()).dropna()


def cap(df: pd.DataFrame, per: int = CAP_PER_AGENT_CLASS) -> pd.DataFrame:
    ordered = df.sort_values("id")
    return ordered.groupby(["agent_id", "steering_mode"], sort=False).head(per).sort_values("id").reset_index(drop=True)


def eval_set(fr: Frames, basis: str) -> pd.DataFrame:
    ep = fr.episodes
    flag = ep["in_headline"] if basis == "first_output" else ep["in_runstart"]
    keep = flag & ep[TIME_COLUMN[basis]].notna() & ep["steering_mode"].isin(HEADLINE_CLASSES)
    return cap(ep[keep])


def contributor_set(fr: Frames) -> pd.DataFrame:
    ep = fr.episodes
    extra = (
        ep["contributor"] & (ep["steering_mode"] == "third_party") & ep["t_first"].notna()
        & ~ep["link_ambiguous"] & ~ep["venue_truncated"] & ep["exclusion_reason"].isna()
    )
    keep = (ep["in_headline"] & ep["t_first"].notna() & ep["steering_mode"].isin(HEADLINE_CLASSES)) | extra
    return cap(ep[keep])


def task_frame(df: pd.DataFrame, task: str) -> tuple[pd.DataFrame, np.ndarray]:
    if task == "three_way":
        sub = df
        y = sub["steering_mode"].to_numpy(dtype=object)
    elif task == "unattended_vs_human":
        sub = df
        y = np.where(sub["steering_mode"] == "unattended", "unattended", "human").astype(object)
    elif task == "operator_vs_third_party":
        sub = df[df["steering_mode"].isin(["operator", "third_party"])]
        y = sub["steering_mode"].to_numpy(dtype=object)
    elif task == "matched_issue_comment":
        sub = df[df["steering_mode"].isin(["operator", "third_party"]) & (df["trigger_event"] == "issue_comment")]
        y = sub["steering_mode"].to_numpy(dtype=object)
    else:
        raise ValueError(f"unknown task: {task}")
    return sub.reset_index(drop=True), np.asarray(y, dtype=object)


def feasible(y: np.ndarray, groups: np.ndarray) -> bool:
    y = np.asarray(y, dtype=object)
    groups = np.asarray(groups, dtype=object)
    classes = np.unique(y)
    if len(classes) < 2 or len(np.unique(groups)) < N_SPLITS:
        return False
    return all(np.sum(y == c) >= 10 and len(np.unique(groups[y == c])) >= 2 for c in classes)


def folds(y: np.ndarray, groups: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    splitter = StratifiedGroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=0)
    return list(splitter.split(np.zeros(len(y)), np.asarray(y, dtype=object), np.asarray(groups, dtype=object)))


def evaluate_task(feat: pd.DataFrame, sub: pd.DataFrame, y: np.ndarray, rows, n_boot: int) -> tuple[dict, dict[str, np.ndarray]]:
    groups = sub["repo_id"].to_numpy(dtype=object)
    if not feasible(y, groups):
        return {"status": "insufficient", "n_episodes": int(len(y)), "n_repos": int(len(np.unique(groups)))}, {}
    classes = np.unique(y)
    X = feat.loc[sub["id"].to_numpy()].reset_index(drop=True)
    fold_list = folds(y, groups)
    res: dict[str, Any] = {"status": "ok", "classes": [str(c) for c in classes], "rows": {}}
    oof: dict[str, np.ndarray] = {}
    for row in rows:
        proba = np.zeros((len(y), len(classes)))
        for tr, te in fold_list:
            proba[te] = fit_predict(row, X.iloc[tr], y[tr], X.iloc[te], classes)
        oof[row] = proba
        res["rows"][row] = summarize(y, proba, classes, groups, n_boot)
    return res, oof


def _early_curve(feat: pd.DataFrame, sub: pd.DataFrame, y: np.ndarray, proba: np.ndarray | None, n_boot: int) -> list[dict]:
    out: list[dict] = []
    if proba is None:
        return [{"j": label, "n": 0, "point": None, "ci": None} for label, _, _ in EARLY_BUCKETS]
    classes = np.unique(y)
    pred = classes[np.argmax(proba, axis=1)]
    pos = feat.loc[sub["id"].to_numpy(), "position"].to_numpy(dtype=float)
    groups = sub["repo_id"].to_numpy(dtype=object)
    for label, lo, hi in EARLY_BUCKETS:
        m = (pos >= lo) & (pos <= hi)
        n = int(m.sum())
        point = balanced_accuracy(y[m], pred[m]) if n else None
        ci = list(cluster_bootstrap(y[m], pred[m], groups[m], n_boot)) if n >= 30 else None
        out.append({"j": label, "n": n, "point": point, "ci": ci})
    return out


def _lopo(feat: pd.DataFrame, df: pd.DataFrame, n_boot: int) -> dict[str, Any]:
    sub, y = task_frame(df, "three_way")
    X = feat.loc[sub["id"].to_numpy()].reset_index(drop=True)
    classes = np.unique(y)
    groups = sub["repo_id"].to_numpy(dtype=object)
    out: dict[str, Any] = {}
    for product in sorted(str(p) for p in sub["product"].dropna().unique()):
        te = (sub["product"] == product).to_numpy()
        counts = pd.Series(y[te]).value_counts()
        if int((counts >= 20).sum()) < 2 or len(np.unique(y[~te])) < 2:
            out[product] = {"status": "insufficient", "n_episodes": int(te.sum())}
            continue
        proba = fit_predict("hgb_T", X[~te], y[~te], X[te], classes)
        out[product] = {"status": "ok", **summarize(y[te], proba, classes, groups[te], n_boot)}
    return out


def run_evaluation(fr: Frames, n_boot: int = 1000, venue: dict | None = None) -> dict[str, Any]:
    venue = venue_index(fr.venue) if venue is None else venue
    metrics: dict[str, dict[str, Any]] = {}
    keep: dict[str, Any] = {}
    for basis in BASES:
        df = eval_set(fr, basis)
        feat = build_features(fr, basis_times(fr, basis), list(df["id"]), venue)
        metrics[basis] = {}
        for task in TASKS:
            sub, y = task_frame(df, task)
            res, oof = evaluate_task(feat, sub, y, ROWS, n_boot)
            metrics[basis][task] = res
            if basis == "first_output":
                keep[task] = (sub, y, oof)
        if basis == "first_output":
            keep["df"], keep["feat"] = df, feat
    sub, y, oof = keep["three_way"]
    early = _early_curve(keep["feat"], sub, y, oof.get("hgb_T"), n_boot)
    lopo = _lopo(keep["feat"], keep["df"], n_boot)

    sensitivity: dict[str, Any] = {"contributor": {}, "basis_switch": {}, "platform_log_upper_bound": "metrics.json: run_start"}
    cset = contributor_set(fr)
    cfeat = build_features(fr, basis_times(fr, "first_output"), list(cset["id"]), venue)
    head = keep["df"]
    sfeat = build_features(fr, basis_times(fr, "run_start"), list(head["id"]), venue)
    for task in ("three_way", "operator_vs_third_party"):
        csub, cy = task_frame(cset, task)
        sensitivity["contributor"][task] = evaluate_task(cfeat, csub, cy, ("gap_threshold", "hgb_T"), n_boot)[0]
        hsub, hy = task_frame(head, task)
        sensitivity["basis_switch"][task] = evaluate_task(sfeat, hsub, hy, ("hgb_T",), n_boot)[0]

    op = metrics["first_output"]["operator_vs_third_party"]
    ci_low = op["rows"]["hgb_T"]["ci"][0] if op["status"] == "ok" else None
    claim = claim_tier(class_counts(head), ci_low)
    claim["counts_run_start"] = class_counts(eval_set(fr, "run_start"))
    return {"metrics": metrics, "early_curve": early, "lopo": lopo, "sensitivity": sensitivity, "claim": claim}
