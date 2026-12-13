"""Balanced accuracy, repo-cluster bootstrap and summaries (spec 5.4)."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import f1_score


def balanced_accuracy(y_true, y_pred) -> float:
    y_true = np.asarray(y_true, dtype=object)
    y_pred = np.asarray(y_pred, dtype=object)
    recalls = [float(np.mean(y_pred[y_true == c] == c)) for c in np.unique(y_true)]
    return float(np.mean(recalls)) if recalls else float("nan")


def cluster_bootstrap(y_true, y_pred, groups, n_boot: int = 1000, seed: int = 0) -> tuple[float, float]:
    y_true = np.asarray(y_true, dtype=object)
    y_pred = np.asarray(y_pred, dtype=object)
    groups = np.asarray(groups, dtype=object)
    uniq = np.unique(groups)
    members = [np.flatnonzero(groups == g) for g in uniq]
    rng = np.random.default_rng(seed)
    stats = np.empty(n_boot)
    for b in range(n_boot):
        pick = rng.integers(0, len(uniq), len(uniq))
        idx = np.concatenate([members[i] for i in pick])
        stats[b] = balanced_accuracy(y_true[idx], y_pred[idx])
    return (float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5)))


def summarize(y_true, proba: np.ndarray, classes: np.ndarray, groups, n_boot: int = 1000, seed: int = 0) -> dict[str, Any]:
    y_true = np.asarray(y_true, dtype=object)
    classes = np.asarray(classes, dtype=object)
    pred = classes[np.argmax(proba, axis=1)]
    onehot = (y_true[:, None] == classes[None, :]).astype(float)
    lo, hi = cluster_bootstrap(y_true, pred, groups, n_boot, seed)
    return {
        "point": balanced_accuracy(y_true, pred),
        "ci": [lo, hi],
        "macro_f1": float(f1_score(y_true, pred, labels=list(classes), average="macro", zero_division=0)),
        "brier": float(np.mean(np.sum((proba - onehot) ** 2, axis=1))),
        "recall": {str(c): (float(np.mean(pred[y_true == c] == c)) if np.any(y_true == c) else None) for c in classes},
        "n_episodes": int(len(y_true)),
        "n_repos": int(len(np.unique(np.asarray(groups, dtype=object)))),
        "chance": 1.0 / len(classes),
    }
