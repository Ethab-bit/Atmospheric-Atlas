"""Central data-source registry (seeded into the `data_sources` table on startup).

`status` is "integrated" only when an adapter in app/adapters fetches real data from the
source. Everything else is "planned" and the UI must not show results for it.
Facts here were checked against official documentation on 2026-12-10; see DATA_SOURCES.md.
"""

S = []


def src(**kw):
    kw.setdefault("limitations", [])
    kw.setdefault("citation", "")
    kw.setdefault("est_cost", "")
    S.append(kw)


# ---------------------------------------------------------------- integrated
src(id="noaa-nclimdiv", name="NOAA nClimDiv (Climate at a Glance)", provider="NOAA NCEI",
    data_type="gridded_observation", status="integrated",
    url="https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/",
    access_method="HTTPS JSON time-series endpoint (statewide/{code} and county/{ST-FIPS})",
    authentication="None", spatial_coverage="Contiguous US: states, climate divisions, counties",
    temporal_coverage="Jan 1895 to present (updated monthly, ~first week of month)",
    update_frequency="Monthly; whole record can be revised as station data are reprocessed",
    spatial_resolution="Area average of the ~5 km nClimGrid grid over each state/county",
    temporal_resolution="Monthly",
    variables=["Precipitation (in)", "Average temperature (degF)", "Max/min temperature",
               "Palmer Drought Severity Index"],
    license="US Government work, public domain",
    citation="Vose et al. (2014): NOAA Monthly U.S. Climate Divisional Database (NClimDiv). NOAA NCEI. doi:10.7289/V5M32STR",
    limitations=["Area averages derived from a gridded interpolation of station observations (nClimGrid), not direct measurements.",
                 "Values can change between retrievals because NCEI reprocesses the full record.",
                 "Station density is low at high elevations in the Intermountain West, where interpolation uncertainty is largest.",
                 "Not available for Hawaii; Alaska uses a different station network."],
    est_cost="Free. Each region/variable series is ~10 KB of JSON.")

src(id="prism-normals", name="PRISM 1991-2020 Climate Normals (4 km)", provider="PRISM Group, Oregon State University",
    data_type="gridded_observation", status="integrated",
    url="https://prism.oregonstate.edu/normals/",
    access_method="PRISM web service: services.nacse.org/prism/data/get/normals/us/4km/{var}/{01-14}; zipped GeoTIFF",
    authentication="None (please limit to a few downloads of the same file per day)",
    spatial_coverage="Contiguous US", temporal_coverage="1991-2020 30-year normal",
    update_frequency="Once per decade (current: 1991-2020, dataset version M5)",
    spatial_resolution="2.5 arc-minute (~4 km), upscaled from 30 arc-second model output",
    temporal_resolution="Monthly and annual normals",
    variables=["ppt (mm)", "tmean (degC)"],
    license="Freely reproduced and distributed with attribution (PRISM terms of use); PRISM retains ownership. Confirm commercial terms with PRISM before resale.",
    citation="PRISM Group, Oregon State University, https://prism.oregonstate.edu, data created 2024/2022, accessed {retrieved}.",
    limitations=["Modeled climatology (PRISM regression on elevation) from station data; not a direct measurement.",
                 "4 km grid smooths terrain; mountain-top precipitation is uncertain.",
                 "Normals describe the 1991-2020 average only, not any specific year."],
    est_cost="Free. ~3 MB per variable per month file; 26 files cover ppt+tmean.")

src(id="noaa-ghcnd", name="Global Historical Climatology Network - Daily / Monthly summaries (GSOM)", provider="NOAA NCEI",
    data_type="observed", status="integrated",
    url="https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily",
    access_method="Station metadata from AWS Open Data (noaa-ghcn-pds); monthly summaries via NCEI Data Service API v1 (dataset=global-summary-of-the-month)",
    authentication="None", spatial_coverage="Global; ~10k+ US stations including COOP and CoCoRaHS",
    temporal_coverage="Varies by station (some 1800s to present)", update_frequency="Daily (GHCN-D); monthly (GSOM)",
    spatial_resolution="Point observations", temporal_resolution="Daily / monthly",
    variables=["PRCP (mm)", "SNOW (mm)", "TAVG/TMAX/TMIN (degC)"],
    license="US Government work, public domain",
    citation="Menne et al. (2012): Global Historical Climatology Network - Daily (GHCN-Daily), Version 3. NOAA NCEI. doi:10.7289/V5D21VHZ",
    limitations=["Point measurements; a single gauge does not represent an area.",
                 "Snowfall measurement practice varies by observer; many stations have gaps.",
                 "Monthly summaries flag months with missing days; incomplete months are not totals."],
    est_cost="Free. Station list ~11 MB once; each station's monthly series a few KB.")

src(id="noaa-igra2", name="Integrated Global Radiosonde Archive v2 (IGRA2)", provider="NOAA NCEI",
    data_type="observed", status="integrated",
    url="https://www.ncei.noaa.gov/products/weather-balloon/integrated-global-radiosonde-archive",
    access_method="HTTPS zipped ASCII per station: access/data-y2d (current year) and access/data-por (period of record)",
    authentication="None", spatial_coverage="Global, ~2,800 stations; ~90 active in the US",
    temporal_coverage="1905 to present (varies by station)", update_frequency="Daily (y2d files)",
    spatial_resolution="Point (launch site); balloon drifts downwind during ascent",
    temporal_resolution="Typically 00Z and 12Z launches",
    variables=["Pressure (Pa)", "Geopotential height (m)", "Temperature (0.1 degC)", "Relative humidity",
               "Dewpoint depression", "Wind direction / speed"],
    license="US Government work, public domain",
    citation="Durre, I., X. Yin, R. S. Vose, S. Applequist, J. Arnfield (2016): IGRA Version 2. NOAA NCEI. doi:10.7289/V5X63K0Q",
    limitations=["Only a few launch sites cover UT/CO/ID (Salt Lake City, Grand Junction, Boise); a sounding is representative of its region only in a broad sense.",
                 "Denver (72469) has no IGRA2 data after 2022 in the current station list.",
                 "Humidity sensors are unreliable at very low temperatures; upper-level moisture is uncertain.",
                 "Derived quantities (LCL, precipitable water, freezing level) come from MetPy and inherit sounding errors."],
    est_cost="Free. y2d file ~4 MB zipped per station; full period-of-record ~90 MB zipped per station.")

src(id="census-cb", name="US Census Cartographic Boundary Files (2023, 1:5M)", provider="US Census Bureau",
    data_type="boundary", status="integrated",
    url="https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html",
    access_method="Zipped shapefile over HTTPS, loaded into PostGIS", authentication="None",
    spatial_coverage="US states and counties", temporal_coverage="2023 vintage",
    update_frequency="Annual", spatial_resolution="1:5,000,000 generalized",
    temporal_resolution="n/a", variables=["State and county polygons", "FIPS codes"],
    license="US Government work, public domain",
    limitations=["Generalized boundaries: fine for mapping and area averages of gridded data, not for legal/cadastral use."],
    est_cost="Free. ~10 MB.")

src(id="aws-terrain", name="Terrain Tiles on AWS (Terrarium)", provider="AWS Open Data / Mapzen (USGS 3DEP, SRTM, GMTED and others)",
    data_type="observed", status="integrated",
    url="https://registry.opendata.aws/terrain-tiles/",
    access_method="Raster-DEM tiles read directly by the browser map (MapLibre hillshade)",
    authentication="None", spatial_coverage="Global", temporal_coverage="Static",
    update_frequency="Static", spatial_resolution="~3-10 m in US (3DEP) up to ~1 km elsewhere at max zoom",
    temporal_resolution="n/a", variables=["Elevation (visual hillshade only)"],
    license="Mixed open licenses; attribution listed at github.com/tilezen/joerd/blob/master/docs/attribution.md",
    limitations=["Used for visual relief only; no elevation statistics are computed from it in this version."],
    est_cost="Free (requester does not pay).")

src(id="usda-snotel", name="USDA NRCS SNOTEL (AWDB REST API)", provider="USDA Natural Resources Conservation Service",
    data_type="observed", status="integrated", url="https://wcc.sc.egov.usda.gov/awdbRestApi/swagger-ui/index.html",
    access_method="REST JSON: /services/v1/stations and /services/v1/data (DAILY, centralTendencyType=MEDIAN)",
    authentication="None", spatial_coverage="Western US mountain sites (UT 141, CO ~115, ID ~85 active SNOTEL)",
    temporal_coverage="Typically 1978-1990s to present (site dependent)", update_frequency="Hourly/daily (provisional), QC'd later",
    spatial_resolution="Point (snow pillow + storage precipitation gauge)", temporal_resolution="Daily",
    variables=["WTEQ snow water equivalent (in)", "SNWD snow depth (in)", "PREC water-year precipitation accumulation (in)", "TAVG (degF)",
               "NRCS daily median (normals period)"],
    license="US Government work, public domain",
    citation="USDA NRCS National Water and Climate Center, SNOTEL data via AWDB REST API, accessed {retrieved}.",
    limitations=["Point measurements at sheltered, mid-to-upper elevation openings; not representative of whole basins or the highest terrain.",
                 "Recent data are provisional and may be revised.",
                 "Storage-gauge precipitation undercatches snow in wind (no correction applied here).",
                 "Medians are NRCS-published daily medians for its current normals period, not computed here."],
    est_cost="Free. ~1-2 MB JSON per site full record.")

src(id="usgs-water", name="USGS Water Data: daily streamflow", provider="US Geological Survey",
    data_type="observed", status="integrated", url="https://api.waterdata.usgs.gov/ogcapi/v0/",
    access_method="OGC API - Features: collections time-series-metadata, monitoring-locations, daily (00060/00003)",
    authentication="None (optional API key raises rate limits)", spatial_coverage="US streamgages (UT ~180, CO ~350, ID ~200 active daily-discharge series)",
    temporal_coverage="Site dependent; many from early-mid 1900s", update_frequency="Daily; provisional values revised on approval",
    spatial_resolution="Point (gauge); integrates the upstream drainage area", temporal_resolution="Daily mean",
    variables=["Discharge, daily mean (ft^3/s)", "Approval status", "Qualifiers"],
    license="US Government work, public domain",
    citation="U.S. Geological Survey, USGS Water Data for the Nation, https://waterdata.usgs.gov, accessed {retrieved}.",
    limitations=["Many gauges are regulated by reservoirs and diversions; flow is not natural runoff.",
                 "Provisional values (recent months) may be revised.",
                 "Ice-affected winter values are estimated by USGS."],
    est_cost="Free. ~1 MB per gauge-century of daily values.")

src(id="usgs-wbd", name="USGS Watershed Boundary Dataset (HUC8 / HUC10)", provider="US Geological Survey / NRCS",
    data_type="boundary", status="integrated", url="https://www.usgs.gov/national-hydrography/watershed-boundary-dataset",
    access_method="The National Map ArcGIS REST (hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer, layers 4 and 5), GeoJSON",
    authentication="None", spatial_coverage="US", temporal_coverage="Current snapshot", update_frequency="Continuous maintenance",
    spatial_resolution="1:24,000 source, simplified ~200 m for this app", temporal_resolution="n/a",
    variables=["HUC8 subbasins", "HUC10 watersheds"], license="US Government work, public domain",
    limitations=["Boundaries are simplified (maxAllowableOffset 0.002 deg) for display and area statistics."],
    est_cost="Free.")

# ---------------------------------------------------------------- planned
def planned(id, name, provider, data_type, url, note, auth="None", license="US Government work, public domain"):
    src(id=id, name=name, provider=provider, data_type=data_type, status="planned", url=url,
        access_method=note, authentication=auth, spatial_coverage="See DATA_SOURCES.md",
        temporal_coverage="See DATA_SOURCES.md", update_frequency="See DATA_SOURCES.md",
        spatial_resolution="See DATA_SOURCES.md", temporal_resolution="See DATA_SOURCES.md",
        variables=[], license=license)


planned("prism-monthly", "PRISM monthly time series (4 km, 1895-present)", "PRISM Group, OSU", "gridded_observation",
        "https://prism.oregonstate.edu/recent/", "Web service per month; enables custom-polygon time series")
planned("noaa-nclimgrid", "NOAA nClimGrid monthly (~5 km)", "NOAA NCEI", "gridded_observation",
        "https://www.ncei.noaa.gov/products/land-based-station/nclimgrid-monthly", "NetCDF on NCEI / AWS; custom-polygon time series")
planned("usdm", "US Drought Monitor", "NDMC / USDA / NOAA", "derived",
        "https://droughtmonitor.unl.edu/", "REST statistics API and weekly shapefiles",
        license="Free with attribution (NDMC)")
planned("usbr-rise", "Bureau of Reclamation RISE (reservoir storage)", "US Bureau of Reclamation", "observed",
        "https://data.usbr.gov/", "RISE REST API")
planned("noaa-nwm", "National Water Model retrospective", "NOAA OWP", "model",
        "https://registry.opendata.aws/nwm-archive/", "Zarr/NetCDF on AWS Open Data")
planned("era5", "ECMWF ERA5 reanalysis", "ECMWF / Copernicus", "reanalysis",
        "https://cds.climate.copernicus.eu/", "CDS API (also ARCO-ERA5 Zarr on Google Cloud)", auth="Free CDS account + API key",
        license="Copernicus licence (free, commercial use permitted with attribution)")
planned("noaa-hrrr", "NOAA HRRR", "NOAA", "model", "https://registry.opendata.aws/noaa-hrrr-pds/", "GRIB2 on AWS (Herbie / cfgrib), byte-range subsetting")
planned("noaa-gfs", "NOAA GFS", "NOAA", "model", "https://registry.opendata.aws/noaa-gfs-bdp-pds/", "GRIB2 on AWS")
planned("noaa-nexrad", "NOAA NEXRAD Level II", "NOAA", "observed", "https://registry.opendata.aws/noaa-nexrad/", "Volume scans on AWS (Py-ART)")
planned("noaa-goes", "NOAA GOES-R ABI (incl. cloud products)", "NOAA", "observed", "https://registry.opendata.aws/noaa-goes/", "NetCDF on AWS; cloud top height/phase L2 products")
planned("nasa-gpm", "NASA GPM IMERG", "NASA GES DISC", "gridded_observation", "https://gpm.nasa.gov/data/imerg", "OPeNDAP / earthaccess", auth="Free NASA Earthdata login")
planned("nasa-modis", "NASA MODIS cloud products (MOD06/MYD06)", "NASA LAADS", "observed", "https://ladsweb.modaps.eosdis.nasa.gov/", "earthaccess", auth="Free NASA Earthdata login")
planned("usgs-3dep", "USGS 3DEP elevation (analysis grade)", "USGS", "observed", "https://www.usgs.gov/3d-elevation-program", "Cloud-optimized GeoTIFF")
planned("natural-earth", "Natural Earth", "Natural Earth", "boundary", "https://www.naturalearthdata.com/", "File download", license="Public domain")
planned("osm", "OpenStreetMap (geocoding, basemap)", "OpenStreetMap contributors", "boundary", "https://www.openstreetmap.org/",
        "Nominatim (low volume) or self-hosted geocoder", license="ODbL 1.0 (attribution, share-alike on databases)")

SOURCES = {s["id"]: s for s in S}


def get_source(source_id: str) -> dict:
    return SOURCES[source_id]
