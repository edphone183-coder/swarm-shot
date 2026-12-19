# Pre-registration — Cycle 007: a day-trading bot at 3:1

Written 2026-12-19, before any of the rules below has been run on market data.

## Why

The owner wants a day-trading bot: positions opened and closed the same day, nothing held overnight. Cycle 006
found a profitable rule only by holding for days. This cycle tests the best-supported same-day ideas, using what
cycles 001–006 showed:

- every trade pays $7, so a rule must earn well over $7 per trade before costs (cycles 001–006);
- the long side earned money before costs in New York hours and the short side lost (cycle 006, D26);
- a 200-day trend filter cut the worst losses (cycle 006, D28).

## The rules (`mesone/sessions/daytrade.py`), no tuned settings

All: one trade per day at most, one micro contract, $7 round trip, one-bar delay, conservative fills, planned
3:1 after costs, flat by 15:55 New York time. Stop = half the usual high-low range of the trade's own window
(median of the previous 20 trading days), as in cycle 006 run 1.

| Rule | Entry | Side |
|---|---|---|
| `last30` | close of the first bar opening 15:25–15:29 | the direction of the move since the previous New York close |
| `last30_trend` | same | same, but only when it agrees with the 200-day trend |
| `day_trend_long` | close of the first bar opening 09:44–09:53 | long, only when the 200-day trend is up |

`last30` is the published "market intraday momentum" effect (Gao, Han, Li and Zhou, *Journal of Financial
Economics* 2018; Baltussen, Da, Lammers and Martens, *Journal of Financial Economics* 2021): the day's move so far
predicts the last half hour, attributed to hedging flows near the close. The papers trade 15:30–16:00; this rule
trades 15:26–15:55 because the project flattens five minutes before the session ends. Read from the papers'
abstracts and earlier notes; the papers' own figures have not been checked here.

## Run 1 — development on seen data

NQ 2015–2025 (MNQ economics) and the unsealed ES period (MES economics). First 120 trading days skipped. Both
datasets have been used many times; NQ's daytime long and the trend filter's effect on multi-day holds are known
(cycle 006). No last-half-hour result and no trend-filtered same-day result has been computed.

**Selection rule:** the rule with the highest NQ net profit among rules whose net profit is above zero on both NQ
and unsealed ES. If none qualifies, the cycle stops and the sealed period stays sealed.

*Predictions:* `last30` above zero before costs on NQ, about 60%; after costs, about 35%. `day_trend_long` above
zero after costs, about 25%.

## Run 2 — the one-time examination

The chosen rule, frozen, on the sealed ES period (the last quarter of the ES file, 2024-02-13 to 2024-07-19, never
loaded by any backtest). All three rules are reported there; the verdict is on the chosen rule only.

- **PASSED, INTERVAL ABOVE ZERO** if its daily net 95% interval is above zero;
- **PASSED (net above zero; interval includes zero)** if net profit is above zero;
- **FAILED** otherwise.

Secondary, same run: the three rules on the 2026 NQ, ES and RTY contracts. Those prices were used by the swing
rule in cycle 006 but by no same-day rule. Reported, not part of the verdict.

## Reported for every rule

Win rate, net and before-cost profit, long and short sides separately, realised payoff, share ending at stop,
target and time, minutes held, drawdown, by year, cost sensitivity, largest days, and the independent audit of
every trade. A check that no trade is held past 15:55.
