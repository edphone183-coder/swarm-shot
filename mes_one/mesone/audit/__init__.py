"""Independent replay auditor (simulation only).

This package must never import ``mesone.core.simulator`` or ``mesone.core.bracket``:
its value comes from re-deriving trade outcomes through a separate code and arithmetic path.
"""
from .auditor import (EXIT_REASONS, VERIFIABLE_REJECTIONS, RawBars, audit_backtest, audit_rejections,
                      audit_trade, audit_trade_warnings, bars_to_raw, replay_signal, rules_from_config,
                      signal_to_dict, trade_to_record)

__all__ = ["EXIT_REASONS", "VERIFIABLE_REJECTIONS", "RawBars", "audit_backtest", "audit_rejections",
           "audit_trade", "audit_trade_warnings", "bars_to_raw", "replay_signal", "rules_from_config",
           "signal_to_dict", "trade_to_record"]
