"""
Reusable data parsing utilities for API responses and DataFrames.
"""

from typing import Any

import pandas as pd


def safe_float(value: Any, default: float = 0.0, min_val: float | None = None, max_val: float | None = None) -> float:
    """Parse a value to float; return default on failure. Optionally clamp to [min_val, max_val]."""
    if value is None:
        return default
    try:
        f = float(value)
    except (TypeError, ValueError):
        return default
    if min_val is not None and f < min_val:
        f = min_val
    if max_val is not None and f > max_val:
        f = max_val
    return f


def safe_int(value: Any, default: int = 0) -> int:
    """Parse a value to int; return default on failure."""
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def coerce_numeric_series(df: pd.DataFrame, columns: list[str], errors: str = "coerce") -> pd.DataFrame:
    """Coerce listed columns to numeric; invalid values become NaN. Returns a copy if any column exists."""
    out = df
    for col in columns:
        if col in out.columns:
            if out is df:
                out = df.copy()
            out[col] = pd.to_numeric(out[col], errors=errors)
    return out
