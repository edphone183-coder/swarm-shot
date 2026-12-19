# Changelog

## cycle-011 — 2026-12-19

ICT-style patterns (silver bullet, Judas swing) as exact rules at 3:1. Both failed.

### Added
- `mesone/sessions/ict.py`, `mesone/pipeline/run_ict.py`, `tests/test_ict.py`.

## cycle-010 — 2026-12-19

Forward paper trading of the 3:1 swing rule with the turbulent-market filter, MNQ and MES. Simulation only.

### Added
- `mesone/paper/` (end-of-day price fetch with schema checks, a day-by-day engine identical to the daily backtest
  plus a roll-week rule, the daily run and status page), `paper/` ledgers, `tests/test_paper.py`.
- Shadow versions, a per-trade journal of entry conditions, and a monthly learning rule (`mesone/paper/learn.py`).

## cycle-009 — 2026-12-19

The 3:1 swing rule on daily data back to 1999. It failed on Nasdaq 2000–2014; a calm-market filter cut losses.

### Added
- `mesone/daily/` (daily loaders and a conservative daily swing simulator), `mesone/pipeline/run_daily_swing.py`,
  `tests/test_daily_swing.py`.

## cycle-008 — 2026-12-19

The swing entries with a win-often bracket: 75%+ wins and profit after fees, at a ninth of the 3:1 profit.

### Added
- `mesone/pipeline/run_winrate.py`; `audit_taken` accepts the shape list it should audit with.

## cycle-007 — 2026-12-19

Three same-day rules at 3:1. None qualified; the sealed ES period stays sealed.

### Added
- `mesone/sessions/daytrade.py` (`last30`, `last30_trend`, `day_trend_long`), `mesone/pipeline/run_daytrade.py`,
  `tests/test_daytrade.py`.

## cycle-006 — 2026-12-18

Overnight and multi-day holding at 3:1. First rule profitable after costs; champion still NO-TRADE.

### Added
- `mesone/sessions/night.py`: overnight and daytime holding rules with a short placebo.
- `mesone/sessions/swing.py`: multi-day trend-filtered long, placebo short, no-filter long, roll-week guard,
  buy-and-hold comparison.
- `mesone/data/lynx_2026.py`: loader for individual 2026 NQ, ES and RTY contracts.
- `mesone/pipeline/run_night.py` (run 1) and `mesone/pipeline/run_swing.py` (runs 2 and 3, account simulation).
- M2K and RTY instruments. Tests: `tests/test_night.py`, `tests/test_swing.py`.

### Fixed
- `AdaptiveLearner` gains `multi_day` mode: one position at a time across days, and no lesson from a trade until
  it has ended. Without it the learner stacked positions and graded early on multi-day trades.

## cycle-005 — 2026-12-18

One rule sharpened on seen data, then examined once on sealed NQ 2022–2025. Verdict as registered: FAILED.

### Added
- `mesone/pipeline/run_noise_ny.py`: `develop` (four versions on seen data) and `exam` (sealed data, one time).
- `noise_stop` option ("further" or "nearer") on `session_signals`.

## cycle-004 — 2026-12-18

Round-the-clock sessions, scheduled-news inputs and two session-generic entry rules, at 3:1 only.

### Added
- `mesone/sessions/`: session clock and entry/flat masks (Asia, London, New York), 18 session and
  multi-timeframe features, and the `sorb` and `noise` entry rules named per session.
- `mesone/ingestion/econ_news.py`: economic-calendar reader with release-time-safe features.
- `mesone/pipeline/run_sessions.py` and `mesone/pipeline/run_adaptive_3to1.py` (cycle 003b).
- `knowledge/research_notes/`: third-party research note on published strategies and bot failures.
- Tests: `tests/test_sessions.py`, `tests/test_econ_news.py`.

## cycle-003 — 2026-12-18

A learner that is praised for gains and scolded for losses, six bracket shapes, and seven years of Nasdaq data.

### Added
- `mesone/learning/geometry.py`: six bracket shapes, from 3:1 after costs to wide-stop high-win-rate shapes, and
  a table of every signal simulated under every shape.
- `mesone/learning/adaptive.py`: test-then-train learner with praise, scolding, benching and reinstatement,
  daily calibration, and profit-first and win-rate-first goals.
- `mesone/data/hf_nq.py`: loader for NQ one-minute parquet files, by year.
- `mesone/pipeline/run_adaptive.py`: the cycle 003 runner, benchmarks, intervals and audit of chosen trades.
- `tests/test_learning.py`: eight tests, including "learns a planted pattern", "finds nothing in noise" and
  "identical decisions when the future is scrambled".

### Changed
- `mesone/strategies/common.py`: stop-distance limits per symbol (MNQ and NQ: 24 to 320 ticks). MES unchanged.

## cycle-002 — 2026-12-18

Replication of cycle 001 on unseen 2020–2024 data. No strategy, feature, fill rule or risk rule changed.

### Added
- `mesone/data/hf_es.py`: loader for the ES one-minute parquet with exact roll and data-hole exclusions from
  contract identifiers, and a sealed vault (last 25% of tradable days) that it does not return.
- `--dataset` and `--cycle` options on the cycle runner; each cycle keeps its own `dashboard_data.json`.
- `mesone/pipeline/replication_verdicts.py`: verdict logic for the cycle 002 hypotheses, committed before the run.
- `ModelRegistry.bootstrap_no_trade_champion`: records NO-TRADE with true zeros and an undefined payoff.
- `research/exploratory/cycle_002_gate_attribution.py`: exploratory check of the gate result.
- A note in the cycle output when a one-contract book loses more than the starting balance.

### Changed
- `build_context` accepts exclusions supplied by the data source in place of the price-gap roll heuristic.
- Hypothesis evidence strings are rounded.

## cycle-001 — 2026-12-18

First version. Everything was written from scratch in this cycle; there is no earlier code.

### Added
- Core accounting and simulation: instruments, integer tick/cent arithmetic, 3:1 net bracket planner,
  event-driven single-position simulator with conservative fills, delay and cost profiles.
- Data engine: loaders (TopstepX CSV, NinjaTrader bar and tick exports, generic CSV), validation, roll detection,
  session labelling, resampling, same-bar ordering study from one-second data.
- 53 causal features with a prefix-invariance look-ahead test.
- Six baseline strategies: trend_retest, retest_plain, orb, vwap_reversion, failed_breakout, trend_pullback.
- Independent risk engine and persistent SQLite memory with frozen decisions and a hash-chained audit log.
- Trade-quality models (logistic, gradient boosting) with walk-forward validation, calibration and a nested gate.
- Evaluation: metrics, Wilson intervals, day-block bootstrap, deflated Sharpe, multiple-testing allowance,
  champion registry with the 15 promotion rules, audit of the supplied V128/V131/V132 benchmark figures.
- Monte Carlo account simulation (one million 252-day paths in under a minute) and the $10k-to-$500k challenge.
- Independent replay auditor.
- Obsidian vault (46 folders, 79 notes), offline FOMC calendar, static dashboard, cycle runner.

### Fixed after the independent audit
- F-01: maximum adverse and favourable excursion now include the exit fill itself.
- F-05: when several same-side signals arrive on one bar, a rejected first signal no longer discards the rest.
- F-04: sessions are forced flat early enough for the configured exit delay (handled in the pipeline).
- Synthetic bar generator no longer drifts by an hour across daylight-saving changes.

### Open
- F-02, F-03 and F-06 from `reports/audit_findings.md` (minor or cosmetic).
- See `KNOWN_WEAKNESSES.md`.
