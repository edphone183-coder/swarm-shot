# Research history

Every significant experiment is recorded here, including the ones that failed. Entries are never removed.

---

## Cycle 001 — 2026-12-18 — "Is there any edge at all in textbook intraday setups at 3:1 net?"

**Pre-registration:** `research/PREREGISTRATION_cycle_001.md`, written and committed (`77de527`) before any
real-data backtest was run.

**Data:** MES one-minute bars, 2026-01-20 to 2026-04-15, third-party and unverified
(`data/raw/topstepx_github/PROVENANCE.md`). 58 tradable days after excluding one short session, the first session
after the March contract roll, and two incomplete days.

**Split:** research 35 days (2026-01-20 to 2026-03-10), embargo 1 day, holdout 23 days (2026-03-12 to 2026-04-15).

**Standard profile:** $7 round trip, entry and exit delayed one bar, stop-first on ambiguous bars, targets fill only
when traded through by one tick, minimum 3:1 net reward-to-risk, regular trading hours only, flat by 15:55 ET.

### Experiment 1 — six baseline strategies, research set

| Strategy | Trades | Wins | Win rate | Net | Profit factor | Marked drawdown |
|---|---|---|---|---|---|---|
| trend_retest | 214 | 36 | 16.8% | −$3,150.50 | 0.56 | $3,586.75 |
| retest_plain | 250 | 55 | 22.0% | −$1,662.50 | 0.78 | $2,208.75 |
| orb | 19 | 9 | 47.4% | −$69.25 | 0.91 | $430.00 |
| vwap_reversion | 92 | 12 | 13.0% | −$1,021.50 | 0.54 | $1,212.50 |
| failed_breakout | 179 | 30 | 16.8% | −$2,470.50 | 0.54 | $2,801.50 |
| trend_pullback | 101 | 25 | 24.8% | −$19.50 | 0.99 | $678.50 |
| all six, one position at a time | 314 | 72 | 22.9% | −$1,996.75 | 0.80 | $2,709.25 |

**Outcome: failed.** No strategy was profitable after costs. Combined, the book made +$201.25 before costs and paid
$2,198 in costs.

### Experiment 2 — cost and delay matrix (research set, net profit, all six combined)

| Round-trip cost | No delay | One-bar delay | Two-bar delay |
|---|---|---|---|
| $4.50 | −$1,657.75 (367 trades) | −$1,612.00 (321) | −$332.00 (246) |
| $7.00 | −$2,067.00 (346) | −$1,996.75 (314) | −$1,063.50 (233) |
| $12.00 | −$3,690.00 (340) | −$2,535.00 (290) | −$2,944.75 (233) |

**Outcome:** negative in all nine cells. Losses shrink with delay mainly because fewer trades are taken, which is
what a strategy with no edge looks like. One apparent exception: `orb` made +$902.50 with no delay and −$69.25 with
a one-bar delay, on 19 to 25 trades. That is far too few to mean anything, and a zero-delay fill is not achievable.

### Experiment 3 — is there skill before costs?

Under a random walk, the chance of reaching a target before a stop is risk / (risk + reward). Observed target rate
on the research set: 17.2% against 19.2% expected with no skill (z = −0.89). Holdout: 16.9% against 19.2%
(z = −0.82). `trend_retest` was significantly *worse* than chance on research (z = −2.18).

**Outcome: no evidence of skill in either direction that survives the number of things tested.** 66
strategy/profile combinations were evaluated; luck alone would be expected to produce a best t-statistic near 2.4.

### Experiment 4 — trade-quality model (meta-labelling)

1,089 shadow-trade examples, 81 features, walk-forward by day with a one-day embargo, four splits.
Logistic model: AUC 0.576 (95% interval 0.466 to 0.682), Brier skill −0.006. Gradient boosting: AUC 0.467.

**Outcome: failed.** No detectable skill.

### Experiment 5 — gating trades with that model

Gated total −42.2R against ungated −132.0R. This looks like an improvement and is not one: the gate simply traded a
losing book less often. The test built for this (did the gate pick better trades than a random subset of the same
size?) gave an interval of −31.6R to +111.5R, which includes zero.

**Outcome: failed.** Recorded as a trap worth remembering (`DISCOVERIES.md`, D8).

### Experiment 6 — does the 30-minute trend filter help the retest?

Mean result with trend agreement −0.256R (463 trades), without −0.339R (60 trades). Interval for the per-day
difference: −0.49 to +0.21.

**Outcome: inconclusive.**

### Experiment 7 — same-bar stop/target ambiguity

Zero research trades were affected. A separate study on one-second data found 0.38% of 188,880 hypothetical brackets
touched both levels in one minute, with the stop first in 61 of 76 resolvable cases.

**Outcome:** the stop-first assumption costs almost nothing at these stop distances and is the right default.

### Experiment 8 — holdout, evaluated with frozen settings

| Strategy | Trades | Wins | Net |
|---|---|---|---|
| trend_retest | 124 | 29 | −$728.00 |
| retest_plain | 176 | 36 | −$1,489.50 |
| orb | 15 | 7 | +$368.75 |
| vwap_reversion | 55 | 7 | −$421.25 |
| failed_breakout | 101 | 25 | +$88.00 |
| trend_pullback | 67 | 18 | +$143.50 |
| all six, one position at a time | 201 | 47 | −$617.00 |

**Outcome:** consistent with no edge. Three strategies were slightly positive on 15 to 101 trades each; none of
them was selected in advance, so those are not out-of-sample confirmations of anything.

### Experiment 9 — Monte Carlo account simulation (resampled, not independent evidence)

One million 252-day account paths resampled in day blocks from the 101 research trades of `trend_pullback`
(0.5% risk per trade, up to 5 contracts). Probability of reaching $500,000: 0. Probability of ruin: 0. Probability
of a 25% drawdown: 0.90. Median ending equity $6,646.50 from $10,000.

**Outcome:** resampling a book with no edge produces a slow bleed. These are one million rearrangements of 35 days,
not one million observations.

### Experiment 10 — audit of the supplied V128/V131/V132 figures

The supplied numbers are internally consistent. V128 and V132 are statistically indistinguishable (p = 0.93). After
allowing for roughly 132 versions tried on the same 800 sessions, the evidence is "suggestive, not established".
Details in `reports/benchmark_audit.md`.

### Champion decision

Pre-registered rule applied: **NO-TRADE**. Recorded in `checkpoints/model_registry.json` as provisional.

### Deviations and disclosures

- The cycle runner was executed five times with identical frozen settings: twice while debugging the runner itself
  (without the test suite), once as the first complete run, and twice more after fixing how the champion is written
  to the registry and rounding some report strings. Results are deterministic and identical across runs. No
  strategy, parameter, split or rule was changed after holdout numbers were first seen.
- `checkpoints/model_registry.json` from the earlier runs held a single "challenger registered" entry and no
  champion. It was removed once and regenerated by the next run with the same version identifier.
- Because the holdout has been looked at, it is spent. It cannot be used to choose anything in cycle 002.
- The simulator was changed during the cycle in response to the independent audit (F-01 and F-05). Both changes were
  made before the first complete run.
- The pre-registration listed days "with full RTH coverage" as tradable. The first session after the contract roll
  was also excluded; this was decided from the data-quality report before any backtest.
