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
