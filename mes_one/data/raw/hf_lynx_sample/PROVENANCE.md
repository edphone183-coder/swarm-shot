# 2026 equity-index futures sample (one-minute bars)

- **Source:** Hugging Face dataset `lynx1231/historical-equity-index-futures-data-sample`, file
  `part-00000.parquet` (revision `1e10ad1f78044d494fe00e0b252fad6cbc097e98`). Published as a free evaluation sample; licence field "other".
  Downloaded 2026-12-18 through the session's network proxy with a generic client name. Nothing was purchased.
- **File:** 10213498 bytes, sha256 `3c89d4069070ce36123fc20e5bbac71e34a71ae401335df6b11937efcd7d0b0d`. Not committed (git-ignored); the dataset's own README is beside it.
- **Content:** 904,659 one-minute rows for individual NQ, ES, RTY and HSI contracts (H26, M26, U26, Z26 and
  Hang Seng months). Front-month coverage runs from December 2025 to 2026-07-10.
- **Established by inspection:** `timestamp` is milliseconds of Chicago wall-clock time written as if UTC and
  marks the bar open; the 16:00 Chicago hour (17:00 New York, the maintenance break) is empty; OHLC values are
  consistent; from 2025-12-22 each front contract has about 1,380 bars per trading day.
- **Status:** third-party and unverified. Used once, as unseen data for cycle 006 run 3
  (`mesone/data/lynx_2026.py`). After that run it counts as seen.
