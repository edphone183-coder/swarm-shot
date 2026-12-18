"""Tiny statistics helpers local to the memory package (no dependency on other modules)."""
from __future__ import annotations

import math


def wilson_interval(wins: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion. Returns (nan, nan) when n == 0."""
    if n < 0 or wins < 0 or wins > n:
        raise ValueError("need 0 <= wins <= n")
    if n == 0:
        return float("nan"), float("nan")
    p = wins / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)
