from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app import services
from app.db import get_db
from app.reports import build_region_report

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/region/{region_id}.pdf")
def region_report(region_id: int, start: str | None = None, end: str | None = None,
                  units: str = Query("imperial", pattern="^(metric|imperial)$"), include_normals: bool = True,
                  db: Session = Depends(get_db)):
    s = services.summary(db, region_id, start, end, units)
    n = services.normals(db, region_id, units) if include_normals else None
    pdf = build_region_report(s, n)
    fname = f"{s['region']['name'].replace(' ', '_').replace(',', '')}_report.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{fname}"'})
