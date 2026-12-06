"""Price elasticity of demand: constant-elasticity model fitted by log-log OLS."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal as D


@dataclass(frozen=True)
class ElasticityFit:
    elasticity: D     # epsilon > 0 means demand falls as price rises
    intercept: D      # ln(k) in  Q = k * P^(-epsilon)
    r2: D
    n: int


def estimate_elasticity(prices, quantities) -> ElasticityFit:
    if len(prices) != len(quantities) or len(prices) < 3:
        raise ValueError("need >= 3 aligned (price, quantity) observations")
    if any(p <= 0 for p in prices) or any(q <= 0 for q in quantities):
        raise ValueError("prices and quantities must be positive")
    if min(prices) == max(prices):          # exact check: rounding in ln-mean would hide zero variance
        raise ValueError("prices have no variation")
    x = [D(p).ln() for p in prices]
    y = [D(q).ln() for q in quantities]
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    slope = sxy / sxx
    intercept = my - slope * mx
    ss_tot = sum((b - my) ** 2 for b in y)
    ss_res = sum((b - (intercept + slope * a)) ** 2 for a, b in zip(x, y))
    r2 = D(1) if ss_tot == 0 else 1 - ss_res / ss_tot
    return ElasticityFit(-slope, intercept, r2, n)


def demand_at(fit: ElasticityFit, price: D) -> D:
    return (fit.intercept - fit.elasticity * D(price).ln()).exp()


def optimal_quote(fair_value: D, elasticity: D, max_markup: D = D("0.05")) -> D:
    """Profit-maximising price under constant elasticity: P* = c * e/(e-1), e > 1.

    Capped at fair_value*(1+max_markup) so a flat demand curve can't produce absurd quotes.
    """
    if fair_value <= 0:
        raise ValueError("fair_value must be positive")
    if elasticity <= 1:
        return fair_value * (1 + max_markup)
    return min(fair_value * elasticity / (elasticity - 1), fair_value * (1 + max_markup))
