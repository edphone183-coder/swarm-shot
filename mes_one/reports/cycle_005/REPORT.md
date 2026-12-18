# MES One — Cycle 005 report: the one-time examination on sealed data

Date: 2026-12-18. Simulation only. No broker, no orders, no credentials.

## PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE

## Verdict, as fixed before the data was opened: **FAILED**

The frozen rule lost **$455.00** over 512 trades on Nasdaq futures from January 2022 to July 2025, data the bot
had never seen. The registered verdict for a net result at or below zero is FAILED, and that is the verdict.

In plain terms it finished **almost exactly at break-even**: 89 cents lost per trade, with one micro contract,
over three and a half years. That is not a profitable bot. It is also not the bot that lost $20,000 in cycle 003.

| | Frozen rule (primary) | Learner with praise and scolding (secondary) |
|---|---|---|
| Trades | 512 | 329 |
| Wins | 179 | 113 |
| Win rate | 35.0% (31.0–39.2) | 34.3% (29.4–39.6) |
| Net result | **−$455.00** | **−$1,202.50** |
| Before costs | +$3,129.00 | +$1,100.50 |
| Average win / average loss | $170.92 / −$93.24 | $127.35 / −$72.19 |
| Realised payoff | 1.83 | 1.76 |
| Break-even win rate at that payoff | 35.3% | 36.2% |
| Largest drawdown | $2,706.50 | $1,749.50 |
| Daily result | −$0.52 (−7.40 to +6.45) | −$1.39 (−6.14 to +3.51) |

**By year (frozen rule):** 2022 −$1,303.00; 2023 +$1,811.00; 2024 +$227.00; 2025 (to July) −$1,190.00.

**All of it was planned at 3:1 after costs.** It won 35.0% and needed 35.3%.

## What was done

- **Run 1 (seen data, tuning only).** Four pre-declared versions of the New York-hours noise-band rule were
  compared on NQ 2015–2021 and ES. The fixed selection rule chose version B: no four-hour time limit, so a trade
  ends only at its stop, its 3:1 target or the session end. On seen data B made +$3,841.50 (NQ, 1,261 trades,
  37.6% wins) and +$693.75 (ES, 215 trades).
- **Run 2 (sealed data, once).** Version B, frozen, on NQ 2022-01-03 to 2025-07-24 (868 trading days). The
  learner from cycle 004, which had been learning in time order since 2015, kept learning through the sealed
  years and is reported alongside.

## The 31 report items

**1. Previous model version.** `cycle-004`. Champion NO-TRADE.
**2. New experimental model version.** `cycle-005`: noise-band rule, New York hours, version B. Champion unchanged.
**3. Exact code changes.** `noise_stop` option in `mesone/sessions/strategies.py`; `mesone/pipeline/run_noise_ny.py`.
**4. Research conducted.** A four-version comparison on seen data and one examination on sealed data.
**5. Hypotheses tested.** `research/PREREGISTRATION_cycle_005.md`: Part A committed before run 1 (`0ef463c`),
Part B committed before the sealed data was loaded (`c05cb22`).
**6. Data used.** NQ one-minute 2015–2025 with MNQ economics; ES unsealed in run 1. Third-party, unverified.
**7. Unique historical dates.** 868 new (the sealed NQ period). Project total 2,972.
**8. Unique completed trades.** 512 by the rule and 329 by the learner on sealed data.
**9. Training examples.** The learner saw 9,456 signals from 2015–2021 before the sealed years.
**10. Number of simulation scenarios.** 8 in run 1 (four versions on two streams); 2 in run 2.
**11–22. Previous and new headline figures** (the rule: seen data → sealed data):

| | Seen (NQ 2015–2021) | Sealed (NQ 2022–2025) |
|---|---|---|
| Win rate | 37.6% | 35.0% |
| Net profit | +$3,841.50 | −$455.00 |
| Max drawdown | $3,328.00 | $2,706.50 |
| Profit factor | 1.10 | 0.99 |
| Expectancy per trade | +$3.05 | −$0.89 |
| Realised payoff | 1.83 | 1.83 |

**23. Execution delay sensitivity.** Not measured (one-bar delay throughout).
**24. Increased cost sensitivity.** The same sealed trades at other costs: $4.50 → +$825.00; $7 → −$455.00;
$9.50 → −$1,735.00; $12 → −$3,015.00. The result turns on a cost difference of about $1 per trade.
**25. Profit concentration.** Best day +$436.50, worst day −$273.50. Without the three best days the result is
−$1,712.00. 162 winning days against 280 losing days.
**26. Statistical significance.** None. The daily interval is centred on zero.
**27. Software tests passed.** 721 passed, 1 expected failure, 0 failed. All 841 sealed-data trades were
independently re-derived from raw bars: 0 failures, 0 warnings, 0 mismatches.
**28. Remaining weaknesses.** `KNOWN_WEAKNESSES.md`. The NQ sealed data is now spent. Only the 106-day ES vault
remains unseen.
**29. New discoveries.** `DISCOVERIES.md`, D24 and D25.
**30. Whether the challenger qualifies for promotion.** No. NO-TRADE stays.
**31. Next most valuable research direction.** No further tuning of this rule: it has had its one fair test. An
edge worth trading has to be larger than about $1 per micro contract per trade, because that is how accurately
costs are known. That points to the owner's own bot and data, or to different instruments and holding periods.

## Disclosures

- No setting was changed after the sealed data was opened, and the run was not repeated.
- The version was chosen on seen data by a rule written beforehand. Its seen-data profit was tuning, and the
  sealed result shows how much of it was real: none that survives costs.
- Run 1's counts differ from cycle 004's because the rule traded alone here.
- Every figure comes from `reports/cycle_005/results_develop.json` and `results_exam.json`.

## WHAT I LEARNED ABOUT TRADING TODAY

### 1. This is what an honest test looks like, and why most backtests are not one

On the data used to build it, the rule made $3,841. On data it had never seen, it lost $455. Nothing was wrong
with the code; both numbers were independently re-derived. The first number was partly the result of choosing,
out of six rule-and-session combinations and then four versions, the one that happened to look best. Choosing
always flatters. **The only number that counts is the one from data that played no part in any choice.** A bot
that reports a high win rate over 100,000 trades on the same days it was built on has not been tested.

### 2. Break-even is a real place, and it is where most ideas end up

The rule won 35.0% and needed 35.3%. Before costs it earned $3,129; costs were $3,584. Markets are competitive
enough that a simple public rule is usually worth about what it costs to trade. Getting from a large loss to
break-even took sound mechanics: wide stops, the busy session, trading less. Getting from break-even to profit
needs information other traders do not already act on, and no amount of praise or scolding supplies that.

### 3. Good years and bad years

The rule made money in 2018, 2020, 2021 and 2023 and lost in 2022 and 2025. A trend-following rule earns when moves
continue and pays when they reverse. Anyone trading it would have needed to sit through a full losing year
without knowing whether the edge had gone. That uncertainty is the real cost of trading a small edge.
