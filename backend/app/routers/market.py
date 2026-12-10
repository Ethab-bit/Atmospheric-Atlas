"""Market intelligence records: manual entry and CSV import. Nothing is pre-populated."""
import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import MarketOrganization

router = APIRouter(prefix="/api/market", tags=["market"])
CATEGORIES = ["government_agency", "water_authority", "irrigation_district", "hydroelectric_utility", "agricultural_org",
              "weather_modification_program", "weather_tech_company", "research_institution", "procurement_opportunity", "other"]
FIELDS = [c.name for c in MarketOrganization.__table__.columns if c.name not in ("id", "created_at")]


class OrgIn(BaseModel):
    name: str
    category: str = "other"
    geographic_coverage: str = ""
    website: str = ""
    contact: str = ""
    program_description: str = ""
    known_contract_value_usd: float | None = None
    contract_start: date | None = None
    contract_end: date | None = None
    existing_contractors: str = ""
    funding_sources: str = ""
    source_links: list[str] = []
    verification_date: date | None = None
    research_notes: str = ""


def _o(o):
    return {c.name: getattr(o, c.name) for c in MarketOrganization.__table__.columns}


@router.get("/categories")
def categories():
    return CATEGORIES


@router.get("/organizations")
def list_orgs(category: str | None = None, q: str | None = None, db: Session = Depends(get_db)):
    stmt = select(MarketOrganization).order_by(MarketOrganization.name)
    if category:
        stmt = stmt.where(MarketOrganization.category == category)
    if q:
        stmt = stmt.where(MarketOrganization.name.ilike(f"%{q}%") | MarketOrganization.geographic_coverage.ilike(f"%{q}%"))
    return [_o(o) for o in db.scalars(stmt)]


@router.post("/organizations", status_code=201)
def create_org(body: OrgIn, db: Session = Depends(get_db)):
    if body.category not in CATEGORIES:
        raise HTTPException(400, f"category must be one of {CATEGORIES}")
    o = MarketOrganization(**body.model_dump())
    db.add(o)
    db.commit()
    return _o(o)


@router.put("/organizations/{oid}")
def update_org(oid: int, body: OrgIn, db: Session = Depends(get_db)):
    o = db.get(MarketOrganization, oid)
    if not o:
        raise HTTPException(404)
    for k, v in body.model_dump().items():
        setattr(o, k, v)
    db.commit()
    return _o(o)


@router.delete("/organizations/{oid}", status_code=204)
def delete_org(oid: int, db: Session = Depends(get_db)):
    o = db.get(MarketOrganization, oid)
    if o:
        db.delete(o)
        db.commit()


def parse_csv(text: str) -> tuple[list[OrgIn], list[str]]:
    """Columns match model field names; source_links separated by ';'. Returns (rows, errors)."""
    rows, errors = [], []
    for i, rec in enumerate(csv.DictReader(io.StringIO(text)), start=2):
        rec = {k.strip(): (v or "").strip() for k, v in rec.items() if k}
        if not rec.get("name"):
            errors.append(f"line {i}: missing name")
            continue
        try:
            data = {k: v for k, v in rec.items() if k in FIELDS and v != ""}
            if "source_links" in data:
                data["source_links"] = [s.strip() for s in data["source_links"].split(";") if s.strip()]
            data.setdefault("category", "other")
            if data["category"] not in CATEGORIES:
                raise ValueError(f"unknown category {data['category']}")
            rows.append(OrgIn(**data))
        except Exception as e:
            errors.append(f"line {i}: {e}")
    return rows, errors


@router.post("/organizations/import")
async def import_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    text = (await file.read()).decode("utf-8-sig")
    rows, errors = parse_csv(text)
    for r in rows:
        db.add(MarketOrganization(**r.model_dump()))
    db.commit()
    return {"imported": len(rows), "errors": errors}


@router.get("/organizations/template.csv")
def template():
    buf = io.StringIO()
    csv.writer(buf).writerow(FIELDS)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="market_organizations_template.csv"'})
