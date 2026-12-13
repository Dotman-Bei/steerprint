import math

import numpy as np
import pandas as pd
import pytest

from steerprint.analysis.metrics import balanced_accuracy, cluster_bootstrap, summarize
from steerprint.analysis.models import ROW_FEATURES, ROWS, aligned_proba, fit_predict, make_model
from steerprint.analysis.tiers import claim_tier, class_counts

CLS3 = np.array(["operator", "third_party", "unattended"], dtype=object)


def frame(gaps, roles=None):
    n = len(gaps)
    data = {c: np.zeros(n) for c in set(sum(ROW_FEATURES.values(), []))}
    data["gap_prev_human"] = np.asarray(gaps, dtype=float)
    data["prev_role_operator"] = np.asarray(roles if roles is not None else [np.nan] * n, dtype=float)
    return pd.DataFrame(data)


def test_rows_order_and_majority():
    assert ROWS == ("majority", "gap_threshold", "lr_T", "hgb_T", "hgb_TS", "hgb_TSC", "role_lookup", "hgb_TSCR")
    y = np.array(["unattended"] * 5 + ["operator"] * 3 + ["third_party"] * 2, dtype=object)
    p = fit_predict("majority", frame(range(10)), y, frame(range(4)), CLS3)
    assert (p.argmax(axis=1) == 2).all()
    assert balanced_accuracy(y, np.array(["unattended"] * 10, dtype=object)) == pytest.approx(1 / 3)


def test_gap_threshold_and_role_lookup():
    gaps = [math.log1p(g) for g in (30, 40, 50, 60, 70, 9000, 12000, 15000, 20000, 30000)]
    y = np.array(["human"] * 5 + ["unattended"] * 5, dtype=object)
    classes = np.array(["human", "unattended"], dtype=object)
    p = fit_predict("gap_threshold", frame(gaps), y, frame(gaps), classes)
    assert balanced_accuracy(y, classes[p.argmax(axis=1)]) == 1.0
    X = frame([math.log1p(5000), math.log1p(60), math.log1p(60)], roles=[np.nan, 1.0, 0.0])
    p3 = aligned_proba(make_model("role_lookup").fit(X, np.array(["operator", "third_party", "unattended"], dtype=object)), X, CLS3)
    assert list(CLS3[p3.argmax(axis=1)]) == ["unattended", "operator", "third_party"]
    y2 = np.array(["operator", "third_party"], dtype=object)
    p2 = aligned_proba(make_model("role_lookup").fit(X.iloc[1:], y2), X.iloc[1:], y2)
    assert list(y2[p2.argmax(axis=1)]) == ["operator", "third_party"]


def test_hgb_and_lr_learn_separable_data_and_align_classes():
    rng = np.random.default_rng(0)
    gaps = np.concatenate([rng.normal(4, 0.3, 40), rng.normal(10, 0.3, 40)])
    y = np.array(["operator"] * 40 + ["unattended"] * 40, dtype=object)
    for row in ("lr_T", "hgb_T"):
        p = fit_predict(row, frame(gaps), y, frame(gaps), CLS3)
        assert p.shape == (80, 3) and np.allclose(p[:, 1], 0.0)
        assert balanced_accuracy(y, CLS3[p.argmax(axis=1)]) > 0.95
    one = fit_predict("hgb_T", frame(gaps[:5]), np.array(["operator"] * 5, dtype=object), frame(gaps[:2]), CLS3)
    assert (one.argmax(axis=1) == 0).all()


def test_bootstrap_and_summary():
    y = np.array(["a", "a", "b", "b"] * 10, dtype=object)
    pred = np.array(["a", "b", "b", "b"] * 10, dtype=object)
    groups = np.repeat(np.arange(10), 4)
    lo, hi = cluster_bootstrap(y, pred, groups, n_boot=200, seed=0)
    assert lo == hi == pytest.approx(0.75)
    classes = np.array(["a", "b"], dtype=object)
    proba = np.where((pred == "a")[:, None], [[1.0, 0.0]], [[0.0, 1.0]])
    s = summarize(y, proba, classes, groups, n_boot=50)
    assert s["point"] == pytest.approx(0.75) and s["recall"] == {"a": 0.5, "b": 1.0}
    assert s["brier"] == pytest.approx(0.5) and s["n_episodes"] == 40 and s["n_repos"] == 10 and s["chance"] == 0.5


def test_claim_tiers():
    def counts(u, o, t, h=None):
        c = {"unattended": u, "operator": o, "third_party": t}
        c["human"] = h or {"episodes": o["episodes"] + t["episodes"], "repos": o["repos"] + t["repos"]}
        return c

    big, small = {"episodes": 200, "repos": 30}, {"episodes": 60, "repos": 12}
    assert claim_tier(counts(big, big, big), 0.61)["tier"] == "A"
    assert claim_tier(counts(big, big, big), 0.49)["tier"] == "B"
    assert claim_tier(counts(big, big, big), None)["tier"] == "B"
    c = claim_tier(counts(big, big, small), 0.7)
    assert c["tier"] == "C" and c["headline_task"] == "unattended_vs_human"
    assert c["headline"] == "Unattended vs human-triggered runs; operator vs third party is described only, with no accuracy claim"
    assert claim_tier(counts(small, big, big), 0.7)["tier"] == "D"
    df = pd.DataFrame({"steering_mode": ["unattended", "operator", "operator", "third_party"], "repo_id": ["r1", "r2", "r2", "r3"]})
    cc = class_counts(df)
    assert cc["operator"] == {"episodes": 2, "repos": 1} and cc["human"] == {"episodes": 3, "repos": 2}
