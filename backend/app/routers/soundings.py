import io
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.adapters import igra
from app.db import SessionLocal, get_db
from app.models import Job, Station
from app.provenance import provenance_from_registry
from app.registry import get_source
from app.science import sounding as snd

router = APIRouter(prefix="/api/soundings", tags=["soundings"])
Archive = Query("y2d", pattern="^(y2d|por)$")


def _prov(meta: dict, processing: list[str]):
    return provenance_from_registry(get_source("noaa-igra2"), url=meta["url"], retrieved_at=meta["retrieved_at"],
                                    dataset_version=meta.get("dataset_version", ""), original_units=meta.get("original_units", ""),
                                    output_units="hPa, m, degC, %, m/s", processing=processing).model_dump(mode="json")


@router.get("/stations")
def demo_stations(db: Session = Depends(get_db)):
    out = []
    for sid, label in igra.DEMO_STATIONS.items():
        st = db.get(Station, ("igra2", sid))
        if st:
            out.append({"id": sid, "label": label, "name": st.name, "lat": st.lat, "lon": st.lon,
                        "elevation_m": st.elevation_m, "first_year": st.first_year, "last_year": st.last_year})
    return out


def _load(station_id: str, archive: str):
    if not station_id.startswith("US") or len(station_id) != 11:
        raise HTTPException(400, "invalid IGRA2 station id")
    try:
        return igra.load_station(station_id, archive)
    except Exception as e:
        raise HTTPException(502, f"IGRA2 download failed for {station_id} ({archive}): {e}")


@router.get("/{station_id}/list")
def list_soundings(station_id: str, archive: str = Archive, start: str | None = None, end: str | None = None):
    h, _, meta = _load(station_id, archive)
    if start:
        h = h[h["time"] >= pd.Timestamp(start, tz="UTC")]
    if end:
        h = h[h["time"] <= pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)]
    return {"station_id": station_id, "archive": archive, "count": int(len(h)),
            "soundings": [{"id": r.sounding_id, "time": r.time.isoformat(), "levels": int(r.numlev)} for r in h.itertuples()][-2000:],
            "provenance": _prov(meta, [])}


@router.get("/{station_id}/{sounding_id}")
def get_sounding(station_id: str, sounding_id: str, archive: str = Archive):
    _, lv, meta = _load(station_id, archive)
    d = igra.get_sounding(lv, sounding_id)
    if d.empty:
        raise HTTPException(404, "sounding not found")
    d["height_m"] = snd.fill_heights(d)
    diag = snd.diagnostics(d)
    w = snd.wind_components(d)
    cols = ["pressure_hpa", "height_m", "temperature_c", "dewpoint_c", "rh_pct", "wind_dir_deg", "wind_speed_ms",
            "lvltyp1", "lvltyp2", "tflag"]
    levels = d[cols].replace({np.nan: None}).to_dict(orient="records")
    return {"station_id": station_id, "sounding_id": sounding_id, "kind": "observed (radiosonde)",
            "levels": levels, "winds": w.to_dict(orient="records"), "diagnostics": diag,
            "provenance": _prov(meta, ["Parsed IGRA2 fixed-width format; -9999/-8888 treated as missing",
                                       "Dewpoint = temperature - reported dewpoint depression",
                                       "Missing geopotential heights interpolated linearly in ln(p)",
                                       "Diagnostics computed with MetPy (see diagnostics.methods)"])}


@router.get("/{station_id}/{sounding_id}/export.csv")
def export_sounding(station_id: str, sounding_id: str, archive: str = Archive):
    _, lv, meta = _load(station_id, archive)
    d = igra.get_sounding(lv, sounding_id)
    if d.empty:
        raise HTTPException(404, "sounding not found")
    buf = io.StringIO()
    buf.write(f"# IGRA2 station {station_id}, sounding {sounding_id} UTC (observed)\n# Source: {meta['url']}\n"
              f"# Retrieved: {meta['retrieved_at']}\n# Citation: {get_source('noaa-igra2')['citation']}\n")
    d.to_csv(buf, index=False)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{station_id}_{sounding_id}.csv"'})


@router.get("/{station_id}/climatology/freezing-level")
def freezing_level_series(station_id: str, archive: str = Archive, start: str | None = None, end: str | None = None,
                          hour: int | None = Query(None, ge=0, le=23)):
    """Lowest freezing level and -10C level height for each sounding in the window (observed only)."""
    h, lv, meta = _load(station_id, archive)
    if start:
        h = h[h["time"] >= pd.Timestamp(start, tz="UTC")]
    if end:
        h = h[h["time"] <= pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)]
    if hour is not None:
        h = h[h["time"].dt.hour == hour]
    if len(h) > 3000:
        raise HTTPException(400, "window too large (max 3000 soundings); narrow the date range")
    ids = set(h["sounding_id"])
    sub = lv[lv["sounding_id"].isin(ids) & lv["pressure_hpa"].notna() & lv["temperature_c"].notna()]
    out = []
    for sid, g in sub.groupby("sounding_id"):
        g = g.sort_values("pressure_hpa", ascending=False).drop_duplicates("pressure_hpa")
        z = snd.fill_heights(g).values
        t = g["temperature_c"].values
        f0 = snd.level_crossings(z, t, 0.0)
        f10 = snd.level_crossings(z, t, -10.0)
        out.append({"id": sid, "time": datetime.strptime(sid, "%Y%m%d%H").replace(tzinfo=timezone.utc).isoformat(),
                    "freezing_level_m": f0[0] if f0 else None,
                    "surface_below_freezing": bool(t[0] < 0) if len(t) else None,
                    "minus10c_level_m": f10[0] if f10 else None})
    return {"station_id": station_id, "count": len(out), "data": out,
            "method": "Lowest height (m above sea level) where the observed temperature profile crosses 0C / -10C",
            "provenance": _prov(meta, ["Per-sounding level crossings by linear interpolation in height"])}


def _run_archive_job(job_id: int, station_id: str):
    with SessionLocal() as db:
        job = db.get(Job, job_id)
        job.status = "running"
        db.commit()
        try:
            h, _, _ = igra.load_station(station_id, "por")
            job.status, job.message = "done", f"{len(h)} soundings cached"
        except Exception as e:  # pragma: no cover
            job.status, job.message = "failed", str(e)
        job.finished_at = datetime.now(timezone.utc)
        db.commit()


@router.post("/{station_id}/archive", status_code=202)
def fetch_archive(station_id: str, bg: BackgroundTasks, db: Session = Depends(get_db)):
    """Download the period-of-record archive (~90 MB) in the background."""
    job = Job(kind="igra_por", params={"station_id": station_id})
    db.add(job)
    db.commit()
    bg.add_task(_run_archive_job, job.id, station_id)
    return {"job_id": job.id, "status": job.status}
