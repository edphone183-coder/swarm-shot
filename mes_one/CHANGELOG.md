# Changelog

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
