"""Loader tests. All fixtures are tiny hand-written files in tmp_path (not market data)."""
import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from mesone.core.types import Bars
from mesone.data import (load_default, load_generic_csv, load_ninjatrader_export, load_ninjatrader_ticks,
                         load_seconds, load_topstepx_csv, ticks_to_bars, write_manifest)

HEADER = "datetime,open,high,low,close,volume\n"
ROWS = [
    "2026-01-20T14:30:00,6880.25,6880.50,6878.50,6880.00,446",
    "2026-01-20T14:31:00,6880.00,6881.00,6879.75,6880.75,391",
    "2026-01-20T14:32:00,6880.75,6882.25,6880.50,6882.00,717",
    "2026-01-20T14:33:00,6882.00,6882.00,6880.00,6880.25,120",
]


def _epoch(text: str, tz: str = "UTC") -> int:
    return int(pd.Timestamp(text, tz=tz).timestamp())


def _write(tmp_path, rows, name="MES_1min_test.csv", header=HEADER):
    p = tmp_path / name
    p.write_text(header + "\n".join(rows) + ("\n" if rows else ""))
    return p


def test_topstepx_basic_open_stamps_and_ticks(tmp_path):
    b = load_topstepx_csv(_write(tmp_path, ROWS), "MES")
    assert isinstance(b, Bars) and len(b) == 4 and b.bar_seconds == 60 and not b.synthetic
    assert b.ts[0] == _epoch("2026-01-20 14:30:00")          # stamp is the bar OPEN, unchanged
    assert list(np.diff(b.ts)) == [60, 60, 60]
    assert (b.o[0], b.h[0], b.l[0], b.c[0], b.v[0]) == (27521, 27522, 27514, 27520, 446)   # 6880.25 / 0.25
    assert b.load_stats["rows_read"] == 4 and b.load_stats["rows_out"] == 4
    assert b.source.startswith("topstepx_github:")


def test_close_stamped_file_is_shifted_to_bar_open(tmp_path):
    p = _write(tmp_path, ROWS)
    as_open = load_topstepx_csv(p, "MES", 60, stamp="open")
    as_close = load_topstepx_csv(p, "MES", 60, stamp="close")
    assert np.array_equal(as_close.ts, as_open.ts - 60)
    with pytest.raises(ValueError):
        load_topstepx_csv(p, "MES", 60, stamp="middle")


def test_duplicates_are_deduped_deterministically_and_counted(tmp_path):
    rows = ROWS + [ROWS[1],                                                    # identical duplicate
                   "2026-01-20T14:32:00,6880.75,6883.00,6880.50,6882.50,800"]  # conflicting duplicate (later row)
    b = load_topstepx_csv(_write(tmp_path, rows), "MES")
    assert len(b) == 4 and np.all(np.diff(b.ts) > 0)
    s = b.load_stats
    assert s["duplicate_rows_identical"] == 1 and s["duplicate_rows_conflicting"] == 1
    i = int(np.flatnonzero(b.ts == _epoch("2026-01-20 14:32:00"))[0])
    assert b.h[i] == 6883 * 4 and b.v[i] == 800                               # the LAST row for a stamp wins
    assert s["rows_out_of_order"] == 2


def test_out_of_order_rows_are_sorted_and_counted(tmp_path):
    b = load_topstepx_csv(_write(tmp_path, [ROWS[2], ROWS[0], ROWS[3], ROWS[1]]), "MES")
    ref = load_topstepx_csv(_write(tmp_path, ROWS, "ref.csv"), "MES")
    assert np.array_equal(b.ts, ref.ts) and np.array_equal(b.c, ref.c)
    assert b.load_stats["rows_out_of_order"] == 2 and ref.load_stats["rows_out_of_order"] == 0


def test_off_grid_prices_rounded_and_counted(tmp_path):
    b = load_topstepx_csv(_write(tmp_path, ["2026-01-20T14:30:00,6880.25,6880.60,6878.50,6880.10,5"]), "MES")
    assert b.load_stats["offgrid_price_values"] == 2 and b.load_stats["rows_offgrid_price"] == 1
    assert b.h[0] == 27522 and b.c[0] == 27520                                # nearest quarter point


@pytest.mark.parametrize("mode,expect_len", [("drop", 3), ("repair", 4)])
def test_inconsistent_ohlc_policy(tmp_path, mode, expect_len):
    rows = ROWS[:3] + ["2026-01-20T14:33:00,6882.00,6881.00,6880.00,6880.25,120"]   # high < open
    b = load_generic_csv(_write(tmp_path, rows), "MES", on_bad_ohlc=mode)
    assert len(b) == expect_len and b.load_stats["rows_bad_ohlc"] == 1
    if mode == "repair":
        assert b.h[-1] == 6882 * 4 and b.l[-1] == 6880 * 4
    with pytest.raises(ValueError):
        load_generic_csv(_write(tmp_path, rows), "MES", on_bad_ohlc="raise")


def test_unusable_rows_dropped_and_counted(tmp_path):
    rows = ROWS + ["not-a-date,1,1,1,1,1", "2026-01-20T14:40:00,6880,6881,6879,,10",
                   "2026-01-20T14:41:00,6880,6881,6879,6880,-5"]
    b = load_topstepx_csv(_write(tmp_path, rows), "MES")
    s = b.load_stats
    assert len(b) == 4
    assert (s["rows_bad_timestamp"], s["rows_nonfinite"], s["rows_negative_volume"]) == (1, 1, 1)
    assert s["rows_read"] == 7 and s["rows_out"] == 4


def test_header_only_file_gives_empty_bars(tmp_path):
    b = load_topstepx_csv(_write(tmp_path, []), "MES")
    assert len(b) == 0 and b.load_stats["rows_read"] == 0


def test_generic_csv_timezone_columns_and_separator(tmp_path):
    p = tmp_path / "g.txt"
    p.write_text("when;O;H;L;C;Vol\n2026-01-20 08:30:00;100.0;101.0;99.0;100.5;7\n"
                 "2026-07-20 08:30:00;100.0;101.0;99.0;100.5;7\n")
    b = load_generic_csv(p, "MES", ts_col="when", tz="America/Chicago", stamp="close", bar_seconds=300,
                         o_col="O", h_col="H", l_col="L", c_col="C", v_col="Vol", sep=";")
    assert b.bar_seconds == 300
    assert b.ts[0] == _epoch("2026-01-20 14:30:00") - 300                    # CST = UTC-6, close-stamped
    assert b.ts[1] == _epoch("2026-07-20 13:30:00") - 300                    # CDT = UTC-5
    with pytest.raises(ValueError):
        load_generic_csv(p, "MES", ts_col="nope", sep=";")


def test_generic_csv_honours_explicit_utc_offsets(tmp_path):
    p = tmp_path / "o.csv"
    p.write_text(HEADER + "2026-01-20T09:30:00-05:00,100,101,99,100,1\n2026-01-20T09:31:00-05:00,100,101,99,100,1\n")
    b = load_generic_csv(p, "MES", tz="Asia/Tokyo")                          # tz is ignored for aware stamps
    assert b.ts[0] == _epoch("2026-01-20 14:30:00")


def test_missing_files_raise_with_guidance(tmp_path, monkeypatch):
    with pytest.raises(FileNotFoundError):
        load_topstepx_csv(tmp_path / "absent.csv", "MES")
    monkeypatch.setenv("MESONE_RAW_DIR", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="MESONE_RAW_DIR"):
        load_default("MES")
    with pytest.raises(FileNotFoundError, match="tick"):
        load_seconds("MES")
    _write(tmp_path, ROWS, "MES_1min_20260120_20260120.csv")
    assert len(load_default("MES")) == 4


# ------------------------------------------------------------------ NinjaTrader
NT_MINUTE = ("20260120 093100;6880.25;6880.5;6878.5;6880;446\n"
             "20260120 093200;6880;6881;6879.75;6880.75;391\n"
             "20260720 093100;6300;6301;6299;6300.5;10\n")


def test_ninjatrader_minute_export_end_stamps_and_dst(tmp_path):
    p = tmp_path / "MES 03-26.Last.txt"
    p.write_text(NT_MINUTE)
    b = load_ninjatrader_export(p, "MES")
    assert len(b) == 3 and b.bar_seconds == 60
    assert b.ts[0] == _epoch("2026-01-20 09:30:00", "America/New_York")      # 09:31:00 END -> 09:30 open
    assert b.ts[0] == _epoch("2026-01-20 14:30:00")                          # EST
    assert b.ts[2] == _epoch("2026-07-20 13:30:00")                          # EDT
    assert (b.o[0], b.h[0], b.l[0], b.c[0], b.v[0]) == (27521, 27522, 27514, 27520, 446)
    assert b.load_stats["stamp"] == "close" and b.source.startswith("ninjatrader:")


def test_ninjatrader_timezone_and_bar_size_are_configurable(tmp_path):
    p = tmp_path / "nt.txt"
    p.write_text(NT_MINUTE)
    utc = load_ninjatrader_export(p, "MES", tz="UTC")
    ny = load_ninjatrader_export(p, "MES", tz="America/New_York")
    assert utc.ts[0] == _epoch("2026-01-20 09:30:00") and ny.ts[0] - utc.ts[0] == 5 * 3600
    five = load_ninjatrader_export(p, "MES", tz="UTC", bar_seconds=300)
    assert five.ts[0] == _epoch("2026-01-20 09:26:00")


def test_ninjatrader_comma_decimal_and_header_line(tmp_path):
    p = tmp_path / "nt.txt"
    p.write_text("Date Time;Open;High;Low;Close;Volume\n20260120 093100;6880,25;6880,5;6878,5;6880;446\n")
    b = load_ninjatrader_export(p, "MES", decimal=",")
    assert len(b) == 1 and b.o[0] == 27521


def test_ninjatrader_ambiguous_dst_hour_is_dropped_not_guessed(tmp_path):
    p = tmp_path / "nt.txt"                         # 01:30 on 2026-11-01 happens twice in New York
    p.write_text("20261101 013000;100;101;99;100;1\n20261101 033000;100;101;99;100;1\n"
                 "20260308 023000;100;101;99;100;1\n")              # 02:30 on 2026-03-08 does not exist
    b = load_ninjatrader_export(p, "MES")
    assert len(b) == 1 and b.load_stats["rows_bad_timestamp"] == 2


NT_TICKS = ("20260120 093000 1230000;6880.25;6880;6880.25;2\n"
            "20260120 093000 1230000;6880.25;6880;6880.25;1\n"       # same stamp: separate trade, must be kept
            "20260120 093000 9990001;6880;6880;6880.25;5\n"
            "20260120 093001 0000000;6880.5;6880.25;6880.5;3\n")


def test_ninjatrader_ticks_preserve_genuine_bid_ask_and_precision(tmp_path):
    p = tmp_path / "ticks.txt"
    p.write_text(NT_TICKS + "garbage;1;1;1;1\n")
    t = load_ninjatrader_ticks(p, "MES")
    assert len(t) == 4 and t.attrs["load_stats"]["rows_dropped_unparseable"] == 1   # nothing deduplicated or invented
    base = _epoch("2026-01-20 14:30:00") * 1_000_000_000
    assert list(t["epoch_ns"]) == [base + 123_000_000, base + 123_000_000, base + 999_000_100, base + 1_000_000_000]
    assert list(t["bid"]) == [6880.0, 6880.0, 6880.0, 6880.25] and list(t["ask"]) == [6880.25, 6880.25, 6880.25, 6880.5]
    assert list(t["last_ticks"]) == [27521, 27521, 27520, 27522] and list(t["volume"]) == [2, 1, 5, 3]
    b = ticks_to_bars(t, "MES", 1)
    assert len(b) == 2 and (b.o[0], b.h[0], b.l[0], b.c[0], b.v[0]) == (27521, 27521, 27520, 27520, 8)


def test_write_manifest_hash_rows_and_range(tmp_path):
    p1 = _write(tmp_path, ROWS, "a.csv")
    p2 = tmp_path / "nt.txt"
    p2.write_text(NT_MINUTE)
    m = write_manifest([p2, p1], name="unit", out_dir=tmp_path / "manifests")
    by = {f["file"]: f for f in m["files"]}
    assert by["a.csv"]["sha256"] == hashlib.sha256(p1.read_bytes()).hexdigest()
    assert by["a.csv"]["rows"] == 4 and by["a.csv"]["has_header"]
    assert by["a.csv"]["first_stamp"] == "2026-01-20T14:30:00" and by["a.csv"]["last_stamp"] == "2026-01-20T14:33:00"
    assert by["nt.txt"]["rows"] == 3 and not by["nt.txt"]["has_header"]
    saved = json.loads((tmp_path / "manifests" / "unit.json").read_text())
    assert saved["dataset_hash"] == m["dataset_hash"] and saved["n_files"] == 2
    assert write_manifest([p1, p2], name="u2", out_dir=tmp_path / "manifests")["dataset_hash"] == m["dataset_hash"]
