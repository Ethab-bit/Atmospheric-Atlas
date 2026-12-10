import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from geoalchemy2.shape import from_shape
from pydantic import BaseModel
from shapely.geometry import MultiPolygon, shape
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Region
from app.services import get_region, region_geojson

router = APIRouter(prefix="/api/regions", tags=["regions"])


def _row(r: Region) -> dict:
    return {"id": r.id, "kind": r.kind, "code": r.code, "name": r.name, "state": r.state, "area_km2": r.area_km2}


@router.get("")
def list_regions(kind: str | None = None, state: str | None = None, q: str | None = None,
                 limit: int = Query(200, le=5000), db: Session = Depends(get_db)):
    stmt = select(Region)
    if kind:
        stmt = stmt.where(Region.kind == kind)
    if state:
        stmt = stmt.where(Region.state == state.upper())
    if q:
        stmt = stmt.where(Region.name.ilike(f"%{q}%") | (Region.code == q.upper()))
    order = case({"state": 0, "county": 1, "huc8": 2, "huc10": 3}, value=Region.kind, else_=4)
    stmt = stmt.order_by(order, Region.name).limit(limit)
    return [_row(r) for r in db.scalars(stmt)]


@router.get("/geojson")
def regions_geojson(kind: str = "state", state: str | None = None, simplify: float = 0.01, db: Session = Depends(get_db)):
    """FeatureCollection of boundaries, simplified server-side for map display."""
    geom = func.ST_AsGeoJSON(func.ST_SimplifyPreserveTopology(Region.geom, simplify), 5)
    stmt = select(Region.id, Region.code, Region.name, Region.state, Region.kind, geom).where(Region.kind == kind)
    if state and kind in ("state", "county"):
        stmt = stmt.where(Region.state.in_([s.upper() for s in state.split(",")]))
    feats = [{"type": "Feature", "id": rid, "properties": {"id": rid, "code": code, "name": name, "state": st, "kind": k},
              "geometry": json.loads(g)} for rid, code, name, st, k, g in db.execute(stmt)]
    return {"type": "FeatureCollection", "features": feats,
            "attribution": "US Census Bureau Cartographic Boundary Files 2023 (1:5M)"}


@router.get("/at")
def region_at(lon: float, lat: float, db: Session = Depends(get_db)):
    """Regions containing a coordinate (state and county)."""
    pt = func.ST_SetSRID(func.ST_MakePoint(lon, lat), 4326)
    rows = db.scalars(select(Region).where(func.ST_Contains(Region.geom, pt), Region.kind.in_(["state", "county", "huc8", "huc10"]))
                     .order_by(case({"state": 0, "county": 1, "huc8": 2, "huc10": 3}, value=Region.kind)))
    return [_row(r) for r in rows]


@router.get("/{region_id}")
def region_detail(region_id: int, db: Session = Depends(get_db)):
    r = get_region(db, region_id)
    bbox = db.execute(select(func.ST_XMin(Region.geom), func.ST_YMin(Region.geom), func.ST_XMax(Region.geom),
                             func.ST_YMax(Region.geom)).where(Region.id == region_id)).one()
    return {**_row(r), "bbox": list(bbox), "geometry": region_geojson(r)}


class CustomRegionIn(BaseModel):
    name: str
    geometry: dict  # GeoJSON Polygon or MultiPolygon in EPSG:4326


@router.post("", status_code=201)
def create_custom(body: CustomRegionIn, db: Session = Depends(get_db)):
    try:
        g = shape(body.geometry)
    except Exception:
        raise HTTPException(400, "geometry must be a GeoJSON Polygon/MultiPolygon")
    if g.geom_type == "Polygon":
        g = MultiPolygon([g])
    if g.geom_type != "MultiPolygon" or not g.is_valid or g.is_empty:
        raise HTTPException(400, "invalid polygon (self-intersecting or empty)")
    minx, miny, maxx, maxy = g.bounds
    if not (-180 <= minx <= maxx <= 180 and -90 <= miny <= maxy <= 90):
        raise HTTPException(400, "coordinates must be lon/lat (EPSG:4326)")
    r = Region(kind="custom", code=f"custom-{uuid.uuid4().hex[:10]}", name=body.name.strip()[:200] or "Custom region",
               geom=from_shape(g, srid=4326))
    db.add(r)
    db.flush()
    r.area_km2 = db.scalar(select(func.ST_Area(func.Geography(Region.geom)) / 1e6).where(Region.id == r.id))
    db.commit()
    return _row(r)


@router.delete("/{region_id}", status_code=204)
def delete_custom(region_id: int, db: Session = Depends(get_db)):
    r = get_region(db, region_id)
    if r.kind != "custom":
        raise HTTPException(400, "only custom regions can be deleted")
    db.delete(r)
    db.commit()
