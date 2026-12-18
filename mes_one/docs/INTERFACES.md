# MES One — module contracts (binding for every contributor and agent)

Project root: `/home/user/swarm-shot/mes_one/`. Python package: `mesone`. Run tests from the project
root: `python -m pytest tests/test_<yours>.py -q`. Python 3.13; available libraries: numpy, pandas,
scipy, scikit-learn, hypothesis, pyarrow, pytest, stdlib (sqlite3, zoneinfo, decimal, hashlib…).
**Do not install anything else. Do not run git. Do not edit files outside the paths you own.**
If you believe a file you do not own (especially `mesone/core/*`) has a bug, do NOT edit it — describe
the bug precisely in your final reply.

## Non-negotiable integrity rules
1. **Simulation only.** No broker connections, no order routing, no credentials, no network calls.
2. **Never fabricate results.** Tests may use synthetic data, but anything synthetic must be labelled
   synthetic in code, file names and outputs. Never write performance numbers you did not compute.
3. **No look-ahead.** A value used for a decision at bar `i` may depend only on bars `0..i` (bar `i`
   completed). Every feature/strategy module must ship a prefix-invariance test: computing on
   `bars.slice(0, n)` must give identical values at indices `< n` as computing on the full series.
4. **Never choose a trade direction at random**, never use martingale/recovery sizing, never drop
   losing trades, never reset balances to hide failure.
5. Integer ticks for prices, integer cents for money (see `mesone/core/instruments.py`).
6. Type-annotated, documented, deterministic (explicit seeds). No placeholder functions that pretend
   to work: if something cannot be done with available data, raise `NotImplementedError` with a
   clear message or return an explicit "unavailable" status.

## Core (already written — read these files first, they are short)
- `mesone/core/instruments.py` — `Instrument`, `get_instrument("MES")`, tick/cents arithmetic.
- `mesone/core/types.py` — `Bars`, `Signal`, `ExecConfig`, `BracketPlan`, `Trade`, `Rejection`, `RiskGate`.
  `Bars.ts[i]` = UTC epoch seconds of bar OPEN; data available at `ts[i] + bar_seconds`.
- `mesone/core/bracket.py` — `plan_bracket(...)`, `min_reward_ticks(...)` (3:1 NET rule).
- `mesone/core/simulator.py` — `simulate_trade(...)`, `run_backtest(...) -> BacktestResult(trades, rejections, cfg, start_equity_cents)`.
- `mesone/core/timeutil.py` — `to_local`, `et_minute_of_day`, `trading_day` (YYYYMMDD int; day starts 18:00 ET), `iso_week`.
- `mesone/core/synthetic.py` — `make_bars(days, seed, edge=0.0, rth_only=False)` SYNTHETIC martingale bars for tests.
- `tests/test_core.py` — examples of how everything is used.

## Real data available locally (third-party, unverified, small)
`data/raw/topstepx_github/` (git-ignored; see PROVENANCE.md there):
`MES_1min_20260120_20260415.csv`, `ES_1min_…csv` (~84k bars each), `MES_tick_20260309_20260415.csv` /
`ES_tick_…csv` (actually ONE-SECOND OHLCV bars, ~520k rows), plus 5min/15min/30min/1h/4h/daily files.
CSV columns: `datetime,open,high,low,close,volume`, timestamps UTC, e.g. `2026-01-20T13:27:00`.
Whether the timestamp marks the bar open or close is NOT documented — the data module must determine it.

## Module ownership and required public API

### DATA — `mesone/data/`, `tests/test_data*.py`, `reports/data_quality.*`
```python
load_topstepx_csv(path, symbol: str, bar_seconds: int = 60) -> Bars     # ts = bar OPEN (convert if file uses close)
load_ninjatrader_export(path, symbol, tz="America/New_York", bar_seconds=60) -> Bars   # NT8 "yyyyMMdd HHmmss;O;H;L;C;V", stamps are bar END
load_generic_csv(path, symbol, ts_col, tz, stamp="open"|"close", ...) -> Bars
load_default(symbol="MES") -> Bars                 # the local 1-minute file above; raises FileNotFoundError with guidance
load_seconds(symbol="MES") -> Bars                 # the 1-second file (bar_seconds=1)
validate_bars(bars) -> DataQualityReport           # dataclass with .to_dict(); gaps, zero/neg volume, outliers, session coverage per trading day, suspected contract-roll jumps
session_labels(ts) -> np.ndarray[str]              # 'asia','london','us_premarket','rth_open','rth_morning','rth_midday','rth_afternoon','rth_close','post_close','maintenance'
                                                   # computed with zoneinfo from Asia/Tokyo, Europe/London, America/New_York local times (US/UK DST mismatch handled)
rth_mask(ts) -> np.ndarray[bool]                   # 09:30 <= ET < 16:00
can_enter_mask(ts, last_entry_et="15:30", rth_only=True) -> np.ndarray[bool]
force_flat_mask(ts, flat_et="15:55") -> np.ndarray[bool]   # True on bars at/after the flat time within each trading day (and on the last bar before any data gap > 30 min)
resample(bars, seconds) -> Bars                    # only COMPLETE higher-timeframe bars
last_completed_htf_index(bars, htf: Bars) -> np.ndarray[int]   # for each base bar i, index of the newest htf bar fully available at ts[i]+bar_seconds, or -1
resolve_same_bar(sec: Bars, minute_open_ts: int, side, stop_ticks, target_ticks, through_ticks=1) -> str   # 'stop'|'target'|'neither'|'ambiguous'|'no_data' using genuine 1-second bars
```

### FEATURES + STRATEGIES — `mesone/features/`, `mesone/strategies/`, `tests/test_features*.py`, `tests/test_strategies*.py`
```python
compute_features(bars) -> pandas.DataFrame          # one row per bar, RangeIndex aligned with bars, numeric columns only, NaN during warm-up
assert_causal(fn, bars, n_checks=8, seed=0) -> None # prefix-invariance checker, raises AssertionError naming the leaking column
all_signals(bars, feats, strategies: list[str] | None = None) -> list[Signal]
STRATEGIES: dict[str, Callable[[Bars, DataFrame], list[Signal]]]
```
Each `Signal.features` must hold a flat dict of JSON-serialisable numbers describing the decision
context (it is the ML feature snapshot and the journal record). Use only `mesone.core` (not `mesone.data`).

### RISK + MEMORY — `mesone/risk/`, `mesone/memory/`, `tests/test_risk*.py`, `tests/test_memory*.py`
```python
RiskConfig(...)  ;  RiskEngine(config, start_equity_cents)      # implements core.types.RiskGate
    .size(ts, risk_per_contract_cents) -> (qty, reason)  ;  .on_close(ts, net_pnl_cents)
    .state() -> dict ; .kill(reason) ; persistent save/load (JSON, atomic write)
MemoryStore(path)                                              # SQLite
    .start_experiment(name, config: dict, dataset_hash, code_version, category) -> experiment_id
    .record_decision(experiment_id, signal, bars_ts, frozen_prediction: dict | None) -> decision_id   # written BEFORE the outcome
    .record_trade(experiment_id, decision_id, trade, extra: dict | None) ; .record_rejection(experiment_id, rejection)
    .trades(experiment_id) -> list[dict] ; .similar(features: dict, before_ts: int, k=20) -> list[dict]
    .audit_append(event: dict) ; .audit_verify() -> bool        # hash-chained, tamper-evident
classify_trade(trade_dict, post_exit_path: dict | None) -> dict   # mistake / decision-quality taxonomy
calculate_reward(...) -> float
```

### EVALUATION — `mesone/evaluation/`, `mesone/research/`, `tests/test_evaluation*.py`, `tests/test_research*.py`
```python
compute_metrics(trades: list[Trade], start_equity_cents, label: str, category: str) -> dict   # everything in the directive's analytics list that trades support
daily_pnl(trades) -> pandas.Series (index trading_day int)
concentration_diagnostics(trades) -> dict          # excl best 1/3/5 days, best week, median day, % profitable days…
official_120k_winrate(wins, completed) -> dict     # wins/120000, with "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE" until completed >= 120000
wilson_interval, stationary_bootstrap_ci, probabilistic_sharpe, deflated_sharpe, pbo_cscv, reality_check   # mesone/evaluation/stats.py
assess_candidate(candidate: dict, champion: dict) -> dict      # strict 15-rule promotion; rejects missing/NaN
ModelRegistry(path)                                # champion/challenger registry with content hashes, promotion + rejection history
audit_supplied_benchmarks() -> dict                # mathematical audit of the user-supplied V128/V131/V132 numbers
run_account_paths(daily_r: list[np.ndarray] | trades, n_paths, ...) -> dict    # vectorised, path-dependent Monte Carlo with integer contracts
challenge_10k_to_500k(...) -> dict
```

### MODELS — `mesone/models/`, `tests/test_models*.py`
```python
build_dataset(trades: list[Trade]) -> (X: DataFrame, y: ndarray, r: ndarray, day: ndarray, ts: ndarray)   # from Signal.features of shadow trades
walk_forward(X, y, r, day, model="logit"|"gbm", n_splits, embargo_days=1, ...) -> WalkForwardResult      # out-of-fold calibrated probabilities, Brier, log-loss, AUC, reliability table
select_threshold_nested(...)                       # EV threshold chosen on training folds only
save_checkpoint / load_checkpoint                  # with sha256 + metadata
```

### AUDIT — `mesone/audit/`, `tests/test_audit*.py`
Independent replay auditor: must NOT import `mesone.core.simulator` or `mesone.core.bracket`.
```python
trade_to_record(trade, inst) -> dict               # plain floats/ints only
audit_trade(record: dict, raw: dict[str, np.ndarray], rules: dict) -> list[str]   # [] if consistent, else discrepancy messages
audit_backtest(trades, bars, cfg, inst) -> dict    # {"checked": n, "failed": k, "discrepancies": [...]}
```
