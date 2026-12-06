"""Market-data layer: zero curve (continuous compounding), linear-in-zero-rate interpolation."""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from decimal import Decimal as D

from .bond import Bond
from .cashflows import build
from .daycount import DayCount, year_frac


@dataclass(frozen=True)
class ZeroCurve:
    tenors: tuple   # years, strictly increasing, > 0
    rates: tuple    # continuously-compounded zero rates

    def __post_init__(self):
        if not self.tenors or len(self.tenors) != len(self.rates):
            raise ValueError("tenors/rates must be non-empty and equal length")
        if any(b <= a for a, b in zip(self.tenors, self.tenors[1:])) or self.tenors[0] <= 0:
            raise ValueError("tenors must be positive and strictly increasing")

    def zero(self, t: D) -> D:
        ts, rs = self.tenors, self.rates
        if t <= ts[0]:
            return rs[0]
        if t >= ts[-1]:
            return rs[-1]
        i = bisect_right(ts, t)
        w = (t - ts[i - 1]) / (ts[i] - ts[i - 1])
        return rs[i - 1] + w * (rs[i] - rs[i - 1])

    def df(self, t: D) -> D:
        return (-self.zero(t) * t).exp() if t > 0 else D(1)


def dirty_price_from_curve(bond: Bond, settle: date, curve: ZeroCurve, spread: D = D(0)) -> D:
    """PV of remaining cash flows at their (business-day adjusted) payment dates."""
    s = build(bond, settle)
    total = D(0)
    for pay, amt in zip(s.pay_dates, s.amounts):
        t = year_frac(DayCount.ACT_365F, settle, max(pay, settle))
        total += amt * (-(curve.zero(t) + spread) * t).exp()
    return total
