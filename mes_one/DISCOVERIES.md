# Discoveries

Each entry states what was measured, on what, and how far it can be trusted.

## D1 — A 3:1 *net* bracket on MES is really a 4:1 to 6:1 *gross* bracket (arithmetic, exact)
With $7 round-trip costs, the target needed for 3:1 net reward-to-risk:

| Stop (points) | Net risk at $7 | Target needed (points) | Gross reward:risk | No-skill hit rate | Target at $4.50 | Target at $12 |
|---|---|---|---|---|---|---|
| 2.00 | $17.00 | 11.75 | 5.88 | 14.3% | 9.75 | 15.75 |
| 3.00 | $22.00 | 14.75 | 4.92 | 16.7% | 12.75 | 18.75 |
| 5.00 | $32.00 | 20.75 | 4.15 | 19.2% | 18.75 | 24.75 |
| 8.00 | $47.00 | 29.75 | 3.72 | 21.1% | 27.75 | 33.75 |
| 10.00 | $57.00 | 35.75 | 3.58 | 21.7% | 33.75 | 39.75 |
| 15.00 | $82.00 | 50.75 | 3.38 | 22.7% | 48.75 | 54.75 |

"No-skill hit rate" is the chance a driftless random walk reaches the target before the stop. A system with no
predictive power wins 14–23% of such brackets and loses exactly its costs on average. **A 75% hit rate on these
brackets would mean being right roughly four times as often as chance.** Tight stops make it worse, not better,
because the fixed $7 is a bigger share of the risk.

## D2 — The six textbook strategies show no skill on this data (measured, preliminary)
Research set (35 days, 314 combined trades): targets hit 17.2% of the time against 19.2% expected from a random
walk (z = −0.89). Holdout (23 days, 201 trades): 16.9% vs 19.2% (z = −0.82). Before costs the combined book made
+$201 (research) and +$790 (holdout); after $7 costs −$1,997 and −$617. Day-block bootstrap intervals on pre-cost
profit include zero for every strategy in both splits. In plain words: these entries are no better than coin flips,
and costs do the rest.

## D3 — The prior system's 58% win rate cannot have come from true 3:1 brackets (inference)
A 3:1 bracket wins about 20% of the time without skill and breaks even at 25%. A 58% win rate with the supplied
realised payoff of about 1.41 means most "wins" were small time-based exits, not targets. The 3:1 rule was a
planning filter there, not the realised payoff. Here, by contrast, 290 of 314 research trades ended at the stop or
the target, so realised payoff (2.68) stayed close to plan — and the win rate fell to 23%.

## D4 — Win rate alone says nothing (arithmetic)
At a 58% win rate the breakeven payoff is 0.72. With 100,000 trades a 58% figure is pinned down to ±0.3 points, so
more of the same trades will never move it toward 75%. It is that system's hit rate, not a stage on the way up.

## D5 — The supplied V128/V132 results are suggestive, not established (audit of supplied numbers)
V128 vs V132 win rates at one-minute delay (57.58% vs 57.98%) differ by z = 0.09: indistinguishable. Each result
looks significant alone (naive t 3.8–5.9), but after allowing for 132+ versions tried on the same ~800 sessions,
between 0 and 7 of the 9 rows survive depending on unverifiable assumptions. Full workings:
reports/benchmark_audit.md.

## D6 — 120,000 genuine out-of-sample trades is unreachable at the prior trade frequency (arithmetic)
At 0.29 trades per session it would take about 413,793 sessions (~1,642 years). Telling 58% from 75% needs only
about 62 independent trades; telling 58% from 60% needs about 4,759.

## D7 — Same-bar stop/target ambiguity is rare at these distances (measured)
With one-second bars (parts of 28 days), only 0.38% of 188,880 hypothetical brackets had stop and target inside
the same minute; where resolvable, the stop came first 80.3% of the time (61 of 76). No trade in cycle 001 was
ambiguous. The simulator's stop-first assumption is mildly conservative and immaterial here.

## D8 — The trade-quality model found nothing, and "gating helps" was an illusion (measured)
Walk-forward logistic model on 1,089 research candidates: AUC 0.576 with a 95% interval of 0.466–0.682, Brier skill
−0.006. Gating raised total R, but only because a losing book was traded less; the selection effect itself was not
distinguishable from zero. Any filter looks good on a losing strategy — that check is now built in.

## D9 — Data hygiene findings (measured)
The source stamps bar OPEN times (proved by rebuilding minutes from seconds: 99.67% exact match). The series rolls
from the March to the June contract over the 13–15 March weekend, producing a false +36-point "gap" (true move
about −13.5 points). MES and ES minute returns correlate 0.986, supporting the data's genuineness.

---

# Cycle 002 (2026-12-18) — ES 2020–2024 proxy data

## D10 — The no-edge result replicates on seven times the data (measured)
All six frozen strategies lost money after costs on 191 research days and again on 127 holdout days
(`reports/cycle_002/REPORT.md`). The two that looked near break-even in cycle 001 were noise: `trend_pullback`
went from −$19.50 / +$143.50 (168 trades) to −$3,188.00 / −$2,507.50 (914 trades); `orb` from +$368.75 on holdout
to −$653.75 / −$1,466.50. **Do not spend further cycles tuning this strategy family.**

## D11 — Before costs these entries earn almost exactly nothing (measured)
4,890 independently simulated candidate trades averaged −0.05 ticks before costs. The combined one-position book's
daily profit before costs has an interval of −30.8 to +7.4 ticks (research) and −14.2 to +16.8 (holdout). The
signals are neither good nor bad; the loss is the cost of trading. A strategy family with zero edge before costs
cannot be rescued by filtering, sizing or exits.

## D12 — A gate scored in R can "work" by preferring wide stops (measured, exploratory)
The pre-registered gate test passed (selection effect +37R to +257R). The follow-up
(`reports/cycle_002/gate_attribution.json`) showed the gate kept trades with stops of 31.4 ticks on average and
skipped trades with 16.7. Costs are 19% of risk for the first group and 29% for the second, so mean R improves
with no prediction at all. In pre-cost ticks the selection effect is +369 with an interval of −3,302 to +4,265.
Stop and target distance alone give AUC 0.590 against the model's 0.537.
**Rule for future cycles: test any model or filter in pre-cost ticks (or dollars at fixed size) as well as in R,
and always compare its AUC with the geometry-only baseline risk ÷ (risk + reward).**

## D13 — The random-walk target benchmark is biased against time-limited trades (reasoning)
The benchmark risk ÷ (risk + reward) assumes a trade runs until it hits one level. Trades closed at 15:55 ET or
after 240 bars cannot reach their target, so observed target rates sit below the benchmark even with no "anti-skill".
Cycle 002's z-scores of −4.65 and −2.83 overstate the shortfall. Pre-cost profit is the unbiased skill test.
A horizon-aware benchmark (simulated random walks with the same time limits) should replace the formula.

## D14 — Fixed costs are a handicap that scales with how tight the stop is (arithmetic)
With $7 costs a no-skill MES trade loses costs ÷ net risk on average: 41% of risk with a 2-point stop, 26% at
4 points, 15% at 8 points, 9% at 15 points. Any future strategy should be designed around stops wide enough that
costs are a small share of risk, with position size reduced to keep dollar risk constant.

## D15 — Win rate is set by the bracket, not by the entry (measured, two datasets)
Cycle 003 took the same signals under six brackets. The win rate ran from 23.5% (3:1 after costs) to 69.3%
(stop three times wider, target at the original stop distance) on NQ, and from 20.5% to 70.4% on ES. Every one
lost money. **A win rate means nothing without the break-even win rate, loss ÷ (loss + win).**

## D16 — A 73% win rate is reachable and loses (measured, two datasets)
The win-rate-first learner won 73.4% of 3,645 NQ trades and 72.5% of 1,168 ES trades, with average win about $24
and average loss about $87. Break-even was about 78%. Net −$19,645.50 and −$6,877.25.

## D17 — The learner chose brackets well and trades no better than chance (measured)
The primary learner's chosen trades earned −0.4 ticks per day (−10.5 to +10.1) against random trades of the same
shape on NQ and −0.5 (−10.1 to +9.5) on ES. Its win-chance estimates were accurate (73% predicted, 73% realised),
which is what a learner with correct base rates and no signal looks like.

## D18 — Scolding losses harder reduces losses by reducing trading (measured on NQ, unclear on ES)
Doubling the weight of the bot's own losses improved net result by $5.02 per day (+0.92 to +9.19) on NQ and by
$4.00 (−5.50 to +13.43) on ES, with about 10% fewer trades. The interval was added after the first run (L5 was
registered as descriptive). Scolding cannot create an edge; taken to its limit it produces NO-TRADE.

## D19 — Locked to 3:1, the learner wins 21–25% and its confidence is not real (measured, two datasets)
With only the 3:1-after-costs bracket the primary learner won 22.5% of 448 NQ trades and 21.0% of 391 ES trades
(break-even 25% planned, about 31% realised). Trades it rated "40% or better" won 24.6% on NQ and 17.9% on ES.
Picking the highest of many noisy estimates overstates every estimate. Scolding cut losses to a tenth of the
take-everything book by refusing 93% of trades; it did not raise the win rate above break-even.

## D20 — Sessions differ sharply, and the quiet ones are the expensive ones (measured, two datasets)
NQ one-minute bars average 7.3 ticks in Asia hours, 9.8 in London hours and 19.5 in New York hours, with volume
53, 121 and 760 contracts per minute. ES shows the same order. A fixed $7 cost is a larger share of every move
at night. Both entry rules lost in Asia hours on both datasets.

## D21 — Session-aware entries at 3:1 reach 35.5% wins on NQ and are close to break-even (measured, one dataset)
The cycle 004 learner won 35.5% of 701 NQ trades (22.5% in cycle 003b) for −$3,259.50; daily result −$1.89
(−4.34 to +0.63). On ES it won 28.8% of 236 and lost $3,110.75. Realised payoff was 1.55, so break-even was 39%.
**A planned 3:1 is not a realised 3:1.**

## D22 — Lead: noise-band momentum in New York hours (exploratory, best of six arms)
Taking every signal: NQ 775 trades, 38.8% wins, +$3,446.50 after costs (+$8,871.50 before). ES 153 trades, 32.7%
wins, −$521.00 after costs (+$550.00 before). Not tested with its own interval, chosen after seeing six arms, and
reported by secondary sources to have weakened after publication. To be tested once on sealed data.

## D23 — News inputs and extra inputs did not help (measured)
Eleven scheduled-news inputs changed the learner's net result by −$1.10 per day (−3.01 to +0.80) on NQ and −$2.82
(−8.73 to +2.92) on ES. With hundreds of trades, more inputs are more ways to fit noise.

## D24 — The New York noise-band rule is break-even on sealed data (measured once, pre-registered: FAILED)
Frozen version B on NQ 2022-01 to 2025-07, never seen before: 512 trades, 35.0% wins (needed 35.3%), −$455.00
after costs, +$3,129.00 before. Daily result −$0.52 (−7.40 to +6.45). The learner on the same period: 329 trades,
34.3%, −$1,202.50. The lead named in D22 did not survive.

## D25 — Seen-data profit shrank to nothing on unseen data (measured)
The same rule made +$3.05 per trade on the data used to choose it and −$0.89 per trade on sealed data. The gap is
the price of choosing the best of six arms and then of four versions. The result flips sign for a cost change of
about $1 per trade, which is finer than costs are known.

## D26 — The long side earns before costs all day and all night; the short side loses (measured, NQ 2015–2025)
One trade a night, long, stop at half the usual range: +$11,834 before costs on 2,411 trades. The same by day:
+$9,705. The mirror-image shorts: −$11,776 and −$4,177. At $7 a trade both longs lose (−$5,043 and −$8,033).

## D27 — Trading less often turned the same drift into a profit after costs (measured on seen data)
Holding for days behind a 200-day trend filter: 314 trades, 37.6% wins, +$25,241 after costs, realised payoff
2.36, drawdown $5,190. Before-cost profit per trade rose from about $5 to about $87 while the fee stayed $7. The
result moves by under $3,000 between a $2.50 and a $12 fee.

## D28 — The swing rule is the market's rise with the worst falls cut, not prediction (measured)
Simply holding one contract made +$32,244 with a $13,289 drawdown. The rule made less and risked less; in 2022 it
lost $2,009 while holding lost $8,997. The trend filter lowered profit and halved drawdown against the same rule
with no filter (+$29,732, drawdown $13,808).

## D29 — On unseen 2026 contracts the frozen rule was profitable, on too few trades to prove (measured once)
33 trades across Nasdaq, S&P and Russell micros: 13 wins, +$8,270, daily interval −$54.95 to +$199.11. Each
market is negative without its five best days. Holding made +$14,870.

## D30 — At $10,000 one micro contract is too large for this rule (arithmetic on the trade list)
Planned risk per trade averaged $312 in 2015–2025 and about $1,000 on MNQ in 2026. The project's 0.5% limit
allowed 0 of 314 trades. A 2% limit allowed 160 and ended at $14,164. One contract regardless ended at $35,241
with single risks up to 8.1% of the account.

## D31 — The learner cannot learn from thirty trades a year (measured, after correcting an error)
Corrected for multi-day trades, the learner took 104 of 314 entries and finished at −$185.50. Its first run-2
figure (+$35,874) came from stacking positions and grading trades before they ended, and is void.

## D32 — Same-day rules earn under $1 per trade before costs (measured, NQ 2015–2025 and ES)
Last-half-hour momentum: +$0.67 per trade before costs over 2,374 trades; with the trend filter +$0.31; a
trend-filtered morning long +$0.91 over 1,956. After $7 they lose $8,838 to $15,017, and they still lose at
$2.50. The published intraday-momentum effect is far smaller than the fee here.

## D33 — The profitable entries win 75%+ with a small target, and keep a ninth of the profit (measured)
Swing entries with the target at one third of the stop: 1,524 trades over five datasets, 77.4% wins, +$9,752.75;
on the sealed ES period 63 trades, 79.4%, +$592.75. On NQ 2015–2025 the same entries made +$2,901.00 this way and
+$25,241.00 at 3:1. Win rate follows the bracket (D15); the profit comes from the entries' drift.

## D34 — The 3:1 swing rule did not work on Nasdaq 2000–2014 (measured once, never-seen years)
Daily QQQ, decisions 1999-11 to 2014-12: 309 trades, 23.3% wins (the no-edge level at 3:1 is about 25%), −$2,388.66,
−$225.66 before costs. SPY 2000–2014: 269 trades, 25.3%, +$1,753.25. Its 2015–2025 profit depended on that
decade's rise.

## D35 — Skipping turbulent markets cuts losses but not losers (measured, unseen years)
The calm filter cut the largest drawdown from $4,212.76 to $1,882.06 (QQQ) and from $1,721.00 to $1,350.25 (SPY),
and the worst trade by 30–52%. Its win rate was 22.9% and 24.9%, slightly below the unfiltered rule.

## D36 — ICT-style patterns, written as exact rules, are near chance at 3:1 (measured, NQ 2015–2025, ES, 2026)
Silver bullet: 1,117 NQ trades, 31.5% wins, +$1.62 a trade before costs, −$6,011.00 after. Judas swing: 1,173
trades, 26.9%, +$4.80 before costs (the best same-day figure so far), −$2,586.00 after; it lost before costs on ES.
