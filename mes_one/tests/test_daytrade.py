"""Day-trading rules: masks, past-only references, and that nothing is held past 15:55."""
import numpy as np

from mesone.core.synthetic import make_bars
from mesone.sessions import MODEL_COLUMNS, session_frame
from mesone.sessions.daytrade import ARMS, masks, signals
from mesone.sessions.swing import daily_table


def test_masks_and_decision_bars():
    bars = make_bars(days=260, seed=4)
    frame = session_frame(bars)
    day = frame["day"].to_numpy(); et = frame["et_minute"].to_numpy()
    t = daily_table(bars, day)
    for arm in ARMS:
        ce, ff = masks(bars.ts, et, arm)
        assert not (ce & ff).any()
        assert ff[et >= 955].all() and ff[et < 570].all()
        sigs = signals(bars, frame, arm, list(MODEL_COLUMNS), t)
        assert sigs, arm
        assert len({int(day[s.decision_idx]) for s in sigs}) == len(sigs), "one decision per day"
        for s in sigs:
            assert ce[s.decision_idx]
            assert s.side * (int(bars.c[s.decision_idx]) - s.stop_ticks) >= 8
        if arm == "day_trend_long":
            assert all(s.side == 1 and t.loc[int(day[s.decision_idx]), "prev_trend_up"] == 1.0 for s in sigs)


def test_last30_side_uses_only_past_prices():
    bars = make_bars(days=120, seed=8)
    frame = session_frame(bars)
    sigs = signals(bars, frame, "last30", [])
    s = sigs[len(sigs) // 2]
    i = s.decision_idx
    b2 = bars.c.copy(); b2[i + 1:] = b2[i + 1:] + 400
    import dataclasses
    bars2 = dataclasses.replace(bars, c=b2, h=np.maximum(bars.h, b2), l=np.minimum(bars.l, b2))
    s2 = [x for x in signals(bars2, session_frame(bars2), "last30", []) if x.decision_idx == i]
    assert s2 and s2[0].side == s.side and s2[0].stop_ticks == s.stop_ticks


def test_cycle_007_runner_end_to_end_on_synthetic_market():
    from mesone.pipeline.context import build_context
    from mesone.pipeline.run_daytrade import run_context
    out = run_context("synthetic", build_context(make_bars(days=260, seed=2)), "synthetic", None)
    assert set(ARMS) <= set(out["books"])
    for a in out["audit"].values():
        assert a["failed"] == 0 and a["mismatch_with_table"] == 0
    for b in out["books"].values():
        assert b.get("held_past_1555", 0) == 0
