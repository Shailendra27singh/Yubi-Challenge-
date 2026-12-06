"""Coupon schedule generation and business-day adjustment."""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from functools import lru_cache


class BDC(str, Enum):
    NONE = "NONE"
    FOLLOWING = "FOLLOWING"
    MOD_FOLLOWING = "MOD_FOLLOWING"
    PRECEDING = "PRECEDING"


@dataclass(frozen=True)
class Calendar:
    holidays: frozenset = frozenset()

    def is_business_day(self, d: date) -> bool:
        return d.weekday() < 5 and d not in self.holidays


WEEKENDS_ONLY = Calendar()


def add_months(d: date, n: int, eom: bool) -> date:
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    last = calendar.monthrange(y, m)[1]
    return date(y, m, last if eom else min(d.day, last))


@lru_cache(maxsize=65536)
def coupon_dates(issue: date, maturity: date, freq: int) -> tuple:
    """Unadjusted coupon dates, anchored backward from maturity (no drift).

    The first element is the last date <= issue (the notional start of the first
    period); the last element is maturity.
    """
    step = 12 // freq
    eom = maturity.day == calendar.monthrange(maturity.year, maturity.month)[1]
    out, k = [], 0
    while True:
        d = add_months(maturity, -step * k, eom)
        out.append(d)
        if d <= issue:
            break
        k += 1
    return tuple(reversed(out))


def adjust(d: date, bdc: BDC, cal: Calendar = WEEKENDS_ONLY) -> date:
    if bdc is BDC.NONE:
        return d
    step = -1 if bdc is BDC.PRECEDING else 1
    r = d
    while not cal.is_business_day(r):
        r += timedelta(days=step)
    if bdc is BDC.MOD_FOLLOWING and r.month != d.month:
        r = d
        while not cal.is_business_day(r):
            r -= timedelta(days=1)
    return r
