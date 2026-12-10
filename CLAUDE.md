# CLAUDE.md: working rules for this repository

Atmospheric Atlas is a commercial scientific application. Data integrity outranks features.

## Non-negotiable
- Never fabricate, interpolate silently or "fill in" observations. Missing data is shown as missing.
- Never show values for a planned module. Use the `Planned` component.
- Every number shown to a user must carry provenance (`app/provenance.py`); every new source goes in
  `app/registry.py` with licence, resolution and limitations.
- Keep data types distinct: observed / gridded_observation / model / reanalysis / derived.
- No composite suitability or seeding-effectiveness scores, no enhancement estimates, no forecasting,
  no operational/aircraft control. See SCIENTIFIC_LIMITATIONS.md.
- Use established libraries (MetPy, SciPy, xarray) for science; cite the function in `methods`.
- Do not provision paid cloud resources.

## Layout
- `backend/app/adapters/` one module per upstream source, returning `(data, meta)`.
- `backend/app/science/` pure functions only (no I/O); every function gets a unit test.
- `backend/app/services.py` assembles analyses and provenance; routers stay thin.
- `frontend/src/components/` shared UI; `frontend/src/app/<section>/page.tsx` per nav item.

## Conventions
- Canonical internal units: mm, °C, m, hPa, m/s. Convert at ingest and at output only.
- Statistics on complete periods only; report n.
- Route order matters in FastAPI: literal paths (e.g. `/compare/summary`) before `/{region_id}/…`.
- Next.js here is v16 with `cacheComponents`: no `new Date()`/random in render of prerendered client
  components; read URL params in effects (`useQueryParam`). Read `frontend/node_modules/next/dist/docs/`
  before using unfamiliar Next APIs.
- MapLibre 6 worker is served from `public/` (postinstall script); do not remove `setWorkerUrl`.

## Commands
```bash
cd backend && uv run pytest            # needs PostGIS + `uv run python -m app.bootstrap`
cd backend && uv run pytest -m live    # live upstream checks
cd frontend && npx tsc --noEmit && npx eslint src && npm run build
```
Update DEVELOPMENT_LOG.md at the end of each work session.
