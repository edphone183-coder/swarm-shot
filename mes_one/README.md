# MES One

A simulation-only research system for Micro E-mini S&P 500 (MES) futures, written from scratch in Python.
It never connects to a broker, never places orders and has no code path that could.

**Current result (cycles 001 to 005): no trading edge has been established. The protected champion is NO-TRADE.**
The owner's rule is 3:1 reward-to-risk. The best rule found (noise-band momentum in New York hours) was examined
once on sealed 2022–2025 data and came out at break-even: 35.0% wins where 35.3% was needed, −$455 on 512 trades.
Six rule-based strategies lost money after costs on 58 days of 2026 data and again, unchanged, on 318 days of
2020–2024 data. All figures are preliminary against the 120,000-trade standard the project sets itself.

## Start here

| To do this | Read or run |
|---|---|
| Understand where the project stands | `PROJECT_STATE.md` |
| Read the latest report | `reports/cycle_005/REPORT.md` (earlier: `cycle_004` … `cycle_001`) |
| See the dashboard | open `reports/dashboard.html` in a browser |
| See what is weak or missing | `KNOWN_WEAKNESSES.md` |
| See what was learned | `DISCOVERIES.md`, `RESEARCH_HISTORY.md` |
| Open the knowledge vault | open `knowledge/vault/MES ONE — Trading Intelligence Academy` as an Obsidian vault |

**Latest result:** `reports/cycle_006/REPORT.md` — a multi-day long rule is the first to make money after
costs (+$25,241 on seen data, +$8,270 on 33 unseen trades). It is not proven and the champion is still NO-TRADE.

**Paper trading:** `paper/STATUS.md` (simulated, updated each weekday after the close).

## Run it

```bash
cd mes_one
pip install -r requirements.txt
python -m pytest -q                                   # full test suite
python -m mesone.pipeline.run_cycle                   # cycle 001 on the 2026 MES sample (about 3 minutes)
python -m mesone.pipeline.run_cycle --dataset hf_es --cycle 002   # 2020–2024 ES proxy (about 8 minutes)
python -m mesone.pipeline.run_adaptive                # cycle 003 learner on NQ 2015–2021 and ES (about 4 minutes)
python -m mesone.dashboard.build reports/dashboard_data.json reports/dashboard.html
```

The cycle needs market data in `data/raw/`. Raw third-party data is deliberately not committed; see
the `PROVENANCE.md` file in each folder under `data/raw/` for how to fetch the samples used so far, and
`mesone/data/loaders.py` (`load_ninjatrader_export`) for loading your own NinjaTrader exports.

## Layout

```
mesone/core         instruments, integer tick/cent accounting, 3:1 net bracket, event-driven simulator
mesone/data         loaders, validation, sessions, resampling, same-bar study
mesone/features     causal features (53 columns) with a look-ahead test harness
mesone/strategies   six transparent rule-based baselines
mesone/risk         independent risk engine (integer contracts, daily/weekly limits, drawdown halt)
mesone/memory       SQLite store: decisions frozen before outcomes, hash-chained audit log
mesone/models       trade-quality models, walk-forward validation, drift monitoring
mesone/learning     research only: bracket shapes and the praised-and-scolded adaptive learner
mesone/sessions     research only: Asia/London/New York sessions, session features and entry rules
mesone/evaluation   metrics, statistics, champion registry and the 15 promotion rules
mesone/research     Monte Carlo account simulation, $10k-to-$500k challenge
mesone/audit        independent replay auditor (shares no code with the simulator)
mesone/knowledge    vault indexer and note writer
mesone/ingestion    offline economic calendar (FOMC dates)
mesone/pipeline     the cycle runners (run_cycle, run_adaptive)
mesone/dashboard    static dashboard generator
```

## Rules the code enforces

- Prices are integer ticks and money is integer cents. Contracts are whole numbers.
- A decision made at the close of a bar can fill no earlier than the open of the next bar.
- A trade is taken only if the planned reward, after costs, is at least three times the planned risk, after costs.
- Stops fill at the stop or worse. Targets fill only when price trades through them. If a bar touches both, the stop
  is assumed first.
- The risk engine has the last word on every order and cannot be overridden by a strategy or model.
- Decisions are written to the store before their outcomes exist, and the audit log is hash-chained.
- Historical, Monte Carlo, synthetic and shadow statistics are kept in separate categories and never added together.
