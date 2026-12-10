import io

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app import services
from app.db import get_db

router = APIRouter(prefix="/api/climate", tags=["climate"])
Units = Query("metric", pattern="^(metric|imperial)$")


# Declared before /{region_id}/... routes so 'compare' is not parsed as a region id.
@router.get("/compare/summary")
def compare(region_ids: str, start: str | None = None, end: str | None = None, units: str = Units,
            db: Session = Depends(get_db)):
    ids = [int(x) for x in region_ids.split(",") if x.strip()]
    if not 1 <= len(ids) <= 8:
        raise HTTPException(400, "compare 1 to 8 regions")
    out = []
    for rid in ids:
        s = services.summary(db, rid, start, end, units)
        out.append({k: s[k] for k in ("region", "period", "annual_precipitation", "annual_temperature",
                                      "seasonal_precipitation", "drought", "coverage", "monthly_precipitation_climatology")})
    return {"unit_system": units, "regions": out,
            "note": "Variables are shown side by side. No composite or suitability score is computed (no validated methodology)."}


@router.get("/{region_id}/monthly")
def monthly(region_id: int, variables: str = "pcp,tavg", start: str | None = None, end: str | None = None,
            units: str = Units, db: Session = Depends(get_db)):
    return services.monthly(db, region_id, [v.strip() for v in variables.split(",") if v.strip()], start, end, units)


@router.get("/{region_id}/summary")
def summary(region_id: int, start: str | None = None, end: str | None = None, units: str = Units,
            db: Session = Depends(get_db)):
    return services.summary(db, region_id, start, end, units)


@router.get("/{region_id}/normals")
def normals(region_id: int, units: str = Units, db: Session = Depends(get_db)):
    return services.normals(db, region_id, units)


@router.get("/{region_id}/export.csv")
def export_csv(region_id: int, variables: str = "pcp,tavg,pdsi", start: str | None = None, end: str | None = None,
               units: str = Units, db: Session = Depends(get_db)):
    m = services.monthly(db, region_id, [v.strip() for v in variables.split(",")], start, end, units)
    frames = []
    for s in m["series"]:
        df = pd.DataFrame(s["data"]).rename(columns={"value": f"{s['variable']}_{s['units']}"}).set_index("date")
        frames.append(df)
    df = pd.concat(frames, axis=1).sort_index()
    buf = io.StringIO()
    p = m["series"][0]["provenance"]
    buf.write(f"# Region: {m['region']['name']} ({m['region']['kind']})\n")
    buf.write(f"# Source: {p['source_name']} | {p['data_type']} | {p['url']}\n")
    buf.write(f"# Dataset version: {p['dataset_version']} | Retrieved: {p['retrieved_at']}\n")
    buf.write(f"# Citation: {p['citation']}\n")
    buf.write("# Processing: " + "; ".join(p["processing"]) + "\n")
    buf.write("# Limitations: " + " ".join(p["limitations"]) + "\n")
    df.to_csv(buf)
    name = f"{m['region']['name'].replace(' ', '_').replace(',', '')}_monthly_{units}.csv"
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{name}"'})
