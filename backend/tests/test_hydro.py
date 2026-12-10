import numpy as np
import pandas as pd
import pytest

from app.science import hydro


def test_water_year_boundaries():
    assert hydro.water_year(pd.Timestamp("2023-09-30")) == 2023
    assert hydro.water_year(pd.Timestamp("2023-10-01")) == 2024
    idx = pd.DatetimeIndex(["2023-10-01", "2024-02-29"])
    assert list(hydro.day_of_water_year(idx)) == [0, 151]


def test_acre_feet_conversion():
    assert hydro.ACRE_FT_PER_CFS_DAY == pytest.approx(1.98347, rel=1e-5)
    days = pd.date_range("2022-10-01", "2023-09-30", freq="D")
    r = hydro.water_year_runoff(pd.Series(1.0, index=days))
    assert r.loc[2023, "volume_af"] == pytest.approx(365 * 1.98347, rel=1e-5) and r.loc[2023, "complete"]


def test_runoff_incomplete_year_flagged():
    days = pd.date_range("2022-10-01", "2023-03-31", freq="D")
    r = hydro.water_year_runoff(pd.Series(10.0, index=days))
    assert not r.loc[2023, "complete"]


def test_swe_metrics_peak_apr1_meltout():
    days = pd.date_range("2022-10-01", "2023-09-30", freq="D")
    v = np.concatenate([np.linspace(0, 30, 182), np.linspace(30, 0, 60), np.zeros(len(days) - 242)])
    m = hydro.swe_metrics(pd.Series(v, index=days))
    row = m.loc[2023]
    assert row["peak"] == pytest.approx(30) and row["peak_date"] == "2023-03-31"
    assert row["apr1"] == pytest.approx(30)  # melt ramp starts at 30 on Apr 1
    assert row["meltout_date"] == "2023-05-30" and row["complete"]


def test_basin_index_ratio_of_sums():
    bi = hydro.basin_index({"a": 10, "b": 30, "c": None}, {"a": 20, "b": 20, "c": 5})
    assert bi["percent_of_median"] == pytest.approx(100.0) and bi["n_sites"] == 2
    assert hydro.percent_of(5, 0) is None


def test_seasonal_total_requires_all_months():
    idx = pd.date_range("2000-10-01", periods=24, freq="MS")
    s = pd.Series(1.0, index=idx).drop(pd.Timestamp("2002-01-01"))
    st = hydro.seasonal_total(s, [11, 12, 1, 2, 3])
    assert list(st.index) == [2001] and st.loc[2001] == 5


def test_target_control_perfect_relationship_and_mdc():
    rng = np.random.default_rng(0)
    c = pd.Series(rng.normal(100, 20, 30), index=range(1990, 2020))
    t = 1.5 * c + rng.normal(0, 5, 30)
    r = hydro.target_control(t, c)
    assert r["n_years"] == 30 and r["slope"] == pytest.approx(1.5, abs=0.15) and r["r_squared"] > 0.9
    # More evaluation years -> smaller detectable change.
    m = r["detectable_change_fraction"]
    assert m[3] > m[5] > m[10] > 0
    assert hydro.target_control(t.iloc[:5], c.iloc[:5])["error"]
