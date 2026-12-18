"""The ES parquet loader: tradable-day rules and the sealed vault (SYNTHETIC data only)."""
import numpy as np
import pandas as pd
import pytest

from mesone.core.timeutil import trading_day
from mesone.data.hf_es import SEALED_FRACTION, load_hf_es, tradable_day_table


def _session(date: str, minutes: int = 390) -> pd.DatetimeIndex:
    start = pd.Timestamp(f"{date} 09:30", tz="America/New_York")
    return pd.date_range(start, periods=minutes, freq="1min").tz_convert("UTC")


def _frame(sessions: list[tuple[str, int, int]]) -> pd.DataFrame:
    """sessions: (date, rth minutes, instrument id). Flat SYNTHETIC prices on the tick grid."""
    idx, iid = [], []
    for date, minutes, inst in sessions:
        s = _session(date, minutes)
        idx.append(s)
        iid += [inst] * len(s)
    index = idx[0].append(idx[1:]) if len(idx) > 1 else idx[0]
    n = len(index)
    px = 4000.0 + 0.25 * (np.arange(n) % 7)
    return pd.DataFrame({"instrument_id": iid, "open": px, "high": px + 0.25, "low": px - 0.25, "close": px,
                         "volume": np.full(n, 10, dtype=np.int64)}, index=index.rename("datetime"))


def test_tradable_day_rules():
    df = _frame([("2023-01-03", 390, 1), ("2023-01-04", 390, 1), ("2023-01-05", 210, 1), ("2023-01-06", 390, 1),
                 ("2023-01-09", 390, 2), ("2023-01-10", 390, 2), ("2023-02-01", 390, 2), ("2023-02-02", 390, 2)])
    ts = df.index.as_unit("s").asi8
    tradable, excluded = tradable_day_table(ts, df["instrument_id"].astype(str).to_numpy())
    assert tradable == [20230104, 20230106, 20230110, 20230202]
    assert "first session in the file" in excluded[20230103]
    assert "incomplete RTH" in excluded[20230105]
    assert "contract roll" in excluded[20230109]
    assert "data hole" in excluded[20230201]


def test_sealed_vault_is_not_loaded(tmp_path):
    days = pd.bdate_range("2023-03-01", periods=41)
    df = _frame([(d.strftime("%Y-%m-%d"), 390, 1) for d in days])
    path = tmp_path / "es.parquet"
    df.to_parquet(path)
    data = load_hf_es(path)
    n_tradable = 40                                   # the first session is excluded
    n_sealed = int(np.floor(n_tradable * SEALED_FRACTION))
    assert len(data.sealed_days) == n_sealed and len(data.tradable_days) == n_tradable - n_sealed
    assert data.seal_first_day == data.sealed_days[0]
    assert int(trading_day(data.bars.ts).max()) < data.seal_first_day      # no sealed bar is present
    assert set(data.tradable_days).isdisjoint(data.sealed_days)
    full = load_hf_es(path, include_sealed=True)
    assert len(full.bars) > len(data.bars) and len(full.tradable_days) == n_tradable


def test_off_grid_prices_are_refused(tmp_path):
    df = _frame([("2023-03-01", 390, 1), ("2023-03-02", 390, 1)])
    df.loc[df.index[5], "close"] = 4000.1
    path = tmp_path / "bad.parquet"
    df.to_parquet(path)
    with pytest.raises(ValueError):
        load_hf_es(path)
