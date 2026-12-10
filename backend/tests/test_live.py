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


def test_snotel_real_data():
    from app.adapters import snotel
    df, meta = snotel.get_daily("766:UT:SNTL")  # Snowbird
    assert len(df) > 10000 and "swe_median" in df
    assert 600 < df.loc["2024-04-01", "swe"] < 2000  # mm; ~47 in on Apr 1 2024
    assert meta["url"].startswith("https://wcc.sc.egov.usda.gov")


def test_usgs_bear_river_runoff():
    from app.adapters import usgs
    from app.science import hydro
    df, _ = usgs.get_daily("USGS-10126000")  # Bear River near Corinne
    r = hydro.water_year_runoff(df["q_cfs"])
    r = r.set_index("water_year") if "water_year" in r.columns else r
    assert r.loc[2024, "complete"] and 0.5e6 < r.loc[2024, "volume_af"] < 2.5e6


def test_target_control_real():
    from fastapi.testclient import TestClient

    from app.main import app
    body = {"metric": "apr1_swe", "target": [{"kind": "snotel", "id": "517:UT:SNTL"}],
            "control": [{"kind": "snotel", "id": "484:ID:SNTL"}]}
    d = TestClient(app).post("/api/water/target-control", json=body).json()
    assert d["n_years"] >= 30 and 0 < d["pearson_r"] < 1
    assert "does not estimate" in d["scope_note"]
