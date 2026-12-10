from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from app.adapters import prism
from app.registry import get_source

router = APIRouter(prefix="/api/layers", tags=["layers"])

# Default overlay window: Intermountain West demo markets (W, S, E, N).
DEFAULT_BBOX = (-125.0, 31.0, -100.0, 49.5)

LAYERS = [
    {"id": "prism-ppt-annual", "name": "Annual precipitation normal 1991-2020", "kind": "raster", "source_id": "prism-normals",
     "var": "ppt", "units": "mm", "status": "available"},
    {"id": "prism-tmean-annual", "name": "Mean temperature normal 1991-2020", "kind": "raster", "source_id": "prism-normals",
     "var": "tmean", "units": "degC", "status": "available"},
    {"id": "boundaries-state", "name": "State boundaries", "kind": "vector", "source_id": "census-cb", "status": "available"},
    {"id": "boundaries-county", "name": "County boundaries", "kind": "vector", "source_id": "census-cb", "status": "available"},
    {"id": "stations-ghcnd", "name": "GHCN-Daily weather stations", "kind": "vector", "source_id": "noaa-ghcnd", "status": "available"},
    {"id": "stations-igra2", "name": "Radiosonde launch sites (IGRA2)", "kind": "vector", "source_id": "noaa-igra2", "status": "available"},
    {"id": "boundaries-huc8", "name": "Watersheds (WBD HUC8)", "kind": "vector", "source_id": "usgs-wbd", "status": "available"},
    {"id": "stations-snotel", "name": "SNOTEL snowpack sites", "kind": "vector", "source_id": "usda-snotel", "status": "available"},
    {"id": "stations-usgs", "name": "USGS streamflow gauges", "kind": "vector", "source_id": "usgs-water", "status": "available"},
    {"id": "terrain", "name": "Terrain hillshade", "kind": "raster-dem", "source_id": "aws-terrain", "status": "available"},
    {"id": "drought-usdm", "name": "US Drought Monitor", "source_id": "usdm", "status": "planned"},
    {"id": "radar", "name": "NEXRAD radar", "source_id": "noaa-nexrad", "status": "planned"},
    {"id": "satellite", "name": "GOES satellite / cloud products", "source_id": "noaa-goes", "status": "planned"},
    {"id": "reservoirs", "name": "Reservoirs (USBR)", "source_id": "usbr-rise", "status": "planned"},
    {"id": "wind", "name": "Wind (reanalysis)", "source_id": "era5", "status": "planned"},
    {"id": "humidity", "name": "Humidity / cloud cover (reanalysis)", "source_id": "era5", "status": "planned"},
]


@router.get("")
def list_layers():
    return LAYERS


@router.get("/prism/{var}/{period}.png")
def prism_png(var: str, period: str):
    if var not in prism.VARIABLES or period not in prism.PERIODS:
        raise HTTPException(404)
    png, _, _ = prism.render_overlay(var, period, DEFAULT_BBOX)
    return Response(png, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


@router.get("/prism/{var}/{period}")
def prism_meta(var: str, period: str = "14"):
    if var not in prism.VARIABLES or period not in prism.PERIODS:
        raise HTTPException(404)
    _, coords, meta = prism.render_overlay(var, period, DEFAULT_BBOX)
    src = get_source("prism-normals")
    return {"image_url": f"/api/layers/prism/{var}/{period}.png", "coordinates": coords, "units": prism.VARIABLES[var],
            "legend": prism.legend(var), "source_id": src["id"], "dataset_version": meta.get("dataset_version"),
            "retrieved_at": meta["retrieved_at"],
            "attribution": f"PRISM Group, Oregon State University, https://prism.oregonstate.edu, accessed {str(meta['retrieved_at'])[:10]}",
            "data_type": src["data_type"]}
