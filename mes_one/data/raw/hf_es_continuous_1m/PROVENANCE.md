# Provenance — ES continuous one-minute bars (Hugging Face)

- Source: Hugging Face dataset `Khanhpham1992/es-futures-1m`, file `es_continuous_1m.parquet`
  (dataset revision `3e05c0408e59cec1b4ec8ca6f26e5ab058a95e09`, created 2026-04-20).
- Downloaded 2026-12-18. SHA-256 `60341739833d7fe98bbfd4c598e5885d04509c9133aa295f165f5243274a4e3a`, 14,918,499 bytes.
- Fetch: `curl -L -o es_continuous_1m.parquet https://huggingface.co/datasets/Khanhpham1992/es-futures-1m/resolve/main/es_continuous_1m.parquet`
- **Status: third-party, unverified, no dataset card and no stated licence.** The original vendor is unknown; the
  `instrument_id` column suggests an exchange-data vendor export. Used for private research only and **not
  redistributed**: the file is git-ignored.
- Contents: 646,948 one-minute bars, 2020-11-17 to 2024-07-19 (UTC bar-open timestamps), columns
  `instrument_id, open, high, low, close, volume, adj_open, adj_high, adj_low, adj_close`. Only the unadjusted
  prices and `instrument_id` are used.
- Inspection (2026-12-18): no duplicate or out-of-order timestamps, no OHLC inconsistencies, all prices on the
  0.25 grid, no zero-volume bars, no gaps inside any full RTH session. Coverage is patchy: 599 calendar days carry
  data, 458 have a complete 390-minute RTH session, and several multi-week or multi-month stretches are missing.
  14 contract changes are marked by `instrument_id`.
- These are **ES** prices. MES One loads them with MES contract economics as a proxy (same index, same tick grid).
- The companion file `es_features_ready.parquet` (267 MB, someone else's engineered features) was not downloaded.
