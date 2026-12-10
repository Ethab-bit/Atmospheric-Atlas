import math

import pytest

from app.science import units as u


def test_inches_mm_exact():
    assert u.inches_to_mm(1) == 25.4
    assert u.mm_to_inches(25.4) == 1.0
    assert u.mm_to_inches(u.inches_to_mm(13.438)) == pytest.approx(13.438)


@pytest.mark.parametrize("f,c", [(32, 0), (212, 100), (-40, -40), (50, 10)])
def test_temperature(f, c):
    assert u.f_to_c(f) == pytest.approx(c)
    assert u.c_to_f(c) == pytest.approx(f)


def test_display_and_deltas():
    assert u.to_display(254.0, "precipitation", "imperial") == pytest.approx(10.0)
    assert u.to_display(10.0, "temperature", "imperial") == pytest.approx(50.0)
    assert u.to_display(-1.5, "index", "imperial") == -1.5
    # A temperature *difference* must not get the +32 offset.
    assert u.to_display_delta(1.0, "temperature", "imperial") == pytest.approx(1.8)
    assert u.unit_label("precipitation", "imperial") == "in"
    assert u.to_display(None, "temperature", "imperial") is None
    assert not math.isnan(u.f_delta_to_c(9))
