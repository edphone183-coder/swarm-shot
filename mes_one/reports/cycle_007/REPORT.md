# MES One — Cycle 007 report: day trading at 3:1

Date: 2026-12-19. Simulation only. No broker, no orders, no credentials.

## PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE

## Verdict: no day-trading rule qualified. The sealed period was not opened.

The registered selection rule needed a rule with net profit above zero on both NQ and unsealed ES. None had it,
so, as registered, the cycle stops and the sealed ES period (2024-02-13 to 2024-07-19) stays sealed for a future
rule.

## Run 1 — NQ 2015-06-26 to 2025-07-24 (2,474 days, MNQ economics, one contract, $7, flat by 15:55)

| Rule | Trades | Win rate | Before costs | Per trade before costs | **Net** | Drawdown | Typical hold |
|---|---|---|---|---|---|---|---|
| `last30` (last-half-hour momentum) | 2,374 | 33.3% | +$1,601.50 | +$0.67 | **−$15,016.50** | $15,113.00 | 30 min |
| `last30_trend` (only with the trend) | 1,322 | 32.7% | +$416.00 | +$0.31 | **−$8,838.00** | $8,926.50 | 30 min |
| `day_trend_long` (morning long in uptrends) | 1,956 | 43.8% | +$1,782.50 | +$0.91 | **−$11,909.50** | $12,256.00 | 6 hours |

Daily results: `last30` −$6.07 (−8.16 to −3.92); `last30_trend` −$3.57 (−4.99 to −2.17); `day_trend_long` −$4.81
(−10.43 to +0.78). Realised payoffs 1.43, 1.41 and 1.16 against a planned 3:1: 1–2% of trades reached the target
before the 15:55 exit. At a $2.50 fee all three still lose (−$4,333.50, −$2,889.00, −$3,107.50).

`last30` by year: losing in 9 of 11 years; best 2022 +$492.00. `day_trend_long`: positive only in 2020, 2021 and
2023.

ES 2022-06-16 to 2024-02-12 (199 days, MES economics): `last30` 191 trades, −$1,285.75; `last30_trend` 95,
−$872.50; `day_trend_long` 104 trades, 47.1% wins, **+$357.00** (+$1,085.00 before costs). Only one dataset was
positive for any rule, so none qualified.

Independent audit: 5,742 trades, 0 failures, 0 mismatches. No trade held past 15:55.

## What it means

Every same-day rule tested in seven cycles earns between −$1 and +$1 per trade before costs and pays $7. The
published last-half-hour effect is present only as a few cents a trade in this data, an order too small. Holding
for days (cycle 006) collected about $87 per trade before costs for the same $7. The difference is the size of
the move a trade is open for, not cleverness.

## Report items (short form)

1 previous version `cycle-006`; 2 new `cycle-007` (no candidate); 3 code: `mesone/sessions/daytrade.py`,
`mesone/pipeline/run_daytrade.py`, `tests/test_daytrade.py`; 4–5 three same-day rules, registered in
`research/PREREGISTRATION_cycle_007.md` (commit `fac7c4b`); 6 NQ 2015–2025 and unsealed ES, both seen; 7 no new
dates; 8 5,742 simulated trades; 9 no learner; 10 six scenarios; 11–22 in the table above; 23 one-bar delay
throughout; 24 losing at every fee from $2.50 to $12.00 on NQ; 25 not applicable to losing rules; 26 `last30`
and `last30_trend` daily intervals are below zero; 27 736 tests passed, 1 expected failure; 28 the cost
assumption is unverified (real MNQ costs are probably $2–4 including slippage; the rules lose at $2.50 too);
29 D32; 30 not eligible; 31 next: the swing rule forward on paper, or the owner's own day-trading rules.

## WHAT I LEARNED ABOUT TRADING TODAY

**A day trade's ceiling is the day's range.** On NQ the last half hour moves about $40 a micro contract; the
predictable part of it is cents. A $7 fee is a fixed toll on a small road. Professional intraday traders get
through it with costs of a fraction of a tick, speed, and information that price bars do not contain (order
flow, queue position). This project has none of those and must not invent them.
