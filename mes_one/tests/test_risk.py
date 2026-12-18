"""Risk engine tests. All market data used here is SYNTHETIC (engineering tests only)."""
import inspect
import json
import math

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st

from mesone.core.instruments import get_instrument
from mesone.core.simulator import run_backtest
from mesone.core.synthetic import make_bars
from mesone.core.timeutil import iso_week, trading_day
from mesone.core.types import ExecConfig, RiskGate, Signal
from mesone.risk import DEFAULT_CONFIG_PATH, HARD_MAX_RISK_FRACTION, RiskConfig, RiskEngine, RiskStateError
from mesone.risk.engine import _day_window

MES = get_instrument("MES")
START = 1_000_000            # $10,000 in cents


def et(stamp: str) -> int:
    return int(pd.Timestamp(stamp, tz="America/New_York").timestamp())


T0 = et("2024-01-10 10:00")   # Wednesday, RTH


def loose(**kw) -> RiskConfig:
    """Config with the frequency limits switched off so one rule can be tested at a time."""
    base = dict(max_trades_per_day=10_000, min_seconds_between_trades=0, max_consecutive_losses=10_000)
    base.update(kw)
    return RiskConfig(**base)


# ---------------------------------------------------------------- configuration
def test_default_config_is_conservative_for_10k():
    c = RiskConfig()
    assert c.risk_fraction == 0.005 and c.margin_per_contract_cents == 250_000
    assert c.daily_loss_limit_fraction == 0.02 and c.weekly_loss_limit_fraction == 0.04
    assert c.max_drawdown_fraction == 0.10 and c.max_consecutive_losses == 4
    assert c.risk_budget_cents(START, START) == 5_000            # $50 on $10,000
    assert c.margin_cap_contracts(START) == 2                     # floor(10000 * 0.5 / 2500)


def test_default_json_matches_dataclass_defaults():
    assert RiskConfig.from_json(DEFAULT_CONFIG_PATH) == RiskConfig()
    assert RiskConfig.load_default() == RiskConfig()


def test_config_json_round_trip_and_unknown_keys(tmp_path):
    c = RiskConfig(risk_fraction=0.002, max_contracts=3, drawdown_scaling=False)
    p = tmp_path / "risk.json"
    c.to_json(p)
    assert RiskConfig.from_json(p) == c
    with pytest.raises(ValueError):
        RiskConfig.from_dict({"risk_fraction": 0.001, "leverage_boost": 5})
    assert RiskConfig.from_dict({"_note": "comment", "risk_fraction": 0.001}).risk_fraction == 0.001


@pytest.mark.parametrize("kw", [
    {"risk_fraction": 0.0}, {"risk_fraction": -0.01}, {"risk_fraction": HARD_MAX_RISK_FRACTION * 1.01},
    {"risk_fraction": float("nan")}, {"size_multiplier": 1.5}, {"size_multiplier": -0.1},
    {"max_contracts": 1.5}, {"max_contracts": True}, {"margin_per_contract_cents": 0},
    {"max_drawdown_fraction": 0.0}, {"daily_loss_limit_fraction": 2.0}, {"drawdown_scaling": 1},
    {"drawdown_scaling_floor": 0.0}, {"max_margin_utilisation": 1.2}, {"max_consecutive_losses": 0},
])
def test_config_rejects_invalid_values(kw):
    with pytest.raises(ValueError):
        RiskConfig(**kw)


def test_engine_satisfies_riskgate_protocol_shape():
    eng: RiskGate = RiskEngine(RiskConfig(), START)
    q, reason = eng.size(T0, 3_200)
    assert isinstance(q, int) and isinstance(reason, str)
    assert eng.on_close(T0 + 60, -100) is None


@pytest.mark.parametrize("bad", [0, -5, 1.5, "1000000", None, True])
def test_engine_rejects_invalid_start_equity(bad):
    with pytest.raises(ValueError):
        RiskEngine(RiskConfig(), bad)


# ---------------------------------------------------------------- sizing
def test_basic_sizing_whole_contracts():
    eng = RiskEngine(RiskConfig(), START)
    # budget $50; per-contract = $32.00 + $2.50 reserve -> exactly one contract
    assert eng.size(T0, 3_200) == (1, "ok")
    assert eng.last_approved_risk_cents == 3_450


def test_reserve_is_added_to_per_contract_risk():
    cfg = loose(execution_risk_reserve_cents=1_000, max_margin_utilisation=1.0)
    eng = RiskEngine(cfg, START)
    assert eng.size(T0, 1_500)[0] == 2            # 5000 // (1500 + 1000)
    cfg0 = loose(execution_risk_reserve_cents=0, max_margin_utilisation=1.0)
    assert RiskEngine(cfg0, START).size(T0, 1_500)[0] == 3


def test_refuses_when_risk_exceeds_budget():
    eng = RiskEngine(RiskConfig(), START)
    assert eng.size(T0, 6_000) == (0, "risk_exceeds_budget")
    assert eng.events[-1]["reason"] == "risk_exceeds_budget" and eng.events[-1]["ts"] == T0
    assert eng.refusal_counts == {"risk_exceeds_budget": 1}
    assert eng.total_entries == 0


def test_margin_cap_and_max_contracts_cap():
    cfg = loose(max_contracts=5)
    eng = RiskEngine(cfg, START)
    assert eng.size(T0, 100)[0] == 2              # risk allows 14, margin allows 2
    eng2 = RiskEngine(loose(max_contracts=1), START)
    assert eng2.size(T0, 100)[0] == 1
    assert RiskEngine(loose(max_contracts=0), START).size(T0, 100) == (0, "max_contracts_zero")
    rich = RiskEngine(loose(max_contracts=5), 100 * START)
    assert rich.size(T0, 100)[0] == 5              # hard cap binds even for a large account


def test_insufficient_margin_refused_but_not_bankrupt():
    eng = RiskEngine(loose(), 400_000)             # $4,000: 50% utilisation funds 0 contracts of $2,500
    assert eng.size(T0, 100) == (0, "insufficient_margin")
    assert eng.status == "active"


def test_max_risk_per_trade_hard_cap():
    cfg = loose(max_risk_per_trade_cents=2_000, max_margin_utilisation=1.0)
    assert cfg.risk_budget_cents(100 * START, 100 * START) == 2_000
    eng = RiskEngine(cfg, 100 * START)
    assert eng.size(T0, 750)[0] == 2               # 2000 // (750 + 250)


def test_size_multiplier_can_only_reduce():
    base = loose(max_margin_utilisation=1.0)
    full = RiskEngine(base, START).size(T0, 500)[0]
    half = RiskEngine(base, START).size_with_confidence(T0, 500, 0.5)[0]
    over = RiskEngine(base, START)
    q_over, _ = over.size_with_confidence(T0, 500, 7.0)
    assert half < full and q_over == full
    assert any(e["kind"] == "multiplier_clamped" for e in over.events)
    assert RiskEngine(base, START).size_with_confidence(T0, 500, 0.0) == (0, "zero_size_multiplier")
    static = RiskEngine(loose(max_margin_utilisation=1.0, size_multiplier=0.5), START)
    assert static.size(T0, 500)[0] == half


@pytest.mark.parametrize("mult", [float("nan"), -0.5, "0.5", None, float("inf"), True])
def test_confidence_multiplier_garbage_fails_closed(mult):
    eng = RiskEngine(RiskConfig(), START)
    assert eng.size_with_confidence(T0, 3_200, mult) == (0, "invalid_input")
    assert eng.invalid_input_count == 1


def test_drawdown_scaling_reduces_budget_linearly():
    c = RiskConfig()
    assert c.risk_budget_cents(950_000, START) == math.floor(950_000 * 0.005 * 0.75)   # 5% dd -> 75%
    assert c.risk_budget_cents(900_000, START) == math.floor(900_000 * 0.005 * 0.5)    # 10% dd -> floor
    assert c.risk_budget_cents(800_000, START) == math.floor(800_000 * 0.005 * 0.5)    # never below the floor share
    off = RiskConfig(drawdown_scaling=False)
    assert off.risk_budget_cents(950_000, START) == 4_750


# ---------------------------------------------------------------- fail closed
@pytest.mark.parametrize("ts,rpc", [
    (T0, 0), (T0, -100), (T0, 32.5), (T0, float("nan")), (T0, "3200"), (T0, None), (T0, True),
    (0, 3_200), (-1, 3_200), (float(T0), 3_200), (None, 3_200), ("now", 3_200), (float("nan"), 3_200),
    (T0, float("inf")), (T0, [3_200]),
])
def test_size_fails_closed_on_garbage(ts, rpc):
    eng = RiskEngine(RiskConfig(), START)
    assert eng.size(ts, rpc) == (0, "invalid_input")
    assert eng.invalid_input_count == 1 and eng.refusal_counts["invalid_input"] == 1
    assert eng.events[-1]["kind"] == "refusal"
    json.dumps(eng.events)                         # the log stays serialisable


def test_time_going_backwards_is_refused():
    eng = RiskEngine(loose(), START)
    assert eng.size(T0, 3_200)[0] == 1
    assert eng.size(T0 - 1, 3_200) == (0, "invalid_input")
    assert eng.size(T0, 3_200)[0] == 1             # equal time is fine


def test_numpy_integers_are_accepted():
    eng = RiskEngine(RiskConfig(), START)
    q, reason = eng.size(np.int64(T0), np.int64(3_200))
    assert (q, reason) == (1, "ok") and type(q) is int
    eng.on_close(np.int64(T0 + 60), np.int64(-3_200))
    assert eng.equity_cents == START - 3_200 and type(eng.equity_cents) is int


@pytest.mark.parametrize("bad", [float("nan"), 12.5, "100", None, True])
def test_garbage_pnl_kills_the_engine(bad):
    eng = RiskEngine(RiskConfig(), START)
    eng.on_close(T0, bad)
    assert eng.status == "killed" and eng.equity_cents == START
    assert eng.size(T0 + 600, 3_200) == (0, "kill_switch")


def test_backwards_close_time_still_books_the_loss():
    eng = RiskEngine(loose(), START)
    eng.size(T0, 3_200)
    eng.on_close(T0 - 3_600, -3_200)               # bad clock: the loss must NOT be dropped
    assert eng.equity_cents == START - 3_200
    assert any(e["reason"] == "time_backwards_on_close" for e in eng.events)
    eng.on_close("garbage", -100)
    assert eng.equity_cents == START - 3_300


# ---------------------------------------------------------------- anti-martingale
def test_budget_signature_has_no_loss_history_inputs():
    params = list(inspect.signature(RiskConfig.risk_budget_cents).parameters)
    assert params == ["self", "equity_cents", "peak_equity_cents", "multiplier"]
    src = inspect.getsource(RiskConfig.risk_budget_cents)
    for forbidden in ("consecutive", "last_", "losses", "recover"):
        assert forbidden not in src


@settings(max_examples=300, deadline=None)
@given(peak=st.integers(1, 10**10), a=st.integers(-10**6, 10**10), b=st.integers(-10**6, 10**10),
       rf=st.sampled_from([0.001, 0.0025, 0.005, 0.01, 0.02]), scaling=st.booleans(),
       floor=st.sampled_from([0.1, 0.5, 1.0]), mult=st.floats(0, 1))
def test_budget_is_monotone_in_equity(peak, a, b, rf, scaling, floor, mult):
    cfg = RiskConfig(risk_fraction=rf, drawdown_scaling=scaling, drawdown_scaling_floor=floor)
    lo, hi = sorted((min(a, peak), min(b, peak)))
    b_lo, b_hi = cfg.risk_budget_cents(lo, peak, mult), cfg.risk_budget_cents(hi, peak, mult)
    assert 0 <= b_lo <= b_hi <= cfg.max_risk_per_trade_cents
    assert b_hi <= cfg.risk_budget_cents(hi, peak)                 # a multiplier never adds risk
    if hi > 0:
        assert b_hi <= math.floor(hi * rf * (1 + 1e-12)) + 1


@settings(max_examples=200, deadline=None)
@given(losses=st.lists(st.integers(1, 30_000), min_size=1, max_size=40),
       rpc=st.integers(1, 6_000), start=st.integers(300_000, 50_000_000),
       rf=st.sampled_from([0.001, 0.005, 0.02]), scaling=st.booleans())
def test_anti_martingale_after_any_loss_sequence(losses, rpc, start, rf, scaling):
    cfg = RiskConfig(risk_fraction=rf, drawdown_scaling=scaling, max_trades_per_day=10**6,
                     min_seconds_between_trades=0, max_consecutive_losses=10**6,
                     daily_loss_limit_fraction=1.0, weekly_loss_limit_fraction=1.0,
                     max_drawdown_fraction=1.0, max_margin_utilisation=1.0)
    eng = RiskEngine(cfg, start)
    ts = T0
    prev_risk = None
    prev_budget = eng.risk_budget_cents()
    for loss in losses:
        qty, _ = eng.size(ts, rpc)
        risk = qty * rpc
        if prev_risk is not None:
            assert risk <= prev_risk               # approved dollars at risk never grow after a loss
        prev_risk = risk
        eng.on_close(ts + 30, -loss)
        assert eng.risk_budget_cents() <= prev_budget
        prev_budget = eng.risk_budget_cents()
        ts += 60


def test_manual_reset_does_not_restore_size_after_losses():
    eng = RiskEngine(loose(daily_loss_limit_fraction=1.0, weekly_loss_limit_fraction=1.0), START)
    before = eng.risk_budget_cents()
    eng.size(T0, 3_200)
    eng.on_close(T0 + 60, -100_000)                # -10% -> permanent halt
    halted_budget = eng.risk_budget_cents()
    assert eng.manual_reset(T0 + 120, "operator", "test") is True
    assert eng.risk_budget_cents() == halted_budget < before     # still scaled down from the LIFETIME peak


# ---------------------------------------------------------------- property tests on size()
_cfgs = st.builds(
    RiskConfig,
    risk_fraction=st.sampled_from([0.001, 0.003, 0.005, 0.02]),
    max_risk_per_trade_cents=st.integers(1, 10**7),
    execution_risk_reserve_cents=st.integers(0, 5_000),
    max_contracts=st.integers(0, 50),
    margin_per_contract_cents=st.integers(1, 2_000_000),
    max_margin_utilisation=st.sampled_from([0.1, 0.5, 1.0]),
    max_trades_per_day=st.integers(0, 20),
    min_seconds_between_trades=st.integers(0, 3_600),
    size_multiplier=st.sampled_from([0.0, 0.3, 1.0]),
    drawdown_scaling=st.booleans(),
)
_garbage = st.one_of(st.none(), st.booleans(), st.floats(allow_nan=True, allow_infinity=True),
                     st.text(max_size=3), st.integers(-10**12, 0))


@settings(max_examples=300, deadline=None)
@given(cfg=_cfgs, start=st.integers(1, 10**10),
       steps=st.lists(st.tuples(st.integers(0, 90_000), st.one_of(st.integers(-10**7, 10**7), _garbage),
                                st.one_of(st.integers(-200_000, 200_000), _garbage),
                                st.one_of(st.floats(-1, 3), _garbage)),
                      min_size=1, max_size=25))
def test_size_never_exceeds_any_cap_for_arbitrary_inputs(cfg, start, steps):
    eng = RiskEngine(cfg, start)
    ts = T0
    for dt, rpc, pnl, mult in steps:
        ts += dt
        equity, peak = eng.equity_cents, eng.peak_equity_cents
        qty, reason = eng.size_with_confidence(ts, rpc, mult)
        assert type(qty) is int and qty >= 0 and isinstance(reason, str) and reason
        if qty > 0:
            assert reason == "ok" and eng.status == "active"
            assert qty <= cfg.max_contracts
            assert qty * cfg.margin_per_contract_cents <= equity * cfg.max_margin_utilisation + 1e-6
            budget = cfg.risk_budget_cents(equity, peak)
            assert qty * (rpc + cfg.execution_risk_reserve_cents) <= budget   # risk taken <= budget
            assert budget <= cfg.max_risk_per_trade_cents
            assert budget <= equity * cfg.risk_fraction + 1
        else:
            assert reason != "ok" and eng.events[-1]["reason"] == reason
        eng.on_close(ts, pnl)
        assert eng.peak_equity_cents >= eng.equity_cents
    assert sum(eng.refusal_counts.values()) == sum(1 for e in eng.events if e["kind"] == "refusal")


@settings(max_examples=200, deadline=None)
@given(ts=st.integers(946_684_800, 2_208_988_800))
def test_day_window_cache_agrees_with_core_timeutil(ts):
    day, week, until = _day_window(ts)
    arr = np.array([ts, until - 1, until])
    days, weeks = trading_day(arr), iso_week(arr)
    assert day == days[0] == days[1] and week == weeks[0] == weeks[1]
    assert days[2] > day and until > ts


# ---------------------------------------------------------------- daily / weekly limits
def test_daily_loss_limit_triggers_and_resets_at_1800_et():
    eng = RiskEngine(loose(), START)
    assert eng.size(et("2024-01-10 10:00"), 3_200)[0] == 1
    eng.on_close(et("2024-01-10 10:30"), -20_000)             # exactly 2% of day-start equity
    assert eng.size(et("2024-01-10 11:00"), 3_200) == (0, "daily_loss_limit")
    assert eng.size(et("2024-01-10 17:59"), 3_200) == (0, "daily_loss_limit")
    q, reason = eng.size(et("2024-01-10 18:00"), 3_200)       # new trading day (labelled 2024-01-11)
    assert (q, reason) == (1, "ok")
    assert eng.trading_day == 20240111 and eng.day_pnl_cents == 0
    assert eng.day_start_equity_cents == START - 20_000


def test_daily_limit_just_below_threshold_still_trades():
    eng = RiskEngine(loose(), START)
    eng.size(T0, 3_200)
    eng.on_close(T0 + 60, -19_999)
    assert eng.size(T0 + 120, 3_200)[0] == 1


def test_daily_reset_is_dst_correct_in_summer_and_on_transition_days():
    for date in ("2024-07-10", "2024-03-11", "2024-11-04"):   # EDT, day after spring-forward, after fall-back
        eng = RiskEngine(loose(), START)
        eng.size(et(f"{date} 10:00"), 3_200)
        eng.on_close(et(f"{date} 10:30"), -25_000)
        assert eng.size(et(f"{date} 17:59:59"), 3_200) == (0, "daily_loss_limit")
        assert eng.size(et(f"{date} 18:00:00"), 3_200)[0] == 1
    # the UTC hour of the roll differs between winter and summer: 23:00Z vs 22:00Z
    assert pd.Timestamp(et("2024-01-10 18:00"), unit="s").hour == 23
    assert pd.Timestamp(et("2024-07-10 18:00"), unit="s").hour == 22


def test_weekly_loss_limit_triggers_and_resets_at_sunday_1800_et():
    eng = RiskEngine(loose(daily_loss_limit_fraction=1.0), START)
    eng.size(et("2024-01-09 10:00"), 3_200)                    # Tuesday
    eng.on_close(et("2024-01-09 10:30"), -25_000)
    eng.size(et("2024-01-11 10:00"), 3_200)                    # Thursday
    eng.on_close(et("2024-01-11 10:30"), -15_000)             # week: -4.0%
    assert eng.size(et("2024-01-12 10:00"), 3_200) == (0, "weekly_loss_limit")      # Friday
    assert eng.size(et("2024-01-14 17:59"), 3_200) == (0, "weekly_loss_limit")      # Sunday before the open
    assert eng.size(et("2024-01-14 18:00"), 3_200)[0] == 1                         # new ISO trading week
    assert eng.week_pnl_cents == 0 and eng.week_start_equity_cents == START - 40_000
    assert eng.iso_week == 202403


def test_weekly_limit_holds_across_daily_resets_and_spring_forward_week():
    eng = RiskEngine(loose(daily_loss_limit_fraction=1.0), START)
    eng.size(et("2024-03-07 10:00"), 3_200)                    # Thursday before the US DST change
    eng.on_close(et("2024-03-07 10:30"), -41_000)
    assert eng.size(et("2024-03-08 10:00"), 3_200) == (0, "weekly_loss_limit")
    assert eng.size(et("2024-03-10 17:59"), 3_200) == (0, "weekly_loss_limit")      # Sunday, now EDT
    assert eng.size(et("2024-03-10 18:00"), 3_200)[0] == 1


# ---------------------------------------------------------------- drawdown halt / kill / pause
def test_drawdown_halt_is_permanent_until_logged_manual_reset():
    sink: list[dict] = []
    eng = RiskEngine(loose(daily_loss_limit_fraction=1.0, weekly_loss_limit_fraction=1.0), START,
                     audit_sink=sink.append)
    eng.size(T0, 3_200)
    eng.on_close(T0 + 60, -100_000)                            # -10% from the high-water mark
    assert eng.status == "halted_drawdown"
    for days in (1, 30, 400):                                   # no automatic reset, ever
        assert eng.size(T0 + days * 86_400, 3_200) == (0, "max_drawdown_halt")
    eng.on_close(T0 + 401 * 86_400, 500_000)                   # even a new equity high does not lift it
    assert eng.size(T0 + 402 * 86_400, 3_200) == (0, "max_drawdown_halt")
    with pytest.raises(ValueError):
        eng.manual_reset(T0 + 403 * 86_400, "", "no operator")
    with pytest.raises(ValueError):
        eng.manual_reset(T0 + 403 * 86_400, "operator", "  ")
    assert eng.manual_reset(T0 + 403 * 86_400, "operator", "reviewed after halt") is True
    assert eng.status == "active" and eng.size(T0 + 404 * 86_400, 3_200)[0] >= 1
    assert eng.manual_resets[0]["operator"] == "operator"
    assert eng.manual_resets[0]["status_before"] == "halted_drawdown"
    assert [e["type"] for e in sink] == ["risk_halt", "risk_manual_reset"]
    assert any(e["kind"] == "manual_reset" for e in eng.events)
    assert eng.max_drawdown_fraction_seen == pytest.approx(0.10)   # history is not erased by the reset


def test_manual_reset_requires_a_working_audit_sink():
    def broken(event):
        raise OSError("audit store unavailable")
    eng = RiskEngine(loose(), START, audit_sink=broken)
    eng.kill("operator pressed the button")
    with pytest.raises(OSError):
        eng.manual_reset(T0, "operator", "try")
    assert eng.status == "killed" and eng.manual_resets == []


def test_high_water_mark_follows_equity_peaks():
    eng = RiskEngine(loose(daily_loss_limit_fraction=1.0, weekly_loss_limit_fraction=1.0), START)
    eng.on_close(T0, 100_000)                                  # new peak $11,000
    assert eng.peak_equity_cents == 1_100_000
    eng.on_close(T0 + 60, -109_999)                            # just under 10% of the NEW peak
    assert eng.status == "active"
    eng.on_close(T0 + 120, -1)
    assert eng.status == "halted_drawdown" and eng.equity_cents == 990_000


def test_consecutive_loss_pause_until_next_trading_day():
    eng = RiskEngine(RiskConfig(min_seconds_between_trades=0, daily_loss_limit_fraction=1.0), START)
    ts = et("2024-01-10 10:00")
    for k in range(4):
        assert eng.size(ts + 600 * k, 3_200)[0] == 1
        eng.on_close(ts + 600 * k + 60, -1_000)
    assert eng.consecutive_losses == 4
    assert eng.size(ts + 3_000, 3_200) == (0, "consecutive_losses_pause")
    assert eng.size(et("2024-01-10 17:59"), 3_200) == (0, "consecutive_losses_pause")
    assert eng.size(et("2024-01-10 18:00"), 3_200)[0] == 1     # next trading day
    assert eng.consecutive_losses == 0


def test_win_resets_consecutive_losses():
    eng = RiskEngine(RiskConfig(min_seconds_between_trades=0, daily_loss_limit_fraction=1.0,
                                max_trades_per_day=20), START)
    for k, pnl in enumerate([-500, -500, -500, 900, -500, -500, -500]):
        eng.size(T0 + 600 * k, 3_200)
        eng.on_close(T0 + 600 * k + 60, pnl)
    assert eng.consecutive_losses == 3
    assert eng.size(T0 + 6_000, 3_200)[0] == 1


def test_max_trades_per_day_and_min_spacing():
    eng = RiskEngine(RiskConfig(max_trades_per_day=2, min_seconds_between_trades=300), START)
    assert eng.size(T0, 3_200)[0] == 1
    assert eng.size(T0 + 299, 3_200) == (0, "min_time_between_trades")
    assert eng.size(T0 + 300, 3_200)[0] == 1
    assert eng.size(T0 + 900, 3_200) == (0, "max_trades_per_day")
    assert eng.size(et("2024-01-10 18:00"), 3_200)[0] == 1     # counter resets with the trading day


def test_kill_switch():
    eng = RiskEngine(RiskConfig(), START)
    eng.kill("data feed inconsistent")
    assert eng.status == "killed" and eng.kill_reason == "data feed inconsistent"
    assert eng.size(T0, 3_200) == (0, "kill_switch")
    assert eng.size(T0 + 10 * 86_400, 3_200) == (0, "kill_switch")
    eng.on_close(T0 + 11 * 86_400, -500)                       # accounting continues while killed
    assert eng.equity_cents == START - 500


# ---------------------------------------------------------------- bankruptcy
def test_bankruptcy_is_permanent_and_cannot_be_reset():
    cfg = loose(daily_loss_limit_fraction=1.0, weekly_loss_limit_fraction=1.0, max_drawdown_fraction=1.0)
    eng = RiskEngine(cfg, START)
    eng.size(T0, 3_200)
    eng.on_close(T0 + 60, -1_200_000)                          # catastrophic gap: equity below zero
    assert eng.status == "bankrupt" and eng.equity_cents == -200_000
    assert eng.size(T0 + 120, 3_200) == (0, "bankrupt")
    assert eng.manual_reset(T0 + 180, "operator", "please") is False
    assert eng.status == "bankrupt" and eng.equity_cents == -200_000
    eng.on_close(T0 + 86_400, 5_000_000)                       # later gains do not resurrect the account
    assert eng.status == "bankrupt" and eng.size(T0 + 2 * 86_400, 3_200) == (0, "bankrupt")


def test_bankrupt_when_equity_cannot_fund_one_contract():
    cfg = loose(daily_loss_limit_fraction=1.0, weekly_loss_limit_fraction=1.0, max_drawdown_fraction=1.0)
    eng = RiskEngine(cfg, START)
    eng.on_close(T0, -(START - 249_999))                       # $2,499.99 left < $2,500 margin
    assert eng.status == "bankrupt"
    ok = RiskEngine(cfg, START)
    ok.on_close(T0, -(START - 250_000))
    assert ok.status == "active"


# ---------------------------------------------------------------- persistence
def _busy_engine() -> RiskEngine:
    eng = RiskEngine(RiskConfig(min_seconds_between_trades=0), START)
    ts = et("2024-01-10 10:00")
    for k, pnl in enumerate([-3_000, 9_000, -3_000, -3_000]):
        eng.size(ts + 600 * k, 3_200)
        eng.on_close(ts + 600 * k + 120, pnl)
    eng.size(ts + 4_000, 99_999)                               # a refusal for the log
    eng.size("bad", 1)
    return eng


def test_save_load_round_trip(tmp_path):
    eng = _busy_engine()
    p = tmp_path / "state" / "risk.json"
    eng.save(p)
    back = RiskEngine.load(p)
    assert back.state(include_events=True) == eng.state(include_events=True)
    assert back.config == eng.config and back.events == eng.events
    t = et("2024-01-10 12:00")
    assert back.size(t, 3_200) == eng.size(t, 3_200)
    t2 = et("2024-01-10 18:00")
    assert back.size(t2, 3_200) == eng.size(t2, 3_200)
    assert back.state() == eng.state()
    assert not list(p.parent.glob("*.tmp"))                    # no temp files left behind


def test_halts_survive_restart(tmp_path):
    cfg = loose(daily_loss_limit_fraction=1.0, weekly_loss_limit_fraction=1.0)
    eng = RiskEngine(cfg, START)
    eng.on_close(T0, -150_000)
    assert eng.status == "halted_drawdown"
    eng.save(tmp_path / "r.json")
    back = RiskEngine.load(tmp_path / "r.json", expected_config=cfg)
    assert back.status == "halted_drawdown" and back.size(T0 + 86_400, 3_200) == (0, "max_drawdown_halt")

    dead = RiskEngine(loose(max_drawdown_fraction=1.0, daily_loss_limit_fraction=1.0,
                            weekly_loss_limit_fraction=1.0), START)
    dead.on_close(T0, -START)
    dead.kill("also killed")
    dead.save(tmp_path / "dead.json")
    back2 = RiskEngine.load(tmp_path / "dead.json")
    assert back2.status == "bankrupt" and back2.equity_cents == 0 and back2.killed


def test_load_fails_closed_on_corruption(tmp_path):
    eng = _busy_engine()
    p = tmp_path / "risk.json"
    eng.save(p)
    doc = json.loads(p.read_text())
    doc["payload"]["state"]["equity_cents"] += 500_000         # someone "repairs" the balance
    p.write_text(json.dumps(doc))
    with pytest.raises(RiskStateError):
        RiskEngine.load(p)
    p.write_text("{not json")
    with pytest.raises(RiskStateError):
        RiskEngine.load(p)
    with pytest.raises(RiskStateError):
        RiskEngine.load(tmp_path / "missing.json")
    eng.save(p)
    with pytest.raises(RiskStateError):
        RiskEngine.load(p, expected_config=RiskConfig(risk_fraction=0.001))


def test_save_is_atomic_when_serialisation_fails(tmp_path):
    eng = _busy_engine()
    p = tmp_path / "risk.json"
    eng.save(p)
    good = p.read_text()
    eng.events.append({"ts": 1, "kind": "x", "reason": "y", "detail": float("nan")})   # not canonical JSON
    with pytest.raises(ValueError):
        eng.save(p)
    assert p.read_text() == good and not list(tmp_path.glob("*.tmp"))


# ---------------------------------------------------------------- integration with the simulator
def test_run_backtest_with_engine_as_risk_gate_on_synthetic_bars():
    bars = make_bars(days=12, seed=7, rth_only=True)            # SYNTHETIC martingale bars
    sigs = []
    for k, d in enumerate(range(30, len(bars) - 300, 37)):      # deterministic alternating probe, no edge implied
        side = 1 if k % 2 == 0 else -1
        sigs.append(Signal(d, side, "probe", int(bars.c[d]) - side * 14))
    cfg = RiskConfig()
    eng = RiskEngine(cfg, START)
    res = run_backtest(bars, sigs, ExecConfig(), MES, risk=eng, start_equity_cents=START)

    assert len(res.trades) > 5
    assert len(res.trades) + len(res.rejections) == len(sigs)
    assert eng.equity_cents == START + res.net_cents             # accounting identity
    assert eng.total_closes == len(res.trades) == eng.total_entries
    refused = [r for r in res.rejections if r.reason == "risk_refused"]
    assert len(refused) == sum(eng.refusal_counts.values())
    assert {r.detail for r in refused} <= set(eng.refusal_counts)
    # replay: every trade respected every limit known at its fill time
    equity, peak = START, START
    per_day: dict[int, int] = {}
    for t in res.trades:
        budget = cfg.risk_budget_cents(equity, peak)
        per_contract = t.plan.net_risk_cents // t.plan.qty + cfg.execution_risk_reserve_cents
        assert 1 <= t.plan.qty <= min(cfg.max_contracts, cfg.margin_cap_contracts(equity))
        assert t.plan.qty * per_contract <= budget
        day = int(trading_day(np.array([t.entry_ts]))[0])
        per_day[day] = per_day.get(day, 0) + 1
        equity += t.net_pnl_cents
        peak = max(peak, equity)
    assert max(per_day.values()) <= cfg.max_trades_per_day
    assert eng.state()["simulation_only"] is True
