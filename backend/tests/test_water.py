"""Phase 2 water module: parsers, JSON safety, spatial selection and target/control validation."""
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.adapters.snotel import parse_daily
from app.science.units import json_safe
from tests.conftest import requires_db


def test_snotel_parse_converts_units_and_keeps_gaps():
    payload = [{"stationTriplet": "766:UT:SNTL", "data": [
        {"stationElement": {"elementCode": "WTEQ"}, "values": [
            {"date": "2024-04-01", "value": 10.0, "median": 8.0},
            {"date": "2024-04-02", "value": None, "median": 8.1}]},
        {"stationElement": {"elementCode": "TAVG"}, "values": [{"date": "2024-04-01", "value": 32.0}]},
        {"stationElement": {"elementCode": "XXXX"}, "values": [{"date": "2024-04-01", "value": 1.0}]},
    ]}]
    df = parse_daily(payload)
    assert df.loc["2024-04-01", "swe"] == pytest.approx(254.0)
    assert df.loc["2024-04-01", "swe_median"] == pytest.approx(203.2)
    assert math.isnan(df.loc["2024-04-02", "swe"])  # missing stays missing
    assert df.loc["2024-04-01", "tavg"] == pytest.approx(0.0)
    assert "tavg_median" not in df.columns and "XXXX" not in df.columns


def test_json_safe_nulls_non_finite():
    out = json_safe({"a": float("nan"), "b": [np.float64(1.5), float("inf")], "c": np.int64(3), "d": 3.4000000000000004})
    assert out == {"a": None, "b": [1.5, None], "c": 3, "d": 3.4}


@requires_db
class TestWaterAPI:
    def setup_method(self):
        from app.main import app
        self.c = TestClient(app)

    def _region(self, kind, q, code=None):
        rows = self.c.get("/api/regions", params={"kind": kind, "q": q}).json()
        return next(r for r in rows if code is None or r["code"] == code)

    def test_huc_regions_loaded_and_searchable(self):
        r = self._region("huc8", "Upper Bear")
        assert r["code"] == "16010101"

    def test_snotel_and_usgs_stations_are_spatial(self):
        ut = self._region("state", "UT", "UT")
        for net in ("snotel", "usgs"):
            fc = self.c.get("/api/stations", params={"region_id": ut["id"], "network": net}).json()
            assert fc["count"] > 50
            states = [f["properties"].get("state") for f in fc["features"]]
            assert sum(s == "UT" for s in states) / len(states) > 0.9

    def test_target_control_rejects_overlap_and_empty(self):
        m = {"kind": "snotel", "id": "766:UT:SNTL"}
        r = self.c.post("/api/water/target-control", json={"metric": "apr1_swe", "target": [m], "control": [m]})
        assert r.status_code == 400 and "both" in r.json()["detail"]
        r = self.c.post("/api/water/target-control", json={"metric": "apr1_swe", "target": [m], "control": []})
        assert r.status_code == 400

    def test_snow_region_404(self):
        assert self.c.get("/api/water/snow/region/99999999").status_code == 404
