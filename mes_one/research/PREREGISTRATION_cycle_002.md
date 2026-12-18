# Pre-registration — cycle 002: replication on unseen 2020–2024 data

Written 2026-12-18, **before any strategy, model or backtest was run on this dataset**. Only data-quality checks
(timestamps, coverage, contract identifiers, tick grid) have been performed.

## Purpose

Cycle 001 found no edge in six rule-based strategies on 58 days of 2026 data. That sample was too small to rule
much out. Cycle 002 repeats the *identical, frozen* procedure on a dataset roughly seven times larger from a
different period. Nothing is tuned. The question is whether cycle 001's conclusion holds.

## Data

`data/raw/hf_es_continuous_1m/es_continuous_1m.parquet` (see `PROVENANCE.md` there): third-party, unverified ES
one-minute bars, 2020-11-17 to 2024-07-19, patchy coverage.

- **Proxy:** these are ES prices evaluated with MES contract economics ($1.25 per tick, $7 round trip). MES tracks
  the same index on the same tick grid; in cycle 001 MES and ES minute returns correlated 0.986. Results are
  labelled as a proxy everywhere.
- Unadjusted prices are used, as in cycle 001. Contract rolls are known from `instrument_id`.

## Tradable days (fixed by rule, from timestamps and contract identifiers only)

A day is tradable if it has a complete 390-minute RTH session and is not (a) the first session in the file,
(b) the first session after a contract roll, or (c) the first session after a data hole (more than 4 calendar days
since the previous session). This gives **425 tradable days**.

## Split

| Set | Days | Dates | Use |
|---|---|---|---|
| Research | 191 | 2020-11-18 to 2023-02-17 | all analysis; model training by walk-forward |
| Embargo | 1 | 2023-02-21 | unused |
| Holdout | 127 | 2023-02-22 to 2024-02-12 | evaluated once, frozen settings |
| **Sealed vault** | **106** | **2024-02-13 to 2024-07-19** | **not loaded, not backtested, not looked at** |

The split inside the unsealed data is cycle 001's rule unchanged (first 60% research, one embargo day, rest
holdout). The sealed vault is the last 25% of tradable days. It is reserved for a future cycle's single validation
of whatever is developed on the unsealed data. The loader refuses to return it unless a flag is passed that the
pipeline never passes.

## Procedure

`python -m mesone.pipeline.run_cycle --dataset hf_es --cycle 002` — cycle 001's runner with a different data
source. Strategies, parameters, features, the standard profile ($7, one-bar entry and exit delay, stop-first,
target through by one tick, minimum 3:1 net, RTH only, flat by 15:55 ET), the cost and delay matrix, the model
specification, the champion rule and the audits are all unchanged from `PREREGISTRATION_cycle_001.md`.

## Hypotheses and predictions

Cycle 001's conclusion predicts all of these fail. They are stated in the direction that would overturn it.

- **R1.** At least one of the six strategies has positive net expectancy on the research set at the standard
  profile, and it stays positive after removing its three best days. *(Champion rule; prediction: none.)*
- **R2.** At least one strategy hits its target more often than a driftless random walk would
  (risk ÷ (risk + reward)), with z ≥ 2.5 on the research set **and** z > 0 on the holdout.
  The 2.5 bar allows for six strategies tested. *(Prediction: none.)*
- **R3.** `trend_pullback`, the least bad strategy in cycle 001, has positive profit before costs with a day-block
  bootstrap 95% interval excluding zero on the research set. *(Prediction: interval includes zero.)*
- **R4.** The walk-forward trade-quality model has AUC with a 95% interval above 0.5 and positive Brier skill.
  *(Prediction: no skill. With roughly five times the training data this is a much stronger test than H5.)*
- **R5.** Gating by that model beats skipping the same number of trades at random: selection-effect interval
  above zero. *(Prediction: indistinguishable from zero.)*
- **R6 (diagnostic, no verdict).** Cycle 001's `orb` result at zero delay (+$902.50 on 25 trades). Recorded to see
  whether it recurs; a zero-delay fill is not achievable, so it cannot support a trading claim either way.

## Champion rule

Unchanged. The current champion is NO-TRADE. If a strategy satisfies R1 it is registered as a **challenger** and
its holdout result is reported. It is not promoted in this cycle: promotion needs the owner's decision on the
drawdown baseline (`PROJECT_STATE.md`) and validation on the sealed vault.

## Multiple-testing account

Cycle 001 ran 66 strategy/profile evaluations. Cycle 002 adds 66 more. Only the six standard-profile research
results bear on R1–R3; the rest of the matrix is sensitivity analysis.

## What would count as a failure of this cycle's integrity

Changing any strategy, parameter, feature, split or threshold after seeing a result; loading the sealed vault;
reporting proxy results as MES results without the label.
