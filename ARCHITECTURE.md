# Architecture

## Overview

```
Browser (Next.js 16 / React 19 / Tailwind 4 / MapLibre GL 6 / ECharts 6)
   │  same-origin /api/* (Next rewrite proxy)
   ▼
FastAPI (Python 3.13) ── routers: regions, climate, stations, soundings, layers,
   │                       sources, projects, market, reports
   ├── services.py        analysis orchestration (+ provenance assembly)
   ├── science/           units, stats, sounding (MetPy)   ← pure, unit-tested
   ├── adapters/          nclimdiv, prism, ghcn, igra      ← one per upstream source
   ├── cache.py           Parquet + JSON sidecar, raw-file cache, retrieval log
   └── PostgreSQL 16 + PostGIS 3.4
         regions (MultiPolygon, GiST), stations (Point, GiST), data_sources,
         dataset_retrievals, projects, project_items, market_organizations, jobs
```

Principles that shape the code:

1. **Provenance travels with data.** Adapters return `(data, meta)`; services wrap every result in a
   `Provenance` object (source id, data type, URL, dataset version, retrieval time, original and output
   units, resolution, processing steps, limitations, citation). The UI renders it under every metric.
2. **Canonical units internally** (mm, °C, m, hPa, m/s). Conversion happens once at ingest
   (`science/units.py`) and once at output, so imperial/metric switching never re-fetches data.
3. **On-demand, filtered retrieval.** No archive is bulk-ingested. Requests are scoped to a region /
   station / variable and cached. Only small catalogues (boundaries, station lists) are loaded up front.
4. **Pure science functions.** `science/*` takes arrays or Series and returns numbers; no I/O. This is
   what makes results reproducible and testable.
5. **Planned ≠ empty.** Unbuilt modules render a `Planned` component listing intended sources and
   prerequisites, never placeholder numbers.

## Data flow example: Utah dashboard

1. UI calls `GET /api/climate/11/summary?start=1995-01&end=2024-12&units=imperial`.
2. `services.summary` asks `adapters.nclimdiv.get_series("state","UT","pcp")`.
3. Adapter checks `data/cache/nclimdiv/state_UT_pcp.parquet` (TTL 7 days). On miss it fetches
   `…/climate-at-a-glance/statewide/time-series/42/pcp/all/1/1895-2026/data.json`, verifies the
   upstream title names Utah (guards against code-mapping errors), converts inches→mm, writes Parquet
   + sidecar (URL, sha256, retrieval time), and appends a row to `dataset_retrievals`.
4. `science.stats` computes annual aggregates (complete years only), distribution, OLS trend,
   seasons, PDSI classes and coverage.
5. Values are converted to the requested display units and returned with provenance.

## Database schema (PostGIS)

| Table | Purpose | Key columns |
|---|---|---|
| `data_sources` | Registry (seeded from `app/registry.py`) | id, data_type, status, url, access_method, licence, resolution, limitations, est_cost |
| `dataset_retrievals` | Append-only provenance log of upstream fetches | source_id, request_key, url, retrieved_at, sha256, dataset_version, original_units |
| `regions` | States, counties, HUC8/HUC10 watersheds, custom polygons | kind, code (UT, UT-035, 16010101, custom-…), name, state, area_km2, geom MULTIPOLYGON 4326 |
| `stations` | GHCN-D, IGRA2, SNOTEL and USGS gauge catalogues | PK (network, id), lat, lon, elevation, first/last year, elements, extra JSON (huc12, county, drainage area), geom POINT 4326 |
| `projects`, `project_items` | Research projects and saved charts/maps/exports/reports/documents | region_ids, dates, notes; item kind + JSON config |
| `market_organizations` | Commercial landscape research records | category, coverage, contract value/dates, contractors, funding, source_links, verification_date |
| `jobs` | Background work (IGRA period-of-record downloads) | kind, params, status, message |

Tables are created with `Base.metadata.create_all` in Phase 1. Alembic migrations are a Phase 2 item
before any production data exists.

Geographic filtering uses PostGIS (`ST_Within` for stations in a region, `ST_Contains` for
point lookup, `ST_Area(geography)` for custom polygon area). PRISM zonal statistics use rasterio
masking with cos(latitude) cell weighting.

## Storage layout

```
backend/data/cache/
  nclimdiv/   *.parquet + *.json   (~10 KB per region-variable)
  prism/      normals zip + GeoTIFF (~5 MB per variable-month), rendered overlay PNGs
  ghcnd/      station + inventory text (~45 MB), gsom/*.parquet per station
  igra/       *_headers.parquet, *_levels.parquet per station/archive
  census/     boundary zips
```

The cache directory is the seam for S3-compatible object storage (Phase 2): the same keys map to
object paths. Multidimensional sources (ERA5, HRRR, nClimGrid) will be subset to Zarr there.

## Water module (Phase 2)
- Adapters: `adapters/snotel.py` (AWDB REST), `adapters/usgs.py` (OGC API, paged), `adapters/wbd.py` (ArcGIS REST).
- Science: `science/hydro.py` (water year, SWE metrics, runoff volume, basin index, target/control + MDC). Pure, unit-tested.
- Service: `water.py` assembles site/region/flow/target-control responses with provenance; `routers/water.py`
  exposes `/api/water/snow/{triplet}`, `/api/water/snow/region/{id}`, `/api/water/flow/{site}`, `POST /api/water/target-control`.
- Responses pass through `science.units.json_safe` so NaN/inf become `null` (missing stays missing).

## Frontend

- App Router, all pages client-rendered against the API; global state (region, period, units,
  recent regions, comparison set) in a React context persisted to `localStorage`.
- `AtlasMap` builds layers in MapLibre from API GeoJSON and a server-rendered, Web-Mercator-
  reprojected PRISM PNG. Basemap style is configurable; failure degrades to data layers.
- Components follow the shadcn/ui pattern (Radix primitives + `cva` + Tailwind) but were written in
  the repo because the shadcn registry was unreachable from the build environment.

## Background processing

`POST /api/soundings/{station}/archive` starts a FastAPI background task that downloads the IGRA
period-of-record file (~90 MB) and records progress in `jobs`. This is adequate for one user; a
proper queue (RQ/Arq + Redis, or Celery) is a Phase 2 item when multiple users or large raster jobs
arrive.

## Anticipated infrastructure costs

All Phase 1 sources are free and require no keys. Costs are hosting only.

| Stage | Setup | Estimated monthly cost |
|---|---|---|
| Local development (now) | Docker Compose on a laptop | $0 |
| Private pilot (a few users) | 1 small VM (2 vCPU / 4–8 GB) + managed Postgres with PostGIS (small tier) + 20–50 GB object storage | ~$40–120 |
| Early commercial (10–50 users, ERA5/HRRR subsets) | 2–4 vCPU API + worker VM, Postgres medium tier, 200–500 GB object storage, CDN | ~$250–700 |
| Heavy raster processing (NEXRAD/GOES climatologies) | Spot/batch compute in the same region as NOAA AWS Open Data to avoid egress | variable; budget per study (~$50–500 per regional climatology build) |

Measured footprint for UT/CO/ID today: ~190 MB cache (136 MB is PRISM normals for all CONUS),
27 MB database. Egress from NOAA/AWS Open Data buckets is free to the requester. No paid
infrastructure has been provisioned.
