# Scientific Limitations

This file states what the platform's numbers can and cannot support. It is part of the product:
summaries, reports and AI features must stay inside these limits.

## Data types are not interchangeable
- **Observed**: GHCN-D station gauges, IGRA2 radiosondes. Point measurements with instrument and siting error.
- **Gridded observation (modeled from stations)**: nClimDiv area averages (from nClimGrid) and PRISM. Interpolations. Mountain precipitation is the most uncertain part, and it is exactly the part that matters for orographic seeding and snowpack.
- **Model / reanalysis**: not integrated yet; will be labelled as such.
The UI shows a data-type badge on every metric. Do not merge these types in one statistic without saying so.

## Area averages hide terrain
Utah's 1991–2020 PRISM normal is 14.1 in on average but ranges from 5.4 to 58.2 in across its 4 km cells.
A state-level number says little about a specific mountain range. Use counties, custom polygons or
(planned) watersheds for any targeted question.

## nClimDiv vs PRISM will not match exactly
For Utah, nClimDiv 1995–2024 mean annual precipitation is 13.4 in; the PRISM 1991–2020 normal is
14.1 in. Different periods, different interpolation methods. Neither is "the truth"; differences of
this size are expected.

## Statistics
- Annual statistics use **complete calendar years only**; partial years are shown but excluded.
- Trends: ordinary least squares on annual values, reported per decade with p-value and R². No
  correction for autocorrelation, so p-values are indicative. PRISM explicitly recommends against using
  its data for very long-term trends; nClimDiv's early decades rest on sparse stations.
- Seasons are meteorological (DJF/MAM/JJA/SON); December counts toward the following winter.
- When the top two seasons differ by less than 2 percentage points we report them as tied rather
  than naming a "wettest season".
- Drought frequency uses Palmer (1965) PDSI classes on monthly values. PDSI has known weaknesses in
  snow-dominated regions (it handles snow storage poorly), so it under-represents snow drought.

## Snowfall
No areal snowfall product is integrated. Station snowfall (GHCN SNOW) depends on observer practice and
has frequent gaps; months with missing days are flagged and excluded from annual totals. Calendar-year
totals split a winter across two years. Snow water equivalent (SNOTEL, below) is the better
water-supply metric.

## Snowpack (SNOTEL)
- SNOTEL sites are points, mostly in mid-to-high elevation clearings. They do not represent basin-wide
  snowpack, low-elevation snow, or forested/wind-scoured terrain. Nothing is interpolated between sites.
- Percent of median uses the NRCS-published daily median (current NRCS normals period). Sites with short
  records have no median and are excluded from the basin index, not estimated.
- Basin index = sum of site SWE ÷ sum of site medians on one common date (the latest date every site
  has reported), following NRCS convention. It is not area-weighted and changes if the site set changes.
- A water year is "complete" when ≥90% of days have SWE. Peak SWE, April 1 SWE and melt-out date are
  computed only from reported days; missing days are not filled, so a gap at peak can understate it.
- Pillow sensors under-catch or over-read in some conditions (bridging, ice layers); NRCS QC flags are not
  yet surfaced. Seasonal precipitation from SNOTEL storage gauges has known under-catch of snow in wind.

## Streamflow (USGS)
- Gauged flow is **not natural flow**. Reservoir operations, diversions, return flows and transbasin
  imports change volumes and timing; many large Intermountain rivers (e.g. the Bear River below Bear Lake)
  are heavily managed. Trends in gauged runoff mix climate and management.
- Water-year volume = Σ daily mean cfs × 1.98347 acre-ft per cfs-day. Years with <95% of days are
  marked incomplete and excluded from statistics; missing days are never filled.
- Recent data are USGS-provisional and can be revised; the count of provisional days is shown.
- Daily medians by day of water year are computed here from complete years; they are not USGS statistics.

## Evaluation design (target/control)
- The tool fits OLS of the target-group value on the control-group value over common complete water years
  (`scipy.stats.linregress`) and reports r, R², residual SD and target/control ratio statistics.
- Minimum detectable change uses the regression prediction-error approximation:
  MDC = (z₁₋α/₂ + z_power) · s_e · √(1/N + 1/n) ÷ mean(target), with n calibration years and N future years.
  It assumes independent, normally distributed residuals and a stable relationship. Serial correlation,
  trends, and non-stationarity (e.g. forest change at a site) make the real MDC larger.
- **It does not know seeding history.** If any calibration year was seeded in either area, or a control is
  downwind of seeding, the calibration is contaminated. The user must restrict years using program records.
- Group values are the mean of members in years where every member reports; no infilling. Adding a
  member with a short record shortens the calibration period.
- The output is a design aid. It produces no effect estimate, and its numbers are not evidence that a
  program works or does not work.

## Soundings
- Only Salt Lake City, Grand Junction and Boise launch in the three demo states; Denver has no IGRA2
  data after 2022 in the current station list.
- Balloons drift tens of kilometres; one sounding represents the regional environment only broadly.
- Radiosonde humidity is unreliable at very low temperatures, so upper-level dewpoint and precipitable
  water carry extra uncertainty.
- Heights where IGRA2 lacks geopotential height are interpolated linearly in ln(p).
- Freezing level = lowest 0 °C crossing above the surface; multiple crossings (warm layers) are listed.
- −10 °C / −20 °C levels are reported because they are standard reference temperatures in cloud
  microphysics. **They are not a seeding suitability indicator.**

## What the platform deliberately does not do
- No cloud-seeding suitability or effectiveness score. Any future assessment needs a written,
  independently reviewed methodology (e.g. randomized or target/control designs with documented
  statistical power), validated against held-out data.
- No estimate of precipitation enhancement.
- No implication that precipitation becomes recoverable water: evapotranspiration, sublimation and
  infiltration losses are large and variable.
- No forecasts and no operational control of aircraft or seeding equipment.

## Reproducibility
Every upstream fetch is logged in `dataset_retrievals` with URL, time and SHA-256 of the raw
payload; cached Parquet files carry the same metadata. Because NCEI revises nClimDiv, re-running an
analysis later can change results. For evaluation-grade work, snapshot the cache with the report (planned:
immutable dataset snapshots attached to projects).
