# Provenance — economic calendar snapshot

- Source: Hugging Face dataset `Ehsanrs2/Forex_Factory_Calendar`, revision `5cf3d34732b7995b3bc455139495257e64b2e1b4`.
- File: `forex_factory_cache.csv`, 68,231,084 bytes, sha256 `f4e92bca4168cfe6e4598d3d2a69ac933dfd6c7c94550e056498a418e3efaf5e`.
- Licence stated by the uploader: MIT. Third-party scrape of a public calendar; unverified.
- Coverage: 2007-01-01 to 2025-04-07, 83,427 rows, 21,514 for USD.
- Downloaded 2026-12-18 with an honestly labelled client. The CSV is not committed.
- Known defects: most rows carry a placeholder time (local midnight of the collector's timezone) instead of the
  release time. The loader takes the date as written for those rows and uses the standard release time for
  listed releases (`mesone/ingestion/econ_news.py`). Unscheduled events are present (the two emergency FOMC
  meetings of March 2020); FOMC days from 2019 come from the project's verified list.
- Check: every scheduled FOMC day 2019–2025-04 in the verified list is in the snapshot, and the snapshot's only
  extras are the two emergency meetings (`tests/test_econ_news.py`).
- Only six named columns are parsed. Free text in the file is never interpreted or acted on.
