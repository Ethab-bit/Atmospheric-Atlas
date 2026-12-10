from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Project, ProjectItem, Region

router = APIRouter(prefix="/api/projects", tags=["projects"])


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = ""
    notes: str = ""
    start_date: date | None = None
    end_date: date | None = None
    region_ids: list[int] = []


class ItemIn(BaseModel):
    kind: str = Field(pattern="^(chart|map|export|report|document|note)$")
    title: str = Field(min_length=1, max_length=255)
    config: dict = {}


def _p(p: Project, db: Session, items: bool = False) -> dict:
    regions = [{"id": r.id, "name": r.name, "kind": r.kind} for r in db.scalars(select(Region).where(Region.id.in_(p.region_ids or [])))]
    d = {"id": p.id, "name": p.name, "description": p.description, "notes": p.notes, "start_date": p.start_date,
         "end_date": p.end_date, "regions": regions, "created_at": p.created_at, "updated_at": p.updated_at,
         "n_items": len(p.items)}
    if items:
        d["items"] = [{"id": i.id, "kind": i.kind, "title": i.title, "config": i.config, "created_at": i.created_at}
                      for i in sorted(p.items, key=lambda i: i.created_at, reverse=True)]
    return d


def _check_regions(db: Session, ids: list[int]):
    found = set(db.scalars(select(Region.id).where(Region.id.in_(ids))))
    missing = set(ids) - found
    if missing:
        raise HTTPException(400, f"unknown region ids {sorted(missing)}")


@router.get("")
def list_projects(db: Session = Depends(get_db)):
    return [_p(p, db) for p in db.scalars(select(Project).order_by(Project.updated_at.desc()))]


@router.post("", status_code=201)
def create_project(body: ProjectIn, db: Session = Depends(get_db)):
    _check_regions(db, body.region_ids)
    p = Project(**body.model_dump())
    db.add(p)
    db.commit()
    return _p(p, db, True)


@router.get("/{pid}")
def get_project(pid: int, db: Session = Depends(get_db)):
    p = db.get(Project, pid)
    if not p:
        raise HTTPException(404)
    return _p(p, db, True)


@router.put("/{pid}")
def update_project(pid: int, body: ProjectIn, db: Session = Depends(get_db)):
    p = db.get(Project, pid)
    if not p:
        raise HTTPException(404)
    _check_regions(db, body.region_ids)
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    db.commit()
    return _p(p, db, True)


@router.delete("/{pid}", status_code=204)
def delete_project(pid: int, db: Session = Depends(get_db)):
    p = db.get(Project, pid)
    if p:
        db.delete(p)
        db.commit()


@router.post("/{pid}/items", status_code=201)
def add_item(pid: int, body: ItemIn, db: Session = Depends(get_db)):
    p = db.get(Project, pid)
    if not p:
        raise HTTPException(404)
    i = ProjectItem(project_id=pid, **body.model_dump())
    db.add(i)
    db.commit()
    return {"id": i.id, "kind": i.kind, "title": i.title, "config": i.config, "created_at": i.created_at}


@router.delete("/{pid}/items/{iid}", status_code=204)
def delete_item(pid: int, iid: int, db: Session = Depends(get_db)):
    i = db.get(ProjectItem, iid)
    if i and i.project_id == pid:
        db.delete(i)
        db.commit()
