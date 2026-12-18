# Dashboard data contract — `reports/dashboard_data.json`

Written by the research pipeline; read by `mesone/dashboard/build.py`. Every key is optional: a
missing or `null` value must be rendered as **"unavailable"**, never as zero and never invented.
Money values are dollars (floats); timestamps are UTC epoch seconds unless stated.

```jsonc
{
  "generated_at": "2026-12-18T20:00:00Z",
  "cycle": "001",
  "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE",
  "data": {"symbol": "MES", "source": "...", "provenance_note": "...", "first": "2026-01-20", "last": "2026-04-15",
           "trading_days": 61, "bars": 84075, "quality_flags": ["..."], "synthetic": false},
  "account": {"start_equity": 10000.0, "target_equity": 500000.0, "official_trades_target": 120000},
  "champion": {"name": "NO-TRADE", "status": "provisional", "reason": "..."},
  "headline": {"label": "...", "split": "holdout", "completed": 0, "wins": 0, "win_rate": null, "wilson": [null, null],
               "net": 0.0, "expectancy": null, "profit_factor": null, "payoff": null, "planned_rr": null,
               "max_dd": null, "marked_dd": null, "official_120k_win_rate": 0.0},
  "splits": {"research": {"first": "...", "last": "...", "days": 36}, "holdout": {"first": "...", "last": "...", "days": 24}},
  "strategies": [   // one row per strategy × split at the standard profile ($7, 1-bar delay)
    {"name": "trend_retest", "split": "research", "completed": 12, "wins": 5, "win_rate": 0.4167, "wilson": [0.19, 0.68],
     "net": -31.25, "expectancy": -2.6, "profit_factor": 0.9, "payoff": 1.3, "planned_rr": 3.02, "mean_r": -0.05,
     "max_dd": 120.0, "marked_dd": 140.0, "excl_best3": -200.0, "target_hit_rate": 0.08, "signals": 40, "rejected": 28}
  ],
  "scenario_matrix": [ {"strategy": "trend_retest", "split": "research", "cost": 7.0, "delay": 1, "completed": 12, "win_rate": 0.41, "net": -31.25} ],
  "equity_curves": {"trend_retest|research": [[1768900000, 10000.0], [1768990000, 9987.5]]},
  "daily_pnl": {"trend_retest|research": [[20260121, -12.5], [20260122, 40.0]]},
  "exit_reasons": {"trend_retest|research": {"target": 1, "stop": 6, "session_flat": 4, "time": 1}},
  "trades": [   // capped sample for the journal; bars = small window around the trade for the before/after chart
    {"id": 1, "strategy": "trend_retest", "split": "research", "side": 1, "decision_ts": 0, "entry_ts": 0, "exit_ts": 0,
     "entry": 6880.25, "stop": 6876.0, "target": 6895.5, "exit": 6876.0, "exit_reason": "stop", "qty": 1,
     "net": -28.25, "r": -1.0, "mfe_r": 0.4, "mae_r": 1.0, "planned_rr": 3.01, "ambiguous": false,
     "category": "target_never_threatened", "lesson": "...", "avoidable": false,
     "bars": [[1768900000, 6880.0, 6881.0, 6879.5, 6880.25]]}   // [ts, o, h, l, c]
  ],
  "ml": {"verdict": "no detectable skill", "n": 300, "auc": 0.51, "auc_ci": [0.44, 0.58], "brier": 0.2, "brier_skill": -0.01,
         "reliability": [{"bin": "0.2-0.3", "n": 50, "predicted": 0.25, "observed": 0.22}],
         "gate": {"ungated_total_r": -4.0, "gated_total_r": -2.0, "diff_ci": [-6.0, 9.0], "verdict": "..."}},
  "hypotheses": [ {"id": "H1", "statement": "...", "result": "supported | not supported | inconclusive", "evidence": "..."} ],
  "benchmark_audit": {"summary": ["plain-English finding", "..."], "rows": [{"model": "V128", "delay": 1, "trades": 231, "win_rate": 0.5758, "wilson": [0.51, 0.64], "net": 3984.25}]},
  "monte_carlo": {"category": "monte_carlo", "bootstrap_paths": 1000000, "unique_historical_days": 36, "unique_historical_trades": 12,
                  "p_target": 0.0, "p_ruin": 0.0, "ending_equity_percentiles": {"5": 9800, "50": 9950, "95": 10100}, "note": "..."},
  "same_bar": {"ambiguous_trades": 0, "net_stop_first": 0.0, "net_target_first": 0.0, "one_second_study": {"...": "..."}},
  "audit": {"checked": 0, "failed": 0, "warnings": 0, "findings": ["..."]},
  "risk": {"status": "active", "config": {"risk_fraction": 0.005}, "events": 0},
  "research_counts": {"unique_market_dates": 61, "unique_signals": 0, "unique_trades": 0, "training_examples": 0,
                      "simulated_scenarios": 0, "bootstrap_paths": 0},
  "learning": {"notes": ["plain-English discovery"], "mistakes": [{"category": "target_never_threatened", "count": 5, "net": -120.0}]},
  "session_stats": [ {"session": "rth_open", "bars": 3600, "mean_range_ticks": 9.1, "mean_volume": 2100} ],
  "weaknesses": ["..."], "next_steps": ["..."],
  "knowledge": {"notes": 50, "by_grade": {"A": 10}, "hypotheses": 30},
  "news": {"available": false, "note": "No live news feed. Offline FOMC schedule only."},
  "system": {"cpu_count": 4, "load_avg": [0.5, 0.4, 0.3], "db_size_mb": 1.2, "tests_passed": 300, "tests_failed": 0, "runtime_seconds": 120}
}
```
