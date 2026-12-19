"""Turn-of-month paper engine: calendar, and equality with the rule lab on a calendar-exact history."""
import datetime as dt

import numpy as np
import pandas as pd

from mesone.paper import calendar as C, engine as E, tom_engine as T
from mesone.pipeline import rule_lab as L


def test_known_holidays_and_month_positions():
    assert not C.is_trading_day(dt.date(2027, 3, 26))        # Good Friday 2027
    assert not C.is_trading_day(dt.date(2026, 6, 19))        # Juneteenth
    assert C.is_trading_day(dt.date(2021, 12, 31))           # New Year's Day 2022 on a Saturday: not observed
    assert not C.is_trading_day(dt.date(2027, 12, 24))       # Christmas 2027 on a Saturday -> Friday
    assert C.days_left_in_month("2026-12-29") == 2 and C.days_left_in_month("2026-12-31") == 0
    assert C.nth_day_of_month("2027-01-06") == 3              # Jan 1 (Friday) holiday, Jan 4 = day 1


def _cal_hist(seed=4):
    days = [d.isoformat() for d in pd.bdate_range("2018-01-01", "2023-12-31").date if C.is_trading_day(d)]
    rng = np.random.default_rng(seed); n = len(days)
    c = 3000 * np.exp(np.cumsum(rng.normal(0.0003, 0.011, n)))
    o = c * (1 + rng.normal(0, 0.003, n)); hi = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.004, n))); lo = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.004, n)))
    q = lambda x: np.round(np.round(x / 0.25) * 0.25, 10)
    return pd.DataFrame({"date": days, "o": q(o), "h": q(np.maximum.reduce([hi, o, c])), "l": q(np.minimum.reduce([lo, o, c])), "c": q(c)})


def test_paper_engine_equals_rule_lab_when_data_follow_the_calendar():
    h = _cal_hist()
    old = E.BREAKER_R; E.BREAKER_R = float("inf")
    try:
        st = T.new_state("MES", "ES=F", 5.0, 0.25, "2018-03-01")
        for cut in (400, 401, 900, len(h)):
            T.step(st, h.iloc[:cut])
    finally:
        E.BREAKER_R = old
    lab = L.tom(h, 3.0, "futures", 5.0, 0.25, start="2018-03-01")
    lab = [t for t in lab if t["exit_date"] <= h.date.iat[-1]]
    got = [(t["decided"], t["exit_date"], round(t["net_usd"], 2)) for t in st["trades"]]
    want = [(t["decided"], t["exit_date"], round(t["net"], 2)) for t in lab]
    assert got == want and len(got) > 40
