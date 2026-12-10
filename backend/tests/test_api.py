"""API + geographic filtering tests against PostGIS (bootstrap must have run)."""
from fastapi.testclient import TestClient

from tests.conftest import requires_db

pytestmark = requires_db


def client():
    from app.main import app
    return TestClient(app)


def _state(c, code):
    return next(r for r in c.get("/api/regions", params={"kind": "state", "q": code}).json() if r["code"] == code)


def test_health_and_sources():
    c = client()
    assert c.get("/api/health").json()["status"] == "ok"
    src = {s["id"]: s for s in c.get("/api/sources").json()}
    assert src["noaa-nclimdiv"]["status"] == "integrated"
    assert src["noaa-hrrr"]["status"] == "planned"
    for s in src.values():
        assert s["license"] and s["url"].startswith("http")


def test_point_in_region_lookup():
    c = client()
    rows = c.get("/api/regions/at", params={"lon": -111.89, "lat": 40.76}).json()  # Salt Lake City
    codes = {r["code"] for r in rows}
    assert "UT" in codes and "UT-035" in codes


def test_station_filter_is_spatial():
    c = client()
    ut = _state(c, "UT")
    fc = c.get("/api/stations", params={"region_id": ut["id"], "network": "ghcnd"}).json()
    assert fc["count"] > 100
    # GHCN station metadata carries a state code; the spatial filter must agree for (nearly) all of them.
    states = [f["properties"]["state"] for f in fc["features"]]
    assert sum(s == "UT" for s in states) / len(states) > 0.99
    igra = c.get("/api/stations", params={"region_id": ut["id"], "network": "igra2"}).json()
    assert any(f["properties"]["id"] == "USM00072572" for f in igra["features"])


def test_custom_polygon_validation_and_roundtrip():
    c = client()
    bad = c.post("/api/regions", json={"name": "bad", "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]}})
    assert bad.status_code == 400
    poly = {"type": "Polygon", "coordinates": [[[-112.0, 40.5], [-111.5, 40.5], [-111.5, 41.0], [-112.0, 41.0], [-112.0, 40.5]]]}
    r = c.post("/api/regions", json={"name": "Test box", "geometry": poly})
    assert r.status_code == 201
    rid = r.json()["id"]
    assert 2000 < r.json()["area_km2"] < 3500
    # nClimDiv series are not available for custom polygons and must say so rather than guess.
    assert c.get(f"/api/climate/{rid}/summary").status_code == 422
    assert c.delete(f"/api/regions/{rid}").status_code == 204


def test_projects_crud():
    c = client()
    ut = _state(c, "UT")
    p = c.post("/api/projects", json={"name": "Utah Winter Precipitation Study", "region_ids": [ut["id"]]}).json()
    assert p["regions"][0]["name"] == "Utah"
    it = c.post(f"/api/projects/{p['id']}/items", json={"kind": "chart", "title": "Annual precipitation", "config": {"region_id": ut["id"]}})
    assert it.status_code == 201
    assert c.get(f"/api/projects/{p['id']}").json()["items"][0]["title"] == "Annual precipitation"
    assert c.post("/api/projects", json={"name": "x", "region_ids": [999999]}).status_code == 400
    assert c.delete(f"/api/projects/{p['id']}").status_code == 204


def test_market_csv_parse():
    from app.routers.market import parse_csv
    rows, errors = parse_csv("name,category,source_links\nExample Water District,water_authority,https://a;https://b\n,other,\n")
    assert len(rows) == 1 and rows[0].source_links == ["https://a", "https://b"]
    assert errors and "missing name" in errors[0]
