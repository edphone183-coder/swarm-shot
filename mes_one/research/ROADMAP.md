# Directive status and research backlog (updated 2026-12-19, after cycle 021)

Status words: DONE (built and tested), PARTIAL, BLOCKED (with the blocker), NOT STARTED.

| Section | Status | Where / blocker |
|---|---|---|
| 3 Recover previous project, NinjaTrader integration, old checkpoints | BLOCKED | The Windows folder is not reachable from this cloud session (no computer folder shared). Supplied V128/V132 figures were audited (`reports/benchmark_audit.md`), not reproduced. |
| 4 Champion/challenger registry, rollback | DONE | `checkpoints/model_registry.json`, `mesone/evaluation/champion.py`; champion NO-TRADE; paper main C_calm |
| 5, 10 Price action, patterns, ICT, liquidity concepts | PARTIAL | Cycles 011, 014, 016 (28 patterns, 10 chart patterns, ICT FVG/sweeps). Order blocks, breaker blocks, volume profile: NOT STARTED |
| 5 Order flow, footprint, delta, order book | BLOCKED | No bid/ask, trade-print or depth data available; never synthesised |
| 7 Data infrastructure | PARTIAL | NQ 1-min 2015–2025, ES 1-min, 2026 contracts, QQQ/SPY daily, Yahoo futures daily (local). Gold/oil/bonds/FX: BLOCKED (no free source reachable) |
| 8 Multi-timeframe | PARTIAL | 15m, 60m, daily, weekly with causal context (cycle 015). Tick/second bars: BLOCKED (no tick data) |
| 9 Regime detection, specialists, supervisor | PARTIAL | Trend + calm filter, regime splits in the atlas (cycle 016). HMM/change-point: NOT STARTED |
| 11 ML | PARTIAL | Logistic (018), gradient boosting walk-forward (020). Calibration (Brier/log loss) report: NOT STARTED |
| 12 Trade memory | PARTIAL | Paper ledgers keep decision-time journal per trade; MFE/MAE per trade: NOT STARTED |
| 13–14 Stops and targets | PARTIAL | Three stop placements (016), breakeven (018, failed), wide-stop paper version (017) |
| 15 Execution delay | PARTIAL | Intraday 1-bar delay throughout; daily rule tested with one-day-late entry (021). Millisecond event simulator: not meaningful for a daily rule; needs tick data for intraday |
| 16 News | PARTIAL | Calendar 2007–2025-04 features (cycle 004). Live calendar feed: NOT STARTED |
| 18 Risk engine | DONE (sim) | `mesone/risk/engine.py`, 17R circuit breaker in paper, whole-contract account simulator (021) |
| 19 Capital growth | DONE | `reports/cycle_021/REPORT.md` |
| 21 Monte Carlo 1,000,000 paths | DONE | cycle 021 (30 cells × 1,000,000 paths) |
| 22 Profit concentration | DONE for the main rule | cycle 021 scorecard |
| 23 Autonomous improvement | PARTIAL | Research loop (015/019), monthly paper learning rule (010). Never edits risk controls |
| 24 Reinforcement learning | NOT STARTED | |
| 25 Visual chart learning | NOT STARTED | Numerical equivalents tested (014–016) |
| 26 Obsidian vault | BLOCKED | The vault is on the owner's PC; markdown in `research/` and `reports/` can be copied in |
| 27 NinjaTrader paper integration | BLOCKED | Owner's PC not connected; owner declined PC login for now |
| 28 Dashboard | PARTIAL | `paper/STATUS.md`; an interactive page is backlog |
| 30 Adversarial testing | PARTIAL | Independent replay auditor (cycles 001–006), held-back years and Bonferroni throughout |

## Backlog, in priority order

1. Multi-market trend following (gold, bonds, FX, energy) — needs daily history (NinjaTrader export or another free source).
2. Walk-forward model (cycle 020 lead): re-check on new years as they arrive; calibration report.
3. The friend's / previous bot's rules, if supplied: code and test them.
4. Deflated Sharpe and probability of backtest overfitting for the main rule.
5. MFE/MAE per paper trade; monthly paper review against the scorecard.
6. Interactive dashboard page.
