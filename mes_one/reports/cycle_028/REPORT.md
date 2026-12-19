# Cycle 028 — Can a 20-a-day RSI(2) version beat its costs?

Registered before running: `research/PREREGISTRATION_cycle_028.md` (commit `9308c66`); script committed before the
run (`mesone/pipeline/run_hf_grid.py`). Raw numbers: `results.json`; console: `run.log`.

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only. NQ 1-minute bars (New York session), MNQ $2 a
point, one contract. Search 2015–2020, check 2021–2025-07.

## Verdict: NO VERSION

All 24 versions lost money after costs in the search years, at both $2.88 and $7, so none could be chosen.

| Version (search years) | Trades a day | Win % before costs | Gross per trade | Net at $2.88 |
|---|---:|---:|---:|---:|
| Cycle 026 rule (RSI 10/90, exit 5-bar, stop 1.5x) | 20.9 | 60.7 | $0.30 | −$80,665 |
| Highest gross: RSI 5/95, exit 10-bar, stop 3x, with the daily trend | 4.7 | 65.6 | **$0.73** | −$15,004 |
| Most trades: RSI 10/90, exit 20-bar, stop 1.5x | 21.1 | 54.3 | $0.22 | −$84,053 |
| Highest win rate: RSI 10/90, exit 20-bar, stop 3x, daily trend | 9.2 | 67.3 | $0.44 | −$33,489 |

Every filter that made trades better made them rarer. Even the best version makes $0.73 a trade before costs, a
quarter of the $2.88 it costs to trade. The versions that reach 20 trades a day make $0.22–$0.30.

## Conclusion

On one-minute bars, the RSI(2) dip-buying effect is real (55–67% wins in every version) but tiny: well under one NQ
point a trade. Trading it 20 times a day loses because each round trip costs more than the move it catches.
