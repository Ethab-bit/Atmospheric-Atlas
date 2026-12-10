import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters import ghcn
from app.db import get_db
from app.models import Region, Station
from app.provenance import provenance_from_registry
from app.registry import get_source
from app.science import stats
from app.science.units import to_display, unit_label

router = APIRouter(prefix="/api/stations", tags=["stations"])


def stations_in_region_stmt(region_id: int, network: str):
    """Geographic filter: stations whose point lies within the region polygon (PostGIS ST_Within)."""
    reg = select(Region.geom).where(Region.id == region_id).scalar_subquery()
    return select(Station).where(Station.network == network, func.ST_Within(Station.geom, reg))


@router.get("")
def list_stations(region_id: int | None = None, network: str = Query("ghcnd", pattern="^(ghcnd|igra2|snotel|usgs)$"),
                  min_years: int = 0, active_since: int | None = None, element: str | None = None,
                  db: Session = Depends(get_db)):
    stmt = stations_in_region_stmt(region_id, network) if region_id else select(Station).where(Station.network == network)
    if min_years:
        stmt = stmt.where((Station.last_year - Station.first_year + 1) >= min_years)
    if active_since:
        stmt = stmt.where(Station.last_year >= active_since)
    rows = list(db.scalars(stmt.limit(5000)))
    if element:
        rows = [r for r in rows if element in (r.elements or [])]
    feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [r.lon, r.lat]},
              "properties": {"id": r.id, "network": r.network, "name": r.name, "state": r.state,
                             "elevation_m": r.elevation_m, "first_year": r.first_year, "last_year": r.last_year,
                             "elements": r.elements, **(r.extra or {})}} for r in rows]
    src = {"ghcnd": "noaa-ghcnd", "igra2": "noaa-igra2", "snotel": "usda-snotel", "usgs": "usgs-water"}[network]
    return {"type": "FeatureCollection", "features": feats, "source_id": src, "count": len(feats)}


@router.get("/{station_id}/monthly")
def station_monthly(station_id: str, start: str | None = None, end: str | None = None,
                    units: str = Query("metric", pattern="^(metric|imperial)$"), db: Session = Depends(get_db)):
    st = db.get(Station, ("ghcnd", station_id))
    if not st:
        raise HTTPException(404, "GHCN-D station not in catalogue")
    df, meta = ghcn.get_monthly(station_id)
    if start:
        df = df[df.index >= pd.Timestamp(start + "-01")]
    if end:
        df = df[df.index <= pd.Timestamp(end + "-01")]
    prov = provenance_from_registry(get_source("noaa-ghcnd"), url=meta["url"], retrieved_at=meta["retrieved_at"],
                                    dataset_version=meta.get("dataset_version", ""), original_units=meta.get("original_units", ""),
                                    processing=["Monthly values as published in GSOM; months with missing days are flagged, not filled"])
    series = {}
    for el, (q, _) in ghcn.ELEMENTS.items():
        if el not in df:
            continue
        rows = []
        for d, r in df.iterrows():
            v = r[el]
            if pd.isna(v):
                continue
            md = r.get(f"{el}_missing_days")
            rows.append({"date": d.strftime("%Y-%m"), "value": to_display(float(v), q, units),
                         "missing_days": None if pd.isna(md) else int(md)})
        ann = None
        if rows and q != "temperature":
            s = pd.Series([x["value"] for x in rows if not x["missing_days"]],
                          index=pd.DatetimeIndex([x["date"] + "-01" for x in rows if not x["missing_days"]]))
            a = stats.annual_aggregate(s, "sum")
            # Snowfall: water-year style seasons are planned; here calendar-year totals of complete years.
            ann = [{"year": int(y), "value": float(v.value)} for y, v in a[a["complete"]].iterrows()]
        series[el] = {"units": unit_label(q, units), "data": rows, "annual_complete_years": ann}
    return {"station": {"id": st.id, "name": st.name, "state": st.state, "lat": st.lat, "lon": st.lon,
                        "elevation_m": st.elevation_m}, "unit_system": units, "series": series,
            "provenance": prov.model_dump(mode="json")}
