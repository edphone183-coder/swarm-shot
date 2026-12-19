# Research library (directive section 6)

Only sources this project actually used are listed as used. "Read" means the text was accessed in this environment;
"from knowledge" means it was applied from the published method without reading the text here (no claim of having
read it). Videos were never watched: none were accessible.

| Source | Author(s), year | Access | Key finding used | Hypothesis / implementation | Result here | Improved the model? |
|---|---|---|---|---|---|---|
| Foundations of Technical Analysis (J. Finance) | Lo, Mamaysky, Wang, 2000 | from knowledge | Kernel-smoothed extrema define 10 chart patterns objectively | `mesone/daily/patterns.py`, `autoresearch/patterns.py` (cycles 014, 016) | FAILED at 3:1 after costs | No |
| Short Term Trading Strategies That Work | Connors, Alvarez, 2008 | from knowledge | RSI(2) pullback in uptrends wins often | `mesone/daily/pullback.py` (cycle 013) | PASSED its marks after publication, far below 3:1 rule's profit | Comparison ledger only |
| Time series momentum (J. Financial Economics) | Moskowitz, Ooi, Pedersen, 2012 | from knowledge | Trend following works across many futures; diversification raises return per risk | Planned multi-market test | BLOCKED: no free daily data for gold/bonds/FX/energy reachable | Pending |
| A Century of Evidence on Trend-Following Investing | Hurst, Ooi, Pedersen, 2017 | from knowledge | Same, over 100+ years | as above | as above | Pending |
| Day Trading for a Living? | Chague, De-Losso, Giovannetti, 2019 | from knowledge | 97% of persistent Brazilian futures day traders lost money | Context for targets | — | — |
| Do Day Traders Rationally Learn About Their Ability? | Barber, Lee, Liu, Odean | from knowledge | <1% of Taiwanese day traders predictably profitable | Context for targets | — | — |
| The Deflated Sharpe Ratio; Probability of Backtest Overfitting | Bailey, López de Prado, 2014; Bailey, Borwein, López de Prado, Zhu, 2016 | from knowledge | Correct performance for the number of trials | Bonferroni and held-back years used instead (cycles 015–020); DSR/PBO not yet computed | — | Backlog |
| Advances in Financial Machine Learning | López de Prado, 2018 | from knowledge | Meta-labelling, purged CV, triple-barrier labels | Meta-labelling (cycles 001–002), triple-barrier-style 3:1 labels (015–020), walk-forward (020) | Gates/filters failed; walk-forward model a lead | No (lead) |
| Systematic Trading | Carver, 2015 | from knowledge | Volatility-scaled sizing, many rules × many markets | Sizing study (cycle 021); multi-market blocked | — | — |
| NinjaTrader futures trading costs blog | NinjaTrader, Aug 2026 | read (web search) | ~$1.88 round-trip fees on a micro (free plan) | `REAL_COST` in `mesone/paper/run.py` | Realistic cost shown beside official $7 | Reporting |
| ICT concepts (fair value gaps, silver bullet, Judas swing) | public written definitions | from knowledge | — | `mesone/sessions/ict.py` (cycle 011) | FAILED after costs | No |

Not accessed: CME, CFTC, NFA, BLS, BEA, Federal Reserve sites beyond the FOMC dates already in
`data/economic/fomc_meetings.csv`; SSRN/arXiv full texts; any video. Order-book, footprint, cumulative delta and
tick data: UNAVAILABLE (not in any reachable dataset; never manufactured from candles).
