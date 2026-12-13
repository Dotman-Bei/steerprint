"""UK probability yardstick words (spec 6.6). Used for every confidence the project reports."""

from __future__ import annotations

import math

BANDS: tuple[tuple[float, str], ...] = (
    (0.075, "remote chance"),
    (0.225, "highly unlikely"),
    (0.375, "unlikely"),
    (0.525, "realistic possibility"),
    (0.775, "likely"),
    (0.925, "highly likely"),
)


def words(p: float) -> str:
    """Map a probability in [0, 1] to its yardstick words; the top band is closed at 1."""
    if p is None or math.isnan(p) or p < 0.0 or p > 1.0:
        raise ValueError(f"probability out of range: {p!r}")
    for upper, label in BANDS:
        if p < upper:
            return label
    return "almost certain"
