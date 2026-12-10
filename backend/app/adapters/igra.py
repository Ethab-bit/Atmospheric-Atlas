"""IGRA2 radiosonde archive: download, parse fixed-width format, cache as Parquet.

Format: https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/doc/igra2-data-format.txt
"""
from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd

from app.cache import cache_path, fetch_binary, now_utc, read_frame, write_frame
from app.config import get_settings

MISSING = (-9999, -8888)

# Active launch sites relevant to the demonstration markets (verified in igra2-station-list.txt).
DEMO_STATIONS = {
    "USM00072572": "Salt Lake City, UT",
    "USM00072476": "Grand Junction, CO",
    "USM00072681": "Boise, ID",
    "USM00072582": "Elko, NV",
    "USM00072672": "Riverton, WY",
    "USM00072776": "Great Falls, MT",
}


def _int(s: str):
    s = s.strip()
    if not s:
        return None
    v = int(s)
    return None if v in MISSING else v


def parse_igra(text: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (headers, levels). Levels are keyed by sounding_id = 'YYYYMMDDHH'."""
    heads, levels = [], []
    sid = None
    for line in text.splitlines():
        if not line:
            continue
        if line[0] == "#":
            year, month, day, hour = int(line[13:17]), int(line[18:20]), int(line[21:23]), int(line[24:26])
            reltime = line[27:31].strip()
            hour_v = hour if hour != 99 else (int(reltime[:2]) if reltime[:2].isdigit() and reltime[:2] != "99" else 0)
            sid = f"{year:04d}{month:02d}{day:02d}{hour_v:02d}"
            heads.append({"sounding_id": sid, "time": pd.Timestamp(year=year, month=month, day=day, hour=hour_v, tz="UTC"),
                          "numlev": int(line[32:36]), "p_src": line[37:45].strip(), "np_src": line[46:54].strip(),
                          "lat": int(line[55:62]) / 1e4, "lon": int(line[63:71]) / 1e4})
            continue
        press = _int(line[9:15])
        gph = _int(line[16:21])
        temp = _int(line[22:27])
        rh = _int(line[28:33])
        dpdp = _int(line[34:39])
        wdir = _int(line[40:45])
        wspd = _int(line[46:51])
        levels.append({
            "sounding_id": sid, "lvltyp1": int(line[0]), "lvltyp2": int(line[1]),
            "pressure_hpa": press / 100.0 if press is not None else None,
            "height_m": float(gph) if gph is not None else None,
            "temperature_c": temp / 10.0 if temp is not None else None,
            "rh_pct": rh / 10.0 if rh is not None else None,
            "dewpoint_depression_c": dpdp / 10.0 if dpdp is not None else None,
            "wind_dir_deg": float(wdir) if wdir is not None else None,
            "wind_speed_ms": wspd / 10.0 if wspd is not None else None,
            "pflag": line[15], "zflag": line[21], "tflag": line[27],
        })
    h = pd.DataFrame(heads)
    lv = pd.DataFrame(levels)
    if not lv.empty:
        lv["dewpoint_c"] = lv["temperature_c"] - lv["dewpoint_depression_c"]
    return h, lv


def _read_zip_text(path) -> str:
    with zipfile.ZipFile(path) as z:
        name = [n for n in z.namelist() if n.endswith(".txt")][0]
        return z.read(name).decode("ascii", errors="replace")


def load_station(station_id: str, archive: str = "y2d") -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """archive='y2d' (current year, small) or 'por' (period of record, ~90 MB zipped)."""
    s = get_settings()
    key = f"{station_id}_{archive}"
    ttl = 12 if archive == "y2d" else 24 * 30
    ch = read_frame("igra", key + "_headers", ttl)
    cl = read_frame("igra", key + "_levels", ttl)
    if ch and cl:
        return ch[0], cl[0], ch[1]
    if archive == "y2d":
        # y2d files are named by the first year they cover; early in January the new file may not exist yet.
        year = now_utc().year
        urls = [f"{s.igra_base}/access/data-y2d/{station_id}-data-beg{y}.txt.zip" for y in (year, year - 1)]
    else:
        urls = [f"{s.igra_base}/access/data-por/{station_id}-data.txt.zip"]
    last_err = None
    for url in urls:
        try:
            zpath, meta = fetch_binary("igra", key, url, ttl_hours=ttl, suffix=".zip")
            break
        except Exception as e:  # noqa: PERF203
            last_err = e
    else:
        raise last_err
    heads, levels = parse_igra(_read_zip_text(zpath))
    meta = {**meta, "dataset_version": "IGRA v2.2", "original_units": "Pa, m, 0.1 degC, 0.1 %, 0.1 m/s",
            "n_soundings": int(len(heads))}
    write_frame("igra", key + "_headers", heads, meta)
    write_frame("igra", key + "_levels", levels, meta)
    zpath.unlink(missing_ok=True)  # parsed Parquet is the cache of record
    return heads, levels, meta


def get_sounding(levels: pd.DataFrame, sounding_id: str) -> pd.DataFrame:
    d = levels[levels["sounding_id"] == sounding_id].copy()
    d = d[d["pressure_hpa"].notna()].sort_values("pressure_hpa", ascending=False)
    return d.drop_duplicates("pressure_hpa").reset_index(drop=True)


__all__ = ["parse_igra", "load_station", "get_sounding", "DEMO_STATIONS", "cache_path", "np", "io"]
