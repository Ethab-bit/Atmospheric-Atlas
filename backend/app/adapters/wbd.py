"""USGS Watershed Boundary Dataset via The National Map ArcGIS REST service."""
from __future__ import annotations

from app.cache import http_get
from app.config import get_settings

LAYERS = {"huc6": 3, "huc8": 4, "huc10": 5}


def fetch(level: str, states: list[str], simplify_deg: float = 0.002) -> list[dict]:
    """GeoJSON features for hydrologic units touching any of `states` (WBD 'states' attribute)."""
    layer = LAYERS[level]
    url = f"{get_settings().wbd_base}/{layer}/query"
    where = " OR ".join(f"states LIKE '%{s}%'" for s in states)
    feats, offset = [], 0
    while True:
        r = http_get(url, params={"where": where, "outFields": f"{level},name,states,areasqkm", "returnGeometry": "true",
                                  "outSR": 4326, "maxAllowableOffset": simplify_deg, "f": "geojson",
                                  "resultOffset": offset, "resultRecordCount": 200, "orderByFields": level})
        d = r.json()
        batch = d.get("features", [])
        feats += batch
        if len(batch) < 200 and not d.get("exceededTransferLimit"):
            break
        offset += len(batch)
        if not batch:
            break
    return feats
