"""Cycle 035 survival sizing: the guard can only take fewer contracts and never trades below what the floor allows."""
import numpy as np

import mesone.pipeline.run_survival as S


def _small(monkeypatch):
    monkeypatch.setattr(S, "N_TRADES", 400)
    monkeypatch.setattr(S, "N_PATHS", 50)
    monkeypatch.setattr(S, "SEG", 100)
    monkeypatch.setattr(S, "HORIZONS", {"1_year": 38})


def test_one_thousand_never_trades_with_todays_contracts(monkeypatch):
    _small(monkeypatch)
    r = np.array([-1.0, 0.5, 0.7, -1.0, 0.3, 1.2])
    risk = np.array([375.0, 419.0, 571.0, 1154.0, 375.0, 419.0])
    for frac in S.FRACS:
        out = S.simulate(r, risk, 1, 1_000.0, frac)
        assert out["pct_ever_traded"] == 0.0 and out["end_p50"] == 1_000.0


def test_balance_never_falls_below_the_floor_when_losses_stay_within_2R(monkeypatch):
    _small(monkeypatch)
    rng = np.random.default_rng(0)
    r = np.clip(rng.normal(0.0, 1.0, 300), -2.0, 2.0)          # includes gaps up to 2x the planned risk, no edge
    risk = rng.choice([375.0, 419.0, 571.0, 1154.0], 300)
    for frac in S.FRACS:
        out = S.simulate(r, risk, 2, 25_000.0, frac)
        assert out["pct_wiped_out"] == 0.0
        assert out["lowest_balance_any_path"] >= 0.5 * 25_000.0 - 1e-6
