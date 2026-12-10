# Data Sources

The machine-readable registry is `backend/app/registry.py` (served at `/api/sources`). This file adds
context. "Verified" means an adapter fetched real data from the endpoint on 2026-12-10.

## Integrated (Phase 1)

### NOAA nClimDiv via Climate at a Glance: verified
- **URL**: https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/
- **Access**: `GET …/statewide/time-series/{n}/{param}/all/1/{y0}-{y1}/data.json` (n = NCEI state number, **unpadded**: Colorado is `5`; `05` returns 404) and `…/county/time-series/{ST}-{FIPS}/…`.
- **Auth**: none. **Coverage**: CONUS states, climate divisions, counties. **History**: Jan 1895 to present.
- **Update**: monthly (first week of the month); full record can be revised. **Resolution**: area average of the ~5 km nClimGrid grid; monthly.
- **Variables used**: `pcp` (in), `tavg`/`tmax`/`tmin` (°F), `pdsi`. Also available: `pdsi`, `phdi`, `zndx`, `cdd`, `hdd`.
- **Licence**: US Government public domain. **Cite**: Vose et al. 2014, doi:10.7289/V5M32STR.
- **Cost**: free; ~10 KB per series.
- **Integrity checks**: response must be JSON and its title must name the requested region.

### PRISM 1991–2020 Normals (4 km): verified
- **URL**: https://prism.oregonstate.edu/normals/ ; web service `https://services.nacse.org/prism/data/get/normals/us/4km/{ppt|tmean|…}/{01-12|14}` (14 = annual), zipped GeoTIFF (NAD83).
- **Auth**: none; PRISM asks users not to download the same file repeatedly (we cache permanently).
- **Coverage**: CONUS. **Version**: `normals/9120.b`, M5 (2024 release). **Resolution**: 2.5 arc-min (~4 km), upscaled from 800 m.
- **Licence**: "freely reproduced and distributed" with attribution (name, URL, access date); PRISM retains ownership. **Commercial terms should be confirmed with PRISM (prism-questions@nacse.org) before resale.** 800 m data is a paid product.
- **Cost**: free; ~5 MB per variable-month.

### GHCN-Daily station catalogue + NCEI Global Summary of the Month: verified
- **URLs**: catalogue `https://noaa-ghcn-pds.s3.amazonaws.com/ghcnd-stations.txt` and `ghcnd-inventory.txt` (AWS Open Data); monthly data `https://www.ncei.noaa.gov/access/services/data/v1?dataset=global-summary-of-the-month&stations=…&dataTypes=PRCP,SNOW,TAVG&units=metric&includeAttributes=true`.
- **Auth**: none. **Coverage**: global; loaded for demo states (UT 929, CO 4,813, ID 763 stations reporting PRCP, many short CoCoRaHS records).
- **History**: station-dependent (SLC: 1948–present). **Update**: daily / monthly.
- **Attributes**: first GSOM attribute field = number of missing days; such months are flagged, not treated as totals.
- **Licence**: public domain. **Cite**: Menne et al. 2012, doi:10.7289/V5D21VHZ.

### IGRA2 radiosonde archive: verified
- **URL**: https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/ ; `access/data-y2d/{ID}-data-beg{YYYY}.txt.zip` (current year, ~4 MB) and `access/data-por/{ID}-data.txt.zip` (period of record, ~90 MB).
- **Format**: fixed-width per `doc/igra2-data-format.txt` (parser follows it column by column). Version 2.2.
- **Relevant stations**: Salt Lake City USM00072572 (1926–2026), Grand Junction USM00072476 (1938–2026), Boise USM00072681 (1926–2026); neighbours Elko, Riverton, Great Falls.
- **Gap found**: Denver USM00072469 shows last year 2022 in the current station list, so Colorado's Front Range has no current IGRA2 sounding here. Worth confirming with NCEI.
- **Licence**: public domain. **Cite**: Durre et al. 2016, doi:10.7289/V5X63K0Q.

### US Census Cartographic Boundary Files 2023 (1:5M): verified
- `https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_{state|county}_5m.zip`; public domain; loaded to PostGIS (48 states, 3,108 counties).

### Terrain Tiles on AWS (Terrarium): browser-side
- `https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png`, used for hillshade only. Attribution per Tilezen/joerd.

### Basemap: OpenFreeMap (configurable)
- `https://tiles.openfreemap.org/styles/dark`; OSM data (ODbL), OpenMapTiles schema; no key. Free service run on donations: for commercial production, self-host tiles or use a paid provider.

## Planned: recommended order

Ordered by value to the business (independent evaluation, water-supply framing, Intermountain West) divided by effort.

| # | Source | Why | Access | Auth | Notes / cost |
|---|---|---|---|---|---|
| 1 | **USDA NRCS SNOTEL** | Snow water equivalent is the core water-supply metric in UT/CO/ID and central to any winter seeding evaluation | AWDB REST API (`wcc.sc.egov.usda.gov/awdbRestApi`) | none | Free; needs network allowlist here |
| 2 | **PRISM monthly (4 km)** or **nClimGrid monthly** | Monthly time series for custom polygons and watersheds (target/control areas) | PRISM web service per month; nClimGrid NetCDF on NCEI/AWS | none | ~3 MB per month-variable (PRISM); nClimGrid ~1–2 GB per variable full record |
| 3 | **USGS Watershed Boundary Dataset** | Watershed/HUC selection | ArcGIS REST / file GDB | none | Free; ~GBs nationally, subset by state |
| 4 | **USGS Water Data** | Streamflow, seasonal runoff | api.waterdata.usgs.gov (OGC API) | none (key optional for rate limits) | Free |
| 5 | **US Drought Monitor** | Recognised drought categories | USDM REST statistics API, weekly shapefiles | none | Free with attribution |
| 6 | **Bureau of Reclamation RISE** | Reservoir storage | RISE REST API | none | Free |
| 7 | **ERA5 (ECMWF/Copernicus)** | Modeled profiles, cloud liquid/ice water, winds | CDS API, or ARCO-ERA5 Zarr on Google Cloud | free CDS account | Copernicus licence allows commercial use with attribution; subset by region |
| 8 | **NOAA HRRR** | High-resolution modeled profiles, recent years | AWS Open Data GRIB2 (byte-range via `.idx`) | none | Free; process in AWS us-east-1 to avoid egress |
| 9 | **NOAA GOES-R ABI L2** | Cloud top height/phase climatology | AWS Open Data NetCDF | none | Large; batch climatology builds |
| 10 | **NASA MODIS MOD06/MYD06** | Cloud properties, longer record | Earthdata / earthaccess | free Earthdata login | Large |
| 11 | **NOAA NEXRAD Level II** | Radar precipitation structure | AWS Open Data | none | Very large; event-scoped only |
| 12 | **NASA GPM IMERG** | Satellite precipitation | Earthdata | free login | Coarse (0.1°) for mountains |
| 13 | **National Water Model retrospective** | Modeled streamflow/SWE | AWS Open Data Zarr | none | Large |
| 14 | **USGS 3DEP** | Elevation statistics per region | COG on AWS | none | Free |
| 15 | Natural Earth, OpenStreetMap/Nominatim | Global context, geocoding | file / API | none | Nominatim policy: ≤1 req/s, no bulk; self-host for production |

Every new adapter must: register in `registry.py`, return `(data, meta)` with URL, retrieval time and
version, convert to canonical units with a test, and add a limitations entry.
