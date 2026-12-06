from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .daycount import DayCount
from .schedule import BDC

VALID_FREQ = (1, 2, 4, 12)


@dataclass(frozen=True)
class Bond:
    """Fixed-rate bullet bond. All prices are per 100 nominal."""

    bond_id: str
    coupon_rate: Decimal          # annual, e.g. Decimal("0.0725")
    frequency: int                # coupons per year
    issue_date: date
    maturity_date: date
    day_count: DayCount = DayCount.THIRTY_360
    bdc: BDC = BDC.FOLLOWING
    redemption: Decimal = Decimal(100)

    def __post_init__(self):
        if self.frequency not in VALID_FREQ:
            raise ValueError(f"frequency must be one of {VALID_FREQ}")
        if self.coupon_rate < 0:
            raise ValueError("coupon_rate must be >= 0")
        if self.issue_date >= self.maturity_date:
            raise ValueError("issue_date must precede maturity_date")
        if self.redemption <= 0:
            raise ValueError("redemption must be > 0")
