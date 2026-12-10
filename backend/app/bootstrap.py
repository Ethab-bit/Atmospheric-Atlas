"""One-time / idempotent bootstrap: registry, boundaries, station catalogues.

Run:  python -m app.bootstrap            (all CONUS boundaries + demo-state stations)
      python -m app.bootstrap --states UT CO ID WY
"""
from __future__ import annotations

import argparse
import logging

import geopandas as gpd
import pandas as pd
from geoalchemy2.shape import from_shape
from shapely.geometry import MultiPolygon, Point, shape
from sqlalchemy import delete, func, select

from app.adapters import ghcn, igra, snotel, usgs, wbd
from app.adapters.nclimdiv import NCEI_STATE_CODES
from app.cache import fetch_binary
from app.config import get_settings
from app.db import SessionLocal, init_db
from app.models import DataSource, Region, Station
from app.registry import S as REGISTRY

log = logging.getLogger("bootstrap")


def seed_registry(db) -> None:
    for s in REGISTRY:
        db.merge(DataSource(**s))
    db.commit()


def _mp(geom):
    return geom if isinstance(geom, MultiPolygon) else MultiPolygon([geom])


def load_boundaries(db) -> None:
    s = get_settings()
    if db.scalar(select(func.count()).select_from(Region).where(Region.kind.in_(["state", "county"]))):
        log.info("boundaries already loaded")
        return
    st_zip, _ = fetch_binary("census", "states_5m", s.census_states_url, None, ".zip")
    co_zip, _ = fetch_binary("census", "counties_5m", s.census_counties_url, None, ".zip")
    states = gpd.read_file(f"zip://{st_zip}").to_crs(4326)
    states = states[states["STUSPS"].isin(NCEI_STATE_CODES)]
    fips_to_postal = dict(zip(states["STATEFP"], states["STUSPS"]))
    counties = gpd.read_file(f"zip://{co_zip}").to_crs(4326)
    counties = counties[counties["STATEFP"].isin(fips_to_postal)]
    for _, r in states.iterrows():
        db.add(Region(kind="state", code=r["STUSPS"], name=r["NAME"], state=r["STUSPS"], state_fips=r["STATEFP"],
                      area_km2=float(r["ALAND"] + r["AWATER"]) / 1e6, source_id="census-cb",
                      geom=from_shape(_mp(r.geometry), srid=4326)))
    for _, r in counties.iterrows():
        st = fips_to_postal[r["STATEFP"]]
        db.add(Region(kind="county", code=f"{st}-{r['COUNTYFP']}", name=f"{r['NAMELSAD']}, {st}", state=st,
                      state_fips=r["STATEFP"], county_fips=r["COUNTYFP"],
                      area_km2=float(r["ALAND"] + r["AWATER"]) / 1e6, source_id="census-cb",
                      geom=from_shape(_mp(r.geometry), srid=4326)))
    db.commit()
    log.info("loaded %d states, %d counties", len(states), len(counties))


def load_stations(db, states: list[str]) -> None:
    cat = ghcn.station_catalog(states)
    db.execute(delete(Station).where(Station.network == "ghcnd", Station.state.in_(states)))
    for r in cat.itertuples():
        db.add(Station(id=r.id, network="ghcnd", name=r.name, state=r.state, lat=r.lat, lon=r.lon,
                       elevation_m=None if pd.isna(r.elevation_m) else r.elevation_m,
                       first_year=int(r.first_year), last_year=int(r.last_year), elements=list(r.elements),
                       geom=from_shape(Point(r.lon, r.lat), srid=4326)))
    db.commit()
    log.info("loaded %d GHCN-D stations for %s", len(cat), states)
    # IGRA2 station list
    s = get_settings()
    p, _ = fetch_binary("igra", "igra2-station-list", f"{s.igra_base}/doc/igra2-station-list.txt", 24 * 30, ".txt")
    db.execute(delete(Station).where(Station.network == "igra2"))
    for line in p.read_text().splitlines():
        sid = line[0:11].strip()
        if not sid.startswith("US"):
            continue
        lat, lon = float(line[12:20]), float(line[21:30])
        elev = float(line[31:37])
        st = line[38:40].strip() or None
        first, last = int(line[72:76]), int(line[77:81])
        db.add(Station(id=sid, network="igra2", name=line[41:71].strip(), state=st, lat=lat, lon=lon,
                       elevation_m=None if elev <= -998 else elev, first_year=first, last_year=last,
                       elements=["sounding"], geom=from_shape(Point(lon, lat), srid=4326)))
    db.commit()


def load_water(db, states: list[str]) -> None:
    """SNOTEL sites, USGS daily-discharge gauges and WBD HUC8/HUC10 regions for `states`."""
    sn = snotel.station_catalog(states)
    db.execute(delete(Station).where(Station.network == "snotel", Station.state.in_(states)))
    for r in sn:
        db.add(Station(id=r["id"], network="snotel", name=r["name"], state=r["state"], lat=r["lat"], lon=r["lon"],
                       elevation_m=r["elevation_m"], first_year=r["first_year"], last_year=None,
                       elements=["WTEQ", "SNWD", "PREC", "TAVG"], extra={"huc12": r["huc"], "county": r["county"]},
                       geom=from_shape(Point(r["lon"], r["lat"]), srid=4326)))
    db.commit()
    log.info("loaded %d SNOTEL sites", len(sn))
    gs = usgs.gauge_catalog(states)
    db.execute(delete(Station).where(Station.network == "usgs", Station.state.in_(states)))
    for g in gs:
        db.add(Station(id=g["id"], network="usgs", name=g["name"], state=g["state"], lat=g["lat"], lon=g["lon"],
                       elevation_m=None, first_year=g["first_year"], last_year=g["last_year"], elements=["00060"],
                       extra={"huc12": g["huc"], "drainage_area_mi2": g["drainage_area_mi2"]},
                       geom=from_shape(Point(g["lon"], g["lat"]), srid=4326)))
    db.commit()
    log.info("loaded %d USGS gauges", len(gs))
    for level in ("huc8", "huc10"):
        feats = wbd.fetch(level, states)
        existing = set(db.scalars(select(Region.code).where(Region.kind == level)))
        n = 0
        for f in feats:
            p = f["properties"]
            code = p[level]
            if code in existing or not f.get("geometry"):
                continue
            g = shape(f["geometry"])
            if not g.is_valid:
                g = g.buffer(0)
            existing.add(code)
            db.add(Region(kind=level, code=code, name=f"{p['name']} ({level.upper()} {code})", state=None,
                          area_km2=p.get("areasqkm"), source_id="usgs-wbd", geom=from_shape(_mp(g), srid=4326)))
            n += 1
        db.commit()
        log.info("loaded %d %s regions", n, level)


def main(argv=None):
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser()
    ap.add_argument("--states", nargs="*", default=None)
    ap.add_argument("--skip-stations", action="store_true")
    ap.add_argument("--skip-water", action="store_true")
    a = ap.parse_args(argv)
    init_db()
    with SessionLocal() as db:
        seed_registry(db)
        load_boundaries(db)
        if not a.skip_stations:
            load_stations(db, a.states or get_settings().demo_states)
        if not a.skip_water:
            load_water(db, a.states or get_settings().demo_states)


if __name__ == "__main__":
    main()
