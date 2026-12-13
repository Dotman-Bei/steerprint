"""23:00 separability check (spec 3.7 part 2): can timing tell operator from third party yet?"""

from __future__ import annotations

from typing import Any

from steerprint.analysis.evaluate import basis_times, eval_set, evaluate_task, task_frame
from steerprint.analysis.features import build_features
from steerprint.analysis.load import frames
from steerprint.analysis.tiers import class_counts


def separability(records: dict[str, list[dict]], n_boot: int = 200) -> dict[str, Any]:
    fr = frames(records)
    df = eval_set(fr, "first_output")
    sub, y = task_frame(df, "operator_vs_third_party")
    feat = build_features(fr, basis_times(fr, "first_output"), list(sub["id"]))
    res, _ = evaluate_task(feat, sub, y, ("gap_threshold", "hgb_T"), n_boot)
    return {"counts": class_counts(df), "operator_vs_third_party": res}
