"""Rule-based decision-quality taxonomy: separates OUTCOME from DECISION QUALITY.

A losing trade is not automatically a mistake and a winning trade is not automatically a good
decision. Each closed trade gets one transparent category from fixed rules. The logic is
deliberately conservative: most losses are ordinary variance, so ``avoidable`` is False unless
a specific rule fires. One trade is never evidence -- only category *frequencies* over many
trades, compared out of sample, can justify changing a rule.

HINDSIGHT WARNING
-----------------
``post_exit_path`` describes what price did AFTER the exit. It is analysis-only hindsight: the
output is then labelled ``uses_hindsight: True`` and must never be fed to decision-time code,
features, labels used for live gating, or sizing.
"""
from __future__ import annotations

import math
from typing import Any

from mesone.core.types import Bars, Trade

__all__ = ["classify_trade", "post_exit_path_from_bars", "LOSS_CATEGORIES", "WIN_CATEGORIES",
           "IMMEDIATE_ADVERSE_MAX_BARS"]

LOSS_CATEGORIES = ("gap_or_slippage", "stopped_then_target_reached", "immediate_adverse", "near_miss_target",
                   "target_never_threatened", "stopped_after_partial_progress", "time_exit_loss", "other_loss")
WIN_CATEGORIES = ("lucky_win", "clean_target", "time_exit_win", "other_win")

#: "Immediate" = stopped within this many bars of the fill.
IMMEDIATE_ADVERSE_MAX_BARS = 3
_IMMEDIATE_MAX_MFE_R = 0.25      # ... having shown less than a quarter of R in our favour
_NEAR_MISS_FRACTION = 0.80       # MFE reached >= 80% of the target distance
_LUCKY_MAE_FRACTION = 0.80       # MAE reached >= 80% of the stop distance before the win
_TIME_EXITS = ("time", "session_flat", "data_end")
_REQUIRED = ("exit_reason", "net_pnl_cents", "risk_ticks", "reward_ticks", "mfe_ticks", "mae_ticks", "bars_held")

_LESSONS = {
    "gap_or_slippage": "Loss exceeded the planned stop distance (gap or slippage). The decision is not "
                       "judged by this; check the execution assumptions and gap exposure, not the entry rule.",
    "stopped_then_target_reached": "HINDSIGHT: the stop was hit and price later reached the original target in "
                                   "the same session. Direction was right; the stop may be too tight or the entry "
                                   "too early. Only a high frequency of this category over many trades would "
                                   "justify testing a different stop/entry rule out of sample.",
    "immediate_adverse": "Stopped within a few bars with almost no favourable movement: poor entry timing or "
                         "direction. Review what the decision bar looked like for this setup.",
    "near_miss_target": "Price came within 20% of the target and then reversed to the stop. This is mostly "
                        "variance; do not move targets because of single cases.",
    "target_never_threatened": "Price never moved one R in our favour before the stop. Ordinary losing trade "
                               "unless this category dominates a setup's losses.",
    "stopped_after_partial_progress": "Trade moved more than one R in favour, fell short of the target zone, "
                                      "then stopped. Ordinary variance for a fixed bracket.",
    "time_exit_loss": "Closed by the time/session rule at a loss: neither stop nor target was reached. "
                      "The idea did not play out in the allowed holding time.",
    "other_loss": "Loss with an exit reason the taxonomy does not recognise; inspect manually.",
    "lucky_win": "Won, but only after price came within 20% of the stop. The outcome was good; the decision "
                 "quality is questionable. Do not count this as confirmation of the entry.",
    "clean_target": "Target reached without the stop being seriously threatened.",
    "time_exit_win": "Closed by the time/session rule in profit without reaching the target: the planned "
                     "reward was not realised.",
    "other_win": "Profit with an exit reason the taxonomy does not recognise; inspect manually.",
    "scratch": "Net result exactly zero.",
}


def _num(trade: dict[str, Any], key: str) -> float:
    v = trade[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"trade[{key!r}] must be a finite number, got {v!r}")
    return v


def classify_trade(trade_dict: dict[str, Any], post_exit_path: dict[str, Any] | None = None) -> dict[str, Any]:
    """Classify one closed trade (a dict as returned by ``MemoryStore.trades``).

    ``post_exit_path`` (optional, HINDSIGHT, analysis only)::

        {"max_favourable_ticks": int,   # furthest favourable distance from the ENTRY price reached
                                        # AFTER the exit, within the same session (>= 0)
         "max_adverse_ticks": int}      # furthest adverse distance from the entry after the exit

    Returns a dict with ``outcome`` (win/loss/scratch), ``category``, ``decision_quality``
    (sound / questionable / poor / not_assessed), ``avoidable``, ``uses_hindsight``, a
    plain-English ``lesson``, the ``rules_fired`` and the R-normalised ``metrics`` used.
    """
    missing = [k for k in _REQUIRED if k not in trade_dict]
    if missing:
        raise ValueError(f"trade dict is missing required keys: {missing}")
    net = _num(trade_dict, "net_pnl_cents")
    risk = _num(trade_dict, "risk_ticks")
    reward = _num(trade_dict, "reward_ticks")
    mfe = _num(trade_dict, "mfe_ticks")
    mae = _num(trade_dict, "mae_ticks")
    bars_held = _num(trade_dict, "bars_held")
    if risk <= 0 or reward <= 0:
        raise ValueError("risk_ticks and reward_ticks must be positive")
    reason = str(trade_dict["exit_reason"])
    ambiguous = bool(trade_dict.get("ambiguous_same_bar", False))
    pnl_ticks = trade_dict.get("pnl_ticks")

    uses_hindsight = post_exit_path is not None
    post_mfe: float | None = None
    if post_exit_path is not None:
        if not isinstance(post_exit_path, dict) or "max_favourable_ticks" not in post_exit_path:
            raise ValueError("post_exit_path must be a dict with 'max_favourable_ticks'")
        post_mfe = float(post_exit_path["max_favourable_ticks"])
        if not math.isfinite(post_mfe):
            raise ValueError("post_exit_path['max_favourable_ticks'] must be finite")

    mfe_r, mae_r = mfe / risk, mae / risk
    target_fraction = mfe / reward
    rules: list[str] = []
    avoidable = False

    if net < 0:
        outcome, quality = "loss", "sound"                       # default: a loss is variance
        exceeded = isinstance(pnl_ticks, (int, float)) and not isinstance(pnl_ticks, bool) and -pnl_ticks > risk
        if reason == "stop_gap" or exceeded:
            category, quality = "gap_or_slippage", "not_assessed"
            rules.append("exit_reason == 'stop_gap' or realised loss in ticks > planned risk ticks")
        elif reason in _TIME_EXITS:
            category = "time_exit_loss"
            rules.append("discretionary (time / session) exit with net loss")
        elif reason == "stop":
            if post_mfe is not None and post_mfe >= reward:
                category, quality, avoidable = "stopped_then_target_reached", "questionable", True
                rules.append("HINDSIGHT: favourable excursion after the exit >= original target distance")
            elif bars_held <= IMMEDIATE_ADVERSE_MAX_BARS and mfe_r < _IMMEDIATE_MAX_MFE_R:
                category, quality, avoidable = "immediate_adverse", "poor", True
                rules.append(f"stopped within {IMMEDIATE_ADVERSE_MAX_BARS} bars with MFE < "
                             f"{_IMMEDIATE_MAX_MFE_R}R")
            elif target_fraction >= _NEAR_MISS_FRACTION:
                category = "near_miss_target"
                rules.append(f"MFE >= {_NEAR_MISS_FRACTION:.0%} of the target distance, then stopped")
            elif mfe_r < 1.0:
                category = "target_never_threatened"
                rules.append("MFE < 1R before the stop")
            else:
                category = "stopped_after_partial_progress"
                rules.append(f"1R <= MFE < {_NEAR_MISS_FRACTION:.0%} of the target distance, then stopped")
        else:
            category, quality = "other_loss", "not_assessed"
            rules.append(f"unrecognised exit_reason {reason!r}")
    elif net > 0:
        outcome, quality = "win", "sound"
        if mae_r >= _LUCKY_MAE_FRACTION:
            category, quality = "lucky_win", "questionable"
            rules.append(f"MAE >= {_LUCKY_MAE_FRACTION:.0%} of the stop distance before the win")
        elif reason == "target":
            category = "clean_target"
            rules.append("target filled with MAE below the lucky-win threshold")
        elif reason in _TIME_EXITS:
            category = "time_exit_win"
            rules.append("discretionary (time / session) exit in profit, target not reached")
        else:
            category, quality = "other_win", "not_assessed"
            rules.append(f"unrecognised exit_reason {reason!r}")
    else:
        outcome, category, quality = "scratch", "scratch", "not_assessed"
        rules.append("net P&L is exactly zero")

    lesson = _LESSONS[category]
    if ambiguous:
        quality = "not_assessed"
        avoidable = False
        rules.append("stop and target were inside one bar: the outcome was decided by the same-bar policy")
        lesson += (" NOTE: stop and target were both inside one bar, so the recorded outcome depends on the "
                   "simulator's same-bar policy, not on observed order; do not draw conclusions from it.")

    return {
        "outcome": outcome,
        "category": category,
        "decision_quality": quality,
        "avoidable": avoidable,
        "uses_hindsight": uses_hindsight,
        "analysis_only": uses_hindsight,          # True => never feed this record to decision-time code
        "hindsight_fields": sorted(post_exit_path) if post_exit_path is not None else [],
        "ambiguous_same_bar": ambiguous,
        "rules_fired": rules,
        "lesson": lesson,
        "metrics": {"mfe_r": mfe_r, "mae_r": mae_r, "mfe_fraction_of_target": target_fraction,
                    "bars_held": bars_held, "exit_reason": reason,
                    "post_exit_mfe_fraction_of_target": (post_mfe / reward) if post_mfe is not None else None},
    }


def post_exit_path_from_bars(bars: Bars, trade: Trade, last_idx: int) -> dict[str, Any]:
    """HINDSIGHT helper: excursions from the entry price over bars ``exit_idx + 1 .. last_idx``
    (inclusive; pass the last bar of the trade's session). The exit bar itself is excluded because
    the intrabar order after the exit is unknown. Analysis only -- never for decisions."""
    if not trade.exit_idx <= last_idx < len(bars):
        raise ValueError("last_idx must satisfy exit_idx <= last_idx < len(bars)")
    side, entry = trade.plan.side, trade.plan.entry_ticks
    lo, hi = trade.exit_idx + 1, last_idx + 1
    if lo >= hi:
        return {"max_favourable_ticks": 0, "max_adverse_ticks": 0, "bars_examined": 0, "hindsight": True}
    high, low = int(bars.h[lo:hi].max()), int(bars.l[lo:hi].min())
    fav = side * ((high if side == 1 else low) - entry)
    adv = side * (entry - (low if side == 1 else high))
    return {"max_favourable_ticks": max(0, int(fav)), "max_adverse_ticks": max(0, int(adv)),
            "bars_examined": hi - lo, "hindsight": True}
