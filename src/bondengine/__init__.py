"""Deterministic, Decimal-based bond pricing engine."""
import decimal

# 34 significant digits (IEEE decimal128 equivalent). Set once at import so every
# process (including multiprocessing workers) uses identical arithmetic.
decimal.getcontext().prec = 34
decimal.getcontext().rounding = decimal.ROUND_HALF_EVEN

__version__ = "1.0.0"
