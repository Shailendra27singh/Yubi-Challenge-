from datetime import date, timedelta
from decimal import Decimal as D

import pytest
from hypothesis import given, settings, strategies as st

from bondengine.bond import Bond
from bondengine.cashflows import build
from bondengine.daycount import DayCount
from bondengine.pricing import accrued_interest, clean_price, dirty_price, risk, yield_to_maturity
from bondengine.schedule import BDC

ISSUE, MAT = date(2020, 1, 15), date(2030, 1, 15)


def mk(c="0.06", f=2, dc=DayCount.THIRTY_360, issue=ISSUE, mat=MAT, bdc=BDC.FOLLOWING):
    return Bond("T", D(c), f, issue, mat, dc, bdc)


def naive_dirty(bond, settle, y):
    """Independent oracle: direct discounting with Decimal powers (no Horner, no shared code path)."""
    s = build(bond, settle)
    a = 1 - s.elapsed
    return sum((c / (1 + y / bond.frequency) ** (k + a) for k, c in enumerate(s.amounts)), D(0))


bonds = st.builds(
    lambda c, f, dc, bdc, iss, yrs, extra: Bond("H", D(c) / 800, f, iss, iss + timedelta(days=365 * yrs + extra), dc, bdc),
    st.integers(0, 80), st.sampled_from([1, 2, 4, 12]), st.sampled_from(list(DayCount)), st.sampled_from(list(BDC)),
    st.dates(date(2005, 1, 1), date(2024, 1, 1)), st.integers(2, 30), st.integers(0, 364))


def settle_for(b, frac):
    span = (b.maturity_date - b.issue_date).days
    return b.issue_date + timedelta(days=int(span * frac))


def test_par_at_coupon_date_when_yield_equals_coupon():
    assert abs(clean_price(mk(), date(2026, 1, 15), D("0.06")) - 100) < D("1e-25")


def test_matches_closed_form_annuity():
    n, i = 8, D("0.08") / 2                      # settle 2026-01-15 -> 8 remaining semiannual coupons
    expected = 3 * (1 - (1 + i) ** -n) / i + 100 * (1 + i) ** -n
    assert abs(clean_price(mk(), date(2026, 1, 15), D("0.08")) - expected) < D("1e-25")


def test_zero_coupon():
    b = mk(c="0", f=1, mat=date(2030, 1, 15))
    assert abs(clean_price(b, date(2026, 1, 15), D("0.05")) - 100 / D("1.05") ** 4) < D("1e-25")


def test_accrued_midperiod_30_360():
    assert accrued_interest(mk(), date(2026, 4, 15)) == D("1.5")     # 90/180 of a 3.00 coupon


def test_short_first_coupon_accrues_from_issue():
    b = mk(issue=date(2020, 3, 15))                                  # period began 2020-01-15
    s = build(b, date(2020, 4, 15))
    assert abs(s.amounts[0] - D(2)) < D("1e-25")                     # stub coupon pro-rated: 3 * (1 - 60/180)
    assert abs(s.accrued - D("0.5")) < D("1e-25")                  # 3 * 30/180


def test_errors():
    with pytest.raises(ValueError):
        build(mk(), MAT)
    with pytest.raises(ValueError):
        build(mk(), date(2019, 1, 1))
    with pytest.raises(ValueError):
        Bond("x", D("0.05"), 3, ISSUE, MAT)
    with pytest.raises(ValueError):
        yield_to_maturity(mk(), date(2026, 1, 15), D(0))


def test_negative_yield_supported():
    b = mk(c="0.01")
    y = yield_to_maturity(b, date(2026, 1, 15), D(104))
    assert y < 0 and abs(clean_price(b, date(2026, 1, 15), y) - 104) < D("1e-20")


@settings(max_examples=150, deadline=None)
@given(bonds, st.floats(0.0, 0.97), st.integers(1, 1000))
def test_price_matches_naive_oracle(b, frac, y_bp):
    s, y = settle_for(b, frac), D(y_bp) / 10000
    assert abs(dirty_price(b, s, y) - naive_dirty(b, s, y)) < D("1e-20")


@settings(max_examples=150, deadline=None)
@given(bonds, st.floats(0.0, 0.97), st.integers(1, 1000), st.integers(1, 50))
def test_price_strictly_decreasing_in_yield(b, frac, y_bp, bump):
    s, y = settle_for(b, frac), D(y_bp) / 10000
    assert dirty_price(b, s, y) > dirty_price(b, s, y + D(bump) / 10000)


@settings(max_examples=150, deadline=None)
@given(bonds, st.floats(0.0, 0.97), st.integers(5, 1500))
def test_yield_price_roundtrip(b, frac, y_bp):
    s, y = settle_for(b, frac), D(y_bp) / 10000
    p = clean_price(b, s, y)
    assert abs(yield_to_maturity(b, s, p) - y) < D("1e-15")


@settings(max_examples=100, deadline=None)
@given(bonds, st.floats(0.0, 0.97), st.integers(10, 1000))
def test_clean_plus_accrued_is_dirty_and_accrued_bounded(b, frac, y_bp):
    s, y = settle_for(b, frac), D(y_bp) / 10000
    sc = build(b, s)
    assert abs(clean_price(b, s, y) + sc.accrued - dirty_price(b, s, y, sc)) < D("1e-25")
    assert 0 <= sc.accrued <= b.coupon_rate * 100 / b.frequency + D("1e-20")


@settings(max_examples=80, deadline=None)
@given(bonds, st.floats(0.0, 0.9), st.integers(50, 1000))
def test_duration_and_convexity_match_finite_differences(b, frac, y_bp):
    s, y, h = settle_for(b, frac), D(y_bp) / 10000, D("1e-6")
    r = risk(b, s, y)
    p0, up, dn = (dirty_price(b, s, y + k * h) for k in (0, 1, -1))
    assert abs(r.modified - (-(up - dn) / (2 * h) / p0)) < D("1e-6") * max(D(1), r.modified)
    assert abs(r.convexity - ((up - 2 * p0 + dn) / (h * h) / p0)) < D("1e-4") * max(D(1), r.convexity)
    assert abs(r.dirty - p0) < D("1e-25")
