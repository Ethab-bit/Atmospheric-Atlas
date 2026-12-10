"""Live upstream checks (network). Run with: pytest -m live"""
import pytest

from tests.conftest import requires_db

pytestmark = [pytest.mark.live, requires_db]


def test_utah_summary_real_data():
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    ut = next(r for r in c.get("/api/regions", params={"kind": "state", "q": "UT"}).json() if r["code"] == "UT")
    s = c.get(f"/api/climate/{ut['id']}/summary", params={"start": "1991-01", "end": "2020-12", "units": "imperial"}).json()
    mean = s["annual_precipitation"]["distribution"]["mean"]
    assert 10 < mean < 16  # Utah statewide normal is ~13 in
    assert s["annual_precipitation"]["provenance"]["source_id"] == "noaa-nclimdiv"
    assert s["coverage"]["pcp"]["fraction"] == 1.0


def test_compare_route_not_shadowed():
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    ids = [r["id"] for r in c.get("/api/regions", params={"kind": "state"}).json() if r["code"] in ("UT", "CO", "ID")]
    r = c.get("/api/climate/compare/summary", params={"region_ids": ",".join(map(str, ids)), "start": "2001-01", "end": "2020-12"})
    assert r.status_code == 200 and len(r.json()["regions"]) == 3
