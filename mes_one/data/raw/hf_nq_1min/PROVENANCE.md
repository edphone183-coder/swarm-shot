# Provenance — NQ continuous one-minute bars (Hugging Face)

- Source: Hugging Face dataset `mdelcristo/NQ-F_1min_OHLCV_Parquet` (revision
  `29f4758ae8968dce79f39315ecb53722dcfd729c`), **MIT licence** as stated on the dataset.
- Files: `NQ_1min_2015.parquet` … `NQ_1min_2025.parquet`, downloaded 2026-12-18. Checksums in `SHA256SUMS`.
- Fetch: `curl -L -O https://huggingface.co/datasets/mdelcristo/NQ-F_1min_OHLCV_Parquet/resolve/main/NQ_1min_<year>.parquet`
- Status: third-party and unverified. Not committed (git-ignored); re-download with the command above.
- Contents: 3,666,771 rows, 2015-01-01 to 2025-07-25, naive UTC bar-open timestamps, columns
  `timestamp, open, high, low, close, volume`.
- Inspection (2026-12-18): prices on the 0.25 grid, no OHLC inconsistencies, no zero-volume bars, 224 duplicated
  timestamps (first kept), 2,594 trading days with a complete 390-minute RTH session. Unadjusted continuous contract
  with no contract identifier.
- These are **NQ** prices. MES One loads them with MNQ (micro Nasdaq-100) contract economics: $0.50 per tick.
