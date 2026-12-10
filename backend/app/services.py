"""Analysis services shared by routers and the report generator."""
from __future__ import annotations

import pandas as pd
from fastapi import HTTPException
from geoalchemy2.shape import to_shape
from shapely.geometry import mapping
from sqlalchemy.orm import Session

from app.adapters import nclimdiv, prism
from app.models import Region
from app.provenance import Provenance, provenance_from_registry
from app.registry import get_source
from app.science import stats
from app.science.units import to_display, to_display_delta, unit_label

QUANTITY = {"pcp": "precipitation", "tavg": "temperature", "tmax": "temperature", "tmin": "temperature", "pdsi": "index"}
LABEL = {"pcp": "Precipitation", "tavg": "Average temperature", "tmax": "Maximum temperature",
         "tmin": "Minimum temperature", "pdsi": "Palmer Drought Severity Index"}


def get_region(db: Session, region_id: int) -> Region:
    r = db.get(Region, region_id)
    if not r:
        raise HTTPException(404, "region not found")
    return r


def region_geojson(r: Region) -> dict:
    return mapping(to_shape(r.geom))


def parse_period(start: str | None, end: str | None, last_available: pd.Timestamp | None = None) -> tuple[pd.Timestamp, pd.Timestamp]:
    e = pd.Timestamp(end + "-01") if end else (last_available or pd.Timestamp.now().normalize().replace(day=1))
    s = pd.Timestamp(start + "-01") if start else e - pd.DateOffset(years=30) + pd.DateOffset(months=1)
    if s > e:
        raise HTTPException(400, "start must be before end")
    return s, e


def nclimdiv_series(r: Region, variable: str) -> tuple[pd.Series, Provenance]:
    if r.kind not in ("state", "county"):
        raise HTTPException(422, f"nClimDiv time series are only available for states and counties, not '{r.kind}' regions. "
                                 "Custom polygons use PRISM normals and station observations.")
    expected = r.name.split(",")[0].replace(" County", "") if r.kind == "county" else r.name
    try:
        s, meta = nclimdiv.get_series(r.kind, r.code, variable, expected_name=expected)
    except nclimdiv.NClimDivError as e:
        raise HTTPException(502, str(e))
    q = QUANTITY[variable]
    prov = provenance_from_registry(
        get_source("noaa-nclimdiv"), url=meta["url"], retrieved_at=meta["retrieved_at"],
        dataset_version=meta.get("dataset_version", ""), original_units=meta.get("original_units", ""),
        output_units=unit_label(q, "metric"),
        processing=[f"Upstream series: '{meta.get('title', '')}'",
                    "Converted inches->mm (x25.4) / degF->degC ((F-32)x5/9)" if q != "index" else "No unit conversion (dimensionless index)"])
    return s, prov


def monthly(db: Session, region_id: int, variables: list[str], start: str | None, end: str | None, system: str) -> dict:
    r = get_region(db, region_id)
    out = {"region": {"id": r.id, "name": r.name, "kind": r.kind}, "unit_system": system, "series": []}
    for v in variables:
        if v not in QUANTITY:
            raise HTTPException(400, f"unknown variable {v}")
        s, prov = nclimdiv_series(r, v)
        a, b = parse_period(start, end, s.index.max())
        sub = s[(s.index >= a) & (s.index <= b)]
        q = QUANTITY[v]
        prov.output_units = unit_label(q, system)
        out["series"].append({
            "variable": v, "label": LABEL[v], "units": unit_label(q, system),
            "start": a.strftime("%Y-%m"), "end": b.strftime("%Y-%m"),
            "data": [{"date": d.strftime("%Y-%m"), "value": round(to_display(x, q, system), 4)} for d, x in sub.items()],
            "coverage": stats.coverage(sub, a, b), "provenance": prov.model_dump(mode="json")})
    return out


def _disp_dist(d: dict, q: str, system: str) -> dict:
    out = dict(d)
    for k in ("mean", "min", "max", "p10", "p25", "p50", "p75", "p90"):
        if out.get(k) is not None:
            out[k] = to_display(out[k], q, system)
    if out.get("std") is not None:
        out["std"] = to_display_delta(out["std"], q, system)
    return out


def summary(db: Session, region_id: int, start: str | None, end: str | None, system: str) -> dict:
    """Dashboard / report summary for a state or county. Every block carries provenance."""
    r = get_region(db, region_id)
    pcp, prov_p = nclimdiv_series(r, "pcp")
    tavg, prov_t = nclimdiv_series(r, "tavg")
    pdsi, prov_d = nclimdiv_series(r, "pdsi")
    a, b = parse_period(start, end, pcp.index.max())
    win = lambda s: s[(s.index >= a) & (s.index <= b)]  # noqa: E731
    pw, tw, dw = win(pcp), win(tavg), win(pdsi)
    ann_p = stats.annual_aggregate(pw, "sum")
    ann_t = stats.annual_aggregate(tw, "mean")
    comp_p = ann_p[ann_p["complete"]]["value"]
    comp_t = ann_t[ann_t["complete"]]["value"]
    tp, tt = stats.linear_trend(comp_p), stats.linear_trend(comp_t)
    if tp:
        tp["slope_per_decade"] = to_display_delta(tp["slope_per_decade"], "precipitation", system)
    if tt:
        tt["slope_per_decade"] = to_display_delta(tt["slope_per_decade"], "temperature", system)
    seasons = stats.seasonal_totals(pw)
    for v in seasons.values():
        if v["mean_total"] is not None:
            v["mean_total"] = to_display(v["mean_total"], "precipitation", system)
    clim = [_disp_dist(d, "precipitation", system) for d in stats.monthly_climatology(pw)]
    for p in (prov_p, prov_t):
        p.output_units = unit_label("precipitation" if p is prov_p else "temperature", system)
    return {
        "region": {"id": r.id, "name": r.name, "kind": r.kind, "code": r.code, "area_km2": r.area_km2},
        "period": {"start": a.strftime("%Y-%m"), "end": b.strftime("%Y-%m")}, "unit_system": system,
        "annual_precipitation": {
            "units": unit_label("precipitation", system),
            "distribution": _disp_dist(stats.distribution(comp_p), "precipitation", system),
            "trend": tp,
            "by_year": [{"year": int(y), "value": to_display(v.value, "precipitation", system), "complete": bool(v.complete),
                         "n_months": int(v.n_months)} for y, v in ann_p.iterrows()],
            "provenance": prov_p.model_dump(mode="json")},
        "annual_temperature": {
            "units": unit_label("temperature", system),
            "distribution": _disp_dist(stats.distribution(comp_t), "temperature", system),
            "trend": tt,
            "by_year": [{"year": int(y), "value": to_display(v.value, "temperature", system), "complete": bool(v.complete),
                         "n_months": int(v.n_months)} for y, v in ann_t.iterrows()],
            "provenance": prov_t.model_dump(mode="json")},
        "monthly_precipitation_climatology": {"units": unit_label("precipitation", system), "months": clim,
                                              "provenance": prov_p.model_dump(mode="json")},
        "seasonal_precipitation": {"units": unit_label("precipitation", system), "seasons": seasons,
                                   "method": "Meteorological seasons; December counted in the following year's DJF; complete seasons only",
                                   "provenance": prov_p.model_dump(mode="json")},
        "drought": {**stats.pdsi_frequency(dw), "provenance": prov_d.model_dump(mode="json")},
        "coverage": {"pcp": stats.coverage(pw, a, b), "tavg": stats.coverage(tw, a, b), "pdsi": stats.coverage(dw, a, b)},
    }


def normals(db: Session, region_id: int, system: str) -> dict:
    """PRISM 1991-2020 area-averaged normals; works for any polygon including custom ones."""
    r = get_region(db, region_id)
    g = region_geojson(r)
    result = {"region": {"id": r.id, "name": r.name, "kind": r.kind}, "unit_system": system, "period": "1991-2020"}
    months = {}
    meta = None
    for var, q in (("ppt", "precipitation"), ("tmean", "temperature")):
        ann, meta = prism.zonal_mean(g, var, "14")
        result[f"annual_{var}"] = {**ann, "value": to_display(ann["value"], q, system), "units": unit_label(q, system),
                                   "min": to_display(ann.get("min"), q, system), "max": to_display(ann.get("max"), q, system)}
        months[var] = []
        for m in range(1, 13):
            mv, _ = prism.zonal_mean(g, var, f"{m:02d}")
            months[var].append({"month": m, "value": to_display(mv["value"], q, system)})
    result["monthly"] = months
    result["units"] = {"ppt": unit_label("precipitation", system), "tmean": unit_label("temperature", system)}
    prov = provenance_from_registry(get_source("prism-normals"), url=meta["url"], retrieved_at=meta["retrieved_at"],
                                    dataset_version=meta.get("dataset_version", ""), original_units="mm, degC",
                                    output_units=f"{result['units']['ppt']}, {result['units']['tmean']}",
                                    processing=["Cells whose centre lies inside the polygon (rasterio.mask)",
                                                "Mean weighted by cos(latitude) to account for cell area"])
    if result["annual_ppt"]["n_cells"] < 10:
        prov.limitations.append("Fewer than 10 grid cells in this polygon; the average represents very few 4 km cells.")
    result["provenance"] = prov.model_dump(mode="json")
    return result
