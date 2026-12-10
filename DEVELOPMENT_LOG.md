# Development Log

## 2026-12-10: Phase 1 foundation slice

**Environment and data access**
- Verified live access to NCEI Climate at a Glance, NCEI Data Service (GSOM), IGRA2, GHCN on AWS,
  PRISM web service and Census boundary downloads.
- Found that CAG statewide URLs need the unpadded state number (Colorado `5`, not `05`); the upstream
  title check caught nothing silently because the request 404'd, and a live test now covers it.
- Found Denver (USM00072469) has no IGRA2 data after 2022 in the current station list.

**Backend** (FastAPI, SQLAlchemy 2, PostGIS)
- Schema: data_sources, dataset_retrievals, regions, stations (PK network+id, since GHCN and IGRA
  share some ids), projects, project_items, market_organizations, jobs.
- Adapters: nClimDiv, PRISM normals (zonal mean + Web-Mercator overlay rendering), GHCN catalogue +
  GSOM, IGRA2 (fixed-width parser, y2d with previous-year fallback, period-of-record background job).
- Science: unit conversions, distribution/percentiles/CV, OLS trend, seasons, PDSI classes and
  episodes, coverage; MetPy LCL, precipitable water, SBCAPE/CIN, level crossings, inversions.
- PDF report generator with template text derived from retrieved values; ties between seasons reported as ties.
- Tests: 28 (units, stats, parsers incl. IGRA column layout, sounding diagnostics, PostGIS spatial
  filter, custom polygon validation, projects CRUD, market CSV parsing, live Utah check, compare route).

**Frontend** (Next.js 16, React 19, Tailwind 4, MapLibre 6, ECharts 6)
- Shell with the 12 specified sections plus Research Projects; dark aerospace theme; planned modules
  clearly marked.
- Fixed: MapLibre 6 worker not emitted by the bundler (served from /public via postinstall copy);
  map container collapsing to zero height; ECharts losing option updates that arrived before async init;
  Next 16 cacheComponents prerender error from `new Date()` in initial state.
- Browser-tested with headless Chrome against real data: dashboard, atlas, history, profiles,
  precipitation, comparison.

**Docker**
- API image verified end to end (real NOAA + PRISM fetch inside the container). Switched from
  `python:3.13-slim` to `python:3.13` because rasterio needs libexpat.
- Web image builds.

**Known gaps** carried to ROADMAP Phase 2: snowpack, watersheds, gridded monthly series for custom
polygons, migrations, auth, job queue.

## 2026-12-10: Phase 2 water-supply and evaluation core
- Added SNOTEL (AWDB REST), USGS daily discharge (OGC API) and WBD HUC8/HUC10 adapters, registry entries
  and bootstrap loading (346 SNOTEL sites, 762 gauges, 1,803 watersheds in UT/CO/ID).
- `science/hydro.py`: water-year helpers, SWE metrics, runoff volume, basin index, target/control with MDC.
- Water API + Water Resources page (snowpack, streamflow), map layers, Evaluation Design page.
- Fixed: NaN in JSON responses (now `null` via `json_safe`); basin index previously mixed each site's own
  latest date, now uses one common date; trend method text now says water years where applicable.
- Finding worth noting for the business: in the illustrative Bear River example (2 UT target vs 2 ID control
  SNOTEL sites, Apr 1 SWE, r = 0.86, 42 years) the minimum detectable change is ±30% over 3 years and
  ±15% over 15 years. Single-program evaluations at this scale cannot detect effects of the size usually
  claimed for winter orographic seeding without better controls, more sites or randomisation. Design
  quality, not data access, is the hard part of evaluation work.
- Tests: 39 offline, 5 live (all pass). Frontend: tsc, eslint, build clean.

