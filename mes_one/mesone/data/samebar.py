"""Same-bar stop/target resolution with genuine higher-resolution data.

A one-minute OHLC bar that contains BOTH the stop and the target of a bracket does not say which
traded first. The simulator therefore applies a policy (default: stop first). Here the ordering
is looked up in genuine one-second bars, and :func:`same_bar_study` measures how often the
conservative policy is actually right - i.e. the size of its bias.

Hit rules are identical to ``mesone.core.simulator``: the stop triggers when price trades AT or
through it; the limit target fills only when price trades THROUGH it by ``through_ticks``.
"""
from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
import pandas as pd

from mesone.core.types import Bars

from .quality import _iso, verified_minutes
from .sessions import rth_mask

OUTCOMES = ("stop", "target", "neither", "ambiguous", "no_data")


def resolve_same_bar(sec: Bars, minute_open_ts: int, side: int, stop_ticks: int, target_ticks: int,
                     through_ticks: int = 1, window_seconds: int = 60) -> str:
    """Which of stop / target traded first inside ``[minute_open_ts, minute_open_ts + window)``
    according to the finer bars ``sec`` (bar-open stamps, e.g. 1-second bars)?

    Returns ``'stop'`` or ``'target'`` when the first finer bar that touches either level touches
    only one of them, ``'ambiguous'`` when a single finer bar contains both (even this resolution
    cannot order them), ``'neither'`` when no level trades in the window, and ``'no_data'`` when
    ``sec`` has no bars in the window. Completeness of ``sec`` inside the window is the caller's
    responsibility (see ``mesone.data.quality.verified_minutes``).
    """
    if side not in (1, -1):
        raise ValueError("side must be +1 or -1")
    if side * (target_ticks - stop_ticks) <= 0:
        raise ValueError("target must be on the profit side of the stop")
    if sec.bar_seconds >= window_seconds:
        raise ValueError("resolution bars must be finer than the window")
    lo = int(np.searchsorted(sec.ts, int(minute_open_ts), side="left"))
    hi = int(np.searchsorted(sec.ts, int(minute_open_ts) + int(window_seconds), side="left"))
    if hi <= lo:
        return "no_data"
    h, l = sec.h[lo:hi], sec.l[lo:hi]
    adverse, favour = (l, h) if side == 1 else (h, l)
    stop_hit = side * (adverse - int(stop_ticks)) <= 0
    tgt_hit = side * (favour - int(target_ticks)) >= int(through_ticks)
    any_hit = stop_hit | tgt_hit
    if not any_hit.any():
        return "neither"
    k = int(np.argmax(any_hit))
    if stop_hit[k] and tgt_hit[k]:
        return "ambiguous"
    return "stop" if stop_hit[k] else "target"


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float] | None:
    """Wilson score interval for a binomial proportion (None when n == 0)."""
    if n <= 0:
        return None
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (round(max(0.0, mid - half), 4), round(min(1.0, mid + half), 4))


def _first_true(m: np.ndarray, limit: np.ndarray) -> np.ndarray:
    """Per row: column of the first True within the first ``limit`` columns, else a large value."""
    cols = np.arange(m.shape[1])
    m = m & (cols[None, :] < limit[:, None])
    idx = m.argmax(axis=1)
    return np.where(m.any(axis=1), idx, np.iinfo(np.int64).max // 2)


def same_bar_study(minute_bars: Bars, sec_bars: Bars, risk_ticks_list: Sequence[int] = (8, 12, 16, 24),
                   rr: float = 3.0, every_n: int = 1, through_ticks: int = 1,
                   max_hold_bars: int = 240, chunk: int = 4096) -> dict[str, Any]:
    """Quantify the bias of the simulator's conservative same-bar rule with genuine 1-second data.

    For every ``every_n``-th RTH minute ``k`` (deterministic: ``(ts // 60) % every_n == 0``; no
    randomness, and no direction is chosen - BOTH a long and a short bracket are evaluated) a
    hypothetical bracket is opened at the OPEN of minute ``k`` with stop ``risk`` ticks away and
    target ``round(rr * risk)`` ticks away. It is walked forward over contiguous minute bars (at
    most ``max_hold_bars``, never across a missing bar) to the first minute in which the stop or
    the target trades. If that minute contains both - and the bar did not simply open beyond the
    stop, which the simulator books as an unambiguous gap stop - it is a *same-bar case*.

    Each same-bar case is then resolved with the 1-second bars, but only where those bars
    reproduce the minute's O/H/L/C exactly (``verified``); otherwise it is counted as
    ``no_verified_seconds``. Reported per risk size and overall: how often the stop truly came
    first, how often the target did, and how often a single second still contains both.

    These are mechanical bracket outcomes on hypothetical entries with no costs. They describe
    intrabar ORDERING only; they are not a trading result.
    """
    if minute_bars.bar_seconds != 60:
        raise ValueError("minute_bars must be 60-second bars")
    if every_n < 1:
        raise ValueError("every_n must be >= 1")
    n = len(minute_bars)
    ts, o, h, l = minute_bars.ts, minute_bars.o, minute_bars.h, minute_bars.l
    verified = verified_minutes(minute_bars, sec_bars) if n and len(sec_bars) else np.zeros(n, dtype=bool)
    W = int(max_hold_bars)
    # run[k] = number of contiguous bars available from k (k itself included)
    run = np.ones(n, dtype=np.int64)
    for i in range(n - 2, -1, -1):
        if ts[i + 1] - ts[i] == 60:
            run[i] = run[i + 1] + 1
    entries = np.flatnonzero(rth_mask(ts) & ((ts // 60) % every_n == 0)) if n else np.zeros(0, np.int64)
    pad = W - 1
    hp = np.r_[h, np.full(pad, np.iinfo(np.int64).min // 4)]
    lp = np.r_[l, np.full(pad, np.iinfo(np.int64).max // 4)]
    op = np.r_[o, np.zeros(pad, np.int64)]
    win = lambda a: np.lib.stride_tricks.sliding_window_view(a, W)      # noqa: E731

    def empty() -> dict[str, int]:
        return {"brackets": 0, "resolved_stop": 0, "resolved_target": 0, "unresolved": 0, "gap_stop": 0,
                "same_bar": 0, "same_bar_on_entry_bar": 0, "sec_stop_first": 0, "sec_target_first": 0,
                "sec_ambiguous": 0, "no_verified_seconds": 0}

    by_risk: dict[str, dict[str, Any]] = {}
    cases: list[tuple[int, int, int, int, int]] = []     # (minute idx, side, stop, target, risk)
    for risk in risk_ticks_list:
        risk = int(risk)
        reward = int(round(rr * risk))
        acc = {"long": empty(), "short": empty()}
        for side, name in ((1, "long"), (-1, "short")):
            a = acc[name]
            for c0 in range(0, len(entries), chunk):
                e = entries[c0:c0 + chunk]
                limit = np.minimum(run[e], W)
                entry = o[e]
                stop = entry - side * risk
                target = entry + side * reward
                H, L, O = win(hp)[e], win(lp)[e], win(op)[e]
                if side == 1:
                    s_hit = L <= stop[:, None]
                    t_hit = H >= (target + through_ticks)[:, None]
                    gap = O <= stop[:, None]
                else:
                    s_hit = H >= stop[:, None]
                    t_hit = L <= (target - through_ticks)[:, None]
                    gap = O >= stop[:, None]
                fs, ft = _first_true(s_hit, limit), _first_true(t_hit, limit)
                first = np.minimum(fs, ft)
                done = first < W
                rows = np.flatnonzero(done)
                j = first[rows]
                gapped = gap[rows, j] & (j > 0)
                both = (fs[rows] == ft[rows]) & ~gapped
                a["brackets"] += int(len(e))
                a["unresolved"] += int((~done).sum())
                a["gap_stop"] += int(gapped.sum())
                a["resolved_stop"] += int(((fs[rows] < ft[rows]) | gapped).sum())
                a["resolved_target"] += int((ft[rows] < fs[rows]).sum())
                a["same_bar"] += int(both.sum())
                a["same_bar_on_entry_bar"] += int((both & (j == 0)).sum())
                for r in rows[both]:
                    cases.append((int(e[r] + first[r]), side, int(stop[r]), int(target[r]), risk))
        by_risk[str(risk)] = {"risk_ticks": risk, "reward_ticks": reward, **acc}

    # resolve the same-bar cases with seconds
    detail: dict[tuple[int, int], dict[str, int]] = {}
    case_minutes: set[int] = set()
    verified_case_minutes: set[int] = set()
    for idx, side, stop, target, risk in cases:
        a = by_risk[str(risk)]["long" if side == 1 else "short"]
        case_minutes.add(idx)
        if not verified[idx]:
            a["no_verified_seconds"] += 1
            continue
        verified_case_minutes.add(idx)
        res = resolve_same_bar(sec_bars, int(ts[idx]), side, stop, target, through_ticks)
        if res == "stop":
            a["sec_stop_first"] += 1
        elif res == "target":
            a["sec_target_first"] += 1
        elif res == "ambiguous":
            a["sec_ambiguous"] += 1
        else:                                   # cannot happen on a verified minute; keep it visible
            a["no_verified_seconds"] += 1

    def summarise(parts: list[dict[str, int]]) -> dict[str, Any]:
        tot = {k: int(sum(p[k] for p in parts)) for k in empty()}
        with_sec = tot["sec_stop_first"] + tot["sec_target_first"] + tot["sec_ambiguous"]
        decided = tot["sec_stop_first"] + tot["sec_target_first"]
        tot["same_bar_rate_of_brackets"] = round(tot["same_bar"] / tot["brackets"], 6) if tot["brackets"] else None
        tot["same_bar_cases_with_verified_seconds"] = with_sec
        tot["stop_first_share_of_decided"] = round(tot["sec_stop_first"] / decided, 4) if decided else None
        tot["stop_first_share_of_decided_wilson95"] = wilson(tot["sec_stop_first"], decided)
        tot["target_first_share_of_verified"] = round(tot["sec_target_first"] / with_sec, 4) if with_sec else None
        tot["still_ambiguous_share_of_verified"] = round(tot["sec_ambiguous"] / with_sec, 4) if with_sec else None
        # gross-R understatement of the stop-first policy per bracket: each same-bar case that truly hit the
        # target first is booked as -1R instead of +rr R. Extrapolates the verified share to all same-bar cases.
        tot["stop_first_policy_bias_gross_R_per_bracket"] = (
            round(tot["same_bar"] / tot["brackets"] * (tot["sec_target_first"] / with_sec) * (rr + 1.0), 6)
            if with_sec and tot["brackets"] else None)
        return tot

    for key, val in by_risk.items():
        val["both_sides"] = summarise([val["long"], val["short"]])
    overall = summarise([v[s] for v in by_risk.values() for s in ("long", "short")])
    overall_long = summarise([v["long"] for v in by_risk.values()])
    overall_short = summarise([v["short"] for v in by_risk.values()])

    sample: dict[str, Any] = {
        "minute_bars_first_utc": _iso(ts[0]) if n else None, "minute_bars_last_utc": _iso(ts[-1]) if n else None,
        "seconds_first_utc": _iso(sec_bars.ts[0]) if len(sec_bars) else None,
        "seconds_last_utc": _iso(sec_bars.ts[-1]) if len(sec_bars) else None,
        "rth_entry_minutes": int(len(entries)),
        "rth_entry_trading_dates_utc": int(len(np.unique(ts[entries] // 86400))) if len(entries) else 0,
        "minutes_verified_by_seconds": int(verified.sum()),
        "rth_minutes_verified_by_seconds": int((verified & rth_mask(ts)).sum()) if n else 0,
        "utc_dates_with_verified_rth_minutes": (sorted(set(pd.to_datetime(ts[verified & rth_mask(ts)], unit="s", utc=True)
                                                           .strftime("%Y-%m-%d"))) if n else []),
        "distinct_same_bar_minutes": len(case_minutes),
        "distinct_same_bar_minutes_with_verified_seconds": len(verified_case_minutes),
    }
    return {
        "symbol": minute_bars.symbol,
        "description": ("Hypothetical long AND short brackets opened at the open of sampled RTH minutes; same-bar = "
                        "stop and target first trade inside the same 1-minute bar. Resolved with 1-second bars "
                        "where those reproduce the minute bar exactly. Ordering statistics only - no costs, "
                        "not a trading result."),
        "params": {"risk_ticks_list": [int(r) for r in risk_ticks_list], "rr": float(rr), "every_n": int(every_n),
                   "through_ticks": int(through_ticks), "max_hold_bars": W,
                   "sampling": "deterministic: every RTH minute with (epoch_minute % every_n) == 0, both sides"},
        "sample": sample,
        "by_risk": by_risk,
        "overall": overall, "overall_long": overall_long, "overall_short": overall_short,
        "caveats": [
            "Brackets opened on consecutive minutes overlap heavily, so cases are not independent; "
            "the Wilson interval is therefore too narrow.",
            "Same-bar cases cluster in a few violent minutes (see distinct_same_bar_minutes).",
            "The 1-second file covers only part of each session (mostly the US afternoon), so the resolved "
            "subset is not a random sample of same-bar cases.",
        ],
    }
