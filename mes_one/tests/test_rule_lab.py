"""The rule lab must reproduce the paper engine exactly for today's main rule, and its variants must behave."""
from dataclasses import replace

import numpy as np
import pytest

from mesone.paper import engine as E, pullback_engine as P
from mesone.pipeline import rule_lab as L
from tests.test_pullback_fast import _hist


def _paper(h, start):
    old = E.BREAKER_R; E.BREAKER_R = float("inf")
    try:
        st = P.new_state("MES", "ES=F", 5.0, 0.25, start, stop_ranges=1.5); P.step(st, h)
    finally:
        E.BREAKER_R = old
    return [(t["decided"], t["entry_date"], t["exit_date"], round(t["net_usd"], 2), round(t["risk_usd"], 2)) for t in st["trades"]]


@pytest.mark.parametrize("seed", [7, 11, 23])
def test_futures_mode_base_equals_paper_engine(seed):
    h = _hist(1200, seed)
    start = h.date.iat[250]
    lab = L.simulate(h, L.BASE, "futures", usd=5.0, tick=0.25, start=start)
    got = [(t["decided"], t["entry_date"], t["exit_date"], round(t["net"], 2), round(t["risk"], 2)) for t in lab]
    want = _paper(h, start)
    assert got == want and len(got) > 5


def test_variants_change_what_they_should():
    h = _hist(1500, 3)
    base = L.simulate(h, L.BASE, "cash")
    tight = L.simulate(h, replace(L.BASE, stop_k=1.0), "cash")
    strict = L.simulate(h, replace(L.BASE, entry="rsi<5"), "cash")
    assert {t["decided"] for t in strict} <= {t["decided"] for t in L.simulate(h, replace(L.BASE, entry="rsi<5", trend=200), "cash")}
    assert sum(t["reason"] == "stop" for t in tight) >= sum(t["reason"] == "stop" for t in base)
    assert len(strict) <= len(base)
    timed = L.simulate(h, replace(L.BASE, exit="sma5_or_10d"), "cash")
    days = np.array([np.busday_count(t["entry_date"], t["exit_date"]) for t in timed])
    assert days.max() <= 12


def test_cash_stop_exit_is_worse_than_the_stop():
    h = _hist(1500, 5)
    for t in L.simulate(h, L.BASE, "cash"):
        if t["reason"] == "stop":
            assert t["r"] < -1.0


@pytest.mark.parametrize("seed", [7, 19])
def test_futures_mode_rsi70_exit_equals_paper_engine(seed):
    h = _hist(1200, seed)
    start = h.date.iat[250]
    old = E.BREAKER_R; E.BREAKER_R = float("inf")
    try:
        st = P.new_state("MES", "ES=F", 5.0, 0.25, start, stop_ranges=1.5, exit_rule="rsi>70"); P.step(st, h)
    finally:
        E.BREAKER_R = old
    want = [(t["decided"], t["exit_date"], round(t["net_usd"], 2)) for t in st["trades"]]
    got = [(t["decided"], t["exit_date"], round(t["net"], 2)) for t in L.simulate(h, replace(L.BASE, exit="rsi>70"), "futures", 5.0, 0.25, start=start)]
    assert got == want and len(got) > 5
