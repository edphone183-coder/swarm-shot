# Cycle 026 — Can the RSI(2) rule trade 20 times a day?

Registered before running: `research/PREREGISTRATION_cycle_026.md` (commit `cf3a733`); script committed before the
run. Raw numbers: `results.json`; console: `run.log`.

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only. NQ 1-minute data 2015–2025 (MNQ, $2 a point),
New York session, one contract, the daily RSI(2) rule translated bar-for-day with longs and mirrored shorts.

## Verdict: FAILS on every bar size

| Bars | Trades | Per day | Win rate before costs | Average move per trade | Net per trade at $2.88 | Net per trade at $7 | Net at $7, 2015–2019 / 2020–2025 |
|---|---:|---:|---:|---:|---:|---:|---|
| 1 minute | 55,081 | **20.9** | **60.4%** | +0.11 pts (+$0.22) | −$2.66 | −$6.78 | −$173,763 / −$199,617 |
| 5 minutes | 11,102 | 4.2 | 59.8% | +0.55 pts (+$1.10) | −$1.78 | −$5.90 | −$34,239 / −$31,216 |
| 15 minutes | 3,702 | 1.4 | 56.2% | −0.63 pts (−$1.26) | −$4.14 | −$8.26 | −$13,068 / −$17,517 |

Longs and shorts behave alike (1-minute: longs 61.0% wins, shorts 59.7%; both lose after costs).

## What this shows

On 1-minute bars the rule trades about 21 times a day and wins 60% of the time before costs, which looks like the
owner's target and the ChatGPT bot's 58%. But the average trade makes **22 cents** before costs, while each round
trip costs $2.88 to $7. One contract would have lost about **$146,000 at realistic costs and $373,000 at $7** over
eleven years. The 60% win rate is real, but a small mean-reversion edge, and it is far smaller than the cost of
trading it. This matches every earlier intraday cycle in this project.

To trade 20 times a day profitably, each trade would have to make more than its cost: at least about 1.5 NQ points
($2.88) to 3.5 points ($7) on average, ten to thirty times what this rule makes per trade.

## Consequences

None. The paper trader stays on the daily rule. No high-frequency version will be added without a rule whose
average trade beats its costs on unseen data.
