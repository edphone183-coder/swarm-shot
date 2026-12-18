# MES One — Cycle 001 report

Date: 2026-12-18

## PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE

**No trading edge was found. The protected champion is NO-TRADE.** None of the project's performance targets
(75% win rate, 3:1 realised, $10,000 to $500,000) is met or close. The platform that would detect an edge if one
existed is built, tested and independently audited.

Statistics are kept in separate categories throughout. Nothing below labelled Monte Carlo or synthetic is a
historical trade.

---

## The 31 report items

**1. Previous model version.** None. This is the first cycle of a from-scratch build.

**2. New experimental model version.** `cycle-001`: six rule-based strategies behind a 3:1 net bracket planner,
with an optional trade-quality gate (off). Registry version `968ded4f…`, strategy NO-TRADE.

**3. Exact code changes.** The whole codebase is new: see `CHANGELOG.md` and the git history on branch
`claude/eloquent-cray-w27pog`. Changes made in response to the independent audit: F-01, F-04, F-05
(`reports/audit_findings.md`).

**4. Research conducted.** Ten experiments, listed in `RESEARCH_HISTORY.md`: six baselines, a 3×3 cost and delay
matrix, a skill test against a random walk, a trade-quality model, a gating test, a trend-filter test, a same-bar
ordering study, a single frozen holdout evaluation, a Monte Carlo account simulation, and an audit of the supplied
V128/V131/V132 figures.

**5. Hypotheses tested.**

| | Hypothesis | Result |
|---|---|---|
| H1 | Each baseline is profitable after costs on the research set | Not supported (0 of 6) |
| H2 | The 30-minute trend filter improves the breakout retest | Inconclusive |
| H3 | Profit falls steadily as entry is delayed 0, 1, 2 bars | Inconclusive (true for 1 of 6) |
| H4 | The shortfall against 3:1 comes from time and session exits | Not supported |
| H5 | A walk-forward trade-quality model has out-of-sample skill | Not supported |
| H6 | Gating trades with that model improves results | Not supported |

**6. Data used.** MES one-minute bars from a public GitHub mirror of TopstepX data, 2026-01-20 to 2026-04-15.
Third-party, unlicensed and unverified. ES bars from the same source were used only as a cross-check (minute-return
correlation 0.986). One-second bars were used only for the same-bar study.

**7. Unique historical dates.** 59 (58 tradable: 35 research, 23 holdout; 1 embargo).

**8. Unique completed trades.** 1,393 across all six strategies and both splits at the standard profile. Run one
position at a time, the combined book completed 314 research and 201 holdout trades.

**9. Training examples.** 1,089 shadow-trade examples for the trade-quality model.

**10. Number of simulation scenarios.** 66 strategy/profile backtests on historical data. Separately, and not to
be added to anything historical: 1,000,000 Monte Carlo account paths (252 million path-days) resampled from 101
trades over 35 days.

**11–22. Previous and new headline figures.** There is no previous version, so "previous" is empty. "New" is shown
for the combined six-strategy book, since the champion itself does not trade.

| | Previous | Research (35 days) | Holdout (23 days) |
|---|---|---|---|
| Win rate | — | 22.9% (72 of 314; 95% interval 18.6% to 27.9%) | 23.4% (47 of 201) |
| Net profit | — | −$1,996.75 | −$617.00 |
| Maximum drawdown, marked to market | — | $2,709.25 | $1,356.75 |
| Profit factor | — | 0.80 | 0.90 |
| Expectancy per trade | — | −$6.36 (−0.15R) | −$3.07 |
| Realised payoff (average win ÷ average loss) | — | 2.68 (planned 3.15) | — |

Champion (NO-TRADE): 0 trades, $0, no drawdown. Official 120,000-trade win rate: 0 of 120,000.

For reference only, the prior system's supplied and unverified figures at a one-minute delay: V128 231 trades,
57.58%, +$3,984.25; V132 307 trades, 57.98%, +$4,767.25. These were measured on different data and are not
comparable with the table above.

**23. Execution delay sensitivity.** Combined book, research set, $7 costs: no delay −$2,067.00 (346 trades),
one bar −$1,996.75 (314), two bars −$1,063.50 (233). Losses shrink with delay only because fewer trades are taken.

**24. Increased cost sensitivity.** Combined book, research set, one-bar delay: $4.50 → −$1,612.00;
$7 → −$1,996.75; $12 → −$2,535.00. Negative at every cost level, including the cheapest.

**25. Profit concentration.** There is no profit to concentrate. Removing the best day moves the research result
from −$1,996.75 to −$2,478.00; removing the best three, to −$3,314.00. 31% of days and 25% of weeks were
profitable. Best day +$481.25, worst day −$633.00.

**26. Statistical significance.** Nothing is significant in the direction of an edge. Targets were hit on 17.2% of
research trades against 19.2% expected from a random walk (z = −0.89); holdout 16.9% against 19.2% (z = −0.82).
Before costs, every strategy's day-block confidence interval includes zero. With 66 evaluations, luck alone would
be expected to produce a best t-statistic near 2.4, and nothing reached it on the positive side.

**27. Software tests passed.** 699 passed, 1 expected failure (the open cosmetic finding F-03), 0 failed. Independent replay audit: 11,260 trade records, 0 failures,
197 heuristic warnings. Audit-log hash chain intact.

**28. Remaining weaknesses.** Ranked in `KNOWN_WEAKNESSES.md`. The top three: no demonstrated edge; far too little
data; the data is third-party and unverified.

**29. New discoveries.** `DISCOVERIES.md`, D1 to D9. The most useful:
- D1: at $7 costs, a 3:1 *net* bracket on MES is really a 4:1 to 6:1 *gross* bracket.
- D3: the prior system's 58% win rate cannot have come from true 3:1 brackets.
- D8: "the model gate improved results" was an illusion caused by trading a losing book less.

**30. Whether the challenger qualifies for promotion.** No. Nothing had positive expectancy on the research set, so
no challenger was put forward and NO-TRADE was installed by the pre-registered rule.

One point needs the owner's decision. A NO-TRADE champion has zero drawdown, and rules 4 and 5 forbid any increase
in drawdown. As written, no trading system can ever replace NO-TRADE. The rules have not been relaxed; see
"Open decision for the owner" in `PROJECT_STATE.md`.

**31. Next most valuable research direction.** More data, before anything else. The owner's roughly 800 NinjaTrader
sessions would multiply the sample by about fourteen. The six frozen strategies can then be re-run unchanged, which
is a true out-of-sample test. After that: study why the prior system's trades paid about 1.4:1, since that is where
its 58% came from.

---

## What works

- Integer tick and cent accounting, the 3:1 net bracket planner, and the event-driven simulator with conservative
  fills, delays and costs.
- Data loading and validation, including roll detection and NinjaTrader loaders (not yet exercised on real exports).
- 53 features with a test that fails if any of them looks ahead.
- The risk engine: whole contracts only, daily and weekly loss limits, drawdown halt, no martingale.
- Persistent memory with decisions frozen before outcomes and a tamper-evident audit log.
- Walk-forward model validation, the champion registry and the 15 promotion rules.
- Monte Carlo at about five million path-days per second.
- An independent auditor that re-derives every trade from raw bars.
- The Obsidian vault (79 notes), the static dashboard, and the one-command cycle runner.

## What is incomplete

- No edge, so no trading model.
- Regime model, stop/target excursion model, entry-timing model, reinforcement learning, chart-image learning:
  not built.
- News: only an offline FOMC schedule. No live or historical news feed.
- No tick or order-book data, so nothing about order flow is modelled or claimed.
- The dashboard is a generated static page, not a live application.
- Monte Carlo sensitivity grids are not implemented.
- Three minor audit findings remain open (F-02, F-03, F-06).
- Vault facts come from search extracts; 26 lines are flagged as unverified.

---

## WHAT I LEARNED ABOUT TRADING TODAY

### 1. Win rate and payoff are one number seen from two sides

A strategy breaks even when its win rate equals 1 ÷ (1 + payoff). At a payoff of 3, that is 25%. At a payoff of
1.41, it is 41.5%.

The prior system's 58% win rate at a realised payoff near 1.41 earns about +0.40R per trade
(0.58 × 1.41 − 0.42). That is a strong result if it is real. It is also a completely different kind of system from
a 3:1 one.

Now the target: 75% wins at a true 3:1. That earns +2.0R per trade (0.75 × 3 − 0.25), five times the prior
system's edge. Turning $10,000 into $500,000 over 120,000 trades needs only about 0.003% growth per trade. A 75%
win rate at 3:1 is hundreds of times more than the goal requires, and nothing in the published record of
intraday futures trading comes near it.

**What this means in practice:** a bot "stuck at 58%" is not broken. Raising the win rate while keeping the payoff
is the hard part. Systems usually buy win rate by taking profits sooner, which lowers the payoff by the same amount.

### 2. Demanding 3:1 after costs pushes the target a long way out

On MES one tick is $1.25, so $7 of costs is 5.6 ticks. With a 5-point stop (20 ticks, $25), the risk after costs is
$32. Three times that is $96, plus the $7 to get back to net: $103, or 20.75 points. The target is more than four
times as far away as the stop. With a tighter stop it gets worse: a 2-point stop needs an 11.75-point target, nearly
six to one.

In this cycle's data, price reached those targets on 17.2% of trades. A coin-flip market would have reached them
19.2% of the time. So the strategies were no better than chance at picking direction, and the distant target did
the rest.

**What this means in practice:** small stops on a micro contract make costs a large part of the risk. Either the
stop has to be wide enough that $7 is a small fraction of it, or the costs have to come down. Real exchange and
broker fees on MES are about $0.90 to $1.52 per round trip; the rest of the $7 is an allowance for slippage.

### 3. A filter that "improves results" may only be trading less

The trade-quality model appeared to cut the loss from −132R to −42R. It did so by skipping 41% of the trades. When
compared with skipping the same number of trades at random, the improvement was indistinguishable from zero.

**What this means in practice:** whenever a filter helps a losing strategy, ask whether it chose better trades or
just fewer. Only the first is skill.

### 4. Not trading is a position

Across 35 days the six textbook setups lost $2,000 after costs on one contract. The system's honest answer was to
stay flat. A model that always finds a trade is worse than one that can say there is nothing here.
