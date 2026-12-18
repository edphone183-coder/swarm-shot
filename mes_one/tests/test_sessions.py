import numpy as np
import pandas as pd

from mesone.core.synthetic import make_bars
from mesone.features.causality import assert_causal
from mesone.sessions import MODEL_COLUMNS, NAMES, session_frame, session_masks, session_signals
from mesone.sessions.clock import ASIA, LATE, LONDON, NY, session_code, session_minute


def test_session_boundaries():
    m = np.array([1080, 1439, 0, 179, 180, 569, 570, 959, 960, 1019])
    code = session_code(m)
    assert code.tolist() == [ASIA, ASIA, ASIA, ASIA, LONDON, LONDON, NY, NY, LATE, LATE]
    assert session_minute(m, code).tolist() == [0, 359, 360, 539, 0, 389, 0, 389, 0, 59]


def test_masks_never_hold_across_sessions():
    b = make_bars(days=6, seed=1)
    ce, ff = session_masks(b.ts)
    f = session_frame(b)
    code, sm = f["sess_code"].to_numpy(), f["sess_minute"].to_numpy()
    assert not (ce & ff).any()
    assert not ce[code == LATE].any() and ff[code == LATE].all()
    for k, length in ((ASIA, 540), (LONDON, 390), (NY, 390)):
        s = code == k
        assert ff[s & (sm >= length - 5)].all()                 # flat in the last five minutes
        assert not ce[s & (sm >= length - 30)].any()            # no entries in the last thirty
        assert not ce[s & (sm < 5)].any()


def test_session_features_do_not_look_ahead():
    b = make_bars(days=25, seed=3)
    assert_causal(session_frame, b, n_checks=10, seed=4)


def test_signals_use_only_the_past_and_are_named_by_session():
    b = make_bars(days=40, seed=5)
    full = session_signals(b, session_frame(b), MODEL_COLUMNS)
    assert len(full) > 50
    assert {s.strategy.split("@")[1] for s in full} <= set(NAMES[:3])
    assert {s.strategy.split("@")[0] for s in full} == {"sorb", "noise"}
    cut = len(b) * 2 // 3
    part = session_signals(b.slice(0, cut), session_frame(b.slice(0, cut)), MODEL_COLUMNS)
    key = lambda s: (s.decision_idx, s.strategy, s.side, s.stop_ticks)
    assert [key(s) for s in part] == [key(s) for s in full if s.decision_idx < cut]
    for s in full:
        close = int(b.c[s.decision_idx])
        assert s.side * (close - s.stop_ticks) > 0              # the stop is on the losing side
        assert all(np.isfinite(v) for v in s.features.values())


def test_cycle_004_runner_end_to_end_on_synthetic_market():
    """Plumbing only, on a synthetic no-edge market with a toy news calendar: tables are filled,
    chosen trades re-simulate identically and the independent auditor finds no failures."""
    from mesone.pipeline.context import build_context
    from mesone.pipeline.run_sessions import run_context

    ctx = build_context(make_bars(days=80, seed=11))
    ev = pd.DataFrame([(20240131, 840.0, "FOMC Statement", True, np.nan, np.nan),
                       (20240213, 510.0, "Core CPI m/m", True, 0.4, 0.3)],
                      columns=["day", "minute_et", "event", "high", "actual", "forecast"])
    out = run_context("synthetic", ctx, "synthetic martingale — not market evidence", ev)
    assert out["evaluated_days"] > 0 and set(out["session_character"]) == {"ASIA", "LONDON", "NY"}
    assert out["benchmark_take_everything"]["trades"] > 0
    for a in out["audit"].values():
        assert a["failed"] == 0 and a["mismatch_with_table"] == 0
    assert set(out["runs"]) == {"S1_learner", "S2_no_extra_scolding", "S3_no_news"}


def test_noise_stop_option_and_validation():
    import pytest
    b = make_bars(days=40, seed=5)
    f = session_frame(b)
    far = {(s.decision_idx, s.side): s for s in session_signals(b, f, MODEL_COLUMNS, noise_stop="further") if s.strategy.startswith("noise")}
    near = {(s.decision_idx, s.side): s for s in session_signals(b, f, MODEL_COLUMNS, noise_stop="nearer") if s.strategy.startswith("noise")}
    both = set(far) & set(near)
    assert both
    for k in both:                                   # the nearer stop is never further from the close than the further one
        c = int(b.c[k[0]])
        assert abs(c - near[k].stop_ticks) <= abs(c - far[k].stop_ticks)
    with pytest.raises(ValueError):
        session_signals(b, f, MODEL_COLUMNS, noise_stop="tightest")
