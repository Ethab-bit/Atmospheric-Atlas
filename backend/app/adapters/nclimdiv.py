"""NOAA nClimDiv via the Climate at a Glance (CAG) time-series JSON endpoints.

Upstream units: precipitation in inches, temperature in degF, PDSI dimensionless.
We convert to canonical units (mm, degC) at ingest and keep the original units in provenance.
"""
from __future__ import annotations

import pandas as pd

from app.cache import http_get, now_utc, read_frame, sha256, write_frame
from app.config import get_settings
from app.science.units import f_to_c, inches_to_mm

# NCEI state codes used by nClimDiv (alphabetical numbering of the 48 contiguous states).
NCEI_STATE_CODES = {
    "AL": "01", "AZ": "02", "AR": "03", "CA": "04", "CO": "05", "CT": "06", "DE": "07", "FL": "08",
    "GA": "09", "ID": "10", "IL": "11", "IN": "12", "IA": "13", "KS": "14", "KY": "15", "LA": "16",
    "ME": "17", "MD": "18", "MA": "19", "MI": "20", "MN": "21", "MS": "22", "MO": "23", "MT": "24",
    "NE": "25", "NV": "26", "NH": "27", "NJ": "28", "NM": "29", "NY": "30", "NC": "31", "ND": "32",
    "OH": "33", "OK": "34", "OR": "35", "PA": "36", "RI": "37", "SC": "38", "SD": "39", "TN": "40",
    "TX": "41", "UT": "42", "VT": "43", "VA": "44", "WA": "45", "WV": "46", "WI": "47", "WY": "48",
}

# variable -> (CAG parameter, quantity, upstream unit)
VARIABLES = {
    "pcp": ("pcp", "precipitation", "in"),
    "tavg": ("tavg", "temperature", "degF"),
    "tmax": ("tmax", "temperature", "degF"),
    "tmin": ("tmin", "temperature", "degF"),
    "pdsi": ("pdsi", "index", "dimensionless"),
}
FIRST_YEAR = 1895


class NClimDivError(RuntimeError):
    pass


def cag_path(region_kind: str, region_code: str) -> str:
    if region_kind == "state":
        if region_code not in NCEI_STATE_CODES:
            raise NClimDivError(f"nClimDiv has no statewide series for {region_code} (CONUS only)")
        # CAG URLs use the unpadded numeric code (".../statewide/time-series/5/..." for Colorado; "05" returns 404).
        return f"statewide/time-series/{int(NCEI_STATE_CODES[region_code])}"
    if region_kind == "county":
        return f"county/time-series/{region_code}"  # e.g. UT-035
    raise NClimDivError(f"nClimDiv does not support region kind '{region_kind}'")


def build_url(region_kind: str, region_code: str, variable: str, end_year: int) -> str:
    param = VARIABLES[variable][0]
    return f"{get_settings().cag_base}/{cag_path(region_kind, region_code)}/{param}/all/1/{FIRST_YEAR}-{end_year}/data.json"


def parse_payload(payload: dict, variable: str) -> pd.Series:
    """Parse CAG JSON {'description':..., 'data': {'YYYYMM': {'value': x}}} into canonical units."""
    _, quantity, unit = VARIABLES[variable]
    data = payload.get("data") or {}
    idx, vals = [], []
    for k, v in data.items():
        val = v.get("value") if isinstance(v, dict) else v
        if val is None or val in (-99.99, -9.99, -99.9):  # documented nClimDiv missing values
            continue
        idx.append(pd.Timestamp(year=int(k[:4]), month=int(k[4:6]), day=1))
        vals.append(float(val))
    s = pd.Series(vals, index=pd.DatetimeIndex(idx), dtype=float).sort_index()
    if quantity == "precipitation":
        s = s * 25.4  # inches -> mm (exact)
        assert unit == "in"
    elif quantity == "temperature":
        s = (s - 32.0) * 5.0 / 9.0
    s.name = variable
    return s


def get_series(region_kind: str, region_code: str, variable: str, expected_name: str | None = None) -> tuple[pd.Series, dict]:
    if variable not in VARIABLES:
        raise NClimDivError(f"unknown variable {variable}")
    s = get_settings()
    key = f"{region_kind}_{region_code}_{variable}"
    cached = read_frame("nclimdiv", key, s.cache_ttl_hours)
    if cached:
        df, meta = cached
        ser = df["value"]
        ser.name = variable
        return ser, meta
    end_year = now_utc().year
    url = build_url(region_kind, region_code, variable, end_year)
    r = http_get(url)
    if "json" not in r.headers.get("content-type", ""):
        raise NClimDivError(f"Unexpected response from NCEI for {region_code}/{variable}")
    payload = r.json()
    title = (payload.get("description") or {}).get("title", "")
    if expected_name and expected_name.lower() not in title.lower():
        # Integrity check: the upstream title must name the region we asked for.
        raise NClimDivError(f"NCEI returned '{title}', expected a series for {expected_name}")
    ser = parse_payload(payload, variable)
    meta = {"url": url, "retrieved_at": now_utc(), "sha256": sha256(r.content), "title": title,
            "original_units": (payload.get("description") or {}).get("units", VARIABLES[variable][2]),
            "dataset_version": "nClimDiv (current operational release)", "n": int(len(ser))}
    write_frame("nclimdiv", key, ser.to_frame("value"), meta)
    return ser, meta


__all__ = ["get_series", "parse_payload", "NCEI_STATE_CODES", "VARIABLES", "NClimDivError", "inches_to_mm", "f_to_c"]
