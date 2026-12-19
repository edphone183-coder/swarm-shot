"""Paper trader: same trades as the backtest, one day at a time; feed parsing; incomplete bars."""
import datetime as dt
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
