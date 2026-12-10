"""Provenance model attached to every analytical response."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class Provenance(BaseModel):
    source_id: str = Field(description="Key into the data-source registry (/api/sources)")
    source_name: str
    data_type: str = Field(description="observed | gridded_observation | model | reanalysis | derived")
    url: str
    dataset_version: str = ""
    retrieved_at: datetime
    original_units: str = ""
    output_units: str = ""
    spatial_resolution: str = ""
    temporal_resolution: str = ""
    processing: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    citation: str = ""


def provenance_from_registry(source, *, url: str, retrieved_at: datetime, dataset_version: str = "",
                             original_units: str = "", output_units: str = "",
                             processing: list[str] | None = None,
                             extra_limitations: list[str] | None = None) -> Provenance:
    return Provenance(
        source_id=source["id"], source_name=source["name"], data_type=source["data_type"], url=url,
        dataset_version=dataset_version, retrieved_at=retrieved_at, original_units=original_units,
        output_units=output_units, spatial_resolution=source["spatial_resolution"],
        temporal_resolution=source["temporal_resolution"], processing=processing or [],
        limitations=list(source.get("limitations", [])) + list(extra_limitations or []),
        citation=source.get("citation", ""))
