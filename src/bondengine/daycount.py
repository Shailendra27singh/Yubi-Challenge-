"""Day-count conventions. Every fraction is an exact Decimal ratio of integers."""
from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal
from enum import Enum


class DayCount(str, Enum):
    ACT_360 = "ACT/360"
    ACT_365F = "ACT/365F"
    THIRTY_360 = "30/360"          # US bond basis (NASD), incl. end-of-Feb rules
    THIRTY_E_360 = "30E/360"       # Eurobond basis
    ACT_ACT_ISDA = "ACT/ACT ISDA"
    ACT_ACT_ICMA = "ACT/ACT ICMA"  # only meaningful relative to a coupon period


def _year_len(y: int) -> int:
    return 366 if calendar.isleap(y) else 365


def _is_last_feb(d: date) -> bool:
    return d.month == 2 and d.day == calendar.monthrange(d.year, 2)[1]


def days_30_360_us(d1: date, d2: date) -> int:
    a, b = d1.day, d2.day
    if _is_last_feb(d1) and _is_last_feb(d2):
        b = 30
    if _is_last_feb(d1):
        a = 30
    if b == 31 and a >= 30:
        b = 30
    if a == 31:
        a = 30
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (b - a)


def days_30e_360(d1: date, d2: date) -> int:
    a, b = min(d1.day, 30), min(d2.day, 30)
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (b - a)


def _isda(d1: date, d2: date) -> Decimal:
    if d1 > d2:
        return -_isda(d2, d1)
    if d1.year == d2.year:
        return Decimal((d2 - d1).days) / Decimal(_year_len(d1.year))
    head = Decimal((date(d1.year + 1, 1, 1) - d1).days) / Decimal(_year_len(d1.year))
    tail = Decimal((d2 - date(d2.year, 1, 1)).days) / Decimal(_year_len(d2.year))
    return head + Decimal(d2.year - d1.year - 1) + tail


def year_frac(dc: DayCount, d1: date, d2: date) -> Decimal:
    """Year fraction from d1 to d2 (negative if d2 < d1)."""
    if dc is DayCount.ACT_360:
        return Decimal((d2 - d1).days) / Decimal(360)
    if dc is DayCount.ACT_365F:
        return Decimal((d2 - d1).days) / Decimal(365)
    if dc is DayCount.THIRTY_360:
        return Decimal(days_30_360_us(d1, d2)) / Decimal(360)
    if dc is DayCount.THIRTY_E_360:
        return Decimal(days_30e_360(d1, d2)) / Decimal(360)
    if dc is DayCount.ACT_ACT_ISDA:
        return _isda(d1, d2)
    raise ValueError(f"{dc.value} has no standalone year fraction; use period_fraction()")


def period_fraction(dc: DayCount, start: date, d: date, end: date) -> Decimal:
    """Fraction of the coupon period [start, end] elapsed at date d, in [0, 1]."""
    if not (start <= d <= end) or start >= end:
        raise ValueError("require start <= d <= end and start < end")
    if dc is DayCount.ACT_ACT_ICMA:
        return Decimal((d - start).days) / Decimal((end - start).days)
    return year_frac(dc, start, d) / year_frac(dc, start, end)
