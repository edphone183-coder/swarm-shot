# Pre-registration — Cycle 018: lose less — breakeven stop, a "looks like a loser" filter, and a circuit breaker

Written 2026-12-19, before either filter has been run on data.

## Why

The owner asks for good profit, small losses, risk management, and no trades that "look like a loss". Every trade
already has a stop, one contract, and calm-uptrend entries. Two changes to the 3:1 rule are tested; a protective
circuit breaker is added to paper trading without a test (it only stops trading, never starts it).

## A. Breakeven stop (`C_calm_be`)

C_calm unchanged, except: at the close of any day after entry on which the close is at least 1R above the fill
(R = fill − stop), the stop moves, from the next day on, to the fill plus the round-trip cost (rounded up to the tick),
so the trade can no longer lose more than nothing after costs. Target stays 3:1 after costs.

## B. "Looks like a loser" filter (`C_calm_q`)

C_calm unchanged, except a C_calm entry signal is skipped when a model predicts a below-average chance of winning.
- Examples: every past C_calm signal day j of the same market, labelled by whether the 3:1 trade entered at j's next
  open would have made money. An example is usable at day i only if that trade had finished before i.
- Features at the decision: distance above the 200-day average, turbulence vs usual, distance from the 10-day
  average, RSI(14), 20-day return, ATR(14)/price.
- Model: logistic regression on standardised features, refitted at the start of each calendar year on all usable
  examples (at least 60; before that, nothing is skipped).
- Skip if the predicted chance of winning is below the win rate of the training examples.

## Data and pass marks

Daily QQQ→MNQ 1999–2024 and SPY→MES 2000–2019, $7 per round trip. **All of this history was used before**, so these
are checks on seen data; new paper days are the real test. For each version, on EACH market, against C_calm:
1. Net profit at least 90% of C_calm's.
2. Worst drawdown, measured in units of risk (sum of per-trade R), at most 85% of C_calm's.
Both on both markets → "PASSED: paper trade as a shadow version". Also reported: average loss, share of trades losing
the full risk, win rate.

## C. Circuit breaker (paper, protective)

C_calm's worst drawdown since 2015 was 12.8R (QQQ) and 17.0R (SPY); from 2011 to 2016 it was 39R. If any paper
version's ledger for a market reaches a drawdown of 17R (sum of per-trade results in units of risk, from its peak),
that version takes no new entries in that market; open trades still exit by their rules; the status page shows
"PAUSED — needs the owner's review". Only the owner can lift it. Nothing else changes.

## Correction disclosed with this cycle

The cycle 012 note measured "worst drop per set" in dollars at historical proxy prices, which were much lower than
today's. In units of risk, C_calm's worst drawdown was 39R (2011–2016); at December 2026 risk (~$1,641 per MNQ
contract, ~$746 per MES) that is far larger than the dollar figures in that note.
