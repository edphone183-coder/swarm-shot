# Pre-registration — Cycle 015: an automatic research loop that learns from its failures

Written 2026-12-19, before the loop has been run on market data. What is fixed here is the PROCEDURE; the loop
chooses the rules itself.

## Why

The owner asks for a bot that scans every timeframe, knows every indicator, "develops after each failure" and keeps
testing until it is perfect. An endless search on the same history will always find rules that look perfect on
that history by luck (overfitting). So the loop may search as much as it likes on one part of the data, and its
best rules are then judged on later data it never searched, with a correction for how many rules it tried.

No third-party trading software is installed: all indicators are written in this project (`mesone/autoresearch/`)
and tested to use only past data.

## Charts (timeframes) and data

| Series | Bars | Data | Contract economics |
|---|---|---|---|
| NQ_15m | 15-minute, New York session 09:30–16:00 | NQ 1-minute 2015–2025 (`data/raw/hf_nq_1min`) | MNQ $2 per point |
| NQ_60m | 1-hour, same session | same | MNQ |
| QQQ_1d | daily | QQQ 1999–2024 | MNQ via $80 per $1 |
| SPY_1d | daily | SPY 2000–2019 | MES via $50 per $1 |
| QQQ_1w | weekly (from daily) | QQQ 1999–2024 | MNQ via $80 per $1 |

Intraday trades are day trades: entry no earlier than the next bar's open, exit by the close of the day's last bar.

## Indicators (~35, `mesone/autoresearch/indicators.py`)

Returns over 1/5/20/60 bars; distance from 20/50/200-bar averages; 20-bar average slope; MACD line and histogram;
RSI(2), RSI(14); Stochastic %K(14) and %K(5); Bollinger %B and width; CCI(20); ATR(14) relative to price; ATR(5)/ATR(50);
ADX(14) and +DI−−DI; Donchian position (20, 55); distance from the 252-bar high; volume z-score; on-balance-volume
slope; bar range vs ATR; close location in the bar; opening gap; up/down streak; Ichimoku base-line distance and
conversion/base spread. Other timeframes as context: intraday bars get the previous day's distance from its 200-day
average, previous day's RSI(14) and minutes since the open; daily bars get the last completed week's distance from its
40-week average and weekly RSI(14), plus the day of the week.

## Trades

Decision at the close of bar i, entry at the open of bar i+1, one contract, one position at a time per rule. Stop at
1× the usual bar range (median high − low of the last 20 bars; at least 6 NQ points intraday) beyond the decision
close; target 3:1 after the $7 cost from the fill; gap and same-bar rules as cycle 014 (stop first). Maximum hold:
15m 16 bars, 60m 7 bars (both also end at the day's last bar), daily 20 bars, weekly 12 bars.

## Splits (per series, by time)

Search: first 60% of bars. Check: next 20%. Final exam: last 20%. A trade counts in a part only if it is decided
and finished inside it. Indicator band edges (quintiles) are computed from the search part only.
Disclosure: earlier cycles have already looked at all of these years with other rules, so the check and exam parts
are unseen by this loop, not by the project. Truly unseen data only comes from paper trading forward.

## The loop

A rule is: long or short, plus 1–3 conditions, each "indicator in band", bands = one of the 5 quintiles or the
bottom/top two quintiles. Fitness on the search part = t-statistic of the per-trade result in risk units (mean /
standard deviation × √trades), only if net > 0 and trades ≥ the minimum (15m/60m 100, daily 40, weekly 20); else
it fails.
- Generation 0: every single-condition rule.
- Each next generation: the 15 fittest distinct rules are parents; each gets 12 children (add a condition, move a
  band to a neighbour, widen/narrow a band, drop a condition); a rule already tried is never tried again.
- **Failure memory:** every rule tried updates each of its indicators' record (tried / failed). The indicator added in
  a mutation is drawn with weight (successes + 1) / (tries + 2), so indicators that keep failing are tried less.
  The run writes what it learned (which indicators kept failing, which kept helping) to its report.
- Stop after 20 generations, or earlier if the best fitness has not improved by 0.05 in 4 generations.
- Random choices use a fixed seed (2026) so the run can be repeated exactly.

## Pass marks

- **Check:** the 10 fittest distinct rules of each series are run once on the check part. A rule survives if it has
  at least a third of the minimum trades, net > $0, and a one-sided t-test of mean result > 0 with
  p < 0.05 / 50 (10 rules × 5 series, Bonferroni).
- **Final exam:** survivors only, once, on the exam part: net > $0 at $7 and the same t-test with
  p < 0.05 / (number of survivors).
- A rule passing both → "PASSED: worth paper trading". If none survives, the result is "NO RULE FOUND", and that is
  reported as the result. The exam part of a series is only looked at for that series' survivors.
