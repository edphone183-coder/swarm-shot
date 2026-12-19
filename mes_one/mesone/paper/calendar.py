"""US stock-exchange trading calendar (published in advance), for the turn-of-month paper engine.

Holidays: New Year's Day, Martin Luther King Jr. Day, Presidents' Day, Good Friday, Memorial Day, Juneteenth (from
2022), Independence Day, Labor Day, Thanksgiving, Christmas; Saturday holidays are observed on Friday and Sunday
holidays on Monday, except that New Year's Day on a Saturday is not observed. Unscheduled closures (e.g. a hurricane)
cannot be known in advance and are not modelled. Checked against Yahoo futures dates 2010-2026 (cycle 040 report).
"""
from __future__ import annotations

import datetime as dt
from functools import lru_cache

from dateutil.easter import easter


def _obs(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=1) if d.weekday() == 5 else (d + dt.timedelta(days=1) if d.weekday() == 6 else d)


def _nth(y: int, m: int, wd: int, n: int) -> dt.date:
    d = dt.date(y, m, 1)
    return d + dt.timedelta(days=(wd - d.weekday()) % 7 + 7 * (n - 1))


def _last(y: int, m: int, wd: int) -> dt.date:
    d = (dt.date(y, m + 1, 1) if m < 12 else dt.date(y + 1, 1, 1)) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - wd) % 7)


@lru_cache(maxsize=None)
def holidays(y: int) -> frozenset:
    s = {_nth(y, 1, 0, 3), _nth(y, 2, 0, 3), easter(y) - dt.timedelta(days=2), _last(y, 5, 0), _obs(dt.date(y, 7, 4)),
         _nth(y, 9, 0, 1), _nth(y, 11, 3, 4), _obs(dt.date(y, 12, 25))}
    if dt.date(y, 1, 1).weekday() != 5:
        s.add(_obs(dt.date(y, 1, 1)))
    if y >= 2022:
        s.add(_obs(dt.date(y, 6, 19)))
    return frozenset(s)


def is_trading_day(d: dt.date) -> bool:
    return d.weekday() < 5 and d not in holidays(d.year)


@lru_cache(maxsize=None)
def month_days(y: int, m: int) -> tuple[str, ...]:
    d, out = dt.date(y, m, 1), []
    while d.month == m:
        if is_trading_day(d):
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return tuple(out)


def days_left_in_month(s: str) -> int:
    """Trading days in the month after day s (0 on the last trading day)."""
    d = dt.date.fromisoformat(s)
    return sum(1 for x in month_days(d.year, d.month) if x > s)


def nth_day_of_month(s: str) -> int | None:
    """1-based position of day s among the month's trading days; None if s is not a trading day."""
    d = dt.date.fromisoformat(s)
    md = month_days(d.year, d.month)
    return md.index(s) + 1 if s in md else None
