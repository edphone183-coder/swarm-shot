"""Multi-day holding rules: roll weeks, past-only daily values, masks and an end-to-end run."""
import datetime as dt

import numpy as np

from mesone.core.synthetic import make_bars
from mesone.sessions import MODEL_COLUMNS, session_frame
from mesone.sessions.swing import (ARMS, daily_table, hold_benchmark_ticks, in_roll_week, swing_masks,
                                   swing_signals, third_friday)


def test_third_friday_and_roll_week():
    assert third_friday(2024, 3) == dt.date(2024, 3, 15)
    assert third_friday(2025, 6) == dt.date(2025, 6, 20)
    days = np.array([20240305, 20240306, 20240311, 20240315, 20240318, 20240415])
    assert in_roll_week(days).tolist() == [False, True, True, True, False, False]


def test_daily_values_use_earlier_days_only():
    bars = make_bars(days=150, seed=5)
    frame = session_frame(bars)
    day = frame["day"].to_numpy()
    t = daily_table(bars, day)
    d = int(t.index[130])
    cut = int(np.flatnonzero(day == d)[0])                # first bar of that trading day
    import dataclasses
    fields = {f.name: getattr(bars, f.name) for f in dataclasses.fields(bars)}
    short = type(bars)(**{k: (v[:cut + 5] if isinstance(v, np.ndarray) and len(v) == len(bars) else v) for k, v in fields.items()})
    t2 = daily_table(short, day[:cut + 5])
    for col in ("prev_close", "prev_trend_up", "usual_range"):
        a, b = float(t.loc[d, col]), float(t2.loc[d, col])
        assert (np.isnan(a) and np.isnan(b)) or a == b, col


def test_masks_and_signals_agree():
    bars = make_bars(days=160, seed=9)
    frame = session_frame(bars)
    day = frame["day"].to_numpy(); et = frame["et_minute"].to_numpy()
    t = daily_table(bars, day)
    for arm in ARMS:
        ce, ff = swing_masks(bars, day, et, arm, t)
        assert not (ce & ff).any()
        sigs = swing_signals(bars, frame, arm, list(MODEL_COLUMNS), t)
        assert sigs, arm
        for s in sigs:
            assert ce[s.decision_idx], "every decision bar is an allowed entry bar"
            assert not t.loc[int(day[s.decision_idx]), "roll_week"]
            assert s.side == (-1 if arm == "swing_short" else 1)
    roll = t["roll_week"].reindex(day).to_numpy(dtype=bool)
    assert swing_masks(bars, day, et, "hold_long", t)[1][roll].all(), "flat all through roll weeks"
    b = hold_benchmark_ticks(bars, day, t)
    assert isinstance(b["total_ticks"], int)


def test_cycle_006_run2_end_to_end_on_synthetic_market():
    from mesone.pipeline.context import build_context
    from mesone.pipeline.run_swing import run_context

    ctx = build_context(make_bars(days=260, seed=21))
    out = run_context("synthetic", ctx, "synthetic martingale — not market evidence", None)
    assert set(ARMS) <= set(out["books"])
    assert out["books"]["hold_long"]["trades"] > 10
    for a in out["audit"].values():
        assert a["failed"] == 0 and a["mismatch_with_table"] == 0
    assert out["held_across_roll_week"] == 0
