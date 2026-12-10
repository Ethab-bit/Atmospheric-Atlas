"""Database schema. See ARCHITECTURE.md for the entity diagram."""
from datetime import date, datetime, timezone

from geoalchemy2 import Geometry
from sqlalchemy import (JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DataSource(Base):
    """Central data-source registry. Every chart, layer and export references one of these."""
    __tablename__ = "data_sources"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    provider: Mapped[str] = mapped_column(String(255))
    # observed | gridded_observation | model | reanalysis | derived | boundary | demonstration
    data_type: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))  # integrated | planned
    url: Mapped[str] = mapped_column(Text)
    access_method: Mapped[str] = mapped_column(Text)
    authentication: Mapped[str] = mapped_column(Text)
    spatial_coverage: Mapped[str] = mapped_column(Text)
    temporal_coverage: Mapped[str] = mapped_column(Text)
    update_frequency: Mapped[str] = mapped_column(Text)
    spatial_resolution: Mapped[str] = mapped_column(Text)
    temporal_resolution: Mapped[str] = mapped_column(Text)
    variables: Mapped[list] = mapped_column(JSON, default=list)
    license: Mapped[str] = mapped_column(Text)
    citation: Mapped[str] = mapped_column(Text, default="")
    limitations: Mapped[list] = mapped_column(JSON, default=list)
    est_cost: Mapped[str] = mapped_column(Text, default="")


class DatasetRetrieval(Base):
    """Provenance log: one row per upstream fetch (or cache hit materialisation)."""
    __tablename__ = "dataset_retrievals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("data_sources.id"))
    request_key: Mapped[str] = mapped_column(String(255), index=True)
    url: Mapped[str] = mapped_column(Text)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    dataset_version: Mapped[str] = mapped_column(Text, default="")
    original_units: Mapped[str] = mapped_column(Text, default="")
    n_records: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64), default="")
    cache_path: Mapped[str] = mapped_column(Text, default="")


class Region(Base):
    __tablename__ = "regions"
    __table_args__ = (UniqueConstraint("kind", "code"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)  # state | county | huc8 | huc10 | custom
    code: Mapped[str] = mapped_column(String(32))  # UT, UT-035, custom-<uuid>
    name: Mapped[str] = mapped_column(String(255), index=True)
    state: Mapped[str | None] = mapped_column(String(2), index=True)
    state_fips: Mapped[str | None] = mapped_column(String(2))
    county_fips: Mapped[str | None] = mapped_column(String(3))
    area_km2: Mapped[float | None] = mapped_column(Float)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("data_sources.id"))
    geom = mapped_column(Geometry("MULTIPOLYGON", srid=4326, spatial_index=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Station(Base):
    __tablename__ = "stations"
    # GHCN-D and IGRA2 share some identifiers (e.g. USW00023012), so the key is (network, id).
    network: Mapped[str] = mapped_column(String(16), primary_key=True)  # ghcnd | igra2
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    state: Mapped[str | None] = mapped_column(String(2), index=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    elevation_m: Mapped[float | None] = mapped_column(Float)
    first_year: Mapped[int | None] = mapped_column(Integer)
    last_year: Mapped[int | None] = mapped_column(Integer)
    elements: Mapped[list] = mapped_column(JSON, default=list)
    # Network-specific metadata (e.g. HUC12, drainage area, county).
    extra: Mapped[dict] = mapped_column(JSON, default=dict)
    geom = mapped_column(Geometry("POINT", srid=4326, spatial_index=True))


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    region_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    items: Mapped[list["ProjectItem"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class ProjectItem(Base):
    """Saved chart / map configuration / export / report / document link inside a project."""
    __tablename__ = "project_items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(32))  # chart | map | export | report | document | note
    title: Mapped[str] = mapped_column(String(255))
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    project: Mapped[Project] = relationship(back_populates="items")


class MarketOrganization(Base):
    """Commercial landscape records. Manual entry / CSV import only; every field is user-sourced."""
    __tablename__ = "market_organizations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    category: Mapped[str] = mapped_column(String(64), default="")
    geographic_coverage: Mapped[str] = mapped_column(Text, default="")
    website: Mapped[str] = mapped_column(Text, default="")
    contact: Mapped[str] = mapped_column(Text, default="")
    program_description: Mapped[str] = mapped_column(Text, default="")
    known_contract_value_usd: Mapped[float | None] = mapped_column(Float)
    contract_start: Mapped[date | None] = mapped_column(Date)
    contract_end: Mapped[date | None] = mapped_column(Date)
    existing_contractors: Mapped[str] = mapped_column(Text, default="")
    funding_sources: Mapped[str] = mapped_column(Text, default="")
    source_links: Mapped[list] = mapped_column(JSON, default=list)
    verification_date: Mapped[date | None] = mapped_column(Date)
    research_notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Job(Base):
    """Background job for large downloads (e.g. IGRA period-of-record archives)."""
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(64))
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued|running|done|failed
    message: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
