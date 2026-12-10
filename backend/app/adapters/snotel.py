"""USDA NRCS SNOTEL via the AWDB REST API (https://wcc.sc.egov.usda.gov/awdbRestApi/).

Elements: WTEQ (snow water equivalent, in), SNWD (snow depth, in), PREC (precipitation accumulation
since Oct 1, in), TAVG (degF). Values are converted to mm / degC at ingest. NRCS-published daily
medians are returned alongside WTEQ and PREC (NRCS normals period).
"""
from __future__ import annotations

import pandas as pd

from app.cache import http_get, now_utc, read_frame, sha256, write_frame
from app.config import get_settings

ELEMENTS = {"WTEQ": ("swe", "in"), "SNWD": ("snow_depth", "in"), "PREC": ("precip_accum", "in"), "TAVG": ("tavg", "degF")}


def _base() -> str:
    return get_settings().awdb_base


def station_catalog(states: list[str]) -> list[dict]:
    out = []
    for st in states:
        r = http_get(f"{_base()}/stations", params={"stationTriplets": f"*:{st}:SNTL", "activeOnly": "true"})
        for s in r.json():
            out.append({"id": s["stationTriplet"], "name": s["name"], "state": s["stateCode"], "lat": s["latitude"],
                        "lon": s["longitude"], "elevation_m": s["elevation"] * 0.3048 if s.get("elevation") else None,
                        "first_year": int(s["beginDate"][:4]) if s.get("beginDate") else None,
                        "huc": s.get("huc"), "county": s.get("countyName")})
    return out


def parse_daily(payload: list[dict]) -> pd.DataFrame:
    """AWDB /data JSON -> daily frame in canonical units (mm, degC) with NRCS medians where provided."""
    cols = {}
    for st in payload:
        for block in st.get("data", []):
            code = block["stationElement"]["elementCode"]
            if code not in ELEMENTS:
                continue
            name, unit = ELEMENTS[code]
            vals = block.get("values") or []
            idx = pd.to_datetime([v["date"] for v in vals])
            v = pd.Series([v.get("value") for v in vals], index=idx, dtype="float64")
            med = pd.Series([x.get("median") for x in vals], index=idx, dtype="float64")
            if unit == "in":
                v, med = v * 25.4, med * 25.4
            else:
                v, med = (v - 32) * 5 / 9, (med - 32) * 5 / 9
            cols[name] = v
            if med.notna().any():
                cols[f"{name}_median"] = med
    df = pd.DataFrame(cols).sort_index()
    df.index.name = "date"
    return df


def get_daily(triplet: str, start: str = "1978-10-01") -> tuple[pd.DataFrame, dict]:
    key = triplet.replace(":", "_")
    cached = read_frame("snotel", key, 24)
    if cached:
        return cached
    params = {"stationTriplets": triplet, "elements": ",".join(ELEMENTS), "duration": "DAILY",
              "beginDate": start, "endDate": now_utc().strftime("%Y-%m-%d"), "centralTendencyType": "MEDIAN"}
    r = http_get(f"{_base()}/data", params=params)
    df = parse_daily(r.json())
    meta = {"url": str(r.url), "retrieved_at": now_utc(), "sha256": sha256(r.content),
            "original_units": "in (WTEQ, SNWD, PREC), degF (TAVG)", "dataset_version": "AWDB REST API v1", "n": int(len(df))}
    write_frame("snotel", key, df, meta)
    return df, meta
