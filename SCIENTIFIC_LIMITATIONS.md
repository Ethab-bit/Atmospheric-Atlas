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
totals split a winter across two years; water-year totals are planned. Snow water equivalent (SNOTEL)
is the better water-supply metric and is planned.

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
