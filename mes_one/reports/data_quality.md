# Data quality report - local MES / ES files

Generated 2026-12-18T18:55:13Z by `python -m mesone.data.report`. Third-party, unverified files of stated TopstepX/ProjectX origin (see data/raw/topstepx_github/PROVENANCE.md). Not an official CME feed.
All figures are computed from the local files by this script. Nothing is simulated or assumed. Dataset hash `f59d2b006ad16c0a...` (manifest: `data/manifests/topstepx_github.json`). Full detail: `reports/data_quality.json`.

## 1. Timestamp convention (bar open vs bar close)

The files do not say what their timestamps mean. Test: aggregate the 1-second bars into minutes under each of the four possible combinations and compare O/H/L/C with the 1-minute file over every overlapping minute. Only the true combination can reproduce the minute bars.

| symbol | 1-second stamp is | 1-minute stamp is | minutes compared | O+H+L+C all equal | open | high | low | close | volume |
|---|---|---|---|---|---|---|---|---|---|
| MES | open | open | 10690 | 95.22% | 98.16% | 98.45% | 95.36% | 98.14% | 95.19% |
| MES | open | close | 10665 | 0.09% | 8.33% | 10.64% | 10.85% | 8.47% | 0.28% |
| MES | close | open | 10689 | 19.93% | 42.63% | 89.48% | 87.07% | 42.56% | 8.49% |
| MES | close | close | 10684 | 0.16% | 9.04% | 11.60% | 11.67% | 8.56% | 0.27% |
| ES | open | open | 12357 | 95.56% | 98.38% | 98.72% | 95.70% | 98.36% | 95.54% |
| ES | open | close | 12332 | 0.10% | 8.68% | 10.36% | 10.30% | 8.18% | 0.26% |
| ES | close | open | 12355 | 23.25% | 44.70% | 89.13% | 86.98% | 46.30% | 11.08% |
| ES | close | close | 12350 | 0.11% | 9.29% | 11.10% | 11.22% | 8.63% | 0.30% |

**Finding: both the 1-minute and the 1-second files stamp the bar OPEN** (conclusive: True). A 1-minute row stamped `13:27:00` covers 13:27:00-13:27:59; a 1-second row stamped `T` covers `[T, T+1)`. `load_topstepx_csv` therefore applies no shift (`TOPSTEPX_STAMP = "open"`).

The winning match rate is below 100% for an identified reason, not because of timing: 478 of the mismatching MES minutes fall on 2026-03-15, 2026-03-18, where the 1-second file contains prints of a different contract month (section 4). Outside those dates the match is 99.67% over 10036 minutes; the remaining 33 mismatches are minutes at the edge of a download chunk where some seconds are missing (other unexplained mismatches: 0).

Independent confirmation - the vendor's own coarser files against the 1-minute file aggregated the same way:

| file | minutes->bar, both stamped open | coarse stamped close | buckets compared |
|---|---|---|---|
| MES_5min | 99.99% | 0.01% | 16816 |
| MES_15min | 99.98% | 0.00% | 5606 |
| MES_30min | 99.96% | 0.00% | 2804 |
| MES_1h | 99.93% | 0.00% | 1402 |
| ES_5min | 100.00% | 0.00% | 16786 |
| ES_15min | 99.98% | 0.00% | 5596 |
| ES_30min | 99.93% | 0.00% | 2799 |
| ES_1h | 99.86% | 0.00% | 1400 |

## 2. Coverage

| dataset | bars | first bar (UTC) | last bar (UTC) | trading days | days with all 390 RTH minutes | median Globex coverage (of 1380 min) | median RTH coverage (of 390 min) | zero-volume bars | off-grid prices | duplicate rows | out-of-order rows | outlier bars | daily break starts (ET) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MES_1min | 84075 | 2026-01-20T13:27:00+0000 | 2026-04-15T23:29:00+0000 | 63 | 60 | 100.00% | 100.00% | 0 | 0 | 0 | 0 | 64 | 17:00 |
| ES_1min | 83924 | 2026-01-20T15:58:00+0000 | 2026-04-15T23:29:00+0000 | 63 | 59 | 100.00% | 100.00% | 0 | 0 | 0 | 0 | 72 | 17:00 |
| MES_1sec | 521499 | 2026-03-09T16:51:52+0000 | 2026-04-15T23:30:01+0000 | 28 | 0 | 26.96% | 65.13% | 0 | 0 | 0 | 0 | 450 | 17:00 |
| ES_1sec | 550556 | 2026-03-09T16:28:26+0000 | 2026-04-15T23:29:51+0000 | 28 | 0 | 31.20% | 73.33% | 0 | 0 | 0 | 0 | 505 | 17:00 |

A trading day runs 18:00 ET -> 17:00 ET and is labelled with the date it ends on (`core.timeutil.trading_day`). Coverage = distinct clock minutes containing at least one bar. Duplicates and disorder are handled in the loader (stable sort; the last row of a duplicated timestamp wins) and counted above.

**MES_1min - days without complete RTH coverage (3 of 63):**

| trading day | weekday | RTH minutes | reason |
|---|---|---|---|
| 20260216 | Mon | 210 | US holiday schedule: Presidents' Day |
| 20260403 | Fri | 0 | US holiday schedule: Good Friday |
| 20260416 | Thu | 0 | file ends before the RTH close of this day |

Gaps: 63 in total = 49 daily maintenance breaks, 12 weekends, 1 holiday/outage, 1 small intraday, **0 inside RTH**. Largest open-vs-prior-close step between adjacent minutes: 25 ticks.
- intraday_small: 2026-02-05T01:50 ET -> 2026-02-05T01:54 ET (3 bars missing)
- holiday_or_outage: 2026-02-16T12:59 ET -> 2026-02-16T18:00 ET (300 bars missing)

**ES_1min - days without complete RTH coverage (4 of 63):**

| trading day | weekday | RTH minutes | reason |
|---|---|---|---|
| 20260120 | Tue | 302 | file starts after the RTH open of this day |
| 20260216 | Mon | 210 | US holiday schedule: Presidents' Day |
| 20260403 | Fri | 0 | US holiday schedule: Good Friday |
| 20260416 | Thu | 0 | file ends before the RTH close of this day |

Gaps: 63 in total = 49 daily maintenance breaks, 12 weekends, 1 holiday/outage, 1 small intraday, **0 inside RTH**. Largest open-vs-prior-close step between adjacent minutes: 20 ticks.
- intraday_small: 2026-02-05T01:50 ET -> 2026-02-05T01:54 ET (3 bars missing)
- holiday_or_outage: 2026-02-16T12:59 ET -> 2026-02-16T18:00 ET (300 bars missing)

**1-second files are NOT continuous.** MES: 521499 one-second bars spread over 28 trading days, median RTH coverage 65.13%, no day with a complete RTH session. The file is a series of download chunks (typically 20,000 rows, mostly the US afternoon and the first evening hours), with 19 holes inside trading hours. Seconds without a trade are absent by design.

## 3. Contract roll (expiry 2026-03-20: H6 -> M6)

- **MES 1-min:** last bar 2026-03-13T16:59 ET closes 6625.25; next bar 2026-03-15T18:00 ET opens 6661.25: **jump +36.00 points (+0.54%)** across the weekend break, evidence `price_jump`; robust z vs other weekend breaks 1.18; median daily volume 2301550 -> 1223201 (x0.531).
- **ES 1-min:** last bar 2026-03-13T16:59 ET closes 6625.25; next bar 2026-03-15T18:00 ET opens 6659.75: **jump +34.50 points (+0.52%)** across the weekend break, evidence `price_jump`; robust z vs other weekend breaks 0.81; median daily volume 1741409 -> 1084921 (x0.623).

**What the data shows.** The series is a continuous front-month feed that is *not* back-adjusted. The jump by itself is not the largest weekend gap in the file, so it cannot be identified by size alone; the identification comes from the 1-second file, which around the roll contains BOTH contract months:

- in the first session after the break (2026-03-15 UTC) the 1-second file carries extra prints about **49.5 points below** the 1-minute file, and extra volume on top of it;
- on 2026-03-18 the 1-second file is *entirely* the other contract for 151 consecutive minutes (2026-03-18T14:06:00+0000 -> 2026-03-18T16:36:00+0000): every price 51.0 points lower (range [50.5, 51.75]) on about 10.00% of the minute file's volume - i.e. the expiring March contract, while the 1-minute file holds the higher-priced, far more active June contract;
- before the break (2026-03-09, 2026-03-12, 2026-03-13) the two files agree to 99%+, so they held the same contract then.

So the 1-minute file switches from the March to the June contract in the break 2026-03-13T20:59 -> 2026-03-15T22:00 UTC, i.e. at the last weekend break before expiry week. Decomposition of the MES jump: +36.00 = roughly +49.5 calendar spread -13.50 genuine weekend move. ES behaves identically (jump 34.5 points, same break, same offset in its own 1-second file). This is an inference from internal consistency; the files carry no contract identifier, so it is *strongly suspected*, not certified.

**Hourly file (2025-03 -> 2026-04, four quarterly expiries):**

- MES 1h, expiry 2025-06-20: break 2025-06-06T20:00 -> 2025-06-08T22:00 UTC, jump +54.75 points, daily volume x0.022, evidence `price_jump+volume_shift`.
- MES 1h, expiry 2025-06-20: break 2025-06-13T20:00 -> 2025-06-15T22:00 UTC, jump -28.50 points, daily volume x25.325, evidence `price_jump+volume_shift`.
- MES 1h, expiry 2025-09-19: break 2025-08-29T20:00 -> 2025-08-31T22:00 UTC, jump +5.50 points, daily volume x0.006, evidence `volume_shift`.
- MES 1h, expiry 2025-09-19: break 2025-09-12T20:00 -> 2025-09-14T22:00 UTC, jump +0.00 points, daily volume x26.496, evidence `volume_shift`.
- MES 1h, expiry 2025-12-19: break 2025-12-12T21:00 -> 2025-12-14T23:00 UTC, jump +58.00 points, daily volume x1.02, evidence `price_jump`.
- MES 1h, expiry 2026-03-20: break 2026-03-13T20:00 -> 2026-03-15T22:00 UTC, jump +36.00 points, daily volume x0.531, evidence `price_jump`.
- ES 1h, expiry 2025-06-20: break 2025-05-21T20:00 -> 2025-05-21T22:00 UTC, jump -0.75 points, daily volume x0.003, evidence `volume_shift`.
- ES 1h, expiry 2025-06-20: break 2025-06-13T20:00 -> 2025-06-15T22:00 UTC, jump -29.00 points, daily volume x13.378, evidence `price_jump+volume_shift`.
- ES 1h, expiry 2025-09-19: break 2025-08-29T20:00 -> 2025-08-31T22:00 UTC, jump +4.75 points, daily volume x0.003, evidence `volume_shift`.
- ES 1h, expiry 2025-09-19: break 2025-09-12T20:00 -> 2025-09-14T22:00 UTC, jump -0.25 points, daily volume x31.813, evidence `volume_shift`.
- ES 1h, expiry 2025-12-19: break 2025-12-12T21:00 -> 2025-12-14T23:00 UTC, jump +56.50 points, daily volume x1.048, evidence `price_jump`.
- ES 1h, expiry 2026-03-20: break 2026-03-13T20:00 -> 2026-03-15T22:00 UTC, jump +34.50 points, daily volume x0.623, evidence `price_jump`.

Of these 12 flagged hourly breaks, 4 are a plain roll-sized price jump at the weekend before expiry week with unchanged volume (the same footprint as the 1-minute file), and 8 involve a step change in daily volume by a factor of 3 or more.
The volume steps bracket multi-day stretches in which the hourly file holds only a tiny fraction of normal volume; a roll-sized price jump appears at some of those boundaries and not at others, and MES and ES do not even switch on the same dates. That is not consistent stitching and it is unexplained: the hourly history around those expiries should not be relied on without an independent source.

**Implications for backtests**

1. No trade may span the roll break. `force_flat_mask` is True on the last bar before every data gap longer than 30 minutes, so the simulator is flat across it (and across every maintenance break and weekend).
2. Price *levels* from before the break are not comparable with prices after it: prior-day/overnight highs and lows, weekly opens, anchored VWAPs, moving averages and any 'gap' feature are off by about the calendar spread (~49.5 points, ~0.75%) for bars whose look-back window crosses 2026-03-15T18:00 ET. `roll_segment_ids(bars)` gives an id that changes at the break so such features can be reset or masked.
3. The first bar after the break looks like a +36.00-point gap; the genuine move implied by the 1-second evidence was about -13.50 points. Any strategy keyed on the opening gap gets a false signal there.
4. Returns computed across the break are overstated by the spread. Do not back-adjust silently; if an adjusted series is wanted it must be built explicitly and labelled.
5. Only one roll is in the 1-minute sample, so its effect on results cannot be averaged away.

## 4. 1-second file contamination

- MES: 10690 minutes compared; exact O/H/L/C match 95.22% overall, 99.67% outside 2026-03-15, 2026-03-18; 478 minutes contain other-contract prints, 151 are entirely the other contract.
- ES: 12357 minutes compared; exact O/H/L/C match 95.56% overall, 99.69% outside 2026-03-15, 2026-03-18; 513 minutes contain other-contract prints, 139 are entirely the other contract.

Consequence: the 1-second bars may only be used for intrabar resolution on minutes where they reproduce the 1-minute bar exactly (`verified_minutes`). `same_bar_study` enforces this.

## 5. MES vs ES consistency

- common minutes: 83924 (only in MES: 151, only in ES: 0);
- minute close-to-close return correlation: **0.985891** (0.992101 excluding the dislocated minutes below; 0.996429 RTH only), n = 83860;
- absolute close difference: median **0 ticks**, mean 0.4372 ticks, 99th percentile 2 ticks, max 208 ticks; 97.74% of minutes within 1 tick, 99.87% within 2 ticks;
- minutes with closes 20+ ticks apart: 3; minute OPENS that far apart: 9 (max 181 ticks).
  - 2026-03-23T11:05:00+0000: MES 6600.5 vs ES 6629.0 (-28.50 points; volume 5739 vs 13541)
  - 2026-03-23T11:06:00+0000: MES 6633.25 vs ES 6685.25 (-52.00 points; volume 1593 vs 8755)
  - 2026-04-01T12:44:00+0000: MES 6638.25 vs ES 6625.5 (+12.75 points; volume 5039 vs 5777)

Two instruments on the same index printing within one tick of each other in 97.74% of minutes is what genuine exchange data looks like and would be hard to fabricate. The few large dislocations sit inside the most violent minutes of the sample (and at session re-opens); they are either real (one contract briefly halted or far thinner) or feed defects - this data cannot tell which. Simulated fills in those minutes are not trustworthy.

## 6. Same-bar stop/target study (bias of the stop-first rule)

**MES.** Brackets: stop [8, 12, 16, 24] ticks, target 3x that, target must trade through by 1 tick; long AND short opened at the open of every RTH minute (sampling step 1); held at most 240 contiguous minutes.
Sample period: same-bar frequency from the 1-minute file 2026-01-20 -> 2026-04-15 (23610 RTH entry minutes); ordering resolved only on the 5761 RTH minutes verified by 1-second data, on 23 dates between 2026-03-09 and 2026-04-15.

| risk (ticks) | reward (ticks) | brackets | same-bar cases | same-bar rate | with verified seconds | stop truly first | target truly first | still ambiguous at 1 s | stop-first share |
|---|---|---|---|---|---|---|---|---|---|
| 8 | 24 | 47220 | 507 | 1.07% | 66 | 53 | 13 | 0 | 80.30% |
| 12 | 36 | 47220 | 141 | 0.30% | 9 | 7 | 2 | 0 | 77.78% |
| 16 | 48 | 47220 | 71 | 0.15% | 1 | 1 | 0 | 0 | 100.00% |
| 24 | 72 | 47220 | 2 | 0.00% | 0 | 0 | 0 | 0 | n/a |
| all |  | 188880 | 721 | 0.38% | 76 | 61 | 15 | 0 | 80.26% |

Overall: stop came first in 61 of 76 resolvable cases (80.26%, Wilson 95% [0.6996, 0.8766]); 0 stayed ambiguous at one-second resolution. The cases come from only 51 distinct minutes (388 distinct same-bar minutes in the whole 1-minute sample), and 406 of the 721 same-bar cases happen on the entry bar itself. Estimated understatement from always booking the stop: 0.003014 R per bracket (gross).

**ES.** Brackets: stop [8, 12, 16, 24] ticks, target 3x that, target must trade through by 1 tick; long AND short opened at the open of every RTH minute (sampling step 1); held at most 240 contiguous minutes.
Sample period: same-bar frequency from the 1-minute file 2026-01-20 -> 2026-04-15 (23522 RTH entry minutes); ordering resolved only on the 6351 RTH minutes verified by 1-second data, on 25 dates between 2026-03-09 and 2026-04-15.

| risk (ticks) | reward (ticks) | brackets | same-bar cases | same-bar rate | with verified seconds | stop truly first | target truly first | still ambiguous at 1 s | stop-first share |
|---|---|---|---|---|---|---|---|---|---|
| 8 | 24 | 47044 | 440 | 0.94% | 64 | 51 | 13 | 0 | 79.69% |
| 12 | 36 | 47044 | 73 | 0.16% | 7 | 5 | 2 | 0 | 71.43% |
| 16 | 48 | 47044 | 20 | 0.04% | 1 | 1 | 0 | 0 | 100.00% |
| 24 | 72 | 47044 | 0 | 0.00% | 0 | 0 | 0 | 0 | n/a |
| all |  | 188176 | 533 | 0.28% | 72 | 57 | 15 | 0 | 79.17% |

Overall: stop came first in 57 of 72 resolvable cases (79.17%, Wilson 95% [0.6843, 0.8695]); 0 stayed ambiguous at one-second resolution. The cases come from only 45 distinct minutes (350 distinct same-bar minutes in the whole 1-minute sample), and 373 of the 533 same-bar cases happen on the entry bar itself. Estimated understatement from always booking the stop: 0.00236 R per bracket (gross).

Reading (MES): in the cases that 1-second data can order, the simulator's conservative stop-first rule matches what happened 80.26% of the time and books a loss where the target was actually reached first 19.74% of the time; same-bar cases are 0.38% of all brackets. The rule therefore understates results slightly and never flatters them. The sample is small, clustered and overlapping (see the caveats in the JSON): treat the share as an order of magnitude, not a calibrated constant.

## 7. Outliers and other things to be suspicious about

- MES 1-min: suspected contract roll between 2026-03-13T20:59:00+0000 and 2026-03-15T22:00:00+0000 (jump +36.00 points, evidence price_jump).
- ES 1-min: suspected contract roll between 2026-03-13T20:59:00+0000 and 2026-03-15T22:00:00+0000 (jump +34.50 points, evidence price_jump).
- MES 1-second file: 478 minutes on 2026-03-15, 2026-03-18 contain prints of a different contract month (~51.0 points away); 151 minutes are entirely the other contract.
- ES 1-second file: 513 minutes on 2026-03-15, 2026-03-18 contain prints of a different contract month (~51.0 points away); 139 minutes are entirely the other contract.
- MES and ES closes differ by -28.50 points in the minute 2026-03-23T11:05:00+0000 (MES 6600.5, ES 6629.0).
- MES and ES closes differ by -52.00 points in the minute 2026-03-23T11:06:00+0000 (MES 6633.25, ES 6685.25).
- MES and ES closes differ by +12.75 points in the minute 2026-04-01T12:44:00+0000 (MES 6638.25, ES 6625.5).
- 151 minutes exist only in the MES file and 0 only in the ES file.
- MES_1min: gap 2026-02-05T06:50:00+0000 -> 2026-02-05T06:54:00+0000 (3 bars, intraday_small).
- MES_1min: gap 2026-02-16T17:59:00+0000 -> 2026-02-16T23:00:00+0000 (300 bars, holiday_or_outage).
- MES_1min: 64 outlier bars; widest 2026-03-23T11:05:00+0000 with a range of 90.75 points in one minute.
- ES_1min: gap 2026-02-05T06:50:00+0000 -> 2026-02-05T06:54:00+0000 (3 bars, intraday_small).
- ES_1min: gap 2026-02-16T17:59:00+0000 -> 2026-02-16T23:00:00+0000 (300 bars, holiday_or_outage).
- ES_1min: 72 outlier bars; widest 2026-03-23T11:05:00+0000 with a range of 138.75 points in one minute.
- MES 1-hour file: daily volume changes by a factor 0.022 across the break 2025-06-06T20:00:00+0000 -> 2025-06-08T22:00:00+0000 (jump +54.75 points).
- MES 1-hour file: daily volume changes by a factor 25.325 across the break 2025-06-13T20:00:00+0000 -> 2025-06-15T22:00:00+0000 (jump -28.50 points).
- MES 1-hour file: daily volume changes by a factor 0.006 across the break 2025-08-29T20:00:00+0000 -> 2025-08-31T22:00:00+0000 (jump +5.50 points).
- MES 1-hour file: daily volume changes by a factor 26.496 across the break 2025-09-12T20:00:00+0000 -> 2025-09-14T22:00:00+0000 (jump +0.00 points).
- ES 1-hour file: daily volume changes by a factor 0.003 across the break 2025-05-21T20:00:00+0000 -> 2025-05-21T22:00:00+0000 (jump -0.75 points).
- ES 1-hour file: daily volume changes by a factor 13.378 across the break 2025-06-13T20:00:00+0000 -> 2025-06-15T22:00:00+0000 (jump -29.00 points).
- ES 1-hour file: daily volume changes by a factor 0.003 across the break 2025-08-29T20:00:00+0000 -> 2025-08-31T22:00:00+0000 (jump +4.75 points).
- ES 1-hour file: daily volume changes by a factor 31.813 across the break 2025-09-12T20:00:00+0000 -> 2025-09-14T22:00:00+0000 (jump -0.25 points).

**MES_1min outlier bars** (range > 10 x median range of the previous 390 bars): 64. Largest by ratio:

| bar (ET) | range (points) | x trailing median | open | high | low | close | volume |
|---|---|---|---|---|---|---|---|
| 2026-03-23T07:05 | 90.75 | 27.9 | 6510.25 | 6600.5 | 6509.75 | 6600.5 | 5739 |
| 2026-04-03T08:30 | 26.5 | 26.5 | 6612.0 | 6638.0 | 6611.5 | 6622.25 | 2097 |
| 2026-02-20T10:01 | 42.0 | 24.0 | 6885.5 | 6924.0 | 6882.0 | 6920.75 | 26318 |
| 2026-02-25T16:31 | 27.25 | 21.8 | 6961.25 | 6988.0 | 6960.75 | 6970.75 | 6305 |
| 2026-03-23T07:07 | 70.25 | 21.6 | 6635.0 | 6705.25 | 6635.0 | 6703.5 | 3482 |
| 2026-04-07T18:32 | 73.5 | 21.0 | 6711.0 | 6750.0 | 6676.5 | 6676.5 | 4759 |
| 2026-04-10T08:29 | 20.25 | 20.2 | 6869.5 | 6889.75 | 6869.5 | 6876.75 | 2626 |
| 2026-01-28T01:00 | 10.0 | 20.0 | 7031.75 | 7041.75 | 7031.75 | 7037.75 | 6060 |

**ES_1min outlier bars** (range > 10 x median range of the previous 390 bars): 72. Largest by ratio:

| bar (ET) | range (points) | x trailing median | open | high | low | close | volume |
|---|---|---|---|---|---|---|---|
| 2026-03-23T07:05 | 138.75 | 42.7 | 6510.5 | 6648.5 | 6509.75 | 6629.0 | 13541 |
| 2026-04-03T08:30 | 30.0 | 40.0 | 6611.0 | 6639.0 | 6609.0 | 6622.5 | 2807 |
| 2026-04-07T18:32 | 97.75 | 30.1 | 6711.0 | 6750.0 | 6652.25 | 6679.25 | 7453 |
| 2026-02-20T10:01 | 42.75 | 24.4 | 6885.5 | 6925.0 | 6882.25 | 6920.25 | 25543 |
| 2026-03-26T16:11 | 62.5 | 20.0 | 6526.25 | 6587.5 | 6525.0 | 6587.5 | 17288 |
| 2026-04-05T18:00 | 15.0 | 20.0 | 6590.0 | 6590.0 | 6575.0 | 6576.25 | 2990 |
| 2026-01-28T01:00 | 9.75 | 19.5 | 7031.75 | 7041.5 | 7031.75 | 7037.75 | 5880 |
| 2026-04-15T01:00 | 9.5 | 19.0 | 7007.75 | 7017.25 | 7007.75 | 7009.0 | 2905 |

None of the outlier bars is removed. Very wide minutes do occur in real index futures around scheduled releases and headlines, and these cannot be verified or refuted offline. They matter for simulation because a stop inside such a bar would realistically fill far beyond its price.

## 8. Limits of this report

- Roughly three months of 1-minute data and one contract roll. Nothing here supports conclusions about other regimes.
- No contract identifiers, no bid/ask, no trade ticks: fills, spread and queue position remain assumptions.
- Holidays are labelled from a rule-based US calendar, not from an exchange calendar file.
- The 4-hour and daily vendor files were not analysed.

