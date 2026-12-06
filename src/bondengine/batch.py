"""CSV batch pipeline: deterministic, order-preserving, never crashes on bad rows."""
from __future__ import annotations

import csv
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal as D
from multiprocessing import Pool

from .bond import Bond
from .daycount import DayCount
from .pricing import risk, yield_to_maturity
from .cashflows import build
from .schedule import BDC

IN_FIELDS = ["bond_id", "coupon_rate", "frequency", "issue_date", "maturity_date",
             "day_count", "bdc", "settle_date", "mode", "value"]
OUT_FIELDS = ["bond_id", "clean_price", "dirty_price", "accrued", "ytm",
              "macaulay_duration", "modified_duration", "convexity", "dv01", "error"]


def _q(x: D, places: int) -> str:
    return format(x.quantize(D(1).scaleb(-places), rounding=ROUND_HALF_EVEN), "f")


def process_row(row: dict) -> dict:
    """mode='yield': value is a decimal yield -> price. mode='price': value is a clean price -> yield."""
    out = dict.fromkeys(OUT_FIELDS, "")
    out["bond_id"] = row.get("bond_id", "")
    try:
        bond = Bond(row["bond_id"], D(row["coupon_rate"]), int(row["frequency"]),
                    date.fromisoformat(row["issue_date"]), date.fromisoformat(row["maturity_date"]),
                    DayCount(row["day_count"]), BDC(row["bdc"]))
        settle = date.fromisoformat(row["settle_date"])
        value, mode = D(row["value"]), row["mode"]
        sched = build(bond, settle)
        if mode == "yield":
            y = value
        elif mode == "price":
            y = yield_to_maturity(bond, settle, value, sched)
        else:
            raise ValueError(f"unknown mode {mode!r}")
        a = risk(bond, settle, y, sched)
        out.update(clean_price=_q(a.clean, 6), dirty_price=_q(a.dirty, 6), accrued=_q(a.accrued, 6),
                   ytm=_q(a.ytm, 10), macaulay_duration=_q(a.macaulay, 6),
                   modified_duration=_q(a.modified, 6), convexity=_q(a.convexity, 6), dv01=_q(a.dv01, 8))
    except Exception as e:  # noqa: BLE001 - invariant: a bad row never aborts the batch
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def run_batch(rows: list, workers: int = 1, chunksize: int = 256) -> list:
    if workers <= 1:
        return [process_row(r) for r in rows]
    with Pool(workers) as pool:
        return pool.map(process_row, rows, chunksize=chunksize)  # map preserves input order


def read_csv(path: str) -> list:
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def write_csv(path: str, rows: list, fields: list) -> None:
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
