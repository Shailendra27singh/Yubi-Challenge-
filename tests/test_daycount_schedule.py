from datetime import date, timedelta
from decimal import Decimal as D

from hypothesis import given, settings, strategies as st

from bondengine.daycount import DayCount as DC, days_30_360_us, days_30e_360, period_fraction, year_frac
from bondengine.schedule import BDC, Calendar, adjust, coupon_dates

dates = st.dates(min_value=date(2000, 1, 1), max_value=date(2060, 12, 31))


def test_isda_reference_example():
    assert year_frac(DC.ACT_ACT_ISDA, date(2003, 11, 1), date(2004, 5, 1)) == D(61) / 365 + D(121) / 366


def test_30_360_us_rules():
    assert days_30_360_us(date(2007, 1, 30), date(2007, 3, 31)) == 60
    assert days_30_360_us(date(2007, 1, 31), date(2007, 2, 28)) == 28
    assert days_30_360_us(date(2007, 2, 28), date(2007, 3, 31)) == 30   # last-Feb start -> 30
    assert days_30_360_us(date(2008, 2, 29), date(2008, 8, 31)) == 180


def test_30e_360_rules():
    assert days_30e_360(date(2007, 1, 31), date(2007, 3, 31)) == 60


def test_actual_bases():
    assert year_frac(DC.ACT_360, date(2024, 1, 1), date(2024, 7, 1)) == D(182) / 360
    assert year_frac(DC.ACT_365F, date(2024, 1, 1), date(2025, 1, 1)) == D(366) / 365


def test_icma_period_fraction_is_actual_ratio():
    assert period_fraction(DC.ACT_ACT_ICMA, date(2024, 1, 15), date(2024, 3, 1), date(2024, 7, 15)) == D(46) / D(182)


@settings(max_examples=200, deadline=None)
@given(dates, dates, dates)
def test_additivity_and_antisymmetry(a, b, c):
    a, b, c = sorted([a, b, c])
    for dc in (DC.ACT_360, DC.ACT_365F, DC.ACT_ACT_ISDA):
        assert abs(year_frac(dc, a, c) - year_frac(dc, a, b) - year_frac(dc, b, c)) < D("1e-25")
    for dc in (DC.ACT_360, DC.THIRTY_E_360, DC.ACT_ACT_ISDA):  # 30/360 US is order-dependent by definition
        assert year_frac(dc, a, b) == -year_frac(dc, b, a)


@settings(max_examples=200, deadline=None)
@given(dates, st.integers(1, 5000))
def test_period_fraction_bounds(start, span):
    end = start + timedelta(days=max(span, 31))
    mid = start + timedelta(days=span // 2)
    for dc in DC:
        if dc in (DC.THIRTY_360, DC.THIRTY_E_360) and (end - start).days < 31:
            continue
        f = period_fraction(dc, start, min(mid, end), end)
        assert 0 <= f <= 1


def test_schedule_eom_and_anchor():
    d = coupon_dates(date(2020, 1, 1), date(2025, 2, 28), 2)
    assert d[-1] == date(2025, 2, 28) and d[-2] == date(2024, 8, 31)   # EOM rolls
    assert all(b > a for a, b in zip(d, d[1:]))
    assert d[0] <= date(2020, 1, 1) < d[1]


@given(st.integers(2000, 2040), st.integers(1, 12), st.integers(1, 28), st.sampled_from([1, 2, 4, 12]), st.integers(1, 25))
def test_schedule_spacing_property(y, m, dd, freq, years):
    mat = date(y + years, m, dd)
    d = coupon_dates(date(y, m, dd) - timedelta(days=17), mat, freq)
    months = [(b.year - a.year) * 12 + b.month - a.month for a, b in zip(d, d[1:])]
    assert set(months) == {12 // freq}


def test_business_day_adjustment():
    sat = date(2025, 3, 15)
    assert adjust(sat, BDC.FOLLOWING) == date(2025, 3, 17)
    assert adjust(sat, BDC.PRECEDING) == date(2025, 3, 14)
    assert adjust(sat, BDC.NONE) == sat
    # Sat 31 May 2025: following would cross the month -> modified falls back to Fri
    assert adjust(date(2025, 5, 31), BDC.MOD_FOLLOWING) == date(2025, 5, 30)
    cal = Calendar(frozenset({date(2025, 3, 17)}))
    assert adjust(sat, BDC.FOLLOWING, cal) == date(2025, 3, 18)
