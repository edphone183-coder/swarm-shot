"""Independent replay auditor for MES One (SIMULATION ONLY - no broker, no orders, no network).

Purpose
-------
Re-derive every trade outcome from the raw market bars so that a bug in the simulator cannot
hide itself. This module deliberately shares NO code with ``mesone.core.simulator`` or
``mesone.core.bracket`` and must never import them.

To make the arithmetic path genuinely different from the simulator's integer-tick / integer-cent
path, the auditor works with

* prices as exact ``decimal.Decimal`` index POINTS (converted from the float arrays in ``raw``),
* money as exact ``Decimal`` DOLLARS computed as ``points x dollars-per-point x quantity``,
* ratios (minimum reward, planned RR) as exact ``fractions.Fraction``.

Public API
----------
``trade_to_record(trade, inst) -> dict``
``bars_to_raw(bars, inst) -> RawBars``                      (dict of float arrays in index points)
``rules_from_config(cfg, inst, bar_seconds, force_flat=None) -> dict``
``audit_trade(record, raw, rules) -> list[str]``            ([] if consistent)
``audit_trade_warnings(record, raw, rules) -> list[str]``   (heuristics, never proof)
``audit_backtest(trades, bars, cfg, inst, force_flat=None, signals=None, rejections=None) -> dict``
``audit_rejections(rejections, bars, cfg, inst) -> dict``
``replay_signal(sig, qty, raw, rules) -> dict``             (what the rules say should happen)

Every discrepancy message starts with an upper-case CODE followed by ``:`` so callers and tests
can match on the kind of problem.
"""
from __future__ import annotations

import math
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from typing import Any, Iterable, Sequence

import numpy as np

_PRICE_KEYS = ("open", "high", "low", "close")

#: rejection reason codes this module can justify (or refute) from the data alone
VERIFIABLE_REJECTIONS = ("no_data", "expired", "stale_gap", "invalidated_before_entry",
                         "stop_not_protective", "risk_too_small", "risk_too_large", "rr_unreachable")

EXIT_REASONS = ("target", "stop", "stop_gap", "time", "session_flat", "data_end")

_RULE_KEYS = ("entry_delay_bars", "exit_delay_bars", "round_trip_cost_cents", "entry_slippage_ticks",
              "stop_slippage_ticks", "exit_slippage_ticks", "target_fill_through_ticks", "same_bar_policy",
              "min_rr", "min_risk_ticks", "max_risk_ticks", "max_hold_bars", "max_entry_gap_seconds")


# --------------------------------------------------------------------------------------------
# raw data access
# --------------------------------------------------------------------------------------------
class RawBars(dict):
    """``dict`` of numpy arrays ``ts/open/high/low/close`` (prices: FLOAT index points).

    Behaves exactly like a plain dict; additionally caches exact ``Decimal`` columns so that
    auditing many trades against the same data converts each price only once.
    """

    def exact(self, key: str) -> list[Decimal]:
        cache: dict[str, list[Decimal]] = self.__dict__.setdefault("_exact", {})
        if key not in cache:
            arr = np.asarray(self[key], dtype=np.float64)
            if not np.all(np.isfinite(arr)):
                raise ValueError(f"raw[{key!r}] contains non-finite prices")
            cache[key] = [Decimal(repr(v)) for v in arr.tolist()]
        return cache[key]


class _Px:
    """Exact (Decimal, index points) accessor over a raw bar dict."""

    def __init__(self, raw: dict) -> None:
        for k in ("ts",) + _PRICE_KEYS:
            if k not in raw:
                raise KeyError(f"raw bar dict is missing {k!r}")
        self.raw = raw
        self.ts = raw["ts"]
        self.n = len(self.ts)
        for k in _PRICE_KEYS:
            if len(raw[k]) != self.n:
                raise ValueError(f"raw[{k!r}] length differs from raw['ts']")
        self._cols = {k: raw.exact(k) for k in _PRICE_KEYS} if isinstance(raw, RawBars) else None
        self._cache: dict[tuple[str, int], Decimal] = {}

    def _get(self, k: str, i: int) -> Decimal:
        if self._cols is not None:
            return self._cols[k][i]
        key = (k, i)
        v = self._cache.get(key)
        if v is None:
            v = Decimal(repr(float(self.raw[k][i])))
            if not v.is_finite():
                raise ValueError(f"raw[{k!r}][{i}] is not finite")
            self._cache[key] = v
        return v

    def o(self, i: int) -> Decimal:
        return self._get("open", i)

    def h(self, i: int) -> Decimal:
        return self._get("high", i)

    def l(self, i: int) -> Decimal:  # noqa: E743
        return self._get("low", i)

    def c(self, i: int) -> Decimal:
        return self._get("close", i)

    def t(self, i: int) -> int:
        return int(self.ts[i])


class _Rules:
    """Parsed, exact view of the plain ``rules`` dict."""

    def __init__(self, rules: dict) -> None:
        missing = [k for k in _RULE_KEYS + ("tick_size", "tick_value_cents", "bar_seconds") if k not in rules]
        if missing:
            raise KeyError(f"rules dict is missing {missing}")
        self.T = Decimal(str(rules["tick_size"]))                      # index points per tick
        self.V = Decimal(int(rules["tick_value_cents"])) / Decimal(100)  # dollars per tick per contract
        if self.T <= 0 or self.V <= 0:
            raise ValueError("tick_size and tick_value_cents must be positive")
        self.M = self.V / self.T                                       # dollars per index point
        if self.M * self.T != self.V:
            raise ValueError("tick specification does not give an exact dollars-per-point multiplier")
        self.cost = Decimal(int(rules["round_trip_cost_cents"])) / Decimal(100)   # dollars per contract
        self.bar_seconds = int(rules["bar_seconds"])
        self.entry_delay = int(rules["entry_delay_bars"])
        self.exit_delay = int(rules["exit_delay_bars"])
        self.eslip = int(rules["entry_slippage_ticks"])
        self.sslip = int(rules["stop_slippage_ticks"])
        self.xslip = int(rules["exit_slippage_ticks"])
        self.through = int(rules["target_fill_through_ticks"])
        self.policy = str(rules["same_bar_policy"])
        if self.policy not in ("stop_first", "target_first"):
            raise ValueError("same_bar_policy must be 'stop_first' or 'target_first'")
        # two defensible exact readings of a float ``min_rr``: the decimal the user typed (primary) and
        # the exact binary value of the double; they coincide for 3.0, 2.5 ... and differ for 1.1, 2.7 ...
        self.min_rr = Fraction(Decimal(str(rules["min_rr"])))
        self.min_rr_binary = Fraction(float(rules["min_rr"]))
        self.min_risk = int(rules["min_risk_ticks"])
        self.max_risk = int(rules["max_risk_ticks"])
        self.max_hold = int(rules["max_hold_bars"])
        self.max_gap = int(rules["max_entry_gap_seconds"])
        ff = rules.get("force_flat")
        self.ff = None if ff is None else np.asarray(ff, dtype=bool)
        ce = rules.get("can_enter")
        self.can_enter = None if ce is None else np.asarray(ce, dtype=bool)
        self.lookback = int(rules.get("lookahead_lookback_bars", 500))


# --------------------------------------------------------------------------------------------
# conversions (public helpers)
# --------------------------------------------------------------------------------------------
def _plain(x: Any) -> Any:
    """numpy scalar -> plain python scalar; everything else unchanged (never rounds)."""
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.floating):
        return float(x)
    return x


def _points(ticks: Any, tick: Decimal) -> float | None:
    if ticks is None:
        return None
    return float(Decimal(str(_plain(ticks))) * tick)


def signal_to_dict(signal: Any, inst: Any) -> dict:
    """Plain-value view of a ``Signal`` (prices both as ticks and as float index points)."""
    tick = Decimal(str(inst.tick_size))
    hint = getattr(signal, "target_hint_ticks", None)
    cap = getattr(signal, "max_reward_ticks", None)
    return {
        "strategy": str(signal.strategy),
        "decision_idx": _plain(signal.decision_idx),
        "side": _plain(signal.side),
        "signal_stop_ticks": _plain(signal.stop_ticks),
        "signal_stop": _points(signal.stop_ticks, tick),
        "target_hint_ticks": None if hint is None else _plain(hint),
        "target_hint": _points(hint, tick),
        "max_reward_ticks": None if cap is None else _plain(cap),
        "expiry_bars": _plain(signal.expiry_bars),
    }


def trade_to_record(trade: Any, inst: Any) -> dict:
    """Flatten a ``Trade`` into plain ints / floats / strings (``None`` for absent optionals).

    Nothing is rounded or coerced: a fractional quantity or a non-integer cent amount in the
    trade survives into the record so that ``audit_trade`` can flag it.
    """
    tick = Decimal(str(inst.tick_size))
    p = trade.plan
    rec = signal_to_dict(trade.signal, inst)
    rec.update({
        "tick_size": str(tick),
        "tick_value_cents": int(inst.tick_value_cents),
        "plan_side": _plain(p.side),
        "entry_ticks": _plain(p.entry_ticks), "entry": _points(p.entry_ticks, tick),
        "stop_ticks": _plain(p.stop_ticks), "stop": _points(p.stop_ticks, tick),
        "target_ticks": _plain(p.target_ticks), "target": _points(p.target_ticks, tick),
        "risk_ticks": _plain(p.risk_ticks),
        "reward_ticks": _plain(p.reward_ticks),
        "qty": _plain(p.qty),
        "gross_risk_cents": _plain(p.gross_risk_cents),
        "gross_reward_cents": _plain(p.gross_reward_cents),
        "net_risk_cents": _plain(p.net_risk_cents),
        "net_reward_cents": _plain(p.net_reward_cents),
        "planned_rr": float(p.planned_rr),
        "fill_idx": _plain(trade.fill_idx),
        "exit_idx": _plain(trade.exit_idx),
        "entry_ts": _plain(trade.entry_ts),
        "exit_ts": _plain(trade.exit_ts),
        "exit_ticks": _plain(trade.exit_ticks), "exit": _points(trade.exit_ticks, tick),
        "exit_reason": str(trade.exit_reason),
        "ambiguous_same_bar": bool(trade.ambiguous_same_bar),
        "pnl_ticks": _plain(trade.pnl_ticks),
        "gross_pnl_cents": _plain(trade.gross_pnl_cents),
        "cost_cents": _plain(trade.cost_cents),
        "net_pnl_cents": _plain(trade.net_pnl_cents),
        "mfe_ticks": _plain(trade.mfe_ticks),
        "mae_ticks": _plain(trade.mae_ticks),
        "bars_held": _plain(trade.bars_held),
        "marks_cents": [_plain(m) for m in np.asarray(trade.marks_cents).tolist()],
    })
    return rec


def bars_to_raw(bars: Any, inst: Any) -> RawBars:
    """``Bars`` (integer ticks) -> ``RawBars`` of FLOAT index points (plus int64 ``ts``)."""
    tick = Decimal(str(inst.tick_size))
    exp = tick.as_tuple().exponent
    nd = -exp if isinstance(exp, int) and exp < 0 else 0
    f = float(tick)
    out = RawBars()
    out["ts"] = np.asarray(bars.ts, dtype=np.int64)
    for key, arr in (("open", bars.o), ("high", bars.h), ("low", bars.l), ("close", bars.c)):
        out[key] = np.round(np.asarray(arr, dtype=np.float64) * f, nd)
    return out


def rules_from_config(cfg: Any, inst: Any, bar_seconds: int, force_flat: Any = None,
                      can_enter: Any = None) -> dict:
    """Plain dict of the ``ExecConfig`` values + instrument tick spec + optional per-bar session
    flags (``force_flat``: position must be flattened; ``can_enter``: entries permitted)."""
    rules: dict[str, Any] = {k: getattr(cfg, k) for k in _RULE_KEYS}
    rules["tick_size"] = str(inst.tick_size)
    rules["tick_value_cents"] = int(inst.tick_value_cents)
    rules["bar_seconds"] = int(bar_seconds)
    if force_flat is not None:
        rules["force_flat"] = np.asarray(force_flat, dtype=bool)
    if can_enter is not None:
        rules["can_enter"] = np.asarray(can_enter, dtype=bool)
    return rules


# --------------------------------------------------------------------------------------------
# the rules, re-derived from the written specification
# --------------------------------------------------------------------------------------------
def _is_whole(q: Decimal) -> bool:
    return q == q.to_integral_value()


def _entry_and_bracket(sig: dict, px: _Px, R: _Rules,
                       min_rr: Fraction | None = None) -> tuple[list[tuple[str, str]], dict]:
    """Evaluate every entry / bracket requirement.

    Returns ``(violations, ctx)`` where ``violations`` is the ordered list of ``(reason_code,
    detail)`` for each requirement that fails (empty => the signal must become a trade) and
    ``ctx`` holds whatever could be derived (fill bar, entry, risk, reward, target ...).
    """
    v: list[tuple[str, str]] = []
    ctx: dict[str, Any] = {}
    d, side = sig["decision_idx"], sig["side"]
    stop: Decimal = sig["stop"]
    T = R.T
    f = d + 1 + R.entry_delay
    ctx["fill_idx"] = f
    if R.entry_delay > sig["expiry"]:
        v.append(("expired", f"entry_delay_bars {R.entry_delay} > expiry_bars {sig['expiry']}"))
    if d >= px.n or f >= px.n:
        v.append(("no_data", f"fill bar {f} does not exist (series has {px.n} bars)"))
        return v, ctx
    gap = px.t(f) - (px.t(d) + R.bar_seconds * (1 + R.entry_delay))
    ctx["gap_seconds"] = gap
    if gap > R.max_gap:
        v.append(("stale_gap", f"fill bar opens {gap}s later than intended (max {R.max_gap}s)"))
    if R.can_enter is not None and not bool(R.can_enter[f]):
        v.append(("session_closed", f"entries are not permitted on fill bar {f}"))
    elif R.ff is not None and bool(np.any(R.ff[d + 1:f + 1])):
        v.append(("session_closed", f"a force-flat bar lies between the decision and the fill (bars {d + 1}..{f})"))
    for j in range(d + 1, f):
        if (side > 0 and px.l(j) <= stop) or (side < 0 and px.h(j) >= stop):
            v.append(("invalidated_before_entry", f"bar {j} traded at/through the stop {stop} before the fill"))
            break
    entry = px.o(f) + side * R.eslip * T
    ctx["entry"] = entry
    risk_pts = side * (entry - stop)
    if risk_pts <= 0:
        v.append(("stop_not_protective", f"entry {entry} vs stop {stop} for side {side:+d}"))
        return v, ctx
    risk_q = risk_pts / T
    if not _is_whole(risk_q):
        v.append(("off_grid", f"risk {risk_pts} points is not a whole number of ticks"))
        return v, ctx
    risk_ticks = int(risk_q)
    ctx["risk_ticks"] = risk_ticks
    if risk_ticks < R.min_risk:
        v.append(("risk_too_small", f"risk {risk_ticks} ticks < min {R.min_risk}"))
    if risk_ticks > R.max_risk:
        v.append(("risk_too_large", f"risk {risk_ticks} ticks > max {R.max_risk}"))
    # per-contract NET risk in dollars: points x $/point + stop slippage + round-trip cost
    net_risk = (risk_pts + R.sslip * T) * R.M + R.cost
    # smallest whole number of ticks r with  r*V - cost >= min_rr * net_risk
    need = ((R.min_rr if min_rr is None else min_rr) * Fraction(net_risk) + Fraction(R.cost)) / Fraction(R.V)
    r_min = max(int(math.ceil(need)), 1)
    reward_ticks = r_min
    hint = sig.get("hint")
    if hint is not None:
        hint_q = side * (hint - entry) / T
        if hint_q > r_min:
            if not _is_whole(hint_q):
                v.append(("off_grid", f"target hint {hint} is not on the tick grid relative to the entry"))
                return v, ctx
            reward_ticks = int(hint_q)
    cap = sig.get("cap")
    if cap is not None and reward_ticks > cap:
        v.append(("rr_unreachable", f"needs {reward_ticks} reward ticks > cap {cap}"))
    net_reward = reward_ticks * R.V - R.cost
    ctx.update({
        "min_reward_ticks": r_min,
        "reward_ticks": reward_ticks,
        "target": entry + side * reward_ticks * T,
        "gross_risk": risk_pts * R.M,
        "gross_reward": reward_ticks * R.V,
        "net_risk": net_risk,
        "net_reward": net_reward,
        "planned_rr": Fraction(net_reward) / Fraction(net_risk),
    })
    return v, ctx


def _walk(side: int, f: int, entry: Decimal, stop: Decimal, target: Decimal, qty: Decimal,
          px: _Px, R: _Rules) -> dict:
    """Walk the bars from the fill bar and return the FIRST exit event allowed by the rules."""
    T = R.T
    n = px.n
    through_px = target + side * R.through * T
    cost_total = R.cost * qty
    scale = R.M * qty
    sched: tuple[int, str] | None = None
    marks: list[Decimal] = []
    fav_pre: Decimal | None = None      # excursions over bars that closed with the position open
    adv_pre: Decimal | None = None

    def done(j: int, price: Decimal, reason: str, amb: bool, bar_fav: Decimal | None,
             bar_adv: Decimal | None) -> dict:
        cands_f = [x for x in (fav_pre, bar_fav, side * (price - entry)) if x is not None]
        cands_a = [x for x in (adv_pre, bar_adv, side * (entry - price)) if x is not None]
        return {"exit_idx": j, "exit": price, "reason": reason, "ambiguous": amb, "marks": marks,
                "fav_pre": fav_pre, "adv_pre": adv_pre,
                "fav_allow": max(cands_f), "adv_allow": max(cands_a)}

    for j in range(f, n):
        o = px.o(j)
        hi, lo = px.h(j), px.l(j)
        fav = (hi - entry) if side > 0 else (entry - lo)
        adv = (entry - lo) if side > 0 else (hi - entry)
        if j > f:
            # (1) discretionary exits: schedule once, execute at the OPEN of the scheduled bar
            if sched is None:
                if R.ff is not None and bool(R.ff[j]):
                    sched = (j + R.exit_delay, "session_flat")
                elif j - f >= R.max_hold:
                    sched = (j + R.exit_delay, "time")
            if sched is not None and j >= sched[0]:
                return done(j, o - side * R.xslip * T, sched[1], False, fav, adv)
            # (2) gap through the stop at the open
            if side * (o - stop) <= 0:
                return done(j, o - side * R.sslip * T, "stop_gap", False, fav, adv)
        # (3) intrabar stop / target
        if side > 0:
            stop_hit = lo <= stop
            tgt_hit = hi >= through_px
        else:
            stop_hit = hi >= stop
            tgt_hit = lo <= through_px
        if stop_hit or tgt_hit:
            amb = stop_hit and tgt_hit
            if stop_hit and (not tgt_hit or R.policy == "stop_first"):
                return done(j, stop - side * R.sslip * T, "stop", amb, fav, adv)
            return done(j, target, "target", amb, fav, adv)
        # (4) bar closes with the position open
        marks.append(side * (px.c(j) - entry) * scale - cost_total)
        fav_pre = fav if fav_pre is None else max(fav_pre, fav)
        adv_pre = adv if adv_pre is None else max(adv_pre, adv)
    # data ended while open: flat at the last close; marks cover bars strictly before the exit bar
    last = n - 1
    marks = marks[:-1]
    return done(last, px.c(last), "data_end", False, None, None)


def _sig_from_record(rec: dict) -> dict:
    hint = rec.get("target_hint")
    cap = rec.get("max_reward_ticks")
    return {
        "decision_idx": int(rec["decision_idx"]),
        "side": int(rec["side"]),
        "stop": Decimal(repr(float(rec["signal_stop"]))),
        "hint": None if hint is None else Decimal(repr(float(hint))),
        "cap": None if cap is None else int(cap),
        "expiry": int(rec["expiry_bars"]),
    }


def replay_signal(sig: dict, qty: Any, raw: dict, rules: dict) -> dict:
    """What the written rules say must happen to a signal (independent of any simulator).

    ``sig`` uses the record field names (``decision_idx, side, signal_stop, target_hint,
    max_reward_ticks, expiry_bars``; prices in float index points). Returns either
    ``{"status": "rejected", "reasons": [...]}`` or ``{"status": "trade", ...}`` with prices
    in float index points and money in integer cents.
    """
    R = _Rules(rules)
    px = _Px(raw)
    s = _sig_from_record(sig)
    viol, ctx = _entry_and_bracket(s, px, R)
    if viol:
        return {"status": "rejected", "reasons": [c for c, _ in viol], "details": [m for _, m in viol]}
    q = Decimal(str(qty))
    w = _walk(s["side"], ctx["fill_idx"], ctx["entry"], s["stop"], ctx["target"], q, px, R)
    gross = s["side"] * (w["exit"] - ctx["entry"]) * R.M * q
    return {
        "status": "trade", "fill_idx": ctx["fill_idx"], "entry": float(ctx["entry"]),
        "stop": float(s["stop"]), "target": float(ctx["target"]),
        "risk_ticks": ctx["risk_ticks"], "reward_ticks": ctx["reward_ticks"],
        "exit_idx": w["exit_idx"], "exit": float(w["exit"]), "exit_reason": w["reason"],
        "ambiguous_same_bar": w["ambiguous"],
        "gross_pnl_cents": int(gross * 100), "cost_cents": int(R.cost * q * 100),
        "net_pnl_cents": int((gross - R.cost * q) * 100),
        "marks_cents": [int(m * 100) for m in w["marks"]],
    }


# --------------------------------------------------------------------------------------------
# record auditing
# --------------------------------------------------------------------------------------------
_REQUIRED = ("decision_idx", "side", "signal_stop_ticks", "signal_stop", "expiry_bars",
             "entry_ticks", "entry", "stop_ticks", "stop", "target_ticks", "target",
             "risk_ticks", "reward_ticks", "qty", "gross_risk_cents", "gross_reward_cents",
             "net_risk_cents", "net_reward_cents", "planned_rr", "fill_idx", "exit_idx",
             "entry_ts", "exit_ts", "exit_ticks", "exit", "exit_reason", "ambiguous_same_bar",
             "pnl_ticks", "gross_pnl_cents", "cost_cents", "net_pnl_cents", "mfe_ticks", "mae_ticks",
             "bars_held", "marks_cents")

_INT_FIELDS = ("decision_idx", "side", "signal_stop_ticks", "expiry_bars", "entry_ticks", "stop_ticks",
               "target_ticks", "risk_ticks", "reward_ticks", "gross_risk_cents", "gross_reward_cents",
               "net_risk_cents", "net_reward_cents", "fill_idx", "exit_idx", "entry_ts", "exit_ts",
               "exit_ticks", "pnl_ticks", "gross_pnl_cents", "cost_cents", "net_pnl_cents", "mfe_ticks",
               "mae_ticks", "bars_held")


def _whole_number(x: Any) -> bool:
    if isinstance(x, (bool, np.bool_)):
        return False
    if isinstance(x, (int, np.integer)):
        return True
    return isinstance(x, (float, np.floating)) and math.isfinite(x) and float(x).is_integer()


def _fmt(x: Any) -> str:
    if isinstance(x, Decimal):
        return format(x.normalize(), "f") if x == x.to_integral_value() else format(x, "f")
    return repr(x)


def _audit_record(rec: dict, px: _Px, R: _Rules) -> list[str]:
    out: list[str] = []
    missing = [k for k in _REQUIRED if k not in rec]
    if missing:
        return [f"RECORD: missing fields {missing}"]
    bad_types = [k for k in _INT_FIELDS if not _whole_number(rec[k])]
    if bad_types:
        out.append(f"TYPE: fields must be whole numbers: " + ", ".join(f"{k}={rec[k]!r}" for k in bad_types))
        fatal = [k for k in bad_types if k in ("decision_idx", "side", "fill_idx", "exit_idx", "expiry_bars",
                                                "signal_stop_ticks")]
        if fatal:
            return out
    side = int(rec["side"])
    if side not in (1, -1):
        return out + [f"SIDE: side must be +1 or -1, got {rec['side']!r}"]
    if "plan_side" in rec and rec["plan_side"] != side:
        out.append(f"SIDE: plan side {rec['plan_side']!r} differs from the signal side {side:+d}")
    d = int(rec["decision_idx"])
    if d < 0:
        return out + [f"RECORD: negative decision_idx {d}"]
    T = R.T

    def where() -> str:
        return f"(decision_idx={d}, side={side:+d})"

    # ---- quantity: whole contracts only -----------------------------------------------------
    qty_raw = rec["qty"]
    qty_ok = _whole_number(qty_raw) and qty_raw >= 1
    if not qty_ok:
        out.append(f"QTY: quantity must be a whole number of contracts >= 1, got {qty_raw!r} {where()}")
    try:
        qty = Decimal(str(_plain(qty_raw)))
        if not qty.is_finite() or qty <= 0:
            raise ValueError
    except Exception:
        return out + [f"QTY: cannot continue the audit with quantity {qty_raw!r}"]

    # ---- the two price representations in the record must agree --------------------------------
    for pts_key, tick_key in (("entry", "entry_ticks"), ("stop", "stop_ticks"), ("target", "target_ticks"),
                              ("exit", "exit_ticks"), ("signal_stop", "signal_stop_ticks"),
                              ("target_hint", "target_hint_ticks")):
        pv, tv = rec.get(pts_key), rec.get(tick_key)
        if pv is None and tv is None:
            continue
        if pv is None or tv is None or Decimal(repr(float(pv))) != Decimal(str(_plain(tv))) * T:
            out.append(f"PRICE_REPR: {pts_key}={pv!r} points disagrees with {tick_key}={tv!r} ticks {where()}")
    r_entry = Decimal(repr(float(rec["entry"])))
    r_stop = Decimal(repr(float(rec["stop"])))
    r_target = Decimal(repr(float(rec["target"])))
    r_exit = Decimal(repr(float(rec["exit"])))

    sig = _sig_from_record(rec)
    if r_stop != sig["stop"]:
        out.append(f"STOP_MOVED: plan stop {_fmt(r_stop)} differs from the signal's stop {_fmt(sig['stop'])} "
                   f"(a stop may not change after the decision) {where()}")

    # ---- entry legitimacy ---------------------------------------------------------------------
    viol, ctx = _entry_and_bracket(sig, px, R)
    if R.min_rr_binary != R.min_rr and ctx.get("reward_ticks") != rec["reward_ticks"]:
        # min_rr is not exactly representable in binary: accept the bracket of either exact reading
        viol_b, ctx_b = _entry_and_bracket(sig, px, R, R.min_rr_binary)
        if ctx_b.get("reward_ticks") == rec["reward_ticks"]:
            viol, ctx = viol_b, ctx_b
    f = ctx["fill_idx"]
    if int(rec["fill_idx"]) != f:
        out.append(f"FILL_BAR: recorded fill_idx {rec['fill_idx']} but the only legitimate fill bar is "
                   f"{f} = decision_idx + 1 + entry_delay_bars {where()}")
    for code, detail in viol:
        out.append(f"SHOULD_BE_REJECTED[{code}]: {detail} {where()}")
    if "entry" not in ctx:
        return out
    if r_entry != ctx["entry"]:
        out.append(f"FILL_PRICE: recorded entry {_fmt(r_entry)} but open of bar {f} with slippage is "
                   f"{_fmt(ctx['entry'])} {where()}")
    if int(rec["entry_ts"]) != px.t(f):
        out.append(f"FILL_TS: recorded entry_ts {rec['entry_ts']} but bar {f} opens at {px.t(f)} {where()}")
    if "target" not in ctx:
        return out

    # ---- bracket --------------------------------------------------------------------------------
    def cmp_int(code: str, name: str, expected: int) -> None:
        if rec[name] != expected:
            out.append(f"{code}: recorded {name} {rec[name]!r}, re-derived {expected} {where()}")

    def cmp_money(code: str, name: str, dollars: Decimal) -> None:
        got = rec[name]
        if not _whole_number(got) or Decimal(int(got)) != dollars * 100:
            out.append(f"{code}: recorded {name} {got!r} cents, re-derived {_fmt(dollars * 100)} cents {where()}")

    cmp_int("RISK", "risk_ticks", ctx["risk_ticks"])
    cmp_int("REWARD", "reward_ticks", ctx["reward_ticks"])
    if r_target != ctx["target"]:
        out.append(f"TARGET: recorded target {_fmt(r_target)}, re-derived {_fmt(ctx['target'])} "
                   f"(min reward {ctx['min_reward_ticks']} ticks) {where()}")
    cmp_money("RISK", "gross_risk_cents", ctx["gross_risk"] * qty)
    cmp_money("REWARD", "gross_reward_cents", ctx["gross_reward"] * qty)
    cmp_money("RISK", "net_risk_cents", ctx["net_risk"] * qty)
    cmp_money("REWARD", "net_reward_cents", ctx["net_reward"] * qty)
    rr = float(rec["planned_rr"])
    rr_exp = float(ctx["planned_rr"])
    if not math.isfinite(rr) or abs(rr - rr_exp) > 1e-9 * max(1.0, abs(rr_exp)):
        out.append(f"RR: recorded planned_rr {rr!r}, re-derived {rr_exp!r} {where()}")
    if ctx["planned_rr"] < R.min_rr:
        out.append(f"RR_BELOW_MIN: re-derived planned RR {rr_exp:.6f} < min_rr {float(R.min_rr)} {where()}")
    if _whole_number(rec["net_risk_cents"]) and _whole_number(rec["net_reward_cents"]) and rec["net_risk_cents"] > 0:
        if Fraction(int(rec["net_reward_cents"]), int(rec["net_risk_cents"])) < R.min_rr:
            out.append(f"RR_BELOW_MIN: recorded net reward/risk "
                       f"{rec['net_reward_cents']}/{rec['net_risk_cents']} < min_rr {float(R.min_rr)} {where()}")

    # ---- walk the bars to the first exit ---------------------------------------------------------
    w = _walk(side, f, ctx["entry"], sig["stop"], ctx["target"], qty, px, R)
    x = w["exit_idx"]
    exit_ok = True
    if int(rec["exit_idx"]) != x:
        exit_ok = False
        out.append(f"EXIT_BAR: recorded exit_idx {rec['exit_idx']}, replay exits on bar {x} "
                   f"({w['reason']} at {_fmt(w['exit'])}) {where()}")
    if rec["exit_reason"] != w["reason"]:
        exit_ok = False
        out.append(f"EXIT_REASON: recorded {rec['exit_reason']!r}, replay gives {w['reason']!r} on bar {x} {where()}")
    if r_exit != w["exit"]:
        exit_ok = False
        out.append(f"EXIT_PRICE: recorded exit {_fmt(r_exit)}, replay gives {_fmt(w['exit'])} "
                   f"({w['reason']} on bar {x}) {where()}")
    if 0 <= int(rec["exit_idx"]) < px.n:
        if int(rec["exit_ts"]) != px.t(int(rec["exit_idx"])):
            out.append(f"EXIT_TS: recorded exit_ts {rec['exit_ts']} but bar {rec['exit_idx']} opens at "
                       f"{px.t(int(rec['exit_idx']))} {where()}")
    else:
        out.append(f"EXIT_BAR: recorded exit_idx {rec['exit_idx']} is outside the data {where()}")
    if bool(rec["ambiguous_same_bar"]) != w["ambiguous"]:
        out.append(f"AMBIGUOUS: recorded ambiguous_same_bar {rec['ambiguous_same_bar']!r}, replay gives "
                   f"{w['ambiguous']} on bar {x} {where()}")
    if rec["exit_reason"] not in EXIT_REASONS:
        out.append(f"EXIT_REASON: unknown exit reason {rec['exit_reason']!r} {where()}")

    # ---- accounting (always against the replayed exit; also internal consistency) ---------------
    pnl_pts = side * (w["exit"] - ctx["entry"])
    pnl_q = pnl_pts / T
    gross = pnl_pts * R.M * qty
    cost = R.cost * qty
    if Decimal(str(_plain(rec["pnl_ticks"]))) != pnl_q:
        out.append(f"PNL: recorded pnl_ticks {rec['pnl_ticks']!r}, re-derived {_fmt(pnl_q)} {where()}")
    cmp_money("PNL", "gross_pnl_cents", gross)
    cmp_money("COST", "cost_cents", cost)
    cmp_money("PNL", "net_pnl_cents", gross - cost)
    if all(_whole_number(rec[k]) for k in ("gross_pnl_cents", "cost_cents", "net_pnl_cents")):
        if int(rec["net_pnl_cents"]) != int(rec["gross_pnl_cents"]) - int(rec["cost_cents"]):
            out.append(f"PNL: recorded net {rec['net_pnl_cents']} != gross {rec['gross_pnl_cents']} - cost "
                       f"{rec['cost_cents']} {where()}")
    # the record's own entry/exit must also reproduce its own gross P&L
    own = side * (r_exit - r_entry) * R.M * qty
    if _whole_number(rec["gross_pnl_cents"]) and Decimal(int(rec["gross_pnl_cents"])) != own * 100 and exit_ok:
        out.append(f"PNL: recorded gross {rec['gross_pnl_cents']} cents is not side x (exit - entry) x "
                   f"multiplier x qty = {_fmt(own * 100)} cents {where()}")
    if rec["bars_held"] != int(rec["exit_idx"]) - int(rec["fill_idx"]):
        out.append(f"BARS_HELD: recorded {rec['bars_held']} != exit_idx - fill_idx "
                   f"{int(rec['exit_idx']) - int(rec['fill_idx'])} {where()}")
    if rec["bars_held"] != x - f:
        if exit_ok and int(rec["fill_idx"]) == f:
            out.append(f"BARS_HELD: recorded {rec['bars_held']}, replay {x - f} {where()}")

    # ---- marks -----------------------------------------------------------------------------------
    marks = list(rec["marks_cents"])
    if len(marks) != len(w["marks"]):
        out.append(f"MARKS: recorded {len(marks)} marks, replay has {len(w['marks'])} bars closed with the "
                   f"position open {where()}")
    else:
        for k, (got, exp) in enumerate(zip(marks, w["marks"])):
            if not _whole_number(got) or Decimal(int(got)) != exp * 100:
                out.append(f"MARKS: mark {k} (bar {f + k}) recorded {got!r} cents, re-derived "
                           f"{_fmt(exp * 100)} cents {where()}")
                break

    # ---- excursion bounds ----------------------------------------------------------------------
    if exit_ok and _whole_number(rec["mfe_ticks"]) and _whole_number(rec["mae_ticks"]):
        mfe, mae = int(rec["mfe_ticks"]), int(rec["mae_ticks"])
        fav_allow = max(w["fav_allow"] / T, Decimal(0))
        adv_allow = max(w["adv_allow"] / T, Decimal(0))
        if mfe > fav_allow:
            out.append(f"MFE: recorded mfe_ticks {mfe} exceeds what the bars allow ({_fmt(fav_allow)}) {where()}")
        if mae > adv_allow:
            out.append(f"MAE: recorded mae_ticks {mae} exceeds what the bars allow ({_fmt(adv_allow)}) {where()}")
        if w["fav_pre"] is not None and mfe < w["fav_pre"] / T:
            out.append(f"MFE_LOW: recorded mfe_ticks {mfe} is below the excursion already seen on bars that "
                       f"closed with the position open ({_fmt(w['fav_pre'] / T)}) {where()}")
        if w["adv_pre"] is not None and mae < w["adv_pre"] / T:
            out.append(f"MAE_LOW: recorded mae_ticks {mae} is below the excursion already seen on bars that "
                       f"closed with the position open ({_fmt(w['adv_pre'] / T)}) {where()}")
        if mae < -pnl_q:
            out.append(f"MAE_BELOW_REALISED_LOSS: recorded mae_ticks {mae} is smaller than the loss actually "
                       f"realised at the {w['reason']} exit ({_fmt(-pnl_q)} ticks) {where()}")
        if mfe < pnl_q:
            out.append(f"MFE_BELOW_REALISED_GAIN: recorded mfe_ticks {mfe} is smaller than the gain actually "
                       f"realised at the {w['reason']} exit ({_fmt(pnl_q)} ticks) {where()}")
        if w["reason"] == "target" and mfe < ctx["reward_ticks"]:
            out.append(f"MFE_LOW: recorded mfe_ticks {mfe} is smaller than the reward realised at the target "
                       f"({ctx['reward_ticks']} ticks) {where()}")
    return out


def _lookahead_warnings(rec: dict, raw: dict, R: _Rules) -> list[str]:
    """Heuristic only: a stop / hint equal to an O/H/L/C print that occurs after the decision bar
    while the price never traded inside any bar's range during the look-back window before it."""
    out: list[str] = []
    try:
        d = int(rec["decision_idx"])
        x = int(rec["exit_idx"])
    except Exception:
        return out
    n = len(raw["ts"])
    if not (0 <= d < n):
        return out
    hi_end = min(max(x, d), n - 1)
    a = max(0, d + 1 - R.lookback)
    lo_pre = np.asarray(raw["low"][a:d + 1], dtype=np.float64)
    hi_pre = np.asarray(raw["high"][a:d + 1], dtype=np.float64)
    for name in ("signal_stop", "target_hint"):
        p = rec.get(name)
        if p is None:
            continue
        p = float(p)
        seen_before = bool(np.any((lo_pre <= p) & (hi_pre >= p)))
        if seen_before:
            continue
        for key in _PRICE_KEYS:
            post = np.asarray(raw[key][d + 1:hi_end + 1], dtype=np.float64)
            hits = np.nonzero(post == p)[0]
            if len(hits):
                out.append(f"LOOKAHEAD_SUSPECT: {name} {p!r} equals the {key} of bar {d + 1 + int(hits[0])} "
                           f"(after decision bar {d}) and never traded in the {d + 1 - a} bars up to the "
                           f"decision - heuristic, not proof")
                break
    return out


def _check_flags(R: _Rules, px: _Px) -> None:
    if R.ff is not None and len(R.ff) != px.n:
        raise ValueError("force_flat length differs from the number of bars")
    if R.can_enter is not None and len(R.can_enter) != px.n:
        raise ValueError("can_enter length differs from the number of bars")


def audit_trade(record: dict, raw: dict, rules: dict) -> list[str]:
    """Re-derive one trade from the raw bars. Returns ``[]`` if the record is consistent with the
    data and the rules, otherwise a list of discrepancy messages (each starts with ``CODE:``).

    ``raw``: dict of numpy arrays ``ts`` (epoch seconds of bar open) and ``open/high/low/close``
    in FLOAT index points. ``rules``: plain dict from ``rules_from_config`` (ExecConfig values,
    ``tick_size``, ``tick_value_cents``, ``bar_seconds``, optional ``force_flat`` array).
    Heuristic warnings are NOT included unless ``rules["include_warnings"]`` is true (they are
    then prefixed with ``WARNING: ``); use ``audit_trade_warnings`` to get them separately.
    """
    R = _Rules(rules)
    px = _Px(raw)
    _check_flags(R, px)
    out = _audit_record(record, px, R)
    if rules.get("include_warnings"):
        out += ["WARNING: " + w for w in _lookahead_warnings(record, raw, R)]
    return out


def audit_trade_warnings(record: dict, raw: dict, rules: dict) -> list[str]:
    """Heuristic look-ahead warnings for one trade record (never proof of anything)."""
    return _lookahead_warnings(record, raw, _Rules(rules))


# --------------------------------------------------------------------------------------------
# whole-backtest audits
# --------------------------------------------------------------------------------------------
def _data_issues(raw: dict, R: _Rules) -> list[str]:
    out: list[str] = []
    ts = np.asarray(raw["ts"])
    if len(ts) > 1 and not np.all(np.diff(ts) > 0):
        out.append("DATA: timestamps are not strictly increasing")
    o, h, l, c = (np.asarray(raw[k], dtype=np.float64) for k in _PRICE_KEYS)
    if len(ts) and (np.any(h < np.maximum(o, c)) or np.any(l > np.minimum(o, c))):
        out.append("DATA: OHLC inconsistent (high < max(open, close) or low > min(open, close))")
    t = float(R.T)
    for k, arr in zip(_PRICE_KEYS, (o, h, l, c)):
        q = arr / t
        if len(q) and np.any(np.abs(q - np.rint(q)) > 1e-6):
            out.append(f"DATA: {k} prices are not all on the tick grid")
    return out


def _sig_key(signal: Any) -> tuple:
    return (int(signal.decision_idx), int(signal.side), str(signal.strategy), int(signal.stop_ticks),
            getattr(signal, "target_hint_ticks", None), getattr(signal, "max_reward_ticks", None),
            int(signal.expiry_bars))


def audit_backtest(trades: Sequence[Any], bars: Any, cfg: Any, inst: Any, force_flat: Any = None,
                   signals: Iterable[Any] | None = None, rejections: Sequence[Any] | None = None,
                   can_enter: Any = None) -> dict:
    """Audit every trade of a backtest plus portfolio-level invariants.

    Returns ``{"checked", "failed", "warnings", "discrepancies", "portfolio_failed", "ok"}``.
    ``failed`` counts trades with at least one discrepancy; ``discrepancies`` lists every message
    (trade messages are prefixed ``trade[k]``, portfolio messages ``[portfolio]``); ``warnings``
    lists heuristic look-ahead suspicions which do not make the audit fail.

    ``force_flat`` / ``can_enter`` must be the very arrays that were given to the backtest.

    Optional completeness check: pass the full ``signals`` list together with ``rejections`` and
    the auditor verifies that every signal is accounted for by exactly one trade or rejection
    (a silently dropped losing trade shows up as an unaccounted signal) and that every rejection
    reason is justified (see ``audit_rejections``), including ``position_open``,
    ``conflicting_signals`` and ``duplicate_signal``.
    """
    raw = bars_to_raw(bars, inst)
    rules = rules_from_config(cfg, inst, int(bars.bar_seconds), force_flat, can_enter)
    R = _Rules(rules)
    px = _Px(raw)
    _check_flags(R, px)
    data_msgs = _data_issues(raw, R)
    disc: list[str] = []
    warns: list[str] = []
    failed = 0
    recs: list[dict] = []
    for k, tr in enumerate(trades):
        rec = trade_to_record(tr, inst)
        recs.append(rec)
        msgs = _audit_record(rec, px, R)
        if msgs:
            failed += 1
            disc.extend(f"trade[{k}] {m}" for m in msgs)
        warns.extend(f"trade[{k}] {m}" for m in _lookahead_warnings(rec, raw, R))

    port: list[str] = list(data_msgs)
    busy_until: Any = None          # latest exit bar among all earlier trades
    for k, r in enumerate(recs):
        try:
            if k:
                p = recs[k - 1]
                if r["fill_idx"] < p["fill_idx"] or r["entry_ts"] < p["entry_ts"]:
                    port.append(f"ORDER: trade[{k}] (fill {r['fill_idx']}) is listed after trade[{k - 1}] "
                                f"(fill {p['fill_idx']}) - trades are not in chronological order")
                if busy_until is not None and r["fill_idx"] <= busy_until:
                    port.append(f"OVERLAP: trade[{k}] fills on bar {r['fill_idx']} but an earlier trade is open "
                                f"until bar {busy_until} - one position at a time, the next fill must be "
                                f"strictly after the previous exit bar")
            busy_until = r["exit_idx"] if busy_until is None else max(busy_until, r["exit_idx"])
        except TypeError:
            port.append(f"ORDER: trade[{k}] has non-numeric bar indices")
    # aggregate look-ahead heuristic: stops that survive by exactly one tick far too often
    survivors = [r for r in recs if r.get("exit_reason") not in ("stop", "stop_gap")
                 and _whole_number(r.get("mae_ticks")) and _whole_number(r.get("risk_ticks"))]
    if len(survivors) >= 20:
        near = sum(1 for r in survivors if r["risk_ticks"] - r["mae_ticks"] == 1)
        if near / len(survivors) >= 0.2:
            warns.append(f"[portfolio] STOP_NEAR_MISS_CLUSTER: {near} of {len(survivors)} trades that were not "
                         f"stopped had their worst excursion end exactly one tick short of the stop - "
                         f"heuristic sign of a stop placed with knowledge of the future path")
    try:
        cost_expected = sum((R.cost * Decimal(str(r["qty"])) for r in recs), Decimal(0)) * 100
        cost_rec = sum((Decimal(str(r["cost_cents"])) for r in recs), Decimal(0))
        gross_rec = sum((Decimal(str(r["gross_pnl_cents"])) for r in recs), Decimal(0))
        net_rec = sum((Decimal(str(r["net_pnl_cents"])) for r in recs), Decimal(0))
        if cost_rec != cost_expected:
            port.append(f"COST_TOTAL: recorded total cost {_fmt(cost_rec)} cents, expected "
                        f"{_fmt(cost_expected)} cents (round-trip cost x quantity over all trades)")
        if net_rec != gross_rec - cost_rec:
            port.append(f"COST_TOTAL: total net {_fmt(net_rec)} != total gross "
                        f"{_fmt(gross_rec)} - total cost {_fmt(cost_rec)}")
    except Exception as exc:  # corrupt numeric fields are already reported per trade
        port.append(f"COST_TOTAL: totals could not be computed ({exc.__class__.__name__})")

    result: dict[str, Any] = {}
    sig_list = None if signals is None else list(signals)
    if sig_list is not None:
        want = Counter(_sig_key(s) for s in sig_list)
        have = Counter(_sig_key(t.signal) for t in trades)
        if rejections is not None:
            have.update(_sig_key(r.signal) for r in rejections)
            for key, cnt in (want - have).items():
                port.append(f"COMPLETENESS: {cnt} signal(s) {key} appear in neither trades nor rejections "
                            f"(a trade was dropped)")
        for key, cnt in (have - want).items():
            port.append(f"COMPLETENESS: {cnt} trade/rejection record(s) {key} do not correspond to any "
                        f"supplied signal (fabricated or duplicated)")
    if rejections is not None:
        rej = audit_rejections(rejections, bars, cfg, inst, force_flat=force_flat, can_enter=can_enter,
                               trades=trades, signals=sig_list)
        result["rejections"] = rej
        port.extend(f"REJECTION: {m}" for m in rej["discrepancies"])

    disc.extend(f"[portfolio] {m}" for m in port)
    result.update({"checked": len(recs), "failed": failed, "warnings": warns, "discrepancies": disc,
                   "portfolio_failed": len(port), "ok": failed == 0 and not port})
    return result


#: a rejection code is also accepted when the data shows one of these equivalent conditions
_REJECTION_ALIASES = {
    # the fill bar itself opened at/through the stop: "invalidated" and "not protective" coincide
    "invalidated_before_entry": ("stop_not_protective",),
    "stop_not_protective": ("invalidated_before_entry",),
}


def audit_rejections(rejections: Sequence[Any], bars: Any, cfg: Any, inst: Any, force_flat: Any = None,
                     can_enter: Any = None, trades: Sequence[Any] | None = None,
                     signals: Sequence[Any] | None = None) -> dict:
    """Check that each rejection reason is justified by the data.

    Verifiable from the bars alone: ``no_data, expired, stale_gap, invalidated_before_entry,
    stop_not_protective, risk_too_small, risk_too_large, rr_unreachable``. A rejection with one
    of these codes is justified only if that very condition holds for the signal.
    Verifiable with extra context: ``session_closed`` (needs the ``force_flat`` / ``can_enter``
    arrays used by the backtest), ``position_open`` (needs ``trades``: some trade must hold the
    signal's fill bar), ``conflicting_signals`` / ``duplicate_signal`` (need ``signals``).
    Everything else (e.g. the risk gate's ``risk_refused``) depends on state outside the bars and
    is counted as ``unverified``.

    Returns ``{"checked", "failed", "unverified", "by_reason", "discrepancies"}``.
    """
    raw = bars_to_raw(bars, inst)
    R = _Rules(rules_from_config(cfg, inst, int(bars.bar_seconds), force_flat, can_enter))
    px = _Px(raw)
    _check_flags(R, px)
    disc: list[str] = []
    checked = failed = unverified = 0
    by_reason: Counter = Counter()
    spans = None if trades is None else [(int(t.fill_idx), int(t.exit_idx)) for t in trades]
    sides_at: dict[int, Counter] | None = None
    if signals is not None:
        sides_at = {}
        for s in signals:
            sides_at.setdefault(int(s.decision_idx), Counter())[int(s.side)] += 1
    for k, rj in enumerate(rejections):
        reason = str(rj.reason)
        by_reason[reason] += 1
        sd = signal_to_dict(rj.signal, inst)
        d, side = sd["decision_idx"], sd["side"]
        ident = f"(decision_idx={d}, side={side:+d}, stop={sd['signal_stop']})"
        f = d + 1 + R.entry_delay
        if reason == "position_open" and spans is not None:
            checked += 1
            if not any(a <= f <= b for a, b in spans):
                failed += 1
                disc.append(f"rejection[{k}] UNJUSTIFIED[position_open]: no trade is open on the signal's fill "
                            f"bar {f} {ident}")
            continue
        if reason in ("conflicting_signals", "duplicate_signal") and sides_at is not None:
            checked += 1
            c = sides_at.get(d, Counter())
            if reason == "conflicting_signals" and not (c[1] and c[-1]):
                failed += 1
                disc.append(f"rejection[{k}] UNJUSTIFIED[conflicting_signals]: no opposite-side signal shares "
                            f"decision bar {d} {ident}")
            if reason == "duplicate_signal" and (c[side] < 2 or c[-side]):
                failed += 1
                disc.append(f"rejection[{k}] UNJUSTIFIED[duplicate_signal]: decision bar {d} does not hold "
                            f"several same-side signals only {ident}")
            continue
        if reason == "session_closed" and R.ff is None and R.can_enter is None:
            unverified += 1
            continue
        if reason not in VERIFIABLE_REJECTIONS and reason != "session_closed":
            unverified += 1
            continue
        checked += 1
        viol, _ = _entry_and_bracket(_sig_from_record(sd), px, R)
        codes = [c for c, _ in viol]
        if R.min_rr_binary != R.min_rr:
            codes += [c for c, _ in _entry_and_bracket(_sig_from_record(sd), px, R, R.min_rr_binary)[0]]
        accepted = (reason,) + _REJECTION_ALIASES.get(reason, ())
        if not any(c in codes for c in accepted):
            failed += 1
            why = ("the signal satisfies every entry and bracket rule" if not codes
                   else f"the data only supports {codes}")
            disc.append(f"rejection[{k}] UNJUSTIFIED[{reason}]: {why} {ident}")
    return {"checked": checked, "failed": failed, "unverified": unverified,
            "by_reason": dict(by_reason), "discrepancies": disc}
