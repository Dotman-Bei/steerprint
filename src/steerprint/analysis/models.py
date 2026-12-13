"""The eight fixed rows of the results table (spec 5.3). No tuning on test folds."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from steerprint.analysis.features import C_FEATURES, R_FEATURES, S_FEATURES, T_FEATURES
from steerprint.analysis.metrics import balanced_accuracy

ROWS = ("majority", "gap_threshold", "lr_T", "hgb_T", "hgb_TS", "hgb_TSC", "role_lookup", "hgb_TSCR")
ROW_FEATURES: dict[str, list[str]] = {
    "majority": ["gap_prev_human"],
    "gap_threshold": ["gap_prev_human"],
    "lr_T": T_FEATURES,
    "hgb_T": T_FEATURES,
    "hgb_TS": T_FEATURES + S_FEATURES,
    "hgb_TSC": T_FEATURES + S_FEATURES + C_FEATURES,
    "role_lookup": ["gap_prev_human", "prev_role_operator"],
    "hgb_TSCR": T_FEATURES + S_FEATURES + C_FEATURES + R_FEATURES,
}
ROLE_GAP = math.log1p(600)


def _onehot(pred, classes) -> np.ndarray:
    index = {str(c): i for i, c in enumerate(classes)}
    out = np.zeros((len(pred), len(classes)))
    for r, p in enumerate(pred):
        if str(p) in index:
            out[r, index[str(p)]] = 1.0
    return out


class Majority:
    def fit(self, X: pd.DataFrame, y) -> Majority:
        vals, counts = np.unique(np.asarray(y, dtype=object), return_counts=True)
        self.classes_ = vals
        self.mode_ = vals[int(np.argmax(counts))]
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        return _onehot([self.mode_] * len(X), self.classes_)


class GapThreshold:
    def fit(self, X: pd.DataFrame, y) -> GapThreshold:
        g = X["gap_prev_human"].to_numpy(dtype=float)
        y = np.asarray(y, dtype=object)
        self.classes_ = np.unique(y)
        self.tau_ = 0.0
        if len(self.classes_) < 2:
            self.near_ = self.far_ = self.classes_[0]
            return self
        if "unattended" in set(self.classes_):
            others = [c for c in self.classes_ if c != "unattended"]
            counts = {c: int(np.sum(y == c)) for c in others}
            self.near_ = max(others, key=lambda c: (counts[c], -others.index(c)))
            self.far_ = "unattended"
        else:
            med = {c: float(np.median(g[y == c])) for c in self.classes_}
            ordered = sorted(self.classes_, key=lambda c: (med[c], str(c)))
            self.near_, self.far_ = ordered[0], ordered[-1]
        best = -1.0
        for tau in np.percentile(g, np.arange(5, 100, 5)):
            score = balanced_accuracy(y, np.where(g < tau, self.near_, self.far_))
            if score > best:
                best, self.tau_ = score, float(tau)
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        g = X["gap_prev_human"].to_numpy(dtype=float)
        return _onehot(np.where(g < self.tau_, self.near_, self.far_), self.classes_)


class RoleLookup:
    def fit(self, X: pd.DataFrame, y) -> RoleLookup:
        self.classes_ = np.unique(np.asarray(y, dtype=object))
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        classes = set(self.classes_)
        gap = X["gap_prev_human"].to_numpy(dtype=float)
        op = X["prev_role_operator"].to_numpy(dtype=float) == 1.0
        human = np.full(len(X), "human", dtype=object) if "human" in classes else np.where(op, "operator", "third_party").astype(object)
        pred = np.where(gap > ROLE_GAP, "unattended", human) if "unattended" in classes else human
        return _onehot(pred, self.classes_)


def make_hgb() -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(
        max_iter=200, learning_rate=0.1, max_leaf_nodes=15, l2_regularization=1.0,
        class_weight="balanced", random_state=0,
    )


def make_model(row: str):
    if row == "majority":
        return Majority()
    if row == "gap_threshold":
        return GapThreshold()
    if row == "role_lookup":
        return RoleLookup()
    if row == "lr_T":
        return make_pipeline(
            SimpleImputer(strategy="median", keep_empty_features=True),
            StandardScaler(),
            LogisticRegression(class_weight="balanced", max_iter=2000),
        )
    if row.startswith("hgb_"):
        return make_hgb()
    raise ValueError(f"unknown row: {row}")


def aligned_proba(model, X: pd.DataFrame, classes: np.ndarray) -> np.ndarray:
    p = model.predict_proba(X)
    index = {str(c): i for i, c in enumerate(classes)}
    out = np.zeros((len(X), len(classes)))
    for j, c in enumerate(model.classes_):
        if str(c) in index:
            out[:, index[str(c)]] = p[:, j]
    return out


def fit_predict(row: str, X_train: pd.DataFrame, y_train: np.ndarray, X_test: pd.DataFrame, classes: np.ndarray) -> np.ndarray:
    cols = ROW_FEATURES[row]
    y_train = np.asarray(y_train, dtype=object)
    model = Majority() if len(np.unique(y_train)) < 2 else make_model(row)
    model.fit(X_train[cols], y_train)
    return aligned_proba(model, X_test[cols], classes)
