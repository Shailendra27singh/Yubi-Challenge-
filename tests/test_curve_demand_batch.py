from datetime import date
from decimal import Decimal as D

import pytest

from bondengine.batch import OUT_FIELDS, process_row, run_batch
from bondengine.bond import Bond
from bondengine.cashflows import build
from bondengine.curve import ZeroCurve, dirty_price_from_curve
from bondengine.daycount import DayCount, year_frac
from bondengine.demand import demand_at, estimate_elasticity, optimal_quote
from bondengine.samples import generate

B = Bond("c", D("0.05"), 2, date(2020, 1, 15), date(2030, 1, 15), DayCount.THIRTY_360)
S = date(2026, 3, 10)


def test_flat_curve_matches_manual_discounting():
    z = D("0.04")
    got = dirty_price_from_curve(B, S, ZeroCurve((D(1), D(10)), (z, z)))
    sch = build(B, S)
    exp = sum(a * (-z * year_frac(DayCount.ACT_365F, S, p)).exp() for a, p in zip(sch.amounts, sch.pay_dates))
    assert abs(got - exp) < D("1e-25")


def test_curve_parallel_shift_lowers_price_and_interpolates():
    lo = ZeroCurve((D(1), D(5)), (D("0.02"), D("0.04")))
    hi = ZeroCurve((D(1), D(5)), (D("0.03"), D("0.05")))
    assert dirty_price_from_curve(B, S, hi) < dirty_price_from_curve(B, S, lo)
    assert lo.zero(D(3)) == D("0.03") and lo.zero(D("0.1")) == D("0.02") and lo.zero(D(50)) == D("0.04")
    with pytest.raises(ValueError):
        ZeroCurve((D(2), D(1)), (D("0.01"), D("0.02")))


def test_elasticity_recovered_exactly_and_noise_robust():
    ps = [D(98), D(99), D(100), D(101), D(102)]
    fit = estimate_elasticity(ps, [1000 * p ** -2 for p in ps])
    assert abs(fit.elasticity - 2) < D("1e-20") and abs(fit.r2 - 1) < D("1e-20")
    assert abs(demand_at(fit, D(100)) - D("0.1")) < D("1e-18")
    with pytest.raises(ValueError):
        estimate_elasticity([D(100)] * 3, [D(1), D(2), D(3)])


def test_optimal_quote_markup_rule():
    assert optimal_quote(D(100), D(40), D("0.5")) == D(100) * 40 / 39   # unconstrained e/(e-1)
    assert optimal_quote(D(100), D(2)) == D(105)                        # capped
    assert optimal_quote(D(100), D("0.8")) == D(105)                    # inelastic -> cap


def test_batch_never_crashes_and_flags_bad_rows():
    good = generate(3)
    bad = [dict(good[0], bond_id="X1", frequency="3"), dict(good[0], bond_id="X2", maturity_date="nope"),
           dict(good[0], bond_id="X3", mode="???"), dict(good[0], bond_id="X4", settle_date="2099-01-01"),
           {"bond_id": "X5"}]
    out = run_batch(good + bad)
    assert [o["bond_id"] for o in out] == [g["bond_id"] for g in good] + ["X1", "X2", "X3", "X4", "X5"]
    assert all(o["error"] == "" for o in out[:3]) and all(o["error"] for o in out[3:])
    assert set(out[0]) == set(OUT_FIELDS)


def test_parallel_is_bit_identical_to_serial_and_repeatable():
    rows = generate(300, seed=7)
    assert run_batch(rows, workers=1) == run_batch(rows, workers=3) == run_batch(rows, workers=1)


def test_out_of_sample_universe_roundtrip():
    """Different seeds => unseen conventions/dates; price-mode rows must reproduce their input price."""
    for seed in (1, 2, 3):
        for row in generate(150, seed):
            o = process_row(row)
            assert o["error"] == "", o
            if row["mode"] == "price":
                assert abs(D(o["clean_price"]) - D(row["value"])) <= D("0.00001")
