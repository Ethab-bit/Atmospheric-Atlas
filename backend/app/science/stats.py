"""Reproducible statistical summaries for monthly climate series.

All functions take a pandas Series indexed by month-start Timestamps and return plain
Python structures. Methods are documented in SCIENTIFIC_LIMITATIONS.md; nothing here
invents a composite score.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats as sps

SEASONS = {"DJF": (12, 1, 2), "MAM": (3, 4, 5), "JJA": (6, 7, 8), "SON": (9, 10, 11)}
PERCENTILES = (10, 25, 50, 75, 90)

# Palmer (1965) PDSI categories. Thresholds are the standard published classes.
PDSI_CLASSES = [
    ("extreme_drought", -math.inf, -4.0),
    ("severe_drought", -4.0, -3.0),
    ("moderate_drought", -3.0, -2.0),
    ("mild_drought", -2.0, -1.0),
    ("near_normal", -1.0, 1.0),
    ("wet", 1.0, math.inf),
]


def _clean(v) -> float | None:
    if v is None:
        return None
    v = float(v)
    return None if math.isnan(v) else v


def coverage(series: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    expected = pd.date_range(start, end, freq="MS")
    present = series.reindex(expected).notna()
    missing = [d.strftime("%Y-%m") for d, ok in present.items() if not ok]
    return {"expected_months": len(expected), "available_months": int(present.sum()),
            "missing_months": missing[:120], "n_missing": len(missing),
            "fraction": (float(present.mean()) if len(expected) else 0.0)}


def annual_aggregate(series: pd.Series, how: str) -> pd.DataFrame:
    """Calendar-year aggregation. A year is 'complete' only if all 12 months are present.

    how: 'sum' (precipitation) or 'mean' (temperature). Incomplete years are reported but
    excluded from summary statistics.
    """
    s = series.dropna()
    g = s.groupby(s.index.year)
    agg = g.sum() if how == "sum" else g.mean()
    out = pd.DataFrame({"value": agg, "n_months": g.count()})
    out["complete"] = out["n_months"] == 12
    return out


def distribution(values: pd.Series | np.ndarray) -> dict:
    v = pd.Series(values, dtype=float).dropna()
    if len(v) == 0:
        return {"n": 0}
    out = {"n": int(len(v)), "mean": float(v.mean()), "min": float(v.min()), "max": float(v.max()),
           "std": float(v.std(ddof=1)) if len(v) > 1 else None}
    out["cv"] = (out["std"] / out["mean"]) if out["std"] is not None and out["mean"] not in (0, 0.0) else None
    for p in PERCENTILES:
        out[f"p{p}"] = float(np.percentile(v, p))
    return out


def linear_trend(annual: pd.Series, period: str = "calendar years") -> dict | None:
    """OLS trend of an annual series, per decade. Requires >= 10 complete years.

    Caveat (documented): no correction for serial autocorrelation; p-values are indicative.
    """
    a = annual.dropna()
    if len(a) < 10:
        return None
    res = sps.linregress(a.index.astype(float), a.values.astype(float))
    return {"slope_per_decade": float(res.slope * 10), "p_value": float(res.pvalue),
            "r_squared": float(res.rvalue ** 2), "n_years": int(len(a)),
            "method": f"Ordinary least squares on complete {period} (scipy.stats.linregress); no autocorrelation correction"}


def monthly_climatology(series: pd.Series) -> list[dict]:
    s = series.dropna()
    out = []
    for m in range(1, 13):
        v = s[s.index.month == m]
        d = distribution(v)
        d["month"] = m
        out.append(d)
    return out


def seasonal_totals(series: pd.Series) -> dict:
    """Meteorological seasons. December is assigned to the following year's DJF.

    Returns mean seasonal total per season and share of the mean annual total, using only
    seasons with all 3 months present.
    """
    s = series.dropna()
    df = pd.DataFrame({"v": s})
    df["month"] = df.index.month
    df["season_year"] = df.index.year + (df["month"] == 12).astype(int)
    result = {}
    for name, months in SEASONS.items():
        sub = df[df["month"].isin(months)].groupby("season_year")["v"].agg(["sum", "count"])
        complete = sub[sub["count"] == 3]["sum"]
        result[name] = {"mean_total": float(complete.mean()) if len(complete) else None,
                        "n_seasons": int(len(complete))}
    total = sum(v["mean_total"] for v in result.values() if v["mean_total"] is not None)
    for v in result.values():
        v["share"] = (v["mean_total"] / total) if (v["mean_total"] is not None and total) else None
    return result


def pdsi_frequency(pdsi: pd.Series) -> dict:
    p = pdsi.dropna()
    n = len(p)
    if n == 0:
        return {"n_months": 0}
    classes = {}
    for name, lo, hi in PDSI_CLASSES:
        classes[name] = float(((p > lo) & (p <= hi)).mean()) if hi != math.inf else float((p > lo).mean())
    # Episodes: consecutive months with PDSI <= -3 (severe or worse).
    severe = (p <= -3.0).astype(int)
    episodes, run, start = [], 0, None
    for ts, flag in severe.items():
        if flag:
            run += 1
            start = start or ts
        elif run:
            episodes.append({"start": start.strftime("%Y-%m"), "months": run})
            run, start = 0, None
    if run:
        episodes.append({"start": start.strftime("%Y-%m"), "months": run})
    return {"n_months": n,
            "fraction_moderate_or_worse": float((p <= -2.0).mean()),
            "fraction_severe_or_worse": float((p <= -3.0).mean()),
            "classes": classes, "severe_episodes": episodes,
            "method": "Share of months by Palmer (1965) PDSI class; severe = PDSI <= -3.0"}
