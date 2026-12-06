"""Remaining cash-flow schedule and accrued interest at a settlement date."""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .bond import Bond
from .daycount import period_fraction
from .schedule import WEEKENDS_ONLY, Calendar, adjust, coupon_dates


@dataclass(frozen=True)
class Schedule:
    accrual_dates: tuple      # unadjusted dates of remaining cash flows (drive yield math)
    pay_dates: tuple          # business-day adjusted payment dates
    amounts: tuple            # per 100 nominal, final one includes redemption
    elapsed: Decimal          # fraction of current period elapsed at settle
    accrued: Decimal


def build(bond: Bond, settle: date, cal: Calendar = WEEKENDS_ONLY) -> Schedule:
    if settle < bond.issue_date:
        raise ValueError("settle precedes issue date")
    if settle >= bond.maturity_date:
        raise ValueError("settle on/after maturity: bond has no remaining cash flows")
    dates = coupon_dates(bond.issue_date, bond.maturity_date, bond.frequency)
    i = bisect_right(dates, settle)           # dates[i-1] <= settle < dates[i]
    prev, remaining = dates[i - 1], dates[i:]
    w = period_fraction(bond.day_count, prev, settle, remaining[0])
    cpn = bond.coupon_rate * 100 / bond.frequency
    amounts = [cpn] * len(remaining)
    accrued = cpn * w
    if i == 1 and prev < bond.issue_date:     # short first period: accrue from issue
        off = period_fraction(bond.day_count, prev, bond.issue_date, remaining[0])
        amounts[0] = cpn * (1 - off)
        accrued = cpn * (w - off)
    amounts[-1] += bond.redemption
    pay = tuple(adjust(d, bond.bdc, cal) for d in remaining)
    return Schedule(tuple(remaining), pay, tuple(amounts), w, accrued)
