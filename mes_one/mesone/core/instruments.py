"""Instrument specifications and exact integer arithmetic.

All prices inside the engine are integer ticks; all money is integer cents.
This removes floating-point drift from accounting entirely.

Specifications below must be re-verified against official CME documentation
before any use beyond simulation (see knowledge vault, folder 02).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN
import math

import numpy as np


@dataclass(frozen=True)
class Instrument:
    symbol: str
    name: str
    exchange: str
    tick_size: Decimal          # index points per tick
    tick_value_cents: int       # cents per tick per contract
    currency: str = "USD"

    @property
    def multiplier(self) -> Decimal:
        """Dollars per full index point."""
        return (Decimal(self.tick_value_cents) / Decimal(100)) / self.tick_size

    # ---- price <-> ticks -------------------------------------------------
    def to_ticks(self, price: float | Decimal | str, strict: bool = False) -> int:
        d = Decimal(str(price))
        if not d.is_finite():
            raise ValueError(f"non-finite price {price!r}")
        q = d / self.tick_size
        t = q.to_integral_value(rounding=ROUND_HALF_EVEN)
        if strict and t != q:
            raise ValueError(f"price {price} is not on the {self.tick_size} tick grid")
        return int(t)

    def to_ticks_array(self, prices: np.ndarray) -> np.ndarray:
        a = np.asarray(prices, dtype=np.float64)
        if not np.all(np.isfinite(a)):
            raise ValueError("non-finite prices in array")
        return np.rint(a / float(self.tick_size)).astype(np.int64)

    def from_ticks(self, ticks: int) -> float:
        return float(Decimal(int(ticks)) * self.tick_size)

    # ---- money -------------------------------------------------------------
    def ticks_to_cents(self, ticks: int, qty: int = 1) -> int:
        validate_qty(qty)
        return int(ticks) * self.tick_value_cents * int(qty)


def validate_qty(qty) -> int:
    """Futures trade in whole contracts only."""
    if isinstance(qty, bool) or not isinstance(qty, (int, np.integer)):
        if isinstance(qty, float) and qty.is_integer() and math.isfinite(qty):
            qty = int(qty)
        else:
            raise ValueError(f"quantity must be a whole number of contracts, got {qty!r}")
    if qty < 1:
        raise ValueError(f"quantity must be >= 1, got {qty}")
    return int(qty)


_Q = Decimal("0.25")
REGISTRY: dict[str, Instrument] = {
    i.symbol: i
    for i in [
        Instrument("MES", "Micro E-mini S&P 500", "CME", _Q, 125),
        Instrument("ES", "E-mini S&P 500", "CME", _Q, 1250),
        Instrument("MNQ", "Micro E-mini Nasdaq-100", "CME", _Q, 50),
        Instrument("NQ", "E-mini Nasdaq-100", "CME", _Q, 500),
        Instrument("M2K", "Micro E-mini Russell 2000", "CME", Decimal("0.1"), 50),
        Instrument("RTY", "E-mini Russell 2000", "CME", Decimal("0.1"), 500),
        Instrument("MYM", "Micro E-mini Dow", "CBOT", Decimal("1"), 50),
        Instrument("YM", "E-mini Dow", "CBOT", Decimal("1"), 500),
        Instrument("MGC", "Micro Gold", "COMEX", Decimal("0.1"), 100),
        Instrument("GC", "Gold", "COMEX", Decimal("0.1"), 1000),
    ]
}


def get_instrument(symbol: str) -> Instrument:
    try:
        return REGISTRY[symbol.upper()]
    except KeyError:
        raise KeyError(f"unknown instrument {symbol!r}; known: {sorted(REGISTRY)}") from None
