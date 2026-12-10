"""Derived sounding diagnostics using MetPy (established, peer-reviewed library).

We do not invent indices. Each output names the MetPy function or the plain definition used.
"""
from __future__ import annotations

import math
import warnings

import metpy.calc as mpcalc
import numpy as np
import pandas as pd
from metpy.units import units


def _f(q, unit: str | None = None):
    try:
        v = q.to(unit).magnitude if unit else q.magnitude
        v = float(np.asarray(v).item() if np.ndim(v) == 0 else np.asarray(v)[0])
        return None if math.isnan(v) else v
    except Exception:
        return None


def fill_heights(df: pd.DataFrame) -> pd.Series:
    """Interpolate missing geopotential heights linearly in ln(p) from reported levels."""
    h = df["height_m"].astype(float)
    ok = h.notna()
    if ok.sum() < 2:
        return h
    lnp = np.log(df["pressure_hpa"].astype(float).values)
    order = np.argsort(lnp[ok.values])
    filled = np.interp(lnp, lnp[ok.values][order], h[ok].values[order], left=np.nan, right=np.nan)
    return pd.Series(np.where(ok, h, filled), index=df.index)


def level_crossings(z: np.ndarray, t: np.ndarray, threshold: float) -> list[float]:
    """Heights where temperature crosses `threshold` (degC), by linear interpolation in height."""
    out = []
    for i in range(len(t) - 1):
        a, b = t[i] - threshold, t[i + 1] - threshold
        if np.isnan(a) or np.isnan(b) or np.isnan(z[i]) or np.isnan(z[i + 1]):
            continue
        if a == 0:
            out.append(float(z[i]))
        elif a * b < 0:
            out.append(float(z[i] + (z[i + 1] - z[i]) * a / (a - b)))
    return out


def inversions(z: np.ndarray, t: np.ndarray, p: np.ndarray, top_hpa: float = 500.0, min_strength: float = 0.5) -> list[dict]:
    """Layers below `top_hpa` where temperature increases with height by >= min_strength degC."""
    out, i, n = [], 0, len(t)
    while i < n - 1:
        if p[i] < top_hpa:
            break
        if not np.isnan(t[i]) and not np.isnan(t[i + 1]) and t[i + 1] > t[i]:
            j = i
            while j < n - 1 and p[j + 1] >= top_hpa and not np.isnan(t[j + 1]) and t[j + 1] > t[j]:
                j += 1
            strength = float(t[j] - t[i])
            if strength >= min_strength:
                out.append({"base_m": float(z[i]), "top_m": float(z[j]), "base_hpa": float(p[i]),
                            "top_hpa": float(p[j]), "strength_c": strength,
                            "surface_based": bool(i == 0)})
            i = j + 1
        else:
            i += 1
    return out


def diagnostics(df: pd.DataFrame) -> dict:
    """df columns: pressure_hpa (desc), height_m, temperature_c, dewpoint_c, wind_dir_deg, wind_speed_ms."""
    d = df[df["temperature_c"].notna()].copy()
    d["height_m"] = fill_heights(d)
    out: dict = {"n_levels": int(len(d)), "methods": {}}
    if len(d) < 5:
        out["error"] = "Too few temperature levels for diagnostics"
        return out
    p = d["pressure_hpa"].values * units.hPa
    t = d["temperature_c"].values * units.degC
    z = d["height_m"].values
    out["surface"] = {"pressure_hpa": float(d["pressure_hpa"].iloc[0]), "height_m": float(z[0]) if not np.isnan(z[0]) else None,
                      "temperature_c": float(d["temperature_c"].iloc[0]),
                      "dewpoint_c": float(d["dewpoint_c"].iloc[0]) if pd.notna(d["dewpoint_c"].iloc[0]) else None}
    tz = d["temperature_c"].values
    for thr, key in ((0.0, "freezing_levels_m"), (-10.0, "minus10c_levels_m"), (-20.0, "minus20c_levels_m")):
        out[key] = level_crossings(z, tz, thr)
    out["methods"]["levels"] = "Linear interpolation in height between reported levels where temperature crosses the threshold"
    out["inversions"] = inversions(z, tz, d["pressure_hpa"].values)
    out["methods"]["inversions"] = "Layers below 500 hPa where temperature increases with height by >= 0.5 degC"

    moist = d[d["dewpoint_c"].notna()]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if len(moist) >= 5:
            pm = moist["pressure_hpa"].values * units.hPa
            tm = moist["temperature_c"].values * units.degC
            tdm = moist["dewpoint_c"].values * units.degC
            try:
                lcl_p, lcl_t = mpcalc.lcl(pm[0], tm[0], tdm[0])
                lcl_p_v = _f(lcl_p, "hPa")
                lnp = np.log(d["pressure_hpa"].values)
                ok = ~np.isnan(z)
                lcl_z = float(np.interp(np.log(lcl_p_v), lnp[ok][::-1], z[ok][::-1])) if lcl_p_v else None
                out["lcl"] = {"pressure_hpa": lcl_p_v, "temperature_c": _f(lcl_t, "degC"), "height_m": lcl_z}
                out["methods"]["lcl"] = "metpy.calc.lcl from the lowest level with dewpoint"
            except Exception as e:  # pragma: no cover
                out["lcl"] = {"error": str(e)}
            try:
                pw = mpcalc.precipitable_water(pm, tdm)
                out["precipitable_water_mm"] = _f(pw, "mm")
                out["methods"]["precipitable_water"] = "metpy.calc.precipitable_water over levels with dewpoint (upper-air humidity is unreliable at low temperatures)"
            except Exception as e:  # pragma: no cover
                out["precipitable_water_mm"] = None
                out["pw_error"] = str(e)
            try:
                cape, cin = mpcalc.surface_based_cape_cin(pm, tm, tdm)
                out["sbcape_jkg"], out["sbcin_jkg"] = _f(cape, "J/kg"), _f(cin, "J/kg")
                out["methods"]["cape"] = "metpy.calc.surface_based_cape_cin"
            except Exception as e:  # pragma: no cover
                out["sbcape_jkg"] = out["sbcin_jkg"] = None
                out["cape_error"] = str(e)
    return out


def wind_components(df: pd.DataFrame) -> pd.DataFrame:
    w = df[df["wind_speed_ms"].notna() & df["wind_dir_deg"].notna()]
    if w.empty:
        return pd.DataFrame(columns=["pressure_hpa", "u_ms", "v_ms"])
    u, v = mpcalc.wind_components(w["wind_speed_ms"].values * units("m/s"), w["wind_dir_deg"].values * units.deg)
    return pd.DataFrame({"pressure_hpa": w["pressure_hpa"].values, "u_ms": u.magnitude, "v_ms": v.magnitude})
