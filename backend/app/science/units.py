"""Unit conversions. Canonical internal units are SI-style: mm, degC, m, m/s, hPa.

Conversion factors are exact definitions (1 in = 25.4 mm; degF = degC * 9/5 + 32).
"""
from __future__ import annotations

import numpy as np

MM_PER_INCH = 25.4

CANONICAL_UNITS = {"precipitation": "mm", "snowfall": "mm", "temperature": "degC",
                   "index": "dimensionless"}
IMPERIAL_UNITS = {"precipitation": "in", "snowfall": "in", "temperature": "degF",
                  "index": "dimensionless"}


def inches_to_mm(x):
    return np.asarray(x, dtype=float) * MM_PER_INCH if not np.isscalar(x) else float(x) * MM_PER_INCH


def mm_to_inches(x):
    return np.asarray(x, dtype=float) / MM_PER_INCH if not np.isscalar(x) else float(x) / MM_PER_INCH


def f_to_c(x):
    return (np.asarray(x, dtype=float) - 32.0) * 5.0 / 9.0 if not np.isscalar(x) else (float(x) - 32.0) * 5.0 / 9.0


def c_to_f(x):
    return np.asarray(x, dtype=float) * 9.0 / 5.0 + 32.0 if not np.isscalar(x) else float(x) * 9.0 / 5.0 + 32.0


def f_delta_to_c(x):
    """Convert a temperature *difference* (e.g. a trend per decade) from degF to degC."""
    return float(x) * 5.0 / 9.0


def to_display(value, quantity: str, system: str):
    """Convert a canonical value to the requested display unit system ('metric' | 'imperial')."""
    if value is None or system == "metric" or quantity == "index":
        return value
    if quantity in ("precipitation", "snowfall"):
        return mm_to_inches(value)
    if quantity == "temperature":
        return c_to_f(value)
    raise ValueError(f"unknown quantity {quantity}")


def to_display_delta(value, quantity: str, system: str):
    if value is None or system == "metric" or quantity == "index":
        return value
    if quantity in ("precipitation", "snowfall"):
        return mm_to_inches(value)
    if quantity == "temperature":
        return float(value) * 9.0 / 5.0
    raise ValueError(f"unknown quantity {quantity}")


def unit_label(quantity: str, system: str) -> str:
    return (IMPERIAL_UNITS if system == "imperial" else CANONICAL_UNITS)[quantity]


def json_safe(obj):
    """Recursively replace NaN/inf with None and numpy scalars with Python types.

    Missing values must reach clients as ``null``, never as a filled number.
    """
    import math

    import numpy as np

    if isinstance(obj, dict):
        return {k: json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    if isinstance(obj, np.generic):
        obj = obj.item()
    if isinstance(obj, float):
        if not math.isfinite(obj):
            return None
        return float(f"{obj:.6g}")  # strip float noise (3.4000000000000004); 6 s.f. exceeds source precision
    return obj
