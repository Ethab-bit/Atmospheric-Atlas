"""GHCN-Daily station metadata (AWS Open Data) and monthly summaries (NCEI GSOM, Data Service v1)."""
from __future__ import annotations

import pandas as pd

from app.cache import fetch_binary, http_get, now_utc, read_frame, sha256, write_frame
from app.config import get_settings

ELEMENTS = {"PRCP": ("precipitation", "mm"), "SNOW": ("snowfall", "mm"), "TAVG": ("temperature", "degC")}


def parse_stations(text: str) -> pd.DataFrame:
    """Fixed-width ghcnd-stations.txt (columns per NCEI readme)."""
    rows = []
    for line in text.splitlines():
        if len(line) < 40:
            continue
        rows.append({"id": line[0:11].strip(), "lat": float(line[12:20]), "lon": float(line[21:30]),
                     "elevation_m": float(line[31:37]), "state": line[38:40].strip() or None,
                     "name": line[41:71].strip()})
    df = pd.DataFrame(rows)
    df.loc[df["elevation_m"] <= -999, "elevation_m"] = None
    return df


def parse_inventory(text: str) -> pd.DataFrame:
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 6:
            rows.append({"id": parts[0], "element": parts[3], "first": int(parts[4]), "last": int(parts[5])})
    return pd.DataFrame(rows)


def station_catalog(states: list[str]) -> pd.DataFrame:
    """US stations in `states` that report PRCP, with element list and record span."""
    s = get_settings()
    st_p, _ = fetch_binary("ghcnd", "ghcnd-stations", s.ghcnd_stations_url, ttl_hours=24 * 30, suffix=".txt")
    inv_p, _ = fetch_binary("ghcnd", "ghcnd-inventory", s.ghcnd_inventory_url, ttl_hours=24 * 30, suffix=".txt")
    st = parse_stations(st_p.read_text())
    st = st[st["id"].str.startswith("US") & st["state"].isin(states)]
    inv = parse_inventory(inv_p.read_text())
    inv = inv[inv["id"].isin(st["id"]) & inv["element"].isin(list(ELEMENTS) + ["TMAX", "TMIN", "SNWD", "WESF"])]
    prcp = inv[inv["element"] == "PRCP"].set_index("id")
    agg = inv.groupby("id").agg(elements=("element", lambda x: sorted(set(x))))
    st = st[st["id"].isin(prcp.index)].set_index("id")
    st = st.join(agg).join(prcp[["first", "last"]])
    return st.reset_index().rename(columns={"first": "first_year", "last": "last_year"})


def parse_gsom(records: list[dict]) -> pd.DataFrame:
    """GSOM JSON rows -> tidy monthly frame. First attribute field = number of missing days."""
    out = []
    for r in records:
        ts = pd.Timestamp(r["DATE"] + "-01")
        row = {"date": ts}
        for el in ELEMENTS:
            v = r.get(el)
            row[el] = float(v) if v not in (None, "") else None
            attrs = (r.get(f"{el}_ATTRIBUTES") or "").split(",")
            try:
                row[f"{el}_missing_days"] = int(attrs[0]) if attrs and attrs[0] else 0
            except ValueError:
                row[f"{el}_missing_days"] = None
        out.append(row)
    df = pd.DataFrame(out)
    if df.empty:
        return pd.DataFrame(columns=["date", *ELEMENTS])
    return df.set_index("date").sort_index()


def get_monthly(station_id: str, start_year: int = 1890) -> tuple[pd.DataFrame, dict]:
    s = get_settings()
    cached = read_frame("gsom", station_id, s.cache_ttl_hours)
    if cached:
        return cached
    end = now_utc().strftime("%Y-%m-%d")
    params = {"dataset": "global-summary-of-the-month", "stations": station_id,
              "startDate": f"{start_year}-01-01", "endDate": end, "dataTypes": ",".join(ELEMENTS),
              "format": "json", "units": "metric", "includeAttributes": "true"}
    r = http_get(s.ncei_access_base, params=params)
    df = parse_gsom(r.json())
    meta = {"url": str(r.url), "retrieved_at": now_utc(), "sha256": sha256(r.content),
            "original_units": "PRCP mm, SNOW mm, TAVG degC (units=metric)",
            "dataset_version": "GSOM v1 (derived from GHCN-Daily)", "n": int(len(df))}
    write_frame("gsom", station_id, df, meta)
    return df, meta
