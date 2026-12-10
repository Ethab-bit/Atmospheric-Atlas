"""PRISM 1991-2020 normals (4 km): download, area-average over polygons, render map overlays."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio.mask import mask as rio_mask
from rasterio.warp import transform_geom
from shapely.geometry import mapping, shape

from app.cache import cache_path, fetch_binary
from app.config import get_settings

VARIABLES = {"ppt": "mm", "tmean": "degC"}
PERIODS = {**{f"{m:02d}": m for m in range(1, 13)}, "14": "annual"}


def _tif_for(var: str, period: str) -> tuple[Path, dict]:
    if var not in VARIABLES or period not in PERIODS:
        raise ValueError("unsupported PRISM variable/period")
    url = f"{get_settings().prism_base}/normals/us/4km/{var}/{period}"
    zpath, meta = fetch_binary("prism", f"normals_{var}_{period}", url, ttl_hours=None, suffix=".zip")
    tif = zpath.with_suffix(".tif")
    info = {}
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():
            if n.endswith(".info.txt"):
                for line in z.read(n).decode(errors="ignore").splitlines():
                    if ":" in line:
                        k, v = line.split(":", 1)
                        info[k.strip()] = v.strip()
            if n.endswith(".tif") and not tif.exists():
                tif.write_bytes(z.read(n))
    meta = {**meta, "dataset_version": f"{info.get('PRISM_DATASET_TYPE', '')} {info.get('PRISM_DATASET_VERSION', '')}".strip(),
            "prism_info": info}
    return tif, meta


def zonal_mean(geojson_geom: dict, var: str, period: str) -> tuple[dict, dict]:
    """Area-weighted mean over cells whose centre falls inside the polygon.

    Cell areas shrink with latitude on a geographic grid, so each cell is weighted by
    cos(latitude). Returns n_cells so small polygons can be flagged.
    """
    tif, meta = _tif_for(var, period)
    with rasterio.open(tif) as ds:
        geom = transform_geom("EPSG:4326", ds.crs, geojson_geom) if ds.crs and ds.crs.to_epsg() != 4326 else geojson_geom
        data, transform = rio_mask(ds, [geom], crop=True, filled=False, all_touched=False)
        arr = data[0].astype("float64")
        valid = ~np.ma.getmaskarray(arr)
        if ds.nodata is not None:
            valid &= arr.data != ds.nodata
        rows = np.arange(arr.shape[0])
        lats = transform.f + (rows + 0.5) * transform.e
        w = np.cos(np.deg2rad(lats))[:, None] * np.ones(arr.shape[1])[None, :]
        n = int(valid.sum())
        if n == 0:
            return {"value": None, "n_cells": 0, "units": VARIABLES[var]}, meta
        val = float((arr.data[valid] * w[valid]).sum() / w[valid].sum())
        return {"value": val, "n_cells": n, "units": VARIABLES[var],
                "min": float(arr.data[valid].min()), "max": float(arr.data[valid].max())}, meta


# Perceptually ordered colour ramps (viridis-like for precipitation, diverging for temperature).
RAMPS = {
    "ppt": [(0, (52, 40, 62)), (150, (72, 62, 122)), (300, (52, 98, 160)), (500, (40, 140, 170)),
            (800, (60, 180, 160)), (1200, (150, 210, 120)), (2000, (235, 235, 140))],
    "tmean": [(-8, (40, 60, 140)), (0, (80, 130, 200)), (6, (170, 200, 220)), (12, (235, 225, 190)),
              (18, (230, 160, 100)), (24, (200, 80, 60))],
}


def _colorize(arr: np.ndarray, valid: np.ndarray, var: str) -> np.ndarray:
    stops = RAMPS[var]
    xs = np.array([s[0] for s in stops], dtype=float)
    rgba = np.zeros(arr.shape + (4,), dtype=np.uint8)
    for c in range(3):
        ys = np.array([s[1][c] for s in stops], dtype=float)
        rgba[..., c] = np.interp(arr, xs, ys).astype(np.uint8)
    rgba[..., 3] = np.where(valid, 200, 0)
    return rgba


def render_overlay(var: str, period: str, bbox: tuple[float, float, float, float]) -> tuple[bytes, list, dict]:
    """Render a PNG overlay clipped to bbox (W,S,E,N). Returns (png, corner coordinates, meta)."""
    from PIL import Image

    key = f"overlay_{var}_{period}_{'_'.join(f'{b:.2f}' for b in bbox)}"
    png_p = cache_path("prism", key, ".png")
    side = png_p.with_suffix(".meta.json")
    tif, meta = _tif_for(var, period)
    if png_p.exists() and side.exists():
        return png_p.read_bytes(), json.loads(side.read_text())["coordinates"], meta
    from rasterio.warp import Resampling, calculate_default_transform, reproject
    from rasterio.warp import transform as warp_xy
    from rasterio.windows import from_bounds
    with rasterio.open(tif) as ds:
        win = from_bounds(*bbox, transform=ds.transform).round_offsets().round_lengths()
        src = ds.read(1, window=win).astype("float32")
        src_t = ds.window_transform(win)
        nodata = ds.nodata if ds.nodata is not None else -9999.0
        src_crs = ds.crs
        h0, w0 = src.shape
        b = (src_t.c, src_t.f + h0 * src_t.e, src_t.c + w0 * src_t.a, src_t.f)
    # Reproject to Web Mercator so the overlay aligns with the basemap at all latitudes.
    dst_t, w, h = calculate_default_transform(src_crs, "EPSG:3857", w0, h0, *b)
    arr = np.full((h, w), nodata, dtype="float32")
    reproject(src, arr, src_transform=src_t, src_crs=src_crs, dst_transform=dst_t, dst_crs="EPSG:3857",
              src_nodata=nodata, dst_nodata=nodata, resampling=Resampling.nearest)
    valid = arr != nodata
    xs = [dst_t.c, dst_t.c + w * dst_t.a]
    ys = [dst_t.f, dst_t.f + h * dst_t.e]
    lons, lats = warp_xy("EPSG:3857", "EPSG:4326", xs, ys)
    west, east = lons
    north, south = lats
    rgba = _colorize(arr, valid, var)
    buf = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(buf, "PNG", optimize=True)
    coords = [[west, north], [east, north], [east, south], [west, south]]
    png_p.write_bytes(buf.getvalue())
    side.write_text(json.dumps({"coordinates": coords}))
    return buf.getvalue(), coords, meta


def legend(var: str) -> list[dict]:
    return [{"value": v, "color": "#%02x%02x%02x" % c} for v, c in RAMPS[var]]


def geom_area_ok(geojson_geom: dict) -> bool:
    return shape(geojson_geom).is_valid


__all__ = ["zonal_mean", "render_overlay", "legend", "VARIABLES", "PERIODS", "mapping"]
