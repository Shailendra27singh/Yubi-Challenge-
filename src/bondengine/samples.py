"""Seeded synthetic bond universe (varied conventions) for demo, tests and benchmarks."""
from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal as D

from .batch import IN_FIELDS, write_csv
from .daycount import DayCount
from .schedule import BDC
from .bond import Bond
from .pricing import clean_price

SETTLE = date(2026, 1, 15)


def generate(n: int, seed: int = 42) -> list:
    rng = random.Random(seed)
    rows = []
    while len(rows) < n:
        issue = date(2012, 1, 1) + timedelta(days=rng.randrange(0, 365 * 13))
        mat = issue + timedelta(days=365 * rng.randrange(2, 31) + rng.randrange(0, 365))
        if mat <= SETTLE + timedelta(days=30) or issue > SETTLE:
            continue
        cpn = D(rng.randrange(0, 73)) / D(800)           # 0% .. 9% in 12.5bp steps
        freq = rng.choice([1, 2, 2, 4, 12])
        row = dict(bond_id=f"B{len(rows):06d}", coupon_rate=str(cpn), frequency=freq,
                   issue_date=issue.isoformat(), maturity_date=mat.isoformat(),
                   day_count=rng.choice(list(DayCount)).value, bdc=rng.choice(list(BDC)).value,
                   settle_date=SETTLE.isoformat())
        y = D(rng.randrange(50, 1200)) / D(10000)
        if rng.random() < 0.5:
            row.update(mode="yield", value=str(y))
        else:
            b = Bond(row["bond_id"], cpn, freq, issue, mat, DayCount(row["day_count"]), BDC(row["bdc"]))
            row.update(mode="price", value=str(clean_price(b, SETTLE, y).quantize(D("0.0001"))))
        rows.append(row)
    return rows


def write_sample(path: str, n: int, seed: int = 42) -> None:
    write_csv(path, generate(n, seed), IN_FIELDS)
