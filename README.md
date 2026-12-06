# Yubi Challenge – Problem 1: High-Precision Bond Pricing Engine

Deterministic Decimal (34-digit) bond pricing: day counts, schedules, price↔yield, duration/convexity/DV01,
zero-curve pricing, and demand-elasticity quoting. Details and benchmarks: see `SUBMISSION.md`.

## Run (one command)
    make run          # docker build + run: invariant tests, then pricing 5,000 bonds + benchmark (~1 min)
    make local        # same without Docker (Python 3.12)

Outputs land in `out/` (`results.csv`, `benchmark.json`). Price your own file:

    PYTHONPATH=src python -m bondengine price data/sample_bonds.csv out/mine.csv --workers 4

Input columns: `bond_id,coupon_rate,frequency,issue_date,maturity_date,day_count,bdc,settle_date,mode,value`
(`mode` = `yield` → value is a decimal yield; `price` → value is a clean price per 100).

## Execution flow
CSV → `Bond` → `cashflows.build` (stub-aware schedule, accrued) → `pricing` (Horner price, Newton/bisection yield,
risk) → `batch` (ordered multiprocessing, per-row error capture) → CSV/JSON.
Market data: `curve.ZeroCurve`; demand: `demand.estimate_elasticity` / `optimal_quote`.

## Layout
`src/bondengine/` engine · `tests/` unit, property (Hypothesis) and invariant tests · `data/` sample input.
