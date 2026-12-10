"""Hydrology helpers: water years, snowpack metrics, runoff volumes, target/control statistics.

Pure functions (no I/O). Methods are documented in SCIENTIFIC_LIMITATIONS.md.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats as sps

# 1 cubic foot per second flowing for one day = 86,400 ft^3 = 1.98347 acre-feet (1 acre-ft = 43,560 ft^3).
ACRE_FT_PER_CFS_DAY = 86400.0 / 43560.0
M3_PER_FT3 = 0.028316846592


def water_year(ts: pd.DatetimeIndex | pd.Timestamp):
    """US water year: Oct 1 of year Y-1 to Sep 30 of year Y is water year Y."""
    if isinstance(ts, pd.Timestamp):
        return ts.year + (1 if ts.month >= 10 else 0)
    return ts.year + (ts.month >= 10).astype(int)


def day_of_water_year(ts: pd.DatetimeIndex) -> np.ndarray:
    """Days since Oct 1 of the water year (Oct 1 = 0). Leap-year Feb 29 shifts later days by one."""
    wy = water_year(ts)
    start = pd.to_datetime([f"{y - 1}-10-01" for y in wy])
    return (ts - start).days.values


def daily_completeness(s: pd.Series, wy: int) -> float:
    days = pd.date_range(f"{wy - 1}-10-01", f"{wy}-09-30", freq="D")
    return float(s.reindex(days).notna().mean())


def swe_metrics(swe: pd.Series, min_coverage: float = 0.9) -> pd.DataFrame:
    """Per water year: peak SWE, peak date, April 1 SWE, melt-out date (first zero after peak).

    Water years with < `min_coverage` daily values are flagged incomplete; their metrics are still
    returned but `complete` is False and they should be excluded from statistics.
    """
    s = swe.dropna().sort_index()
    if s.empty:
        return pd.DataFrame(columns=["peak", "peak_date", "apr1", "meltout_date", "coverage", "complete"])
    rows = []
    for wy, g in s.groupby(water_year(s.index)):
        cov = daily_completeness(s, int(wy))
        peak_date = g.idxmax()
        apr1 = g.get(pd.Timestamp(f"{wy}-04-01"))
        after = g[g.index > peak_date]
        zero = after[after <= 0]
        rows.append({"water_year": int(wy), "peak": float(g.max()), "peak_date": peak_date.strftime("%Y-%m-%d"),
                     "apr1": None if apr1 is None or pd.isna(apr1) else float(apr1),
                     "meltout_date": zero.index[0].strftime("%Y-%m-%d") if len(zero) else None,
                     "coverage": cov, "complete": cov >= min_coverage})
    return pd.DataFrame(rows).set_index("water_year")


def percent_of(value: float | None, reference: float | None) -> float | None:
    if value is None or reference is None or reference <= 0 or math.isnan(value) or math.isnan(reference):
        return None
    return 100.0 * value / reference


def basin_index(values: dict[str, float | None], medians: dict[str, float | None]) -> dict:
    """NRCS-style basin index: sum of current values / sum of medians over sites that have both."""
    sites = [k for k in values if values.get(k) is not None and medians.get(k) not in (None, 0)]
    if not sites:
        return {"percent_of_median": None, "n_sites": 0}
    num = sum(values[k] for k in sites)
    den = sum(medians[k] for k in sites)
    return {"percent_of_median": 100.0 * num / den if den > 0 else None, "n_sites": len(sites)}


def water_year_runoff(q_cfs: pd.Series, min_coverage: float = 0.95) -> pd.DataFrame:
    """Water-year runoff volume (acre-ft) from daily mean discharge (cfs).

    A year is complete only if >= `min_coverage` of days have values; missing days are NOT filled,
    so incomplete-year volumes are underestimates and are excluded from statistics.
    """
    s = q_cfs.dropna().sort_index()
    rows = []
    for wy, g in s.groupby(water_year(s.index)):
        cov = daily_completeness(s, int(wy))
        rows.append({"water_year": int(wy), "volume_af": float(g.sum() * ACRE_FT_PER_CFS_DAY),
                     "mean_cfs": float(g.mean()), "peak_cfs": float(g.max()), "peak_date": g.idxmax().strftime("%Y-%m-%d"),
                     "coverage": cov, "complete": cov >= min_coverage})
    return pd.DataFrame(rows).set_index("water_year") if rows else pd.DataFrame()


def monthly_mean_flow(q_cfs: pd.Series, min_days: int = 25) -> pd.Series:
    s = q_cfs.dropna()
    g = s.groupby(pd.Grouper(freq="MS"))
    m = g.mean()
    return m[g.count() >= min_days]


def seasonal_total(monthly: pd.Series, months: list[int], how: str = "sum") -> pd.Series:
    """Aggregate monthly values over a season spanning the water year (e.g. Nov-Mar), keyed by water year.

    Only seasons with every listed month present are returned.
    """
    s = monthly.dropna()
    s = s[s.index.month.isin(months)]
    if s.empty:
        return pd.Series(dtype=float)
    g = s.groupby(water_year(s.index))
    agg = g.sum() if how == "sum" else g.mean()
    return agg[g.count() == len(months)]


def target_control(target: pd.Series, control: pd.Series, alpha: float = 0.05, power: float = 0.8) -> dict:
    """Historical target/control relationship over common years (calibration period only).

    Reports OLS target-on-control regression, correlation, the ratio series, and the smallest
    relative change in the target that a future N-year comparison could detect with the stated
    alpha and power, using the standard regression-prediction approximation:

        MDC(N) ~= (z_{1-alpha/2} + z_{power}) * s_e * sqrt(1/N + 1/n + (xbar_N - xbar)^2/Sxx) / mean(target)

    with xbar_N = xbar (future control years assumed typical). Assumes independent years and normal
    residuals; no correction for autocorrelation or multiplicity. This is a planning statistic, not an
    estimate of any treatment effect.
    """
    df = pd.concat({"t": target, "c": control}, axis=1).dropna()
    n = len(df)
    out: dict = {"n_years": n, "years": [int(y) for y in df.index]}
    if n < 8:
        out["error"] = "At least 8 common years are needed"
        return out
    t, c = df["t"].values.astype(float), df["c"].values.astype(float)
    reg = sps.linregress(c, t)
    resid = t - (reg.intercept + reg.slope * c)
    s_e = float(np.sqrt((resid ** 2).sum() / (n - 2)))
    ratio = t / c
    za = sps.norm.ppf(1 - alpha / 2)
    zb = sps.norm.ppf(power)
    mdc = {}
    for N in (3, 5, 8, 10, 15):
        mdc[N] = float((za + zb) * s_e * math.sqrt(1 / N + 1 / n) / t.mean())
    out.update({
        "target_mean": float(t.mean()), "control_mean": float(c.mean()),
        "pearson_r": float(reg.rvalue), "r_squared": float(reg.rvalue ** 2), "p_value": float(reg.pvalue),
        "slope": float(reg.slope), "intercept": float(reg.intercept), "residual_sd": s_e,
        "residual_sd_pct_of_target_mean": float(100 * s_e / t.mean()),
        "ratio_mean": float(ratio.mean()), "ratio_cv": float(ratio.std(ddof=1) / ratio.mean()),
        "detectable_change_fraction": mdc, "alpha": alpha, "power": power,
        "series": [{"year": int(y), "target": float(a), "control": float(b), "ratio": float(a / b),
                    "residual": float(r)} for y, a, b, r in zip(df.index, t, c, resid)],
        "method": "OLS of target on control over common complete years (scipy.stats.linregress); detectable change "
                  "uses the regression prediction-error approximation with independent, normal residuals.",
    })
    return out
