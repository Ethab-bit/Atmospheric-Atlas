# Atmospheric Atlas

Historical atmospheric, meteorological and hydrological intelligence for any US region, with
provenance on every number. Phase 1 is a working vertical slice on **real public data** for the
demonstration markets **Utah, Colorado and Idaho** (all 48 contiguous states and their counties
are loaded and work the same way).

This is not a forecasting app and contains no weather-modification or aircraft-control
functionality.

## What works today (real data)

| Area | Data | Notes |
|---|---|---|
| Interactive map | Census boundaries, PRISM 1991–2020 normals overlay, terrain hillshade, GHCN-D stations, IGRA2 radiosonde sites | Click to select state/county, draw custom polygons, inspect a point |
| Dashboard | NOAA nClimDiv monthly area averages (precip, temperature, PDSI) + PRISM normals | Every metric shows source, period, units and full provenance on hover |
| Historical analysis | nClimDiv 1895–present | Annual totals, percentiles, CV, OLS trend, monthly climatology, seasons, PDSI classes and episodes, year-over-year, coverage, CSV export |
| Atmospheric profiles | NOAA IGRA2 soundings (SLC, Grand Junction, Boise, + neighbours) | Skew-T log-P, wind profile, MetPy LCL / precipitable water / CAPE, 0 °C / −10 °C / −20 °C levels, inversions, freezing-level time series, CSV |
| Precipitation | GHCN-Daily stations via NCEI GSOM | Monthly precipitation and snowfall per station, missing-day flags, calendar-year snowfall |
| Regional comparison | nClimDiv | Side-by-side table and charts, CSV; **no composite score by design** |
| Custom polygons | PRISM normals (zonal, cos-lat weighted) + stations inside | Time series need gridded monthly data (planned) |
| Water resources | USDA NRCS SNOTEL (346 sites), USGS daily discharge (762 gauges) | Snowpack: water-year SWE vs NRCS median, Apr 1 % of median, peak SWE, trend, basin index. Streamflow: hydrograph vs median, water-year volume, monthly climatology |
| Watersheds | USGS WBD HUC8 (232) and HUC10 (1,571) | Selectable regions via search or map click; stations filtered spatially |
| Evaluation design | SNOTEL, USGS, nClimDiv | Target/control calibration: regression, residual SD, ratio stability, minimum detectable change by future record length. **No effect estimate by design** |
| Reports | PDF (ReportLab + Matplotlib) | Fixed-template text generated from retrieved numbers; sources, versions, retrieval times and limitations included |
| Research projects | PostgreSQL | Regions, dates, notes, saved charts/comparisons, document links |
| Market intelligence | PostgreSQL | Manual entry + CSV import/template; nothing pre-populated |
| Data sources | Registry table | 9 integrated, 15 planned, with access, licence, resolution, limitations, cost |

Cloud Intelligence is shown as **Planned** with no values.

## Run locally

### Option A: Docker Compose (simplest)

```bash
cp .env.example .env
docker compose up --build
# web: http://localhost:3000   api docs: http://localhost:8000/docs
```

First start downloads Census boundaries (~10 MB) and GHCN station catalogues (~45 MB) and loads
them into PostGIS (about 1 minute). Data is then fetched on demand and cached under the
`atlasdata` volume.

### Option B: native dev servers

Requirements: Python 3.13 + [uv](https://docs.astral.sh/uv/), Node 22, Docker (for PostGIS).

```bash
docker run -d --name atlas-db -e POSTGRES_USER=atlas -e POSTGRES_PASSWORD=atlas -e POSTGRES_DB=atlas \
  -p 5432:5432 postgis/postgis:16-3.4

cd backend
uv sync
uv run python -m app.bootstrap          # boundaries + stations (idempotent)
uv run uvicorn app.main:app --reload --port 8000

cd ../frontend
npm install                              # also copies the MapLibre worker into public/
npm run dev                              # http://localhost:3000 (proxies /api to :8000)
```

### Tests

```bash
cd backend
uv run pytest            # unit + API + PostGIS geographic-filter tests (needs the db + bootstrap)
uv run pytest -m live    # also hits NOAA live endpoints
cd ../frontend && npx tsc --noEmit && npx eslint src && npm run build
```

## Configuration

Backend: `ATLAS_*` environment variables (see `backend/app/config.py`), e.g. `ATLAS_BRAND_NAME`,
`ATLAS_DATABASE_URL`, `ATLAS_DEMO_STATES`, `ATLAS_CACHE_TTL_HOURS`.
Frontend (build time): `NEXT_PUBLIC_BRAND_NAME`, `NEXT_PUBLIC_BASEMAP_STYLE` (default
OpenFreeMap dark; the map degrades to data layers only if unreachable), `NEXT_PUBLIC_DEMO_STATES`,
`ATLAS_API_URL` (where Next proxies `/api`).

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md): system design, schema, data flow, costs
- [DATA_SOURCES.md](DATA_SOURCES.md): every integration and candidate, with access and licence
- [SCIENTIFIC_LIMITATIONS.md](SCIENTIFIC_LIMITATIONS.md): what the numbers can and cannot support
- [ROADMAP.md](ROADMAP.md): phased plan
- [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md): what was built and verified, by date
- [CLAUDE.md](CLAUDE.md): rules for AI-assisted development in this repo
