# Cycle 016 — the pattern atlas: every pattern, every chart, every market condition, three stop placements

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only. Registered before running:
`research/PREREGISTRATION_cycle_016.md` (commit `9caef80`; stop placements added at the owner's request before any
run). Runner `mesone/pipeline/run_atlas.py`. Full atlas: `atlas.csv` (3,534 rows); checks: `results.json`; log `run.log`.

## Result: NO PATTERN FOUND

- 28 patterns (18 candlestick, 10 chart) × direction × 5 charts × up to 8 market conditions × 3 stop placements =
  **3,534 combinations**, measured on the search years, 3:1 after $7.
- 345 (9.8%) made money in the search years with enough trades. The 20 strongest went to the check years:
  **0 survived** (required p < 0.0025). The exam years were not opened.
- The strongest search-year result was only t = 1.87 (NQ 1-hour, sell a bearish harami in a downtrend: 139 trades,
  +$3,956), which made +$285 in the check years. Closest call: QQQ daily, buy a bullish engulfing in turbulent
  markets with the wide stop: +$1,528 on 38 search trades, +$3,433 on 14 check trades (p = 0.054).

## Where the stop should go (average result per trade, in units of risk, search years, all patterns)

| Chart | Usual-range stop | Structure stop (behind the pattern) | Wide stop (2× ATR) |
|---|---|---|---|
| NQ 15-minute | −0.22 | −0.22 | **−0.12** |
| NQ 1-hour | −0.13 | −0.15 | **−0.07** |
| QQQ daily | −0.22 | −0.19 | **−0.09** |
| SPY daily | −0.18 | −0.15 | **−0.08** |
| QQQ weekly | **−0.01** | −0.15 | −0.10 |

On every chart except weekly, the wide stop lost the least: tighter stops are hit by ordinary noise and pay the $7
cost on a smaller risk. The structure stop that most traders use ("just below the pattern's low") was no better than
the usual-range stop. All averages are negative: across all patterns, trading them at 3:1 lost money.

## What else the atlas learned (search years, all-conditions cells)

- Worst patterns: shooting star (−0.33 R), broadening top, three black crows, bearish engulfing, evening star — mostly
  sell signals in markets that rose over these years.
- Least bad: dark cloud cover, 20-bar breakout, inverse head-and-shoulders, piercing line, bullish engulfing (all
  between −0.06 and −0.02 R: close to break-even, not profitable on average).
- Market condition mattered less than the pattern or the stop: averages ranged from −0.18 R (last two hours) to
  −0.11 R (downtrend).

## Champion

Unchanged: NO-TRADE remains the champion; the paper-traded main version stays C_calm 3:1.
