# Submission Header: Problem 1 – High-Precision Bond Pricing Engine
**Candidate Name:** [Shailendra Singh]
**Institution & Roll Identifier:** [VIT Bhopal University| 23BCE11494]
**GitHub Repository Link:** [https://github.com/Shailendra27singh/Yubi-Challenge-]
**Target Commit Hash:** [SHA-I]

## 1. Problem Definition
Price fixed-rate bonds deterministically and fast: handle term-sheet conventions (day counts, frequencies, business-day rules, stub periods), market data (zero curve), price↔yield conversion, risk analytics, and demand elasticity for quoting.

## 2. Solution Approach with usecase
1. Trader/ops supplies a CSV of bonds (terms, settle date, a yield or a clean price).
2. `make run` builds the container, runs the invariant suite, prices the batch, writes `out/results.csv` (clean/dirty/accrued, YTM, durations, convexity, DV01) and `out/benchmark.json`.
3. Bad rows are reported in an `error` column; the batch never aborts.
4. Quotes can be priced off a zero curve and marked up with a fitted demand elasticity.

Trade-offs: Decimal (34 digits) over float for exact, reproducible money maths, at ~10-50× the cost; recovered with Horner evaluation, schedule caching and multiprocessing.

## 3. User Interface Design
CLI + CSV in/out (`python -m bondengine price in.csv out.csv`). A UI adds no correctness value for a batch engine, so it is out of scope.

## 4. System Architecture & Technical Approach
Street convention: dirty = vᵃ·Σ cₖvᵏ, v = 1/(1+y/f), a = 1 − elapsed fraction of the current period; clean = dirty − accrued. Modules: `daycount` (ACT/360, ACT/365F, 30/360 US, 30E/360, ACT/ACT ISDA & ICMA), `schedule` (backward-anchored dates, EOM, FOLLOWING/MOD_FOLLOWING/PRECEDING + holidays), `cashflows` (stub-aware amounts, accrued), `pricing` (Horner price, safeguarded Newton–bisection yield solver, Macaulay/modified duration, convexity, DV01), `curve` (log-free linear zero-rate interpolation, continuous DFs), `demand` (log-log OLS elasticity; P* = c·ε/(ε−1), capped), `batch` (ordered multiprocessing).

## 5. Invariants, Concurrency & Edge Conditions
- Price strictly decreasing in yield; price(yield(p)) = p (≤1e-15 in yield); clean + accrued = dirty; 0 ≤ accrued ≤ coupon.
- At a coupon date with y = coupon, clean = 100 exactly; closed-form annuity and zero-coupon parity.
- Horner implementation equals an independent naive-discounting oracle (≤1e-20).
- Analytic duration/convexity equal finite differences.
- Parallel output is bit-identical to serial; order preserved.
- Edges tested: EOM, leap years, short first coupon, negative yields, settle ≥ maturity, settle < issue, bad frequency/date/mode, malformed rows, out-of-sample universes (new seeds).

## 6. Empirical Benchmarks & Performance Metrics
Env: Python 3.12.3, 1 vCPU, Decimal prec 34. Data: 5,000 seeded synthetic bonds (all 6 day counts, 4 BDCs, freq 1–12, 2–30y), settle 2026-01-15; baseline is the first unoptimised version.
- Yield→price latency: p50 84 µs, p95 251 µs, p99 348 µs.
- Price→yield (full solve + risk): p50 535 µs, p95 1161 µs, p99 1579 µs.
- Throughput: 2,865 bonds/s single core (mixed workload); baseline 471/s → ~6× after replacing per-flow Decimal powers with iterative discounting and a single schedule build.
- Multi-worker scaling is not demonstrated: the benchmark host has 1 vCPU. Output is bit-identical across worker counts (tested).

## 7. Trade-Off Analysis & Scalability Limits
Exactness vs speed (Decimal). Per-call cost scales with cash-flow count (monthly 30y = 360 flows); yield solves cost ~5× a price. At 10× volume the bottleneck is single-host CPU in Decimal arithmetic: remedy is sharding by bond_id across workers/hosts, a Rust/C core with fixed-point i128 for the hot loop (Decimal kept as the test oracle), and caching schedules per (issue, maturity, freq) in shared memory.

## 8. AI Assistance Audit Log (Mandatory)
Tools: Claude (architecture, code and test generation).
1. Claude's first `risk()` computed `v ** tau` (Decimal power) for every cash flow; correct but 6× slower. Diagnosis: profiling showed p50 1.1 ms; fix: one non-integer power then multiply by v per flow.
2. Claude's elasticity code guarded zero price variance with `sxx == 0`, but ln-mean rounding left sxx ≈ 1e-68, so constant prices silently fit. Caught by a test; fixed with an exact min==max check.
3. Claude's tests asserted exact Decimal equality and symmetric 30/360; I corrected both (division rounding; 30/360 US is order-dependent by definition).
