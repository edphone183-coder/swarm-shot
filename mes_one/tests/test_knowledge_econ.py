import numpy as np
import pandas as pd

from mesone.ingestion.economic_calendar import (event_window_mask, load_fomc, minutes_to_next_event, status)
from mesone.knowledge.index import VaultIndex, parse_frontmatter

NOTE = """---
title: Fair Value Gap
type: concept
tags: [ict, price-action]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://example.org/a
related: ["[[Order Block]]", "[[Liquidity Sweep]]"]
testable_hypothesis: Returns after a bullish gap retest exceed unconditional returns.
---
## Definition
A three candle imbalance. See [[Order Block]] and [[Liquidity Sweep|sweeps]].
"""


def _vault(tmp_path):
    (tmp_path / "08 ICT Research").mkdir()
    (tmp_path / "08 ICT Research" / "Fair Value Gap.md").write_text(NOTE, encoding="utf-8")
    (tmp_path / "08 ICT Research" / "Order Block.md").write_text(
        NOTE.replace("Fair Value Gap", "Order Block").replace("2026-12-18", "2027-06-01").replace("grade: D", "grade: B"),
        encoding="utf-8")
    (tmp_path / "plain.md").write_text("no frontmatter here about volatility", encoding="utf-8")
    return tmp_path


def test_frontmatter_parsing():
    meta, body = parse_frontmatter(NOTE)
    assert meta["title"] == "Fair Value Gap" and meta["tags"] == ["ict", "price-action"]
    assert meta["sources"] == ["https://example.org/a"] and meta["evidence_grade"] == "D"
    assert meta["related"] == ["[[Order Block]]", "[[Liquidity Sweep]]"]
    assert body.startswith("## Definition")
    assert parse_frontmatter("hello")[0] == {}


def test_search_respects_availability_date_and_grade(tmp_path):
    idx = VaultIndex.build(_vault(tmp_path))
    assert idx.stats()["notes"] == 3
    hits = idx.search("candle imbalance gap", as_of="2026-12-31")
    assert [n.title for _, n in hits] == ["Fair Value Gap"]          # the 2027 note is not yet available
    assert len(idx.search("candle imbalance", as_of="2027-12-31")) == 2
    assert idx.search("candle imbalance", as_of="2026-01-01") == []   # nothing existed yet: no leakage into the past
    assert [n.title for _, n in idx.search("candle imbalance", as_of="2027-12-31", min_grade="B")] == ["Order Block"]


def test_educational_notes_are_never_validated_rules(tmp_path):
    idx = VaultIndex.build(_vault(tmp_path))
    assert idx.validated_rules() == []
    assert len(idx.hypotheses()) == 2
    assert idx.graph()["edges"] >= 1


def test_cache_roundtrip(tmp_path):
    v = _vault(tmp_path / "v") if (tmp_path / "v").mkdir() is None else None
    cache = tmp_path / "idx.json"
    a = VaultIndex.load_or_build(v, cache)
    assert cache.exists()
    b = VaultIndex.load_or_build(v, cache)
    assert a.fingerprint() == b.fingerprint()


def test_calendar_unavailable_is_explicit(tmp_path):
    assert load_fomc(tmp_path / "missing.csv") == []
    st = status([])
    assert not st.available and "UNAVAILABLE" in st.note
    assert np.isnan(minutes_to_next_event(np.array([0, 60]), [])).all()


def test_fomc_times_are_dst_correct(tmp_path):
    p = tmp_path / "f.csv"
    p.write_text("date,statement_time_et,has_sep,source_url\n2026-01-28,14:00,0,u\n2026-06-17,14:00,1,u\nbad,xx,0,u\n")
    ev = load_fomc(p)
    assert len(ev) == 2                                             # malformed row skipped, not guessed
    assert pd.Timestamp(ev[0].ts, unit="s", tz="UTC").hour == 19    # 14:00 EST = 19:00 UTC
    assert pd.Timestamp(ev[1].ts, unit="s", tz="UTC").hour == 18    # 14:00 EDT = 18:00 UTC
    ts = np.array([ev[0].ts - 600, ev[0].ts - 601, ev[0].ts + 1800, ev[1].ts + 1])
    assert list(event_window_mask(ts, ev, 10, 30)) == [True, False, True, True]
    m = minutes_to_next_event(ts, ev)
    assert m[0] == 10.0 and np.isnan(m[3])
