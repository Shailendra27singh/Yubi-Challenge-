"""CLI:  python -m bondengine run [--n 5000] [--workers N] [--out out]"""
from __future__ import annotations

import argparse
import json
import os
import time

from . import bench
from .batch import OUT_FIELDS, process_row, read_csv, run_batch, write_csv
from .samples import write_sample


def main() -> None:
    ap = argparse.ArgumentParser(prog="bondengine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="generate sample data, price it, benchmark")
    r.add_argument("--n", type=int, default=5000)
    r.add_argument("--workers", type=int, default=max(1, os.cpu_count() or 1))
    r.add_argument("--out", default="out")
    p = sub.add_parser("price", help="price an existing CSV (see data/sample_bonds.csv for format)")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()

    if a.cmd == "price":
        rows = run_batch(read_csv(a.input), workers=a.workers)
        write_csv(a.output, rows, OUT_FIELDS)
        print(f"{len(rows)} rows -> {a.output} ({sum(1 for x in rows if x['error'])} errors)")
        return

    os.makedirs(a.out, exist_ok=True)
    src = os.path.join(a.out, "sample_bonds.csv")
    write_sample(src, a.n)
    rows_in = read_csv(src)
    t0 = time.perf_counter()
    results = run_batch(rows_in, workers=a.workers)
    wall = time.perf_counter() - t0
    write_csv(os.path.join(a.out, "results.csv"), results, OUT_FIELDS)
    errors = [x for x in results if x["error"]]
    print(f"priced {len(results)} bonds in {wall:.2f}s with {a.workers} workers; errors: {len(errors)}")
    for x in results[:3]:
        print("  ", {k: x[k] for k in ("bond_id", "clean_price", "ytm", "modified_duration", "dv01")})

    report = {"environment": bench.environment(), "latency": bench.latency(rows_in, process_row),
              "throughput_bonds_per_sec": {
                  "1_worker": bench.throughput(rows_in, run_batch, 1),
                  f"{a.workers}_workers": bench.throughput(rows_in, run_batch, a.workers)}}
    with open(os.path.join(a.out, "benchmark.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
