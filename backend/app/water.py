"""Water-resource services: snowpack (SNOTEL), streamflow (USGS), target/control evaluation design."""
from __future__ import annotations

import pandas as pd
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters import nclimdiv, snotel, usgs
from app.models import Region, Station
from app.provenance import provenance_from_registry
from app.registry import get_source
from app.science import hydro, stats

MM_PER_IN = 25.4


def _prov(source_id: str, meta: dict, processing: list[str], output_units: str):
    return provenance_from_registry(get_source(source_id), url=meta["url"], retrieved_at=meta["retrieved_at"],
                                    dataset_version=meta.get("dataset_version", ""), original_units=meta.get("original_units", ""),
                                    output_units=output_units, processing=processing).model_dump(mode="json")


def _len(v, system):  # mm -> display
    return None if v is None else (v / MM_PER_IN if system == "imperial" else v)


def _flow(v, system):  # cfs -> display
    return None if v is None else (v if system == "imperial" else v * hydro.M3_PER_FT3)


def _vol(v, system):  # acre-ft -> display (acre-ft or million m^3)
    return None if v is None else (v if system == "imperial" else v * 1233.48184 / 1e6)


def units(system: str) -> dict:
    return {"length": "in" if system == "imperial" else "mm", "flow": "cfs" if system == "imperial" else "m3/s",
            "volume": "acre-ft" if system == "imperial" else "million m3"}


def stations_in_region(db: Session, region_id: int, network: str) -> list[Station]:
    reg = select(Region.geom).where(Region.id == region_id).scalar_subquery()
    return list(db.scalars(select(Station).where(Station.network == network, func.ST_Within(Station.geom, reg))))


def _station(db: Session, network: str, sid: str) -> Station:
    st = db.get(Station, (network, sid))
    if not st:
        raise HTTPException(404, f"{network} station {sid} not in catalogue")
    return st


# ---------------------------------------------------------------- snowpack
def snow_site(db: Session, triplet: str, system: str) -> dict:
    st = _station(db, "snotel", triplet)
    try:
        df, meta = snotel.get_daily(triplet)
    except Exception as e:
        raise HTTPException(502, f"SNOTEL request failed: {e}")
    if "swe" not in df:
        raise HTTPException(404, "site has no SWE record")
    swe = df["swe"]
    med = df.get("swe_median")
    m = hydro.swe_metrics(swe)
    comp = m[m["complete"]]
    # Reference April 1 median: NRCS-published median for Apr 1 (any year carries the same day-of-year median).
    apr1_med = None
    if med is not None:
        apr = med[(med.index.month == 4) & (med.index.day == 1)].dropna()
        apr1_med = float(apr.iloc[-1]) if len(apr) else None
    by_year = [{"water_year": int(y), "peak": _len(r.peak, system), "peak_date": r.peak_date, "apr1": _len(r.apr1, system),
                "apr1_pct_median": hydro.percent_of(r.apr1, apr1_med), "meltout_date": r.meltout_date,
                "coverage": r.coverage, "complete": bool(r.complete)} for y, r in m.iterrows()]
    # Daily curves for the current and previous water year, and the median curve.
    cur_wy = hydro.water_year(df.index.max())
    curves = {}
    for wy in (cur_wy, cur_wy - 1):
        g = df[(hydro.water_year(df.index) == wy)]
        curves[str(wy)] = [{"day": int(d), "date": ts.strftime("%Y-%m-%d"), "swe": _len(v, system)}
                           for d, ts, v in zip(hydro.day_of_water_year(g.index), g.index, g["swe"]) if pd.notna(v)]
    median_curve = []
    if med is not None:
        g = df[hydro.water_year(df.index) == cur_wy - 1]  # full previous water year gives a full median curve
        median_curve = [{"day": int(d), "swe": _len(v, system)} for d, v in zip(hydro.day_of_water_year(g.index), g["swe_median"]) if pd.notna(v)]
    latest = swe.dropna()
    latest_date = latest.index.max() if len(latest) else None
    latest_val = float(latest.iloc[-1]) if len(latest) else None
    latest_med = float(med.loc[latest_date]) if med is not None and latest_date is not None and pd.notna(med.get(latest_date)) else None
    precip = []
    if "precip_accum" in df:
        pa = df["precip_accum"].dropna()
        wy_end = pa[(pa.index.month == 9) & (pa.index.day == 30)]
        precip = [{"water_year": int(ts.year), "total": _len(v, system)} for ts, v in wy_end.items()]
    return {
        "site": {"id": st.id, "name": st.name, "state": st.state, "lat": st.lat, "lon": st.lon, "elevation_m": st.elevation_m,
                 "huc12": (st.extra or {}).get("huc12")},
        "unit_system": system, "units": units(system),
        "latest": {"date": latest_date.strftime("%Y-%m-%d") if latest_date is not None else None, "swe": _len(latest_val, system),
                   "median": _len(latest_med, system), "pct_median": hydro.percent_of(latest_val, latest_med)},
        "apr1_median": _len(apr1_med, system),
        "peak_distribution": {k: (_len(v, system) if k not in ("n", "cv") else v) for k, v in stats.distribution(comp["peak"]).items()},
        "apr1_trend": _trend_disp(stats.linear_trend(comp["apr1"].dropna(), "water years"), system),
        "by_year": by_year, "curves": curves, "median_curve": median_curve, "water_year_precip": precip,
        "provenance": _prov("usda-snotel", meta, ["Converted inches to mm (x25.4)", "Water year = Oct 1 to Sep 30",
                                                  "Year complete if >= 90% of days present", "Peak = max daily SWE; melt-out = first zero after peak",
                                                  "Percent of median uses the NRCS-published daily median"], units(system)["length"]),
    }


def _trend_disp(t, system):
    if t and system == "imperial":
        t["slope_per_decade"] = t["slope_per_decade"] / MM_PER_IN
    return t


def snow_region(db: Session, region_id: int, system: str, date: str | None = None) -> dict:
    """Basin index (NRCS-style ratio of sums) on a date for SNOTEL sites inside a region."""
    sites = stations_in_region(db, region_id, "snotel")
    reg = db.get(Region, region_id)
    if not reg:
        raise HTTPException(404)
    if not sites:
        return {"region": {"id": reg.id, "name": reg.name}, "n_sites": 0, "sites": [],
                "note": "No active SNOTEL sites fall inside this region."}
    if len(sites) > 40:
        raise HTTPException(400, f"{len(sites)} SNOTEL sites in region; choose a smaller region (max 40)")
    rows, vals, meds, meta, frames = [], {}, {}, None, {}
    for st in sites:
        try:
            df, meta = snotel.get_daily(st.id)
        except Exception:
            rows.append({"id": st.id, "name": st.name, "elevation_m": st.elevation_m, "error": "fetch failed"})
            continue
        s = df["swe"].dropna() if "swe" in df else pd.Series(dtype=float)
        if s.empty:
            rows.append({"id": st.id, "name": st.name, "elevation_m": st.elevation_m, "error": "no SWE record"})
            continue
        frames[st] = df
    # One common date for every site: an index that mixes days is not a basin index.
    if date:
        d = pd.Timestamp(date)
    elif frames:
        d = min(df["swe"].dropna().index.max() for df in frames.values())
    for st, df in frames.items():
        v = df["swe"].get(d)
        m = df["swe_median"].get(d) if "swe_median" in df else None
        v = None if v is None or pd.isna(v) else float(v)
        m = None if m is None or pd.isna(m) else float(m)
        vals[st.id], meds[st.id] = v, m
        rows.append({"id": st.id, "name": st.name, "elevation_m": st.elevation_m, "swe": _len(v, system),
                     "median": _len(m, system), "pct_median": hydro.percent_of(v, m),
                     **({} if m is not None else {"note": "no NRCS median (short record)"})})
    bi = hydro.basin_index(vals, meds)
    return {"region": {"id": reg.id, "name": reg.name}, "date": d.date().isoformat() if frames else date, "unit_system": system, "units": units(system),
            "basin_index": bi, "n_sites": len(sites), "sites": sorted(rows, key=lambda r: -(r.get("elevation_m") or 0)),
            "method": "Basin index = sum of site SWE / sum of NRCS site medians, over sites reporting both (NRCS convention)",
            "provenance": _prov("usda-snotel", meta, ["Sites selected with PostGIS ST_Within(region)"], units(system)["length"]) if meta else None}


# ---------------------------------------------------------------- streamflow
def flow_site(db: Session, site_id: str, system: str) -> dict:
    st = _station(db, "usgs", site_id)
    try:
        df, meta = usgs.get_daily(site_id)
    except Exception as e:
        raise HTTPException(502, f"USGS request failed: {e}")
    q = df["q_cfs"].astype(float) if "q_cfs" in df else pd.Series(dtype=float)
    if q.dropna().empty:
        raise HTTPException(404, "no daily discharge values")
    ro = hydro.water_year_runoff(q)
    comp = ro[ro["complete"]]
    monthly = hydro.monthly_mean_flow(q)
    clim = []
    for mth in (10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9):
        v = monthly[monthly.index.month == mth]
        d = stats.distribution(v)
        clim.append({"month": mth, **{k: (_flow(d.get(k), system) if k not in ("n", "cv", "std") else d.get(k)) for k in ("n", "mean", "p10", "p50", "p90")}})
    cur_wy = hydro.water_year(q.dropna().index.max())
    hydrographs = {}
    for wy in (cur_wy, cur_wy - 1):
        g = q[hydro.water_year(q.index) == wy].dropna()
        hydrographs[str(wy)] = [{"date": ts.strftime("%Y-%m-%d"), "q": _flow(v, system)} for ts, v in g.items()]
    # Daily median by day of water year over complete years (computed here; documented).
    cq = q[hydro.water_year(q.index).isin(comp.index)].dropna()
    med = cq.groupby(hydro.day_of_water_year(cq.index)).median()
    prov_cnt = int((df.get("approval") == "Provisional").sum()) if "approval" in df else 0
    vol_dist = stats.distribution(comp["volume_af"]) if len(comp) else {"n": 0}
    vol_trend = stats.linear_trend(comp["volume_af"], "water years") if len(comp) else None
    if vol_trend:
        vol_trend["slope_per_decade"] = _vol(vol_trend["slope_per_decade"], system)
    return {
        "site": {"id": st.id, "name": st.name, "state": st.state, "lat": st.lat, "lon": st.lon,
                 "drainage_area_mi2": (st.extra or {}).get("drainage_area_mi2"), "first_year": st.first_year, "last_year": st.last_year},
        "unit_system": system, "units": units(system), "n_provisional_days": prov_cnt,
        "annual": [{"water_year": int(y), "volume": _vol(r.volume_af, system), "mean_flow": _flow(r.mean_cfs, system),
                    "peak_flow": _flow(r.peak_cfs, system), "peak_date": r.peak_date, "coverage": r.coverage, "complete": bool(r.complete)}
                   for y, r in ro.iterrows()],
        "volume_distribution": {k: (_vol(v, system) if k in ("mean", "min", "max", "std", "p10", "p25", "p50", "p75", "p90") else v) for k, v in vol_dist.items()},
        "volume_trend": vol_trend,
        "monthly_climatology": clim, "hydrographs": hydrographs,
        "median_by_day": [{"day": int(d), "q": _flow(float(v), system)} for d, v in med.items()],
        "provenance": _prov("usgs-water", meta, ["Daily mean discharge (00060/00003) as published; missing days not filled",
                                                 "Water-year volume = sum(daily cfs) x 1.98347 acre-ft per cfs-day; complete if >= 95% of days",
                                                 "Daily median over complete water years, computed here"], units(system)["flow"]),
    }


# ---------------------------------------------------------------- target / control
def _member_series(db: Session, m: dict, metric: str, months: list[int]) -> tuple[pd.Series, str, dict]:
    """Return an annual (water-year) series in canonical units for one member of a target/control group."""
    kind, mid = m["kind"], m["id"]
    if kind == "snotel":
        df, meta = snotel.get_daily(mid)
        if metric == "apr1_swe":
            s = df["swe"]
            s = s[(s.index.month == 4) & (s.index.day == 1)].dropna()
            return pd.Series(s.values, index=s.index.year), "usda-snotel", meta
        if metric == "peak_swe":
            mm = hydro.swe_metrics(df["swe"])
            return mm[mm["complete"]]["peak"], "usda-snotel", meta
        if metric == "season_precip":
            pa = df["precip_accum"].dropna()
            # Season total from accumulated precipitation: value at end of last month minus value at start of first month.
            out = {}
            for wy in sorted(set(hydro.water_year(pa.index))):
                first_m, last_m = months[0], months[-1]
                y0 = wy - 1 if first_m >= 10 else wy
                y1 = wy - 1 if last_m >= 10 else wy
                start = pd.Timestamp(year=y0, month=first_m, day=1) - pd.Timedelta(days=1)
                end = pd.Timestamp(year=y1, month=last_m, day=1) + pd.offsets.MonthEnd(0)
                if first_m == 10:
                    a = 0.0  # accumulation resets on Oct 1
                else:
                    a = pa.get(start)
                b = pa.get(end)
                if a is not None and b is not None and pd.notna(a) and pd.notna(b):
                    out[wy] = float(b - a)
            return pd.Series(out, dtype=float), "usda-snotel", meta
    if kind == "usgs":
        df, meta = usgs.get_daily(mid)
        q = df["q_cfs"].astype(float)
        if metric == "runoff_volume":
            ro = hydro.water_year_runoff(q)
            return ro[ro["complete"]]["volume_af"], "usgs-water", meta
        if metric == "season_flow":
            mon = hydro.monthly_mean_flow(q)
            return hydro.seasonal_total(mon, months, how="mean"), "usgs-water", meta
    if kind == "region" and metric == "season_precip":
        r = db.get(Region, int(mid))
        if not r or r.kind not in ("state", "county"):
            raise HTTPException(422, "region members must be states or counties (nClimDiv)")
        s, meta = nclimdiv.get_series(r.kind, r.code, "pcp")
        return hydro.seasonal_total(s, months, how="sum"), "noaa-nclimdiv", meta
    raise HTTPException(400, f"metric '{metric}' is not available for member kind '{kind}'")


def target_control(db: Session, target: list[dict], control: list[dict], metric: str, months: list[int],
                   start_wy: int | None, end_wy: int | None, system: str) -> dict:
    if not target or not control:
        raise HTTPException(400, "need at least one target and one control member")
    ids_t = {(m["kind"], str(m["id"])) for m in target}
    if ids_t & {(m["kind"], str(m["id"])) for m in control}:
        raise HTTPException(400, "a member cannot be in both target and control groups")
    groups, provs = {}, {}
    for name, members in (("target", target), ("control", control)):
        series = []
        for m in members:
            try:
                s, src, meta = _member_series(db, m, metric, months)
            except HTTPException:
                raise
            except Exception as e:
                raise HTTPException(502, f"fetch failed for {m['kind']} {m['id']}: {e}")
            series.append(s.rename(f"{m['kind']}:{m['id']}"))
            provs[src] = meta
        df = pd.concat(series, axis=1)
        if start_wy:
            df = df[df.index >= start_wy]
        if end_wy:
            df = df[df.index <= end_wy]
        # Group value = mean of members, only for years where every member reports (no infilling).
        groups[name] = df.dropna().mean(axis=1)
        groups[name + "_members"] = df
    res = hydro.target_control(groups["target"], groups["control"])
    kind = "volume" if metric == "runoff_volume" else "flow" if metric == "season_flow" else "length"
    conv = {"volume": _vol, "flow": _flow, "length": _len}[kind]
    for k in ("target_mean", "control_mean", "residual_sd", "intercept"):
        if res.get(k) is not None:
            res[k] = conv(res[k], system)
    for row in res.get("series", []):
        row["target"], row["control"], row["residual"] = conv(row["target"], system), conv(row["control"], system), conv(row["residual"], system)
    labels = {"apr1_swe": "April 1 snow water equivalent", "peak_swe": "Peak snow water equivalent",
              "season_precip": "Seasonal precipitation", "runoff_volume": "Water-year runoff volume", "season_flow": "Seasonal mean streamflow"}
    return {
        "metric": metric, "metric_label": labels.get(metric, metric), "months": months, "unit_system": system,
        "units": units(system)[kind], **res,
        "members": {"target": target, "control": control},
        "member_years": {g: {c: int(groups[g + "_members"][c].notna().sum()) for c in groups[g + "_members"].columns} for g in ("target", "control")},
        "provenance": [_prov(src, meta, ["Group value = mean of members in years where all members report (no infilling)"], units(system)[kind])
                       for src, meta in provs.items()],
        "scope_note": "Calibration-period statistics only. This tool characterises how well the control predicts the target "
                      "historically and how large a change a future comparison could detect. It does not estimate any "
                      "seeding effect; that requires a pre-registered design and independent review.",
    }
