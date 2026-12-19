# Cycle 015 — an automatic research loop that learns from its failures

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only. Procedure registered before running:
`research/PREREGISTRATION_cycle_015.md` (commit `95cf05b`). Code: `mesone/autoresearch/`, runner
`mesone/pipeline/run_autoresearch.py`. Full output: `results.json`, `run.log`. 3:1 after $7, long and short, one contract.

## Result: NO RULE FOUND

| Chart | Bars | Search years | Rules tried | Generations | Best on search (t) | Top-10 that made money in the check years | Survived check | Passed exam |
|---|---|---|---|---|---|---|---|---|
| NQ_15m | 68,405 | 2015-01-02 – 2021-04-30 | 490 | 20 | none profitable | 0 of 0 | 0 | 0 |
| NQ_60m | 18,417 | 2015-01-02 – 2021-04-30 | 1,041 | 9 | 2.42 | 5 of 10 | 0 | 0 |
| QQQ_1d | 6,087 | 1999-11-01 – 2014-05-08 | 1,459 | 7 | 3.05 | 5 of 10 | 0 | 0 |
| SPY_1d | 5,000 | 2000-01-03 – 2011-12-02 | 1,253 | 5 | 2.39 | 2 of 10 | 0 | 0 |
| QQQ_1w | 1,263 | 1999-11-05 – 2014-05-02 | 1,419 | 6 | 3.24 | 9 of 10 | 0 | 0 |

Total rules tried: 5,662. Rules that passed: 0.

## What happened

The loop did what it was built to do: it found rules that looked strong on the years it searched (t-statistics
2.4–3.2, win rates up to 64% at 3:1). On the next years, which it had not searched, most of them lost money or
made too little to be distinguishable from luck after allowing for the 50 rules checked (required p < 0.001).
That gap between the search years and the later years is overfitting, measured.

Best-looking rule per chart, search years vs check years:

- **NQ_15m:** none of the 490 single-indicator rules made money after costs in the search years with at least 100 trades, so the loop had nothing to breed from (the registered procedure only breeds from profitable rules). 15-minute day trades at 3:1 do not cover the $7 cost.
- **NQ_60m:** SELL when dist_high252 in its bottom two fifths and rsi2 in its bottom fifth and volume_z20 in its fifths 3-4. Search: 274 trades, 51.5% wins, $4,875. Check: 188 trades, 42.6% wins, $-79 (p = 0.63615).
- **QQQ_1d:** BUY when bb_width in its middle fifth and volume_z20 in its 2nd fifth. Search: 75 trades, 46.7% wins, $3,845. Check: 26 trades, 34.6% wins, $657 (p = 0.16069).
- **SPY_1d:** SELL when adx14 in its bottom fifth and range_vs_atr in its top fifth. Search: 60 trades, 40.0% wins, $3,812. Check: 30 trades, 26.7% wins, $169 (p = 0.57673).
- **QQQ_1w:** BUY when gap in its 2nd fifth and ret_5 in its 2nd fifth. Search: 22 trades, 63.6% wins, $3,836. Check: 9 trades, 33.3% wins, $637 (p = 0.39793).

Closest calls (not passes): NQ_60m "SELL when bb_pctb in its 2nd fifth and dist_high252 in its bottom two fifths
and rsi2 in its bottom fifth" made $4,227 in 70 check trades (p = 0.038, needed < 0.001). QQQ_1w: 9 of its top 10
weekly buy rules made money in the check years, but on 7–16 trades each.

## What the failure memory learned (indicators tried / times they helped)

- **NQ_60m** kept helping: volume_z20 (10/96), dist_high252 (15/166), macd (7/93), macd_hist (9/127); kept failing: ret_20 (0/52), streak (1/87), adx14 (0/36), bb_width (0/34).
- **QQQ_1d** kept helping: ret_1 (35/141), ret_60 (38/166), close_location (39/196), volume_z20 (43/222); kept failing: macd (0/25), stoch_k14 (0/23), dist_sma20 (0/22), ichimoku_base_dist (1/43).
- **SPY_1d** kept helping: ret_20 (26/146), adx14 (75/508), close_location (9/66), donchian_pos20 (5/40); kept failing: atr14_rel (0/39), rsi14 (0/38), obv_slope20 (0/37), ret_60 (0/35).
- **QQQ_1w** kept helping: close_location (25/113), bb_width (18/100), stoch_k5 (16/109), dist_sma200 (19/129); kept failing: sma20_slope (0/25), donchian_pos55 (5/144), obv_slope20 (1/45), ret_20 (1/34).

These are lessons about the search years only; the check years did not confirm the rules built from them.

## Disclosures

- Earlier cycles looked at all these years with other rules; check and exam years are unseen by this loop only.
- NQ continuous prices include contract-roll jumps inside indicator windows (day trades themselves never span a roll).
- No exam part was opened: no rule survived the check, so the exam data of every chart is still unused by this loop.

## Champion

Unchanged: NO-TRADE remains the champion; the paper-traded main version stays C_calm 3:1.
