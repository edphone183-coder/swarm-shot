# Cycle 018 — lose less: breakeven stop, a "looks like a loser" filter, and a circuit breaker

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only. Registered before running:
`research/PREREGISTRATION_cycle_018.md` (commit `066b130`). Code `mesone/daily/managed.py`; numbers `results.json`.
Daily QQQ→MNQ 1999–2024 and SPY→MES 2000–2019, $7, one contract. **Seen data** (used before in this project).

| Market | Version | Trades | Win % | Net | Sum of R | Worst drawdown (R) | Avg loss (R) | Trades losing the full risk |
|---|---|---|---|---|---|---|---|---|
| QQQ | C_calm (main) | 427 | 26.9 | +$13,220 | +27.1 | 39.5 | −1.01 | 70.7% |
| QQQ | C_calm_be (breakeven) | 522 | 28.0 | +$13,513 | +18.4 | 42.3 | −0.81 | 55.0% |
| QQQ | C_calm_q (loser filter) | 220 | 20.5 | −$611 | −41.8 | 57.7 | −1.01 | 75.9% |
| SPY | C_calm (main) | 304 | 26.3 | +$2,857 | +11.4 | 39.2 | −1.01 | 71.1% |
| SPY | C_calm_be (breakeven) | 378 | 40.7 | +$298 | −15.1 | 47.6 | −0.97 | 54.8% |
| SPY | C_calm_q (loser filter) | 111 | 29.7 | +$3,545 | +21.5 | 10.0 | −0.97 | 64.0% |

## Verdict

- **Breakeven stop: FAILED.** It cut full-size losses (71% → 55% of trades) but stopped out at breakeven many trades
  that would later have reached the 3:1 target; drawdown in risk units got worse on both markets and SPY profit fell
  from $2,857 to $298.
- **Loser filter: FAILED.** Excellent on SPY (drawdown 39R → 10R) but it turned QQQ from +$13,220 into −$611.
  Opposite results on two closely related markets: it learned noise, not which trades lose.
- Neither is added to paper trading.

## Circuit breaker — added to paper trading (protective)

Every paper version (main, shadows and the RSI(2) comparison) now stops taking new entries in a market once its
paper drawdown there reaches **17R** (17 times one trade's risk: the main rule's worst since 2015). Open trades still
exit by their rules. The status page shows the drawdown in risk units and "PAUSED" when it triggers. Only the owner
can lift it. Tested in `tests/test_paper.py`.

## Correction to the cycle 012 note (`reports/cycle_012/SCALE.md`)

That note measured profits and drawdowns in dollars at the proxies' historical prices, which were far below today's,
so its per-contract dollar figures are too small. In units of risk, the main rule's worst drawdown was **39R**
(2011-02 to 2016-07, both markets) and **13–17R** in 2015 onward. At December 2026 risk per trade (about $1,641 per MNQ
contract, $746 per MES) 17R is roughly $28,000 on one MNQ contract and $12,700 on one MES; 39R is roughly $64,000 and
$29,000. Profits scale the same way (2015 onward QQQ averaged about +5.7R a year, roughly $9,400 per MNQ contract at
today's risk), so the note's conclusion about account size for $30,000 a month (millions of dollars) is unchanged;
only its per-contract dollar figures were understated.

## Champion

Unchanged: NO-TRADE remains the champion; the paper-traded main version stays C_calm 3:1.
