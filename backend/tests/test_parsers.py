import pandas as pd
import pytest

from app.adapters import ghcn, igra, nclimdiv
from app.science import sounding

CAG = {"description": {"title": "Utah Precipitation", "units": "Inches"},
       "data": {"202001": {"value": 1.0}, "202002": {"value": 2.0}, "202003": {"value": None}}}


def test_nclimdiv_parse_converts_inches_and_skips_missing():
    s = nclimdiv.parse_payload(CAG, "pcp")
    assert list(s.values) == [25.4, 50.8]
    assert s.index[0] == pd.Timestamp("2020-01-01")


def test_nclimdiv_parse_temperature():
    s = nclimdiv.parse_payload({"data": {"202001": {"value": 50.0}}}, "tavg")
    assert s.iloc[0] == pytest.approx(10.0)


def test_nclimdiv_state_codes():
    assert nclimdiv.NCEI_STATE_CODES["UT"] == "42" and nclimdiv.NCEI_STATE_CODES["CO"] == "05"
    assert nclimdiv.NCEI_STATE_CODES["ID"] == "10" and len(nclimdiv.NCEI_STATE_CODES) == 48
    assert "statewide/time-series/42/pcp/all/1/1895-2026" in nclimdiv.build_url("state", "UT", "pcp", 2026)
    assert "statewide/time-series/5/pcp" in nclimdiv.build_url("state", "CO", "pcp", 2026)
    with pytest.raises(nclimdiv.NClimDivError):
        nclimdiv.cag_path("state", "HI")


def test_gsom_parse_missing_days():
    rows = [{"DATE": "2023-01", "STATION": "X", "SNOW": "257", "SNOW_ATTRIBUTES": "1,,,W", "PRCP": "69.2",
             "PRCP_ATTRIBUTES": ",,,W", "TAVG": "0.9", "TAVG_ATTRIBUTES": ",W"}]
    df = ghcn.parse_gsom(rows)
    assert df.loc["2023-01-01", "SNOW"] == 257 and df.loc["2023-01-01", "SNOW_missing_days"] == 1
    assert df.loc["2023-01-01", "PRCP_missing_days"] == 0


def test_ghcn_station_fixed_width():
    line = "USW00024127  40.7706 -111.9650 1288.4 UT SALT LAKE CITY INTL AP                 72572"
    df = ghcn.parse_stations(line)
    r = df.iloc[0]
    assert r["id"] == "USW00024127" and r["state"] == "UT" and r["elevation_m"] == pytest.approx(1288.4)


def _lvl(t1, t2, et, p, gph, t, rh, dpd, wd, ws, pf="B", zf="B", tf="B"):
    """Build an IGRA2 data line using the documented fixed-width columns."""
    return f"{t1}{t2} {et:5d} {p:6d}{pf}{gph:5d}{zf}{t:5d}{tf}{rh:5d} {dpd:5d} {wd:5d} {ws:5d}"


IGRA = "\n".join([
    "#USM00072572 2026 01 01 00 2307    6 ncdc-nws ncdc-gts  407722 -1119552",
    _lvl(2, 1, 0, 87700, 1289, 38, 600, 7, 319, 21),
    _lvl(1, 0, 48, 85000, 1541, 17, 573, 75, 349, 19),
    _lvl(1, 0, 558, 70000, 3126, 32, 283, 165, 181, 58),
    _lvl(2, 0, 600, 60000, -9999, -80, 200, 120, 200, 80, zf=" "),
    _lvl(1, 0, 700, 50000, 5690, -200, 100, 150, 250, 150),
    _lvl(1, 0, 800, 40000, 7300, -350, -9999, -9999, 260, 200),
]) + "\n"


def test_igra_parse_and_units():
    h, lv = igra.parse_igra(IGRA)
    assert h.iloc[0]["sounding_id"] == "2026010100" and h.iloc[0]["lat"] == pytest.approx(40.7722)
    first = lv.iloc[0]
    assert first["pressure_hpa"] == 877.0 and first["temperature_c"] == pytest.approx(3.8)
    assert first["dewpoint_c"] == pytest.approx(3.1)  # 3.8 - 0.7 and first["wind_speed_ms"] == pytest.approx(2.1)
    assert pd.isna(lv.iloc[3]["height_m"])  # -9999 -> missing
    assert pd.isna(lv.iloc[5]["rh_pct"])


def test_sounding_levels_and_height_fill():
    _, lv = igra.parse_igra(IGRA)
    d = igra.get_sounding(lv, "2026010100")
    z = sounding.fill_heights(d)
    assert 3126 < z.iloc[3] < 5690  # interpolated in ln(p)
    fz = sounding.level_crossings(z.values, d["temperature_c"].values, 0.0)
    assert len(fz) == 1 and 3126 < fz[0] < z.iloc[3]
    diag = sounding.diagnostics(d)
    assert diag["lcl"]["pressure_hpa"] < 877 and diag["precipitable_water_mm"] > 0


def test_inversion_detection():
    z = [1000, 1200, 1400, 1600]
    t = [-5.0, -2.0, 1.0, -1.0]
    p = [880, 860, 840, 820]
    inv = sounding.inversions(z, t, p)
    assert inv and inv[0]["strength_c"] == pytest.approx(6.0) and inv[0]["surface_based"]
