from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import DatasetRetrieval, DataSource, Job

router = APIRouter(prefix="/api", tags=["sources"])


def _src(s: DataSource) -> dict:
    return {c.name: getattr(s, c.name) for c in DataSource.__table__.columns}


@router.get("/sources")
def list_sources(db: Session = Depends(get_db)):
    return [_src(s) for s in db.scalars(select(DataSource).order_by(DataSource.status, DataSource.name))]


@router.get("/sources/{source_id}")
def get_source(source_id: str, db: Session = Depends(get_db)):
    s = db.get(DataSource, source_id)
    if not s:
        raise HTTPException(404)
    return _src(s)


@router.get("/retrievals")
def retrievals(limit: int = 100, db: Session = Depends(get_db)):
    rows = db.scalars(select(DatasetRetrieval).order_by(DatasetRetrieval.retrieved_at.desc()).limit(limit))
    return [{c.name: getattr(r, c.name) for c in DatasetRetrieval.__table__.columns} for r in rows]


@router.get("/jobs/{job_id}")
def job(job_id: int, db: Session = Depends(get_db)):
    j = db.get(Job, job_id)
    if not j:
        raise HTTPException(404)
    return {c.name: getattr(j, c.name) for c in Job.__table__.columns}
