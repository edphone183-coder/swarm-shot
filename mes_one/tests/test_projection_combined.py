"""Combined-book projection: the sizing never takes more than the 2% rule or the floor guard allows."""
import numpy as np
import pandas as pd
import pytest

import mesone.pipeline.run_projection_combined as C


def test_contracts_never_exceed_the_2pct_rule_or_the_floor_guard():
    rng = np.random.default_rng(7)
    start = rng.choice(C.STARTS, 5_000)
    bal = start * rng.uniform(0.0, 4.0, 5_000)
    risk = rng.uniform(50.0, 3_000.0, 5_000)
    n = C.contracts(bal, start, risk)
    assert (n >= 0).all() and (n == np.floor(n)).all()
    assert (n * risk <= 0.02 * bal + 1e-9).all()                                     # 2% budget
    assert (bal - n * 2.0 * risk >= 0.5 * start - 1e-9)[n > 0].all()                 # a 2R loss cannot cross the floor
    assert (C.contracts(0.5 * start, start, risk) == 0).all()                         # at the floor: no trade


def test_ten_thousand_never_trades_mnq_at_2pct():
    for risk in (375.0, 1154.0, 2605.8, 201.0):                                       # 2% of $10k is $200
        assert C.contracts(10_000.0, 10_000.0, risk) == 0
    assert C.contracts(10_000.0, 10_000.0, 200.0) == 1


def test_month_simulation_sizes_from_balance_at_entry_and_never_trades_mnq_with_10k():
    # one month: MNQ main-rule loser, then an M2K trade entered after it exited (sized from the lower balance)
    df = pd.DataFrame({"market": ["MNQ", "M2K"], "entry_date": ["2010-03-01", "2010-03-10"],
                       "exit_date": ["2010-03-05", "2010-03-15"], "usd_today": [-1154.0, 400.0],
                       "risk_today": [1154.0, 400.0], "exit_month": ["2010-03", "2010-03"]})
    arr = C.month_arrays(df, ["2010-03"])
    assert arr["dep"][0, 1, 0] and not arr["dep"][0, 0, 1]
    idx = np.zeros((3, 12), np.int64)
    snap = C.simulate(arr, idx, 10_000.0)["1_year"]
    assert snap["trades_taken_by_market_all_paths"]["MNQ"] == 0 and snap["pct_ever_traded"] == 0.0
    snap = C.simulate(arr, idx, 100_000.0)["1_year"]
    # $100k: each month 1 MNQ contract from the month-start balance, then M2K sized from the balance after that loss
    b = 100_000.0
    for _ in range(12):
        b -= np.floor(0.02 * b / 1154.0) * 1154.0
        b += np.floor(0.02 * b / 400.0) * 400.0
    assert snap["end_p50"] == round(b, 0)
