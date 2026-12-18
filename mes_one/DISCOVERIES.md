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
