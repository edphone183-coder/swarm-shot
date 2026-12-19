import numpy as np

from mesone.capital import account as A


def test_whole_contracts_and_rejection():
    assert A.contracts(10_000, 0.005, 746.0, "MES") == 0           # $50 budget < one contract's risk: reject
    assert A.contracts(10_000, 0.10, 746.0, "MES") == 1
    assert A.contracts(10_000, 0.25, 746.0, "MES") == 2            # margin cap: 10,000*0.5/2,500 = 2
    assert A.contracts(1_000_000, 0.01, 746.0, "MES") == 13


def test_replay_counts_rejections_and_stops_when_out_of_business():
    tr = [A.Trade("MES", -1.0, 2020, 202001)] * 30
    r = A.replay(tr, 10_000, 0.10, {"MES": 746.0})
    # whole contracts: after 4 losses even one contract exceeds 10% of equity, so the rest are rejected, not taken
    assert r["taken"] == 4 and r["rejected"] == 26 and abs(r["end"] - (10_000 - 4 * 746)) < 1e-6
    r3 = A.replay(tr, 10_000, 0.25, {"MES": 746.0})
    assert r3["out_of_business"] and r3["end"] < A.OUT_OF_BUSINESS
    r2 = A.replay(tr, 10_000, 0.005, {"MES": 746.0})
    assert r2["taken"] == 0 and r2["rejected"] == 30 and r2["end"] == 10_000


def test_monte_carlo_matches_a_hand_calculation_and_is_repeatable():
    r = np.array([3.0, -1.0]); mkt = np.array(["MES", "MES"])
    a = A.monte_carlo(r, mkt, {"MES": 500.0}, 0.20, n_trades=4, n_paths=2000, block=1, seed=1)
    b = A.monte_carlo(r, mkt, {"MES": 500.0}, 0.20, n_trades=4, n_paths=2000, block=1, seed=1)
    assert a == b
    assert a["share_of_trades_rejected"] == 0.0                    # 20% of equity >= $1,000 >= one $500 contract throughout
    assert a["ending_balance"]["p1"] >= 10_000 - 4 * 4 * 500 - 1
    z = A.monte_carlo(r, mkt, {"MES": 500.0}, 0.005, n_trades=4, n_paths=1000, block=1)
    assert z["share_of_trades_rejected"] == 1.0 and z["ending_balance"]["median"] == 10_000


def test_block_bootstrap_keeps_runs():
    idx = A.block_bootstrap(3, 10, 100, 5, np.random.default_rng(0))
    assert idx.shape == (3, 10)
    assert np.all((idx[:, 1:5] - idx[:, :4]) % 100 == 1)
