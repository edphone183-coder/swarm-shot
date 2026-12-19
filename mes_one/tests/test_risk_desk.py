from mesone.paper import risk_desk as R


def st(pos=None, trades=(), pending=None, usd=5.0):
    return {"position": pos, "trades": list(trades), "pending_entry": pending, "usd_per_point": usd}


def test_open_risk_is_entry_to_stop_plus_cost():
    s = st(pos={"entry": 100.0, "stop": 90.0})
    assert R.open_risk_usd(s) == 10 * 5.0 + R.COST_USD
    assert R.open_risk_usd(st()) == 0.0


def test_losing_streak_counts_from_the_latest_exit_across_markets():
    a = st(trades=[{"exit_date": "2027-01-02", "net_usd": 50, "risk_usd": 100}, {"exit_date": "2027-01-05", "net_usd": -100, "risk_usd": 100}])
    b = st(trades=[{"exit_date": "2027-01-04", "net_usd": -80, "risk_usd": 100}])
    assert R.losing_streak([a, b]) == 2
    d = R.desk({"MES": a, "MNQ": b})
    assert d["open_positions"] == 0 and d["per_market"]["MES"]["to_breaker_r"] == R.BREAKER_R - 1.0


def test_desk_does_not_change_the_ledgers():
    import copy
    a = st(pos={"entry": 10.0, "stop": 9.0}, pending={"decided": "x"})
    before = copy.deepcopy(a)
    R.lines({"MES": a})
    assert a == before
