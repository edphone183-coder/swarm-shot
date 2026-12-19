"""ICT-style pattern rules: exact definitions, past-only decisions, plumbing."""
import dataclasses

import numpy as np

from mesone.core.synthetic import make_bars
from mesone.sessions import session_frame
from mesone.sessions.ict import ARMS, five_minute, masks, signals


def test_signals_follow_the_definitions_and_use_only_the_past():
    bars = make_bars(days=120, seed=6)
    frame = session_frame(bars)
    day = frame["day"].to_numpy(); et = frame["et_minute"].to_numpy()
    ce, ff = masks(bars.ts, et)
    for arm in ARMS:
        sigs = signals(bars, frame, arm)
        assert sigs, arm
        assert len({int(day[s.decision_idx]) for s in sigs}) == len(sigs)
        for s in sigs:
            m = int(et[s.decision_idx])
            assert (600 <= m < 665) if arm == "ict_silver_bullet" else (570 <= m < 635)
            assert s.side * (int(bars.c[s.decision_idx]) - s.stop_ticks) > 0
        s = sigs[len(sigs) // 2]; i = s.decision_idx
        c2 = bars.c.copy(); c2[i + 1:] += 500
        b2 = dataclasses.replace(bars, c=c2, h=np.maximum(bars.h, c2), l=np.minimum(bars.l, c2))
        same = [x for x in signals(b2, session_frame(b2), arm) if x.decision_idx == i]
        assert same and same[0].side == s.side and same[0].stop_ticks == s.stop_ticks


def test_fair_value_gap_definition():
    bars = make_bars(days=60, seed=7)
    frame = session_frame(bars)
    t = five_minute(bars, frame["day"].to_numpy(), frame["et_minute"].to_numpy())
    for s in signals(bars, frame, "ict_silver_bullet"):
        row = t.index[t["last_i"] == s.decision_idx][0]
        k = t.loc[row]; k2 = t.loc[row - 2]
        assert (k.l > k2.h) if s.side == 1 else (k.h < k2.l)


def test_cycle_011_runner_end_to_end_on_synthetic_market():
    from mesone.pipeline.context import build_context
    from mesone.pipeline.run_ict import run_context
    out = run_context("synthetic", build_context(make_bars(days=80, seed=3)), "synthetic")
    for a in out["audit"].values():
        assert a["failed"] == 0 and a["mismatch_with_table"] == 0
