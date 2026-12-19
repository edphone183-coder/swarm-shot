"""Paper trader: same trades as the backtest, one day at a time; feed parsing; incomplete bars."""
import datetime as dt
import math
import json

import numpy as np
import pandas as pd

from mesone.daily.swing import simulate
from mesone.paper.engine import new_state, step
from mesone.paper.fetch import ET, complete_only, parse_chart
from tests.test_daily_swing import bars


def test_day_by_day_matches_the_backtest():
    b = bars(n=700, seed=11, drift=0.0006)
    hist = pd.DataFrame({"date": [str(d) for d in b.date], "o": b.o, "h": b.h, "l": b.l, "c": b.c})
    st = new_state("T", "T", 80.0, 0.01, hist["date"].iat[0])
    for k in range(1, len(hist) + 1, 37):                    # arrives in uneven chunks, as runs do
        step(st, hist.iloc[:k], use_rolls=False)
    step(st, hist, use_rolls=False)
    ref = [t for t in simulate(b, "C_calm")]
    got = st["trades"]
    assert len(ref) > 5 and len(got) == len(ref)
    for r, g in zip(ref, got):
        assert str(b.date[r.entered]) == g["entry_date"] and str(b.date[r.exited]) == g["exit_date"]
        assert abs(r.net_usd - g["net_usd"]) < 0.01 and r.reason == g["reason"]


def test_roll_weeks_are_never_held():
    b = bars(n=700, seed=12, drift=0.0008)
    d0 = np.datetime64("2024-01-01")
    dates = [str(d0 + k) for k in range(700)]
    hist = pd.DataFrame({"date": dates, "o": b.o, "h": b.h, "l": b.l, "c": b.c})
    st = new_state("T", "T", 80.0, 0.01, dates[0])
    step(st, hist)
    from mesone.paper.engine import roll_week
    for t in st["trades"]:
        days = pd.date_range(t["entry_date"], t["exit_date"]).strftime("%Y-%m-%d")
        assert not any(roll_week(x) for x in days)


def test_feed_parsing_and_forming_bar():
    ts = [int(dt.datetime(2026, 12, d, tzinfo=ET).timestamp()) for d in (16, 17, 18)]
    payload = json.dumps({"chart": {"result": [{"timestamp": ts, "indicators": {"quote": [
        {"open": [10.0, 11.0, None], "high": [11.1, 12.0, 13.0], "low": [9.9, 10.9, 11.0], "close": [11.0, 11.93, 12.0]}]}}]}}).encode()
    df = parse_chart(payload, 0.25)
    assert list(df["date"]) == ["2026-12-16", "2026-12-17"] and df["c"].iat[1] == 12.0
    early = complete_only(df, dt.datetime(2026, 12, 17, 16, 0, tzinfo=ET))
    assert list(early["date"]) == ["2026-12-16"]
    assert list(complete_only(df, dt.datetime(2026, 12, 17, 17, 30, tzinfo=ET))["date"]) == ["2026-12-16", "2026-12-17"]


def test_every_version_matches_its_backtest():
    from mesone.daily.swing import PAPER_VARIANTS as VARIANTS
    b = bars(n=700, seed=14, drift=0.0006)
    hist = pd.DataFrame({"date": [str(d) for d in b.date], "o": b.o, "h": b.h, "l": b.l, "c": b.c})
    for v in VARIANTS:
        st = new_state("T", "T", 80.0, 0.01, hist["date"].iat[0], v)
        step(st, hist, use_rolls=False)
        ref = simulate(b, v)
        assert [round(t.net_usd, 2) for t in ref] == [t["net_usd"] for t in st["trades"]]
        assert all(t["journal"] is not None for t in st["trades"])


def test_learning_rule_needs_enough_trades_and_runs_monthly(tmp_path):
    from mesone.paper.learn import MIN_TRADES, load_main, review

    def ledger(name, nets, last="2027-08-02"):
        tr = [{"entry_date": f"2027-01-{k % 28 + 1:02d}", "exit_date": f"2027-02-{k % 28 + 1:02d}", "net_usd": x} for k, x in enumerate(nets)]
        (tmp_path / name).write_text(json.dumps({"trades": tr, "last_processed_date": last}))

    good, main = [100.0] * 30 + [-50.0] * 10, [100.0] * 25 + [-50.0] * 15
    ledger("ledger_X.json", main); ledger("ledger_X_B_pullback.json", good)
    assert review(tmp_path, ["X"], ["C_calm", "B_pullback"]) == "monthly review 2027-08: main stays C_calm"   # too few trades
    good, main = [100.0] * 45 + [-50.0] * 15, [100.0] * 40 + [-50.0] * 20
    ledger("ledger_X.json", main); ledger("ledger_X_B_pullback.json", good)
    assert review(tmp_path, ["X"], ["C_calm", "B_pullback"]) is None                                         # once a month
    ledger("ledger_X.json", main, last="2027-09-01")
    assert "switched C_calm -> B_pullback" in review(tmp_path, ["X"], ["C_calm", "B_pullback"])
    assert load_main(tmp_path)["main"] == "B_pullback" and len(good) >= MIN_TRADES


def test_rsi2_paper_engine_matches_its_backtest():
    from mesone.daily.pullback import simulate as pb_simulate
    from mesone.paper import pullback_engine as pe
    b = bars(n=900, seed=21, drift=0.0005)
    hist = pd.DataFrame({"date": [str(d) for d in b.date], "o": b.o, "h": b.h, "l": b.l, "c": b.c})
    st = pe.new_state("T", "T", 80.0, 0.01, hist["date"].iat[0])
    for k in range(1, len(hist) + 1, 41):
        pe.step(st, hist.iloc[:k], use_rolls=False)
    pe.step(st, hist, use_rolls=False)
    ref = pb_simulate(b, 7.0)
    assert len(ref) > 5
    assert [(str(b.date[r.entered]), str(b.date[r.exited]), round(r.net_usd, 2), r.reason) for r in ref] == \
           [(t["entry_date"], t["exit_date"], t["net_usd"], t["reason"]) for t in st["trades"]]


def test_wide_version_uses_a_2x_atr_stop_and_3_to_1():
    from mesone.daily.swing import features
    b = bars(n=700, seed=14, drift=0.0006)
    hist = pd.DataFrame({"date": [str(d) for d in b.date], "o": b.o, "h": b.h, "l": b.l, "c": b.c})
    st = new_state("T", "T", 80.0, 0.01, hist["date"].iat[0], "C_calm_wide")
    step(st, hist, use_rolls=False)
    f = features(b)
    dates = [str(d) for d in b.date]
    assert len(st["trades"]) > 3
    for t in st["trades"]:
        i = dates.index(t["decided"])
        expect = math.floor((b.c[i] - 2.0 * f["atr14"].iat[i]) / 0.01) * 0.01
        assert abs(t["stop"] - expect) < 1e-9
        assert (t["target"] - t["entry"]) * 80 - 7 >= 3 * t["risk_usd"] - 1e-6


def test_circuit_breaker_pauses_new_entries_only():
    from mesone.paper.engine import BREAKER_R, check_breaker
    st = new_state("T", "T", 80.0, 0.01, "2027-01-01")
    st["trades"] = [{"net_usd": -100.0, "risk_usd": 100.0}] * int(BREAKER_R - 1)
    assert check_breaker(st) is None and not st.get("paused")
    st["trades"] = st["trades"] + [{"net_usd": -100.0, "risk_usd": 100.0}]
    assert check_breaker(st, "2027-05-01") and st["paused"]["since"] == "2027-05-01"
    b = bars(n=700, seed=11, drift=0.0006)
    hist = pd.DataFrame({"date": [str(d) for d in b.date], "o": b.o, "h": b.h, "l": b.l, "c": b.c})
    st2 = new_state("T", "T", 80.0, 0.01, hist["date"].iat[0]); st2["paused"] = {"since": "x"}
    step(st2, hist, use_rolls=False)
    assert st2["trades"] == [] and st2["pending_entry"] is None


def test_fetch_rejects_unknown_range():
    import pytest
    from mesone.paper.fetch import fetch_daily
    with pytest.raises(ValueError):
        fetch_daily("ES=F", 0.25, rng="max")


def test_status_text_without_target_for_rsi2_main():
    from mesone.paper.run import now_text
    s = {"paused": None, "pending_entry": None, "open_position": {"entry_date": "2027-01-04", "entry": 100.0, "stop": 90.0}}
    assert "first close above the 5-day average" in now_text(s)
    s["open_position"]["target"] = 130.0
    assert "target 130.0" in now_text(s)


def test_rsi2_research_options_tighter_stop_and_risk_cap():
    from mesone.paper import pullback_engine as pe
    b = bars(n=900, seed=21, drift=0.0005)
    hist = pd.DataFrame({"date": [str(d) for d in b.date], "o": b.o, "h": b.h, "l": b.l, "c": b.c})
    base = pe.new_state("T", "T", 80.0, 0.01, hist["date"].iat[0])
    assert "stop_ranges" not in base and "max_risk_usd" not in base        # paper ledgers unchanged
    pe.step(base, hist, use_rolls=False)
    tight = pe.new_state("T", "T", 80.0, 0.01, hist["date"].iat[0], stop_ranges=0.5)
    pe.step(tight, hist, use_rolls=False)
    assert np.median([t["risk_usd"] for t in tight["trades"]]) < np.median([t["risk_usd"] for t in base["trades"]])
    cap = float(np.median([t["risk_usd"] for t in base["trades"]]))
    capped = pe.new_state("T", "T", 80.0, 0.01, hist["date"].iat[0], max_risk_usd=cap)
    pe.step(capped, hist, use_rolls=False)
    assert 0 < len(capped["trades"]) < len(base["trades"])
    assert max(t["risk_usd"] for t in capped["trades"]) <= cap + 80.0 * 0.01   # at most one tick of rounding
    assert any("skip: risk above" in a for e in capped["log"] for a in e["actions"])


def test_capped_ledgers_never_hold_more_than_the_cap():
    from mesone.paper import pullback_engine as pe
    from mesone.paper.run import step_capped
    H = {}
    for k, m in enumerate(("MES", "MNQ", "MYM", "M2K")):
        b = bars(n=700, seed=30 + k, drift=0.0004)
        H[m] = pd.DataFrame({"date": [str(d) for d in b.date], "o": b.o, "h": b.h, "l": b.l, "c": b.c})
    states = {m: pe.new_state(m, m, 10.0, 0.01, H[m].date.iat[0], stop_ranges=1.5) for m in H}
    peak = []
    orig = pe.step
    def spy(state, hist, use_rolls=True, entry_filter=None):
        out = orig(state, hist, use_rolls=use_rolls, entry_filter=entry_filter)
        peak.append(sum((s["position"] is not None) + (s["pending_entry"] is not None) for s in states.values()))
        return out
    pe.step = spy
    try:
        step_capped(states, H, cap=2)
    finally:
        pe.step = orig
    assert max(peak) <= 2 and sum(len(s["trades"]) for s in states.values()) > 10
    assert any(not x["kept"] for s in states.values() for x in s.get("signals", []))


def test_every_paper_ledger_starts_from_a_valid_state():
    from mesone.paper.run import CAP, META, RSI2_VERSIONS, rsi2_state
    for name in list(RSI2_VERSIONS) + [CAP]:
        st = rsi2_state("MES", "ES=F", 5.0, 0.25, name)
        assert st["variant"] == name and st["last_processed_date"] is None and st["stop_ranges"] == RSI2_VERSIONS.get(name, 1.5)
    assert "learning layer" in rsi2_state("MES", "ES=F", 5.0, 0.25, META)["rule"]
    assert "at most 2 positions" in rsi2_state("MES", "ES=F", 5.0, 0.25, CAP)["rule"]
