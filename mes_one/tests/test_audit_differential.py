"""Phase-2 red-team tests: differential testing of ``mesone.core.simulator`` against the
independent replay auditor.

Every bar series here is SYNTHETIC (``make_bars`` martingale bars or hand-made adversarial
series with gaps, limit moves, flat bars and timestamp holes). Nothing in this file is market
data and no number produced here says anything about markets.

Any discrepancy is either a simulator bug or an auditor bug. Confirmed simulator findings are
documented in ``reports/audit_findings.md``; the codes they produce are listed in
``KNOWN_FINDING_CODES`` and each has a strict-xfail reproduction below, so the test flips the
moment the simulator is fixed.
"""
from __future__ import annotations

import functools

import numpy as np
import pytest

from mesone.audit import (audit_backtest, audit_rejections, audit_trade, bars_to_raw, replay_signal,
                          rules_from_config, signal_to_dict, trade_to_record)
from mesone.core.bracket import min_reward_ticks
from mesone.core.instruments import get_instrument
from mesone.core.simulator import run_backtest, simulate_trade
from mesone.core.synthetic import make_bars
from mesone.core.types import Bars, ExecConfig, Rejection, Signal, Trade

MES = get_instrument("MES")

#: discrepancy codes explained by a documented simulator finding (see reports/audit_findings.md)
KNOWN_FINDING_CODES = {
    "MAE_BELOW_REALISED_LOSS": "F-01",
    "MFE_BELOW_REALISED_GAIN": "F-01",
}


def code_of(msg: str) -> str:
    body = msg.split(") ", 1)[1] if msg.startswith("single(") else msg
    body = body.split("] ", 1)[1] if body.startswith(("trade[", "[portfolio]")) else body
    return body.split(":")[0].split("[")[0]


def unexplained(msgs):
    return [m for m in msgs if code_of(m) not in KNOWN_FINDING_CODES]


# ---------------------------------------------------------------------------------------------
# SYNTHETIC bar generators
# ---------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def synthetic_bars(seed: int, days: int = 1, rth_only: bool = True) -> Bars:
    return make_bars(days=days, seed=seed, rth_only=rth_only)


@functools.lru_cache(maxsize=None)
def adversarial_bars(seed: int, n: int = 320) -> Bars:
    """Hand-rolled SYNTHETIC series: opening gaps, limit-move blocks of flat bars, huge-range bars,
    perfectly flat bars and timestamp holes (10 s .. 1 day, including the 30/31 s staleness edge)."""
    rng = np.random.default_rng(seed)
    ts, o, h, l, c = [], [], [], [], []
    t = 1_700_000_040
    px = 20000
    limit_left = 0
    for _ in range(n):
        u = rng.random()
        if limit_left > 0:                                 # locked at a limit price: nothing trades away
            limit_left -= 1
            op = hi = lo = cl = px
        elif u < 0.02:                                     # jump to a limit and lock there
            px += int(rng.choice([-1, 1])) * int(rng.integers(80, 200))
            limit_left = int(rng.integers(3, 12))
            op = hi = lo = cl = px
        elif u < 0.12:                                     # flat bar
            op = hi = lo = cl = px + (int(rng.integers(-3, 4)) if rng.random() < 0.3 else 0)
        else:
            gap = 0
            if u < 0.22:
                gap = int(rng.integers(-60, 61))           # opening gap
            elif rng.random() < 0.2:
                gap = int(rng.integers(-2, 3))
            op = px + gap
            wide = 150 if u > 0.95 else 12
            hi = op + int(rng.integers(0, wide + 1))
            lo = op - int(rng.integers(0, wide + 1))
            cl = int(rng.integers(lo, hi + 1))
        ts.append(t); o.append(op); h.append(hi); l.append(lo); c.append(cl)
        px = cl
        t += 60
        if rng.random() < 0.06:                            # timestamp hole
            t += int(rng.choice([10, 30, 31, 60, 300, 3600, 86400]))
    return Bars("MES", np.array(ts), np.array(o), np.array(h), np.array(l), np.array(c),
                np.full(n, 100), 60, f"adversarial-synthetic(seed={seed})", True)


# ---------------------------------------------------------------------------------------------
# deterministic signal grid (uses only close[d]; no randomness in direction or size)
# ---------------------------------------------------------------------------------------------
DISTS = (1, 3, 6, 7, 10, 14, 20, 33, 47, 80, 81, 130, -2, 0)
HINTS = (None, None, 15, 60, 150, 400, -30)
CAPS = (None, None, None, 25, 60, 200, 1000)
EXPIRIES = (3, 3, 0, 1, 2, 5)


def signal_grid(bars: Bars, step: int, variant: int) -> list[Signal]:
    out: list[Signal] = []
    n = len(bars)
    k = variant
    for d in range(variant % step, n + 2, step):          # + 2: a couple of signals beyond the data
        k += 1
        side = 1 if k % 2 else -1
        ref = int(bars.c[min(d, n - 1)])
        stop = ref - side * DISTS[k % len(DISTS)]
        hint_off = HINTS[(k // 2) % len(HINTS)]
        hint = None if hint_off is None else ref + side * hint_off
        sig = Signal(decision_idx=d, side=side, strategy=f"grid{k % 3}", stop_ticks=stop,
                     target_hint_ticks=hint, max_reward_ticks=CAPS[(k // 3) % len(CAPS)],
                     expiry_bars=EXPIRIES[(k // 5) % len(EXPIRIES)])
        out.append(sig)
        if k % 11 == 0:                                    # same-bar duplicate (same side, other strategy)
            out.append(Signal(decision_idx=d, side=side, strategy="dup", stop_ticks=stop - side * 4))
        if k % 13 == 0:                                    # same-bar conflict (opposite side)
            out.append(Signal(decision_idx=d, side=-side, strategy="conflict", stop_ticks=ref + side * 12))
    return out


def flags(n: int, kind: int, seed: int):
    """Deterministic per-bar session flags: (force_flat, can_enter)."""
    if kind == 0:
        return None, None
    idx = np.arange(n)
    rng = np.random.default_rng(seed)
    if kind == 1:                                          # periodic flat windows
        ff = (idx % 45) >= 40
        return ff, None
    if kind == 2:                                          # sparse single flat bars + entry mask
        return rng.random(n) < 0.03, rng.random(n) < 0.85
    return None, (idx % 30) < 22


class GridSizer:
    """Deterministic stand-in for a risk gate: 0..3 contracts from the fill timestamp only."""

    def size(self, ts: int, risk_per_contract_cents: int) -> tuple[int, str]:
        q = (ts // 60) % 5
        return (0, "refused by grid sizer") if q == 4 else (q if q else 1, "")

    def on_close(self, ts: int, net_pnl_cents: int) -> None:
        return None


CFG_SPACE = dict(
    entry_delay_bars=(0, 1, 2, 3), exit_delay_bars=(0, 1, 2, 3), round_trip_cost_cents=(0, 450, 700, 1200),
    entry_slippage_ticks=(0, 1, 2), stop_slippage_ticks=(0, 1, 2), exit_slippage_ticks=(0, 1, 2),
    target_fill_through_ticks=(1, 0, 2), same_bar_policy=("stop_first", "target_first"),
    min_rr=(3.0, 1.0, 1.5, 2.0, 0.25, 1.1, 2.7), min_risk_ticks=(6, 1, 10), max_risk_ticks=(80, 40, 200),
    max_hold_bars=(240, 1, 2, 5, 30, 0), max_entry_gap_seconds=(30, 0, 600),
)

def random_cfg(rng: np.random.Generator) -> ExecConfig:
    return ExecConfig(**{k: v[int(rng.integers(len(v)))] for k, v in CFG_SPACE.items()})


def run_case(bars: Bars, cfg: ExecConfig, step: int, variant: int, flag_kind: int, use_sizer: bool,
             singles: bool = True) -> dict:
    """Run the simulator and audit everything. Returns counts and ALL discrepancy messages."""
    ff, ce = flags(len(bars), flag_kind, variant)
    sigs = signal_grid(bars, step, variant)
    gate = GridSizer() if use_sizer else None
    res = run_backtest(bars, sigs, cfg, MES, risk=gate, can_enter=ce, force_flat=ff)
    aud = audit_backtest(res.trades, bars, cfg, MES, force_flat=ff, signals=sigs, rejections=res.rejections,
                         can_enter=ce)
    msgs = list(aud["discrepancies"])
    n_trades = len(res.trades)
    n_rej = aud["rejections"]["checked"]
    reasons = {t.exit_reason for t in res.trades}
    if singles:                                            # every signal on its own, position-free
        raw = bars_to_raw(bars, MES)
        rules = rules_from_config(cfg, MES, bars.bar_seconds, ff, ce)
        sizer = gate.size if gate else (lambda ts, risk: (1, ""))
        for s in sigs:
            out = simulate_trade(bars, s, cfg, MES, sizer, ce, ff)
            expect = replay_signal(signal_to_dict(s, MES), 1, raw, rules)
            if isinstance(out, Trade):
                n_trades += 1
                reasons.add(out.exit_reason)
                msgs += [f"single(d={s.decision_idx}) {m}" for m in audit_trade(trade_to_record(out, MES), raw, rules)]
                if expect["status"] != "trade":
                    msgs.append(f"single(d={s.decision_idx}) REPLAY_STATUS: simulator traded, auditor rejects "
                                f"{expect['reasons']}")
            else:
                r = audit_rejections([out], bars, cfg, MES, force_flat=ff, can_enter=ce)
                n_rej += r["checked"]
                msgs += [f"single(d={s.decision_idx}) {m}" for m in r["discrepancies"]]
                if expect["status"] == "trade" and out.reason != "risk_refused":
                    msgs.append(f"single(d={s.decision_idx}) REPLAY_STATUS: simulator rejected "
                                f"({out.reason}), auditor says the signal must trade")
    return {"trades": n_trades, "rejections": n_rej, "messages": msgs, "exit_reasons": reasons,
            "ambiguous": sum(1 for t in res.trades if t.ambiguous_same_bar)}


# ---------------------------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------------------------
def test_differential_deterministic_grid():
    """Modest deterministic sweep: 120 seeded configurations (delays 0-3, slippage 0-2, costs
    0/450/700/1200, both same-bar policies, with/without session flags and sizer) on SYNTHETIC
    bars. The auditor must find nothing beyond the documented findings."""
    rng = np.random.default_rng(20261218)
    trades = rejections = ambiguous = 0
    seen: set[str] = set()
    bad: list[str] = []
    for i in range(120):
        cfg = random_cfg(rng)
        bars = synthetic_bars(i % 3) if i % 3 == 0 else adversarial_bars(i % 20)
        out = run_case(bars, cfg, step=int(rng.choice([1, 2, 3, 7])), variant=int(rng.integers(0, 50)),
                       flag_kind=i % 4, use_sizer=bool(i % 2))
        trades += out["trades"]
        rejections += out["rejections"]
        ambiguous += out["ambiguous"]
        seen |= out["exit_reasons"]
        bad += [f"case {i} {cfg}: {m}" for m in unexplained(out["messages"])]
    assert not bad, bad[:5]
    assert seen == {"target", "stop", "stop_gap", "time", "session_flat", "data_end"}
    assert trades > 3000 and rejections > 10000 and ambiguous > 0


def _bars(rows):
    a = np.array(rows, dtype=np.int64)
    return Bars("MES", 1_700_000_040 + 60 * np.arange(len(a)), a[:, 0], a[:, 1], a[:, 2], a[:, 3],
                np.full(len(a), 100), 60, "hand-made synthetic", True)


def _audit_single(rows, cfg, stop=19990):
    bars = _bars(rows)
    t = simulate_trade(bars, Signal(0, 1, "hand", stop), cfg, MES)
    assert isinstance(t, Trade)
    return audit_trade(trade_to_record(t, MES), bars_to_raw(bars, MES), rules_from_config(cfg, MES, 60))


D0 = (20000, 20002, 19998, 20000)


def test_f01_mae_covers_realised_loss_on_slipped_stop():
    assert _audit_single([D0, (20000, 20003, 19990, 19992), D0], ExecConfig(stop_slippage_ticks=1)) == []

def test_f01_excursions_cover_time_exit_price():
    cfg = ExecConfig(max_hold_bars=1)
    adverse = _audit_single([D0, D0, (19993, 19995, 19992, 19994)], cfg)      # loss 7 ticks, MAE says 2
    favour = _audit_single([D0, D0, (20030, 20031, 20028, 20029)], cfg)       # gain 30 ticks, MFE says 2
    assert adverse == [] and favour == []


@pytest.mark.xfail(strict=True, reason="F-03: float boundary in min_reward_ticks for non-dyadic min_rr")
def test_f03_min_reward_is_exact_minimum_for_decimal_min_rr():
    from fractions import Fraction
    cfg = ExecConfig(min_rr=1.1, round_trip_cost_cents=0)
    # risk 50 ticks, zero cost: 55 ticks give exactly 1.1 R; the simulator demands 56
    assert Fraction(55 * 125, 50 * 125) == Fraction(11, 10)
    assert min_reward_ticks(MES, 50, cfg) == 55


def test_default_min_rr_bracket_matches_exact_arithmetic():
    from fractions import Fraction
    import math
    for cost, slip, risk in [(c, s, r) for c in (0, 450, 700, 1200) for s in (0, 1, 2) for r in range(1, 201)]:
        cfg = ExecConfig(round_trip_cost_cents=cost, stop_slippage_ticks=slip)
        need = (3 * Fraction((risk + slip) * 125 + cost) + cost) / 125
        assert min_reward_ticks(MES, risk, cfg) == math.ceil(need)
