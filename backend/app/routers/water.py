from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import water
from app.db import get_db
from app.science.units import json_safe

router = APIRouter(prefix="/api/water", tags=["water"])
Units = Query("imperial", pattern="^(metric|imperial)$")


@router.get("/snow/region/{region_id}")
def snow_region(region_id: int, date: str | None = None, units: str = Units, db: Session = Depends(get_db)):
    return json_safe(water.snow_region(db, region_id, units, date))


@router.get("/snow/{triplet}")
def snow_site(triplet: str, units: str = Units, db: Session = Depends(get_db)):
    return json_safe(water.snow_site(db, triplet, units))


@router.get("/flow/{site_id}")
def flow_site(site_id: str, units: str = Units, db: Session = Depends(get_db)):
    return json_safe(water.flow_site(db, site_id, units))


class Member(BaseModel):
    kind: str = Field(pattern="^(snotel|usgs|region)$")
    id: str
    label: str | None = None


class TargetControlIn(BaseModel):
    metric: str = Field(pattern="^(apr1_swe|peak_swe|season_precip|runoff_volume|season_flow)$")
    target: list[Member]
    control: list[Member]
    months: list[int] = [11, 12, 1, 2, 3]
    start_wy: int | None = None
    end_wy: int | None = None
    units: str = Field("imperial", pattern="^(metric|imperial)$")


@router.post("/target-control")
def target_control(body: TargetControlIn, db: Session = Depends(get_db)):
    months = [m for m in body.months if 1 <= m <= 12]
    return json_safe(water.target_control(db, [m.model_dump() for m in body.target], [m.model_dump() for m in body.control],
                                body.metric, months, body.start_wy, body.end_wy, body.units))
