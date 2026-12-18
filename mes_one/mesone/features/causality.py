"""Prefix-invariance (no look-ahead) checker usable for any ``Bars -> DataFrame`` function."""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd

from mesone.core.types import Bars


def assert_causal(fn: Callable[[Bars], pd.DataFrame], bars: Bars, n_checks: int = 8, seed: int = 0,
                  rtol: float = 1e-9, atol: float = 1e-9) -> None:
    """Assert ``fn(bars.slice(0, m))`` equals ``fn(bars).iloc[:m]`` for ``n_checks`` prefixes.

    A causal function cannot change a value at index ``i < m`` when bars ``>= m`` are removed.
    Integer / boolean columns are compared exactly, float columns with ``np.isclose`` (NaN equals
    NaN), everything else with ``==``. The prefix lengths are drawn deterministically from
    ``seed``; the longest possible prefix (``len(bars) - 1``) is always included.

    Raises ``AssertionError`` naming the first leaking column and row index.

    Power: a leak is only visible in rows close to the cut, and some leaks are intermittent
    (an unconfirmed swing pivot leaks only when the cut lands just after a local extreme that is
    exceeded later). Passing with few cuts is therefore weak evidence; use many cuts on a short
    series for such features (the test-suite does both).
    """
    n = len(bars)
    if n < 3:
        raise ValueError("assert_causal needs at least 3 bars")
    full = fn(bars)
    if len(full) != n:
        raise AssertionError(f"output has {len(full)} rows for {n} bars (must be one row per bar)")
    rng = np.random.default_rng(seed)
    cuts = set(int(x) for x in rng.integers(2, n, size=max(n_checks - 1, 0)))
    cuts.add(n - 1)
    for m in sorted(cuts):
        part = fn(bars.slice(0, m))
        if len(part) != m:
            raise AssertionError(f"prefix of {m} bars produced {len(part)} rows")
        if list(part.columns) != list(full.columns):
            raise AssertionError(f"column set changes with the amount of data (prefix length {m})")
        for col in full.columns:
            a = part[col].to_numpy()
            b = full[col].to_numpy()[:m]
            if a.dtype.kind in "iub" and b.dtype.kind in "iub":
                bad = a != b
            elif a.dtype.kind in "iubf" and b.dtype.kind in "iubf":
                bad = ~np.isclose(a.astype(np.float64), b.astype(np.float64), rtol=rtol, atol=atol,
                                  equal_nan=True)
            else:
                sa, sb = pd.Series(a), pd.Series(b)
                bad = ~((sa == sb) | (sa.isna() & sb.isna())).to_numpy()
            if bad.any():
                i = int(np.flatnonzero(bad)[0])
                raise AssertionError(
                    f"look-ahead leak in column '{col}' at index {i} (prefix length {m}): "
                    f"value from the prefix {a[i]!r} != value from the full series {b[i]!r}")
