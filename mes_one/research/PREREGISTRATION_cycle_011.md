# Pre-registration — Cycle 011: ICT-style patterns at 3:1

Written 2026-12-19, before any ICT rule has been run on market data.

## Why

The owner asked to teach the bot ICT patterns ("Inner Circle Trader": fair value gaps, liquidity sweeps, kill
zones, silver bullet). Videos cannot be watched from this environment; the rules below are written from the
concepts' widely published written definitions, as exact rules. ICT teaching says these patterns show what
institutions are doing. One-minute price bars cannot confirm that, and this project does not claim it: the test is
only whether the patterns, defined exactly, make money at 3:1 after $7 fees.

## Rules (`mesone/sessions/ict.py`)

New York time, 5-minute candles from 1-minute bars, one trade per day per rule, entry at the next 1-minute open
(plus the standard one-bar delay), flat by 15:55, target 3:1 after costs, the project's usual minimum and maximum
stop distances (NQ: 6 to 80 points).

- **Overnight range:** high and low from 18:00 to 09:30. Liquidity "taken" when New York trades beyond it.
- **Fair value gap (FVG):** bullish when candle k's low is above candle k−2's high; bearish when candle k's high is
  below candle k−2's low.
- **`ict_silver_bullet`:** in the 10:00–11:00 window, the first FVG that forms after the opposite side's liquidity
  was taken (bullish after the overnight low was broken, bearish after the high). Stop beyond the two candles
  before the gap.
- **`ict_judas`** (Judas swing): in 09:30–10:30, the first 5-minute candle that closes back inside the overnight
  range after New York broke out of it; trade back into the range. Stop one tick beyond the extreme of the false
  break.

## Data

NQ 2015–2025 (MNQ economics) and ES 2020–2024 unsealed part (MES): both used many times before, but no ICT rule
has been run on them. 2026 NQ, ES and RTY contracts: used by other rules, not by these.

## Verdict per rule

PASSED if NQ net profit's daily 95% interval is above zero and net profit is above zero on ES and on the three
2026 markets together. MIXED if NQ net profit is above zero otherwise. FAILED if not.

*Predictions:* both FAILED (70%). Every same-day rule tested so far earned under $1 per trade before costs (D32).

Reported: trades, win rate, net and before costs, long and short sides, realised payoff, how trades ended,
drawdown, by year, cost sensitivity, and the independent audit of every trade.
