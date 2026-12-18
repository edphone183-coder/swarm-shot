# MES One — Cycle 002 report: replication on unseen 2020–2024 data

Date: 2026-12-18

## PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE

**Cycle 001's conclusion held on a dataset seven times larger: no edge. The champion remains NO-TRADE.**

The same six strategies, with nothing changed, were run on 318 new trading days from 2020 to 2024. All six lost
money on the research part and all six lost money on the holdout part. One pre-registered test did come back
positive (the trade-quality gate); a follow-up check showed it is an accounting effect of fixed costs, not market
skill.

**Proxy warning.** This dataset is ES prices. Results use MES contract economics ($1.25 per tick, $7 per round
trip) on those prices. MES tracks the same index on the same tick grid, but these are not MES fills. The data is
third-party and unverified, with no stated licence.

**Bankruptcy, stated plainly.** Run at one contract with no risk engine, the combined research book lost
$12,234.25, more than the entire $10,000 starting balance. An account traded this way would have been wiped out.
The risk engine exists to prevent exactly this: in the sized diagnostic run (opening-range strategy, all limits
active) it refused 298 trades and the account ended at $9,363.25.

---

## The 31 report items

**1. Previous model version.** `cycle-001`. Champion NO-TRADE.

**2. New experimental model version.** `cycle-002`. The strategies, features, model specification and rules are
identical to cycle 001. Only the data source changed.

**3. Exact code changes.** A loader for the new file with exact roll and data-hole exclusions
(`mesone/data/hf_es.py`); `--dataset` and `--cycle` options on the runner; the pre-registered verdict logic
(`mesone/pipeline/replication_verdicts.py`); an explicit NO-TRADE record in the champion registry. No strategy,
feature, fill rule or risk rule was touched.

**4. Research conducted.** The full cycle 001 procedure on new data, six pre-registered replication tests, and one
exploratory follow-up on the gate result.

**5. Hypotheses tested** (`research/PREREGISTRATION_cycle_002.md`, committed before the run):

| | Hypothesis, stated so that passing would overturn cycle 001 | Result |
|---|---|---|
| R1 | At least one strategy is profitable after costs on research, even without its three best days | **Not supported** (0 of 6) |
| R2 | At least one strategy reaches its targets more often than a random walk would | **Not supported** (all six were *below* it) |
| R3 | `trend_pullback` is profitable before costs | **Not supported** (interval −7.9 to +13.4 ticks a day) |
| R4 | The trade-quality model has out-of-sample skill | **Not supported** (ranking slightly better than chance, calibration worse than a constant) |
| R5 | The model's gate beats skipping the same number of trades at random | **Supported as registered; explained away by the follow-up below** |
| R6 | Does the zero-delay opening-range result from cycle 001 recur? (diagnostic) | It does not: −$174.25 with no delay |

**6. Data used.** ES one-minute bars from a Hugging Face mirror, 2020-11-17 to 2024-07-19
(`data/raw/hf_es_continuous_1m/PROVENANCE.md`). Coverage is patchy. 425 tradable days after excluding short
sessions, the first session after each of 14 contract rolls, and the first session after each data hole.

**7. Unique historical dates.** 319 used in this cycle (191 research, 1 embargo, 127 holdout).
**106 further days (2024-02-13 to 2024-07-19) are sealed and were not loaded.** Across both cycles: 378 dates.

**8. Unique completed trades.** 6,728 across the six strategies and both splits. Run one position at a time, the
combined book completed 1,364 research and 873 holdout trades.

**9. Training examples.** 5,220 shadow-trade examples (4,890 scored out of fold).

**10. Number of simulation scenarios.** 66 historical strategy/profile backtests (132 across both cycles).
Separately, and never to be added to historical counts: 1,000,000 Monte Carlo paths resampled from 190 trades.

**11–22. Previous and new headline figures.** The champion did not change, so these compare the same combined
six-strategy book on the two datasets. They are different markets and periods, not a before-and-after of a model
change.

| | Cycle 001 research (35 days, MES 2026) | Cycle 002 research (191 days, ES proxy) | Cycle 002 holdout (127 days) |
|---|---|---|---|
| Win rate | 22.9% (72 of 314) | 21.1% (288 of 1,364; interval 19.0% to 23.4%) | 20.5% (179 of 873) |
| Net profit | −$1,996.75 | −$12,234.25 | −$5,962.25 |
| Maximum drawdown, marked | $2,709.25 | $12,810.75 (exceeds the account) | $6,169.50 |
| Profit factor | 0.80 | 0.67 | 0.69 |
| Expectancy per trade | −$6.36 (−0.15R) | −$8.97 (−0.29R) | −$6.83 (−0.29R) |
| Realised payoff | 2.68 | 2.50 (planned 3.07) | 2.66 |
| Profit before costs | +$201.25 | −$2,686.25 | +$148.75 |
| Costs paid | $2,198.00 | $9,548.00 | $6,111.00 |

Per strategy, standard profile (trades / wins / net):

| Strategy | Research | Holdout |
|---|---|---|
| trend_retest | 937 / 183 / −$7,246.50 | 597 / 112 / −$5,191.50 |
| retest_plain | 1,195 / 232 / −$9,321.25 | 741 / 143 / −$5,302.00 |
| orb | 190 / 71 / −$653.75 | 167 / 44 / −$1,466.50 |
| vwap_reversion | 411 / 48 / −$5,097.00 | 236 / 42 / −$1,282.00 |
| failed_breakout | 816 / 148 / −$8,397.00 | 524 / 105 / −$2,523.00 |
| trend_pullback | 544 / 127 / −$3,188.00 | 370 / 86 / −$2,507.50 |

Champion (NO-TRADE): 0 trades, $0. Official 120,000-trade win rate: 0 of 120,000.

**23. Execution delay sensitivity.** Combined book, research, $7: no delay −$13,602.75 (1,617 trades); one bar
−$12,234.25 (1,364); two bars −$10,769.00 (1,167). Again, delay "helps" only by reducing the number of trades.

**24. Increased cost sensitivity.** Combined book, research, one-bar delay: $4.50 → −$9,291.50; $7 → −$12,234.25;
$12 → −$16,868.25. Negative at every cost level.

**25. Profit concentration.** No profit to concentrate. Without the best day the research result is −$12,586.00;
without the best three, −$13,262.25. 39% of days and 26% of weeks were profitable. Best day +$351.75,
worst −$802.00.

**26. Statistical significance.** The losses are now statistically solid; an edge is not. Before costs, the
combined book's daily profit interval is −30.8 to +7.4 ticks on research and −14.2 to +16.8 on holdout: no skill
in either direction. Targets were reached on 13.5% of research trades against 18.3% for a random walk (z = −4.65)
and 13.7% against 17.4% on holdout (z = −2.83). Part of that gap is mechanical, because trades closed by the clock
cannot reach their targets and the benchmark assumes unlimited time. The before-costs figures do not have that
problem and are the cleaner test.

**27. Software tests passed.** 702 passed, 1 expected failure (the open cosmetic finding F-03), 0 failed.
Independent replay audit: 53,234 trade records, 0 failures, 1,043 heuristic warnings. Audit-log chain intact.

**28. Remaining weaknesses.** `KNOWN_WEAKNESSES.md`. The largest is now structural rather than a lack of data: the
strategy family tested has no edge, and the 3:1-after-costs rule makes fixed costs very expensive.

**29. New discoveries.** `DISCOVERIES.md`, D10 to D13:
- D10: the no-edge result replicates on seven times the data. Two strategies that looked close to break-even in
  cycle 001 were sampling noise.
- D11: before costs, these entry signals earn almost exactly nothing. The whole loss is the toll.
- D12: a gate scored in R can "work" by choosing wide stops. It is cost geometry, not prediction.
- D13: the random-walk target benchmark is biased against strategies with a time limit.

**30. Whether the challenger qualifies for promotion.** No. Nothing qualified as a challenger. NO-TRADE stays.

**31. Next most valuable research direction.** Stop testing this strategy family; two datasets agree. The useful
directions are:
1. Obtain the owner's own data and the prior system's actual entry and exit logic, to find out what produced 58%.
2. Research setups where the stop is wide enough that costs are a small share of risk.
3. Ask the owner whether research (not trading) may explore reward-to-risk below 3:1, since the prior system's
   58% win rate came with a realised payoff near 1.4. The 3:1 rule has not been changed.

---

## The gate result, and why it is not an edge

**What the registered test showed.** The gate kept 1,177 of 4,890 trades. The kept trades lost 173R; a random
selection of the same size would have lost about 317R. The difference, +144R, has an interval of +37R to +257R,
which excludes zero. By the letter of the pre-registration, R5 is supported.

**What the follow-up showed** (`reports/cycle_002/gate_attribution.json`; exploratory, done after seeing the
result):

| | Kept by the gate | Skipped |
|---|---|---|
| Average stop distance | 31.4 ticks | 16.7 ticks |
| Costs as a share of risk | 19% | 29% |
| Profit before costs, per trade | +0.27 ticks | −0.15 ticks |

- The gate chose wide stops. $7 is a smaller fraction of a wide stop, so the same no-skill trade loses less *when
  measured in R*.
- Measured in ticks before costs, where stop width and costs cannot flatter the result, the selection effect is
  +369 ticks with an interval of −3,302 to +4,265. Zero is in the middle of it.
- Stop and target distance alone predict wins better (AUC 0.590) than the model does (AUC 0.537). The model
  found bracket arithmetic, and found it less well than a one-line formula.

**Conclusion.** The model did not learn to predict price. The gated book still loses, and before costs it earns
+1.8 ticks a day with an interval of −28.5 to +32.1.

---

## Disclosures

- The runner was executed twice on this dataset with identical frozen settings. The second run corrected two
  descriptive data-quality notes that had been copied from cycle 001 and were wrong for this file, and added the
  bankruptcy note. No result changed.
- The sealed vault (106 days) has not been loaded by any code.
- The gate follow-up is exploratory and is labelled as such wherever it appears.
- The cycle 002 holdout has now been seen for these six strategies.

---

## WHAT I LEARNED ABOUT TRADING TODAY

### 1. Every trade starts in the hole, and a tight stop digs the hole deeper

Costs are fixed in dollars. Risk is not. On MES with $7 all-in costs:

| Stop | Risk after costs | Costs as a share of that risk |
|---|---|---|
| 2 points | $17 | 41% |
| 4 points | $27 | 26% |
| 8 points | $47 | 15% |
| 15 points | $82 | 9% |

A trader with no edge loses, on average, exactly that share of risk on every trade. In this cycle the skipped
trades averaged a 4-point stop and lost 0.31R each; the kept ones averaged an 8-point stop and lost 0.15R each.
Neither group predicted anything. The difference is the table above.

**What this means in practice:** scalping a micro contract with very tight stops means overcoming a 25% to 40%
handicap on every trade before any skill shows. Wider stops with smaller size carry the same dollar risk and a far
smaller handicap.

### 2. The entries were not bad. They were worth nothing, which costs money

Across 4,890 simulated trades, the average result before costs was −0.05 ticks: zero. Breakout retests,
pullbacks, opening ranges, VWAP reversions and failed breakouts were no worse than random entries, and no better.
Run one position at a time, the combined book lost about $18,200 across both parts of the data, and $15,659 of
that was the cost of trading 2,237 times.

**What this means in practice:** a setup that "looks right" on a chart and a setup with positive expectancy are
different things. The only way to tell them apart is to count, over hundreds of trades, after costs.

### 3. Small samples make ordinary noise look like promise

In cycle 001, `trend_pullback` lost $19.50 on research and made $143.50 on holdout, on 168 trades. It looked like
the one to keep working on. On 914 trades in cycle 002 it lost $3,188.00 and $2,507.50. The opening-range
strategy made $368.75 on cycle 001's holdout and lost $653.75 and $1,466.50 here.

**What this means in practice:** a few dozen good trades prove nothing. This is also why the earlier system's
figures, measured on about 230 to 320 trades after 132 versions, deserve caution.

### 4. Be careful what unit a result is measured in

The gate looked like a real discovery when scored in R and vanished when scored in ticks. R is the right unit for
sizing risk. It is the wrong unit for asking whether a model predicts price, because the stop distance sits in the
denominator and anything that changes the stop changes the answer.
