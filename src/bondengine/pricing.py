"""Street-convention price/yield maths with Decimal arithmetic.

dirty(y) = v**a * sum_k c_k v**k,   v = 1/(1+y/f),  a = 1 - elapsed
Integer powers via Horner => one non-integer power per evaluation.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal as D

from .bond import Bond
from .cashflows import Schedule, build

_LO_FACTOR = D("0.99")   # y > -f*0.99 keeps 1 + y/f positive
_HI_YIELD = D(10)


def _dirty(cfs, a: D, y: D, f: int) -> D:
    v = 1 / (1 + y / f)
    s = D(0)
    for c in reversed(cfs):
        s = s * v + c
    return s * (v ** a if a else D(1))


def _dirty_and_slope(cfs, a: D, y: D, f: int):
    v = 1 / (1 + y / f)
    s = t = D(0)
    pw = D(1)
    for k, c in enumerate(cfs):
        term = c * pw
        s += term
        t += k * term
        pw *= v
    p = v ** a if a else D(1)
    dp_dv = (p / v) * (a * s + t)
    return p * s, dp_dv * (-(v * v) / f)


def dirty_price(bond: Bond, settle: date, y: D, sched: Schedule | None = None) -> D:
    sched = sched or build(bond, settle)
    return _dirty(sched.amounts, 1 - sched.elapsed, y, bond.frequency)


def clean_price(bond: Bond, settle: date, y: D) -> D:
    s = build(bond, settle)
    return _dirty(s.amounts, 1 - s.elapsed, y, bond.frequency) - s.accrued


def accrued_interest(bond: Bond, settle: date) -> D:
    return build(bond, settle).accrued


def yield_to_maturity(bond: Bond, settle: date, clean: D, sched: Schedule | None = None) -> D:
    """Safeguarded Newton (bisection fallback) on the dirty-price equation."""
    s = sched or build(bond, settle)
    f, a, cfs = bond.frequency, 1 - s.elapsed, s.amounts
    target = D(clean) + s.accrued
    if target <= 0:
        raise ValueError("price must be positive")
    lo, hi = -f * _LO_FACTOR, _HI_YIELD
    if _dirty(cfs, a, lo, f) < target:
        raise ValueError("price above the maximum representable range")
    if _dirty(cfs, a, hi, f) > target:
        raise ValueError("price below the minimum representable range")
    y = min(max(bond.coupon_rate or D("0.05"), lo + D("0.01")), hi - D("0.01"))
    for _ in range(200):
        p, dp = _dirty_and_slope(cfs, a, y, f)
        g = p - target
        if g > 0:
            lo = y
        else:
            hi = y
        if abs(g) < D("1e-22"):
            return y
        nxt = y - g / dp
        if not (lo < nxt < hi):
            nxt = (lo + hi) / 2
        if abs(nxt - y) < D("1e-26"):
            return nxt
        y = nxt
    raise ArithmeticError("yield solver failed to converge")


@dataclass(frozen=True)
class Analytics:
    clean: D
    dirty: D
    accrued: D
    ytm: D
    macaulay: D
    modified: D
    convexity: D
    dv01: D          # price change per 1bp, per 100 nominal


def risk(bond: Bond, settle: date, y: D, sched: Schedule | None = None) -> Analytics:
    s = sched or build(bond, settle)
    f, a = bond.frequency, 1 - s.elapsed
    v = 1 / (1 + y / f)
    disc = v ** a if a else D(1)          # one non-integer power; the rest by multiplication
    dirty = mac_num = conv_num = D(0)
    for k, c in enumerate(s.amounts):
        tau = k + a
        pv = c * disc
        dirty += pv
        mac_num += pv * tau
        conv_num += pv * tau * (tau + 1)
        disc *= v
    mac = mac_num / f / dirty
    mod = mac * v
    conv = conv_num / (f * f * dirty) * v * v
    return Analytics(dirty - s.accrued, dirty, s.accrued, y, mac, mod, conv, mod * dirty / 10000)
