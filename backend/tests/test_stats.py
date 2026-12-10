import numpy as np
import pandas as pd
import pytest

from app.science import stats


def monthly(values, start="2000-01"):
    return pd.Series(values, index=pd.date_range(start + "-01", periods=len(values), freq="MS"), dtype=float)


def test_annual_aggregate_flags_incomplete_years():
    s = monthly([1.0] * 18)  # 2000 complete, 2001 has 6 months
    a = stats.annual_aggregate(s, "sum")
    assert a.loc[2000, "value"] == 12 and bool(a.loc[2000, "complete"])
    assert not bool(a.loc[2001, "complete"])


def test_distribution_percentiles():
    d = stats.distribution(np.arange(1, 101, dtype=float))
    assert d["n"] == 100 and d["p50"] == pytest.approx(50.5) and d["p10"] == pytest.approx(10.9)
    assert d["cv"] == pytest.approx(d["std"] / d["mean"])


def test_trend_requires_ten_years_and_recovers_slope():
    assert stats.linear_trend(pd.Series([1.0] * 9, index=range(2000, 2009))) is None
    s = pd.Series([2.0 * (y - 2000) + 5 for y in range(2000, 2020)], index=range(2000, 2020))
    t = stats.linear_trend(s)
    assert t["slope_per_decade"] == pytest.approx(20.0) and t["r_squared"] == pytest.approx(1.0)


def test_seasons_assign_december_to_next_winter():
    # Dec 2000 = 10, Jan/Feb 2001 = 1 -> DJF(2001) = 12; incomplete DJF(2000) excluded.
    vals = [0.0] * 11 + [10.0] + [1.0, 1.0] + [0.0] * 10
    s = stats.seasonal_totals(monthly(vals))
    assert s["DJF"]["mean_total"] == pytest.approx(12.0) and s["DJF"]["n_seasons"] == 1


def test_coverage_reports_missing_months():
    s = monthly([1.0, np.nan, 1.0])
    c = stats.coverage(s, pd.Timestamp("2000-01-01"), pd.Timestamp("2000-04-01"))
    assert c["expected_months"] == 4 and c["available_months"] == 2 and c["missing_months"] == ["2000-02", "2000-04"]


def test_pdsi_classes_and_episodes():
    p = monthly([-4.5, -3.5, -3.2, 0.0, 2.0, -3.0, -1.5, -2.5])
    f = stats.pdsi_frequency(p)
    assert f["fraction_severe_or_worse"] == pytest.approx(4 / 8)
    assert f["classes"]["extreme_drought"] == pytest.approx(1 / 8)
    assert sum(f["classes"].values()) == pytest.approx(1.0)
    assert f["severe_episodes"][0] == {"start": "2000-01", "months": 3}
