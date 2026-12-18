# Pre-registration — research cycle 001

Written 2026-12-18, **before any strategy has been run on the real data**. Nothing below may be
edited after results exist; deviations are recorded in RESEARCH_HISTORY.md with the reason.

## Data
Third-party MES 1-minute bars, 2026-01-20 → 2026-04-15 (about 60 trading days), plus one-second bars
from 2026-03-09. Unverified provenance (see data/raw/topstepx_github/PROVENANCE.md). This is far too
little data to establish an edge; the cycle's purpose is to prove the machinery and obtain
first, explicitly preliminary, measurements.

## Split (by trading day, chronological, fixed now)
* **Research set** — the first 60% of trading days. Everything exploratory happens here.
* **Embargo** — the next 1 trading day is discarded.
* **Holdout** — the remaining days. Touched exactly once, at the end, with frozen settings.
  After that it counts as contaminated research data for any later model selection.
If a contract roll with a price jump is found, positions never span it and structural levels
from before it are not carried across.

## Fixed settings (no tuning against the data)
* Strategies and parameters exactly as shipped by the strategies module (defaults chosen from
  definitions/priors, not from this data set).
* Standard profile: $7.00 round trip, entry delay 1 bar, exit delay 1 bar, stop-first on same-bar
  ambiguity, target must trade through by 1 tick, min planned net RR 3.0, RTH only, flat by 15:55 ET.
* Scenario matrix: costs {$4.50, $7.00, $12.00} × entry delay {0, 1, 2 bars}, identical conventions.
* One contract per trade for strategy comparison (sizing studied separately).

## Hypotheses (each can fail)
* H1 Each baseline strategy has positive net expectancy on the research set under the standard profile.
  *Expectation stated in advance: most will not; under a driftless market every one loses its costs.*
* H2 The 30-minute trend filter improves the breakout-retest (trend_retest vs retest_plain).
* H3 Profit declines monotonically with entry delay 0 → 1 → 2 bars.
* H4 Realised payoff ratio is far below the planned 3:1 because most trades end in time/session exits.
* H5 A walk-forward trade-quality model has detectable skill (AUC CI excludes 0.5) on research-set candidates.
* H6 Gating trades with that model improves total R out of fold.

## Champion rule (decided now)
The first champion is the single strategy (or the model-gated combination, only if H5 and H6 both hold)
with the highest research-set net profit under the standard profile, **provided** its expectancy is
positive and stays positive after removing its three best days. If nothing qualifies, the champion is
**NO-TRADE** (doing nothing is a valid decision) and the best candidates are kept as experimental
challengers. The holdout then tests the chosen champion once. A champion from ~35 research days is
labelled *provisional* regardless of outcome.

## Multiple testing
Every strategy × profile evaluated is counted and reported; the holdout is the only number that is
not selected. Statistical claims use day-block bootstrap intervals, never per-trade iid assumptions.
