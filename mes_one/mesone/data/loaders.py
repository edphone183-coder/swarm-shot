"""Market-data loaders. Every loader returns :class:`mesone.core.types.Bars` whose ``ts`` is
the UTC epoch second at which the bar OPENS, with prices in integer ticks.

Nothing is invented here: rows are parsed, converted, and (when they are unusable) dropped
and COUNTED. The counts travel with the result as ``bars.load_stats`` (a plain dict) so the
validation report can show exactly what the loader did.

Cleaning policy (deterministic, applied in this order)
------------------------------------------------------
1. rows whose timestamp cannot be parsed / localised, or with non-finite O/H/L/C/V   -> dropped
2. rows with negative volume                                                         -> dropped
3. prices not on the instrument tick grid                -> rounded to the nearest tick, counted
4. rows whose OHLC is self-inconsistent (high < max(o,c), low > min(o,c))
   -> dropped by default (``on_bad_ohlc="drop"``); ``"repair"`` widens high/low; ``"raise"`` aborts
5. out-of-order rows                                     -> stable sort by timestamp, counted
6. duplicate timestamps -> the LAST row in file order wins (a later row for the same stamp is
   treated as the vendor's correction); identical and conflicting duplicates are counted apart

Timestamp convention of the local TopstepX files (determined empirically, see
``mesone.data.quality.detect_stamp_convention`` and ``reports/data_quality.md``): both the
1-minute and the 1-second files stamp the bar OPEN. Aggregating the 1-second bars into minutes
reproduces the 1-minute O/H/L/C exactly for ~95% of all overlapping minutes (~99.6% outside the
two contract-roll-contaminated dates) under the "open" hypothesis and for <0.2% under "close".
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd

from mesone.core.instruments import get_instrument
from mesone.core.types import Bars

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw" / "topstepx_github"
MANIFEST_DIR = PROJECT_ROOT / "data" / "manifests"

#: Empirically determined stamp convention of the TopstepX-origin CSV files (bar OPEN).
TOPSTEPX_STAMP = "open"

_GRID_EPS = 1e-6


@dataclass
class LoadStats:
    """What a loader did to a file. All counts are rows unless stated otherwise."""
    path: str = ""
    symbol: str = ""
    bar_seconds: int = 0
    stamp: str = "open"                 # convention of the FILE; output ts is always bar open
    tz: str = "UTC"
    rows_read: int = 0
    rows_bad_timestamp: int = 0         # unparseable / ambiguous / non-existent local time
    rows_nonfinite: int = 0
    rows_negative_volume: int = 0
    rows_fractional_volume: int = 0     # rounded to the nearest contract
    offgrid_price_values: int = 0       # individual O/H/L/C values not on the tick grid (rounded)
    rows_offgrid_price: int = 0
    rows_bad_ohlc: int = 0
    bad_ohlc_action: str = "drop"
    rows_out_of_order: int = 0          # rows stamped earlier than a row above them
    duplicate_rows_identical: int = 0   # dropped duplicates equal to the surviving row
    duplicate_rows_conflicting: int = 0 # dropped duplicates that DIFFER from the surviving row
    rows_off_grid_timestamp: int = 0    # bar open not a multiple of bar_seconds (kept as is)
    rows_out: int = 0
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# --------------------------------------------------------------------------- helpers
def _naive_to_epoch(naive: pd.Series, tz: str) -> tuple[np.ndarray, np.ndarray]:
    """Localise naive wall-clock datetimes in ``tz`` -> (UTC epoch seconds, valid mask).

    Ambiguous (autumn DST hour) and non-existent (spring DST hour) local times cannot be
    mapped to a unique instant; they are marked invalid rather than guessed.
    """
    naive = pd.Series(naive).reset_index(drop=True)
    if getattr(naive.dt, "tz", None) is not None:
        aware = naive.dt.tz_convert("UTC")
    elif tz.upper() == "UTC":
        aware = naive.dt.tz_localize("UTC")
    else:
        aware = naive.dt.tz_localize(tz, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
    valid = aware.notna().to_numpy()
    filled = aware.dt.tz_localize(None).fillna(pd.Timestamp(0)).dt.as_unit("ns")
    epoch_ns = filled.to_numpy().astype("datetime64[ns]").astype(np.int64)
    return np.floor_divide(epoch_ns, 1_000_000_000), valid


def _parse_timestamps(raw: pd.Series, tz: str, ts_format: str | None) -> tuple[np.ndarray, np.ndarray]:
    raw = raw.astype("string").str.strip()
    if ts_format is not None:
        dt = pd.to_datetime(raw, format=ts_format, errors="coerce")
    else:
        try:
            dt = pd.to_datetime(raw, format="ISO8601", errors="coerce")
        except (ValueError, TypeError):
            dt = pd.to_datetime(raw, format="ISO8601", errors="coerce", utc=True)
        if dt.dtype == object:           # mixed offsets -> force UTC
            dt = pd.to_datetime(raw, format="ISO8601", errors="coerce", utc=True)
    return _naive_to_epoch(dt, tz)


def _to_float(col: pd.Series, decimal: str = ".") -> np.ndarray:
    if col.dtype.kind in "fiu":
        return col.to_numpy(dtype=np.float64)
    s = col.astype("string").str.strip()
    if decimal != ".":
        s = s.str.replace(decimal, ".", regex=False)
    return pd.to_numeric(s, errors="coerce").to_numpy(dtype=np.float64, na_value=np.nan)


def build_bars(ts_open: np.ndarray, ts_valid: np.ndarray, o: np.ndarray, h: np.ndarray, l: np.ndarray,
               c: np.ndarray, v: np.ndarray, symbol: str, bar_seconds: int, source: str,
               stats: LoadStats, on_bad_ohlc: str = "drop") -> Bars:
    """Apply the module's cleaning policy to raw columns and build ``Bars`` (+ ``load_stats``)."""
    if on_bad_ohlc not in ("drop", "repair", "raise"):
        raise ValueError("on_bad_ohlc must be 'drop', 'repair' or 'raise'")
    if bar_seconds < 1:
        raise ValueError("bar_seconds must be >= 1")
    inst = get_instrument(symbol)
    tick = float(inst.tick_size)
    ts = np.asarray(ts_open, dtype=np.int64)
    px = np.column_stack([np.asarray(a, dtype=np.float64) for a in (o, h, l, c)])
    vol = np.asarray(v, dtype=np.float64)
    stats.symbol, stats.bar_seconds, stats.bad_ohlc_action = symbol, int(bar_seconds), on_bad_ohlc
    stats.rows_read = int(len(ts))

    ts_ok = np.asarray(ts_valid, dtype=bool)
    stats.rows_bad_timestamp = int((~ts_ok).sum())
    finite = np.isfinite(px).all(axis=1) & np.isfinite(vol)
    stats.rows_nonfinite = int((ts_ok & ~finite).sum())
    keep = ts_ok & finite
    neg = keep & (vol < 0)
    stats.rows_negative_volume = int(neg.sum())
    keep &= ~neg
    ts, px, vol = ts[keep], px[keep], vol[keep]

    vr = np.rint(vol)
    stats.rows_fractional_volume = int((np.abs(vol - vr) > _GRID_EPS).sum())
    q = px / tick
    qr = np.rint(q)
    off = np.abs(q - qr) > _GRID_EPS
    stats.offgrid_price_values = int(off.sum())
    stats.rows_offgrid_price = int(off.any(axis=1).sum())
    t = qr.astype(np.int64)
    oo, hh, ll, cc = t[:, 0], t[:, 1], t[:, 2], t[:, 3]
    vv = vr.astype(np.int64)

    bad = (hh < np.maximum(oo, cc)) | (ll > np.minimum(oo, cc))
    stats.rows_bad_ohlc = int(bad.sum())
    if stats.rows_bad_ohlc:
        if on_bad_ohlc == "raise":
            raise ValueError(f"{stats.rows_bad_ohlc} rows with inconsistent OHLC in {stats.path or source}")
        if on_bad_ohlc == "repair":
            hh = np.maximum.reduce([oo, hh, ll, cc])
            ll = np.minimum.reduce([oo, t[:, 1], ll, cc])
        else:
            g = ~bad
            ts, oo, hh, ll, cc, vv = ts[g], oo[g], hh[g], ll[g], cc[g], vv[g]

    n = len(ts)
    if n:
        run_max = np.maximum.accumulate(ts)
        stats.rows_out_of_order = int((ts[1:] < run_max[:-1]).sum())
        order = np.argsort(ts, kind="stable")
        ts, oo, hh, ll, cc, vv = (a[order] for a in (ts, oo, hh, ll, cc, vv))
        last = np.r_[ts[1:] != ts[:-1], True]            # last row of every equal-timestamp run
        if not last.all():
            grp = np.cumsum(np.r_[True, ts[1:] != ts[:-1]]) - 1
            win = np.flatnonzero(last)[grp]              # index of the surviving row per row
            same = np.ones(n, dtype=bool)
            for a in (oo, hh, ll, cc, vv):
                same &= a == a[win]
            dropped = ~last
            stats.duplicate_rows_identical = int((dropped & same).sum())
            stats.duplicate_rows_conflicting = int((dropped & ~same).sum())
            ts, oo, hh, ll, cc, vv = (a[last] for a in (ts, oo, hh, ll, cc, vv))
    stats.rows_off_grid_timestamp = int((ts % bar_seconds != 0).sum())
    stats.rows_out = int(len(ts))
    bars = Bars(symbol, ts, oo, hh, ll, cc, vv, int(bar_seconds), source, False)
    bars.load_stats = stats.to_dict()                    # type: ignore[attr-defined]
    return bars


def _stamp_shift(stamp: str, bar_seconds: int) -> int:
    if stamp == "open":
        return 0
    if stamp == "close":
        return -int(bar_seconds)
    raise ValueError("stamp must be 'open' or 'close'")


# --------------------------------------------------------------------------- generic CSV
def load_generic_csv(path: str | os.PathLike, symbol: str, ts_col: str | int = "datetime", tz: str = "UTC",
                     stamp: str = "open", bar_seconds: int = 60, o_col: str | int = "open",
                     h_col: str | int = "high", l_col: str | int = "low", c_col: str | int = "close",
                     v_col: str | int = "volume", sep: str = ",", ts_format: str | None = None,
                     decimal: str = ".", header: int | None | str = "infer",
                     names: Sequence[str] | None = None, on_bad_ohlc: str = "drop",
                     source: str | None = None) -> Bars:
    """Load any delimited OHLCV bar file.

    ``tz`` is the timezone of naive timestamps in the file (stamps carrying an explicit UTC
    offset are honoured as written). ``stamp`` says whether the file stamps the bar ``"open"``
    or the bar ``"close"``; the returned ``Bars.ts`` is always the bar OPEN in UTC.
    """
    shift = _stamp_shift(stamp, bar_seconds)
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"bar file not found: {path}")
    df = pd.read_csv(path, sep=sep, header=header, names=list(names) if names is not None else None,
                     dtype={ts_col: "string"}, skipinitialspace=True)
    missing = [c for c in (ts_col, o_col, h_col, l_col, c_col, v_col) if c not in df.columns]
    if missing:
        raise ValueError(f"{path.name}: missing columns {missing}; found {list(df.columns)}")
    stats = LoadStats(path=str(path), stamp=stamp, tz=tz)
    ts, valid = _parse_timestamps(df[ts_col], tz, ts_format)
    cols = [_to_float(df[c], decimal) for c in (o_col, h_col, l_col, c_col, v_col)]
    return build_bars(ts + shift, valid, *cols, symbol=symbol, bar_seconds=bar_seconds,
                      source=source or f"csv:{path.name}", stats=stats, on_bad_ohlc=on_bad_ohlc)


# --------------------------------------------------------------------------- TopstepX files
def load_topstepx_csv(path: str | os.PathLike, symbol: str, bar_seconds: int = 60,
                      stamp: str = TOPSTEPX_STAMP) -> Bars:
    """Load a ``datetime,open,high,low,close,volume`` CSV of TopstepX / ProjectX origin (UTC).

    The files do not document their stamp convention. It was determined empirically to be the
    bar OPEN (module docstring); ``stamp="close"`` is available should another vendor file of
    the same layout stamp the bar end. The result always carries bar-open timestamps.
    """
    path = Path(path)
    return load_generic_csv(path, symbol, ts_col="datetime", tz="UTC", stamp=stamp, bar_seconds=bar_seconds,
                            ts_format="%Y-%m-%dT%H:%M:%S", source=f"topstepx_github:{path.name}")


def raw_dir() -> Path:
    """Directory holding the local third-party files (override with ``MESONE_RAW_DIR``)."""
    return Path(os.environ.get("MESONE_RAW_DIR", str(DEFAULT_RAW_DIR)))


def find_raw_file(symbol: str, kind: str) -> Path:
    """Locate ``{SYMBOL}_{kind}_*.csv`` (kind: ``1min``, ``tick``, ``1h`` ...) in :func:`raw_dir`."""
    d = raw_dir()
    hits = sorted(glob.glob(str(d / f"{symbol.upper()}_{kind}_*.csv")))
    if not hits:
        raise FileNotFoundError(
            f"No local file matching {symbol.upper()}_{kind}_*.csv in {d}. The raw CSVs are git-ignored "
            "third-party data (see data/raw/topstepx_github/PROVENANCE.md): copy them into that directory, "
            "or point MESONE_RAW_DIR at them, or import your own data with "
            "mesone.data.load_ninjatrader_export / load_generic_csv.")
    return Path(hits[-1])


def load_default(symbol: str = "MES") -> Bars:
    """The local 1-minute file for ``symbol`` (bar-open stamps, UTC)."""
    return load_topstepx_csv(find_raw_file(symbol, "1min"), symbol, 60)


def load_seconds(symbol: str = "MES") -> Bars:
    """The local ``*_tick_*`` file, which really holds ONE-SECOND OHLCV bars (``bar_seconds=1``).

    Seconds without a trade are absent, and the file is a set of ~20,000-row download chunks
    (mostly the US afternoon), not a continuous record. See reports/data_quality.md.
    """
    return load_topstepx_csv(find_raw_file(symbol, "tick"), symbol, 1)


# --------------------------------------------------------------------------- NinjaTrader 8
def _read_nt(path: Path, ncols: int) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"NinjaTrader export not found: {path}")
    df = pd.read_csv(path, sep=";", header=None, dtype="string", skip_blank_lines=True)
    if df.shape[1] < ncols:
        raise ValueError(f"{path.name}: expected {ncols} ';'-separated fields, found {df.shape[1]}")
    df = df.iloc[:, :ncols]
    first = str(df.iloc[0, 0]) if len(df) else ""
    if first and not first.strip()[:8].isdigit():        # tolerate a header line
        df = df.iloc[1:].reset_index(drop=True)
    return df


def load_ninjatrader_export(path: str | os.PathLike, symbol: str, tz: str = "America/New_York",
                            bar_seconds: int = 60, decimal: str = ".", on_bad_ohlc: str = "drop") -> Bars:
    """NinjaTrader 8 minute-bar text export: ``yyyyMMdd HHmmss;open;high;low;close;volume``.

    NT8 stamps each bar with its END time, so ``Bars.ts = stamp - bar_seconds``. ``tz`` is the
    timezone the stamps were written in. That depends on how the export was made (NT8 can write
    UTC or the PC's local time), so CHECK it: ``validate_bars(...)`` reports the Eastern time at
    which the daily CME maintenance break starts in the loaded data; anything other than 17:00
    means ``tz`` is wrong.
    """
    path = Path(path)
    df = _read_nt(path, 6)
    stats = LoadStats(path=str(path), stamp="close", tz=tz)
    ts, valid = _parse_timestamps(df.iloc[:, 0], tz, "%Y%m%d %H%M%S")
    cols = [_to_float(df.iloc[:, k], decimal) for k in range(1, 6)]
    return build_bars(ts - int(bar_seconds), valid, *cols, symbol=symbol, bar_seconds=bar_seconds,
                      source=f"ninjatrader:{path.name}", stats=stats, on_bad_ohlc=on_bad_ohlc)


def load_ninjatrader_ticks(path: str | os.PathLike, symbol: str, tz: str = "America/New_York",
                           decimal: str = ".") -> pd.DataFrame:
    """NinjaTrader 8 tick export: ``yyyyMMdd HHmmss fffffff;last;bid;ask;volume``.

    Returns one row per tick, in file order (a stable sort by time is applied only if the file
    is out of order): ``epoch_ns`` (int64 UTC), ``ts_utc``, ``last``, ``bid``, ``ask`` (floats as
    written), ``last_ticks``/``bid_ticks``/``ask_ticks`` (integer ticks), ``volume``.
    The bid/ask are the genuine quotes recorded with each trade - nothing is synthesised, and
    identical consecutive ticks are kept (they are separate trades). Rows that cannot be parsed
    are dropped and counted in ``df.attrs["load_stats"]``.
    """
    path = Path(path)
    df = _read_nt(path, 5)
    inst = get_instrument(symbol)
    tick = float(inst.tick_size)
    raw = df.iloc[:, 0].str.strip()
    sec, valid = _parse_timestamps(raw.str.slice(0, 15), tz, "%Y%m%d %H%M%S")
    frac_s = raw.str.slice(16).fillna("").str.strip()
    frac_ok = (frac_s.str.fullmatch(r"\d{0,9}")).to_numpy(dtype=bool, na_value=False)
    digits = frac_s.str.len().fillna(0).to_numpy(dtype=np.int64)
    frac_v = pd.to_numeric(frac_s.where(frac_ok & (digits > 0), "0"), errors="coerce").fillna(0).to_numpy(dtype=np.int64)
    frac_ns = frac_v * np.power(10, np.clip(9 - digits, 0, 9)).astype(np.int64)
    last, bid, ask, vol = (_to_float(df.iloc[:, k], decimal) for k in range(1, 5))
    ok = valid & frac_ok & np.isfinite(last) & np.isfinite(bid) & np.isfinite(ask) & np.isfinite(vol) & (vol >= 0)
    epoch_ns = sec * 1_000_000_000 + frac_ns
    out = pd.DataFrame({"epoch_ns": epoch_ns, "last": last, "bid": bid, "ask": ask, "volume": vol})[ok]
    n_disorder = int((out["epoch_ns"].to_numpy()[1:] < np.maximum.accumulate(out["epoch_ns"].to_numpy())[:-1]).sum()) if len(out) > 1 else 0
    if n_disorder:
        out = out.sort_values("epoch_ns", kind="stable")
    out = out.reset_index(drop=True)
    offgrid = 0
    for name in ("last", "bid", "ask"):
        q = out[name].to_numpy() / tick
        qr = np.rint(q)
        offgrid += int((np.abs(q - qr) > _GRID_EPS).sum())
        out[f"{name}_ticks"] = qr.astype(np.int64)
    out["volume"] = np.rint(out["volume"].to_numpy()).astype(np.int64)
    out.insert(1, "ts_utc", pd.to_datetime(out["epoch_ns"].to_numpy(), unit="ns", utc=True))
    out.attrs["symbol"] = symbol
    out.attrs["load_stats"] = {
        "path": str(path), "tz": tz, "rows_read": int(len(df)), "rows_dropped_unparseable": int((~ok).sum()),
        "rows_out_of_order": n_disorder, "offgrid_price_values": offgrid, "rows_out": int(len(out)),
        "crossed_or_locked_quotes": int((out["ask"] <= out["bid"]).sum()),
    }
    return out


def ticks_to_bars(ticks: pd.DataFrame, symbol: str, bar_seconds: int = 1) -> Bars:
    """Aggregate genuine trades (from :func:`load_ninjatrader_ticks`) into OHLCV bars of
    ``bar_seconds``, stamped at the bar open. Intervals without a trade produce no bar."""
    if len(ticks) == 0:
        z = np.zeros(0, np.int64)
        return Bars(symbol, z, z, z, z, z, z, bar_seconds, "ticks:empty", False)
    key = ticks["epoch_ns"].to_numpy() // 1_000_000_000 // bar_seconds * bar_seconds
    px = ticks["last_ticks"].to_numpy()
    start = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    end = np.r_[start[1:], len(key)] - 1
    return Bars(symbol, key[start], px[start], np.maximum.reduceat(px, start), np.minimum.reduceat(px, start),
                px[end], np.add.reduceat(ticks["volume"].to_numpy(), start), bar_seconds,
                f"ticks:{Path(str(ticks.attrs.get('load_stats', {}).get('path', 'frame'))).name}", False)


# --------------------------------------------------------------------------- manifests
def _file_facts(path: Path) -> dict[str, Any]:
    sha = hashlib.sha256()
    newlines = 0
    size = 0
    head = b""
    tail = b""
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            if len(head) < 4096:
                head += chunk[: 4096 - len(head)]
            tail = (tail + chunk)[-4096:]
            sha.update(chunk)
            newlines += chunk.count(b"\n")
            size += len(chunk)
    lines = newlines + (1 if size and not tail.endswith(b"\n") else 0)
    head_lines = [x for x in head.decode("utf-8", "replace").splitlines() if x.strip()]
    tail_lines = [x for x in tail.decode("utf-8", "replace").splitlines() if x.strip()]

    def stamp(line: str) -> str:
        return line.replace(";", ",").split(",")[0].strip()

    has_header = bool(head_lines) and not stamp(head_lines[0])[:4].isdigit()
    data_rows = max(lines - (1 if has_header else 0), 0)
    first = stamp(head_lines[1 if has_header else 0]) if len(head_lines) > (1 if has_header else 0) else None
    last = stamp(tail_lines[-1]) if tail_lines and data_rows else None
    try:
        shown = str(path.resolve().relative_to(PROJECT_ROOT))
    except ValueError:
        shown = str(path)
    return {"file": path.name, "path": shown, "bytes": size, "sha256": sha.hexdigest(),
            "has_header": has_header, "rows": data_rows, "first_stamp": first, "last_stamp": last}


def write_manifest(paths: Iterable[str | os.PathLike], name: str = "manifest",
                   out_dir: str | os.PathLike | None = None) -> dict[str, Any]:
    """Fingerprint data files (sha256, size, data-row count, first/last timestamp AS WRITTEN in
    the file) and save the manifest as ``data/manifests/<name>.json``. The combined
    ``dataset_hash`` (sha256 over the sorted per-file hashes) identifies a dataset in experiment
    records. Returns the manifest dict."""
    files = [_file_facts(Path(p)) for p in sorted(str(p) for p in paths)]
    combo = hashlib.sha256("\n".join(f"{f['file']}:{f['sha256']}" for f in files).encode()).hexdigest()
    manifest = {"name": name, "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "n_files": len(files), "dataset_hash": combo, "files": files}
    target = Path(out_dir) if out_dir is not None else MANIFEST_DIR
    target.mkdir(parents=True, exist_ok=True)
    tmp = target / f".{name}.json.tmp"
    tmp.write_text(json.dumps(manifest, indent=2) + "\n")
    os.replace(tmp, target / f"{name}.json")
    manifest["manifest_path"] = str(target / f"{name}.json")
    return manifest
