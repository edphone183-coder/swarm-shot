# MES One charts (simulated)

Everything here is **simulated**: back-tests on historical daily bars or resampled back-test trades. Nothing trades
real money. Made by `mesone/pipeline/make_charts.py` from data already on disk (cached Yahoo daily bars and
`reports/cycle_035`, `reports/cycle_040` results). 1 R = a trade's planned risk (entry to stop, plus costs).

## equity_main_vs_tom_futures.png
Cumulative R from 2000 to 2026 on the four index micro futures (MES, MNQ, MYM, M2K, pooled by exit date, one contract
per trade, $7 costs). The main rule (RSI(2) pullback) ends at +66.3 R from 725 trades (worst drop
from a high 20.5 R); the turn-of-month engine ends at +41.5 R from 1035 trades (worst drop
15.4 R); both together end at +107.8 R (worst drop 18.1 R). Both climb slowly with
long flat and losing stretches; these futures years were used in earlier research, so they are not unseen data.

## main_rule_by_era.png
The main rule's total R per year from 1962 to 2026. On the S&P 500 cash index it **lost** −20.8 R
over the 1962–1987 search years (247 trades, 14 of 26 years down), made
+28.1 R in the unseen 1988–1999 check (162 trades), and made
+66.3 R on the four futures in 2000–2026 (725 trades,
8 of 27 years down). The edge is not constant across eras. Cash years use conservative
fills (stop exits 10% worse, 0.03% cost) and one market, so they have fewer trades per year than the futures years.

## win_rate_vs_profit.png
Win rate against total R on the futures 2000–2026 for the main rule, the cycle-040 "V2" rule and each one-change
option. V2 wins 78.1% of trades but makes only +22.6 R from 228 trades, about
34% of the main rule's +66.3 R at 62.8% wins. The highest-win single change
(S3, stop 3.0×: 70.2% wins) makes
+42.5 R; the largest total (T3, no trend filter:
+98.1 R) wins only 61.5% (and dropping the trend filter lost
−78.2 R on the S&P 500 in 1962–1987). A high win rate is not the goal; total R after costs is.

## zero_wipeout_by_capital.png
Share of 2,000 resampled paths that are below the starting balance after 1 and 5 years, for $1k–$50k starts with
the floor guard and 2% or 5% risk per trade (cycle 035). 0% of paths are wiped out in every row, but at 2% risk
$1k, $2.5k, $5k, $10k **never trade at all** (one micro contract risks $375–$1,154, more than 2% of those balances), and at
5% risk $1k, $2.5k, $5k never trade. Where it does trade, about 29–35% of paths are down after
1 year and 12–24% after 5 years: survival is not the same as steady profit.
