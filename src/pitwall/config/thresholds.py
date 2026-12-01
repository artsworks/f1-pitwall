"""Numeric threshold lookup shared by the model, strategy and learning modules."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any


def threshold(th: Mapping[str, object], name: str, default: float) -> float:
    v = th.get(name, default)
    return float(v) if isinstance(v, int | float) else default


def finite_number(value: object) -> float | None:
    """Return a finite float for an int or float value, else None. Bools are not numbers."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        result = float(value)
    except (OverflowError, ValueError):
        return None
    return result if math.isfinite(result) else None


def thermal_window(thresholds: Mapping[str, Any], compound: int) -> tuple[float, float]:
    cold_map = thresholds.get("tyre_inner_cold_by_compound_c", {})
    hot_map = thresholds.get("tyre_inner_hot_by_compound_c", {})
    cold = cold_map.get(compound, thresholds.get("tyre_inner_cold_c", 80.0))
    hot = hot_map.get(compound, thresholds.get("tyre_inner_hot_c", 110.0))
    return widen_window(
        float(cold),
        float(hot),
        float(thresholds.get("tyre_window_min_width_c", 15.0)),
    )


def widen_window(cold: float, hot: float, min_width: float) -> tuple[float, float]:
    if hot - cold < min_width:
        centre = (cold + hot) / 2
        half_width = min_width / 2
        return centre - half_width, centre + half_width
    return cold, hot


def pressure_window(thresholds: Mapping[str, Any], compound: int) -> tuple[float, float]:
    cold_map = thresholds.get("tyre_inner_cold_by_compound_c", {})
    if compound not in cold_map:
        return (
            float(thresholds.get("pressure_window_low_c", 88.0)),
            float(thresholds.get("pressure_window_high_c", 102.0)),
        )
    inset = float(thresholds.get("pressure_window_inset_c", 5.0))
    cold, hot = thermal_window(thresholds, compound)
    inset = min(inset, max(0.0, (hot - cold) / 4))
    return cold + inset, hot - inset
