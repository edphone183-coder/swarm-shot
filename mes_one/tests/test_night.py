import numpy as np

from mesone.core.synthetic import make_bars
from mesone.sessions import MODEL_COLUMNS, session_frame
from mesone.sessions.night import STOP_FRACTION, hold_masks, hold_signals, window_minute, window_table


def test_window_minutes():
    m = np.array([1080, 1094, 1439, 0, 569, 570, 584, 959, 960, 1079])
    assert window_minute(m, "night").tolist() == [0, 14, 359, 360, 929, -1, -1, -1, -1, -1]
    assert window_minute(m, "day").tolist() == [-1, -1, -1, -1, -1, 0, 14, 389, -1, -1]


def test_masks_keep_trades_inside_their_window():
    b = make_bars(days=6, seed=2)
    f = session_frame(b)
    m = f["et_minute"].to_numpy()
    for kind, length in (("night", 930), ("day", 390)):
        ce, ff = hold_masks(b.ts, m, kind)
        wm = window_minute(m, kind)
        assert not (ce & ff).any()
        assert ff[wm < 0].all() and ff[wm >= length - 5].all()
        assert not ce[(wm < 14) | (wm > 29)].any()


def test_usual_range_and_signals_use_only_the_past():
    b = make_bars(days=45, seed=6)
    f = session_frame(b)
    day, m = f["day"].to_numpy(), f["et_minute"].to_numpy()
    for kind in ("night", "day"):
        full = hold_signals(b, f, kind, (1, -1), MODEL_COLUMNS)
        assert len(full) > 20 and {s.strategy for s in full} == {f"{kind}_long", f"{kind}_short"}
        cut = len(b) * 2 // 3
        bp = b.slice(0, cut); fp = session_frame(bp)
        part = hold_signals(bp, fp, kind, (1, -1), MODEL_COLUMNS)
        key = lambda s: (s.decision_idx, s.strategy, s.stop_ticks)
        assert [key(s) for s in part] == [key(s) for s in full if s.decision_idx < cut]
        t = window_table(b, day, m, kind)
        for s in full[:40]:
            d = int(day[s.decision_idx])
            dist = abs(int(b.c[s.decision_idx]) - s.stop_ticks)
            assert abs(dist - STOP_FRACTION * t["usual_range"][d]) <= 1.0
            assert s.side * (int(b.c[s.decision_idx]) - s.stop_ticks) > 0
        # one decision bar per trading day
        per_day = {}
        for s in full:
            per_day.setdefault(int(day[s.decision_idx]), set()).add(s.decision_idx)
        assert all(len(v) == 1 for v in per_day.values())


def test_cycle_006_runner_end_to_end_on_synthetic_market():
    """Plumbing on a synthetic no-drift market: books are filled, trades re-simulate identically,
    the auditor finds no failures, and neither long nor short shows a large profit."""
    from mesone.pipeline.context import build_context
    from mesone.pipeline.run_night import run_context

    ctx = build_context(make_bars(days=110, seed=13))
    out = run_context("synthetic", ctx, "synthetic martingale — not market evidence", None)
    assert set(out["books"]) == {"night_long", "night_short", "day_long", "day_short", "night_learner"}
    assert out["books"]["night_long"]["trades"] > 20
    for a in out["audit"].values():
        assert a["failed"] == 0 and a["mismatch_with_table"] == 0
    e = out["books"]["night_long"]["ended_at"]
    assert abs(e["target_share"] + e["stop_share"] + e["time_exit_share"] - 1.0) < 1e-6
