"""USGS Water Data OGC API (api.waterdata.usgs.gov/ogcapi/v0): streamgage catalogue and daily discharge.

Parameter 00060 = discharge (ft^3/s); statistic 00003 = daily mean. Values are stored in cfs (the
hydrology convention for volume calculations) and converted to m^3/s only for display.
"""
from __future__ import annotations

import pandas as pd

from app.cache import http_get, now_utc, read_frame, sha256, write_frame
from app.config import get_settings

STATE_NAMES = {"UT": "Utah", "CO": "Colorado", "ID": "Idaho", "WY": "Wyoming", "NV": "Nevada", "AZ": "Arizona",
               "NM": "New Mexico", "MT": "Montana", "OR": "Oregon", "WA": "Washington", "CA": "California"}


def _paged(url: str, params: dict, max_pages: int = 50) -> list[dict]:
    feats, page_url, p = [], url, dict(params)
    for _ in range(max_pages):
        r = http_get(page_url, params=p)
        d = r.json()
        feats += d.get("features", [])
        nxt = next((ln["href"] for ln in d.get("links", []) if ln.get("rel") == "next"), None)
        if not nxt:
            break
        page_url, p = nxt, None
    return feats


def gauge_catalog(states: list[str]) -> list[dict]:
    """Gauges with a daily-mean discharge series that reported in the last 2 years."""
    base = get_settings().usgs_ogc_base
    out, seen = [], set()
    cutoff = f"{now_utc().year - 2}-01-01"
    for st in states:
        feats = _paged(f"{base}/collections/time-series-metadata/items",
                       {"f": "json", "parameter_code": "00060", "statistic_id": "00003", "state_name": STATE_NAMES[st], "limit": 1000})
        for f in feats:
            p = f["properties"]
            sid = p["monitoring_location_id"]
            if sid in seen or (p.get("end") or "") < cutoff or not f.get("geometry"):
                continue
            seen.add(sid)
            lon, lat = f["geometry"]["coordinates"][:2]
            out.append({"id": sid, "state": st, "lat": lat, "lon": lon, "huc": p.get("hydrologic_unit_code"),
                        "first_year": int(p["begin"][:4]), "last_year": int(p["end"][:4])})
    # Names and drainage areas from monitoring-locations, in batches.
    ids = [g["id"] for g in out]
    info = {}
    for i in range(0, len(ids), 100):
        for f in _paged(f"{base}/collections/monitoring-locations/items", {"f": "json", "id": ",".join(ids[i:i + 100]), "limit": 100}):
            pr = f["properties"]
            info[pr["id"]] = (pr.get("monitoring_location_name"), pr.get("drainage_area"), pr.get("site_type_code"))
    for g in out:
        name, da, stype = info.get(g["id"], (None, None, None))
        g["name"] = name or g["id"]
        g["drainage_area_mi2"] = da
        g["site_type"] = stype
    return [g for g in out if g.get("site_type") in (None, "ST", "ST-CA", "ST-DCH", "ST-TS")]


def get_daily(site_id: str, start: str = "1900-01-01") -> tuple[pd.DataFrame, dict]:
    s = get_settings()
    cached = read_frame("usgs", site_id, 24)
    if cached:
        return cached
    url = f"{s.usgs_ogc_base}/collections/daily/items"
    params = {"f": "json", "monitoring_location_id": site_id, "parameter_code": "00060", "statistic_id": "00003",
              "time": f"{start}/{now_utc().strftime('%Y-%m-%d')}", "limit": 10000,
              "properties": "time,value,approval_status,qualifier"}
    feats = _paged(url, params, max_pages=10)
    rows = [{"date": pd.Timestamp(f["properties"]["time"]),
             "q_cfs": float(f["properties"]["value"]) if f["properties"].get("value") not in (None, "") else None,
             "approval": f["properties"].get("approval_status"), "qualifier": str(f["properties"].get("qualifier") or "")}
            for f in feats]
    df = pd.DataFrame(rows).set_index("date").sort_index() if rows else pd.DataFrame(columns=["q_cfs", "approval", "qualifier"])
    df = df[~df.index.duplicated()]
    meta = {"url": f"{url}?monitoring_location_id={site_id}&parameter_code=00060&statistic_id=00003",
            "retrieved_at": now_utc(), "sha256": sha256(df.to_csv().encode()), "original_units": "ft^3/s",
            "dataset_version": "USGS Water Data OGC API v0", "n": int(len(df))}
    write_frame("usgs", site_id, df, meta)
    return df, meta
