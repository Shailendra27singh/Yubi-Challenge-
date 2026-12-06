"""Reproducible micro-benchmarks: per-call latency percentiles and batch throughput."""
from __future__ import annotations

import os
import platform
import sys
import time


def _pct(sorted_ns: list, q: float) -> float:
    return sorted_ns[min(len(sorted_ns) - 1, int(q * len(sorted_ns)))] / 1e3  # microseconds


def latency(rows: list, process_row) -> dict:
    process_row(rows[0])  # warm caches
    out = {}
    for mode in ("yield", "price"):
        sample = [r for r in rows if r["mode"] == mode]
        ns = []
        for r in sample:
            t0 = time.perf_counter_ns()
            process_row(r)
            ns.append(time.perf_counter_ns() - t0)
        ns.sort()
        out[mode] = {"n": len(ns), "p50_us": _pct(ns, .5), "p95_us": _pct(ns, .95), "p99_us": _pct(ns, .99)}
    return out


def throughput(rows: list, run_batch, workers: int) -> float:
    t0 = time.perf_counter()
    run_batch(rows, workers=workers)
    return len(rows) / (time.perf_counter() - t0)


def environment() -> dict:
    return {"python": sys.version.split()[0], "platform": platform.platform(),
            "cpu_count": os.cpu_count(), "decimal_precision": 34}
