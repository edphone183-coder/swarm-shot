"""Expected-R model, permutation importance, incremental model, drift and checkpoints (SYNTHETIC data)."""
import json

import numpy as np
import pandas as pd
import pytest

from mesone.models import (NO_SKILL, SKILL, CheckpointError, IncrementalTradeModel, feature_psi, feature_stability,
                           fit_trade_model, load_checkpoint, model_health, permutation_importance_oof, psi,
                           rolling_brier, save_checkpoint, walk_forward, walk_forward_r)
from tests.test_models_helpers import dataset


@pytest.fixture(scope="module")
def planted():
    return dataset(0, 0.6)


def test_expected_r_model_null_and_planted(planted):
    X, y, r, day, _ = dataset(0, 0.0)
    res0 = walk_forward_r(X, r, day)
    assert res0.verdict == NO_SKILL and res0.terciles["diff_ci_low"] < 0 < res0.terciles["diff_ci_high"]
    X, y, r, day, _ = planted
    res1 = walk_forward_r(X, r, day)
    t = res1.terciles
    assert res1.verdict == SKILL and t["top_beat_bottom"] and t["distinguishable"] and t["diff_ci_low"] > 0.5
    assert t["top"]["n"] > 400 and t["bottom"]["n"] > 400 and res1.pooled["corr_ci_low"] > 0.2
    assert np.isnan(res1.oof_pred[~res1.tested]).all() and np.isfinite(res1.oof_pred[res1.tested]).all()
    json.dumps(res1.to_dict(), allow_nan=False)


def test_permutation_importance_and_stability(planted):
    X, y, r, day, _ = planted
    imp = permutation_importance_oof(X, y, day, "logit", n_repeats=3)
    top = imp.table.iloc[0]
    assert top["feature"] == "planted" and top["frac_folds_positive"] == 1.0
    assert imp.table["importance_mean"].iloc[1:].abs().max() < top["importance_mean"] / 10
    assert imp.per_fold.shape == (5, X.shape[1]) and imp.stability["top1_agreement"] == 1.0
    cols = list("abcde")
    assert feature_stability(pd.DataFrame([[5, 4, 3, 2, 1], [9, 8, 7, 6, 5]], columns=cols))["mean_rank_corr"] == pytest.approx(1)
    assert feature_stability(pd.DataFrame([[5, 4, 3, 2, 1], [1, 2, 3, 4, 5]], columns=cols))["mean_rank_corr"] == pytest.approx(-1)


@pytest.mark.parametrize("embargo", [0, 1, 2])
def test_incremental_model_only_predicts_with_strictly_older_days(planted, embargo):
    X, y, r, day, _ = planted
    m = IncrementalTradeModel(list(X.columns), embargo_days=embargo, window_days=5)
    p = m.run(X, y, day)
    assert np.isfinite(p).all() and p.min() > 0 and p.max() < 1
    u = list(np.unique(day))
    hist = m.history()
    assert [h["day"] for h in hist] == u and len(m.decisions) == len(u)
    for h in hist:                                              # trained on days < d - embargo
        for key in ("live_trained_through", "challenger_trained_through"):
            if h[key] is not None:
                assert u.index(h[key]) < u.index(h["day"]) - embargo
    accepts = [d for d in m.decisions if d["action"] == "accept"]
    assert accepts and m.live_version == len(accepts)           # planted signal earns promotion
    for d in m.decisions:
        if d["action"] == "accept":
            assert d["brier_challenger"] < d["brier_live"]
        elif d["action"] == "reject":
            assert d["brier_challenger"] >= d["brier_live"]
    with pytest.raises(ValueError):
        m.update_day(u[3], X.iloc[:5], y[:5])                   # out of order
    with pytest.raises(ValueError):
        m.predict_proba(X.iloc[:5], day=u[-1])                  # day already completed


def test_incremental_predictions_ignore_outcomes_inside_the_embargo(planted):
    X, y, r, day, _ = planted
    u = np.unique(day)

    def predict(target: int, flip: int) -> np.ndarray:
        m = IncrementalTradeModel(list(X.columns), embargo_days=1, window_days=3, min_window_trades=10)
        for i in range(target):
            rows = day == u[i]
            m.update_day(int(u[i]), X[rows], 1 - y[rows] if i == flip else y[rows])
        return m.predict_proba(X[day == u[target]], day=int(u[target]))

    for target in (12, 30):
        clean = predict(target, -1)
        assert np.array_equal(clean, predict(target, target - 1))       # yesterday is embargoed
        assert not np.allclose(clean, predict(target, target - 2))      # the day before is not


def test_incremental_model_rejects_a_noise_challenger():
    X, y, r, day, _ = dataset(1, 0.0)
    m = IncrementalTradeModel(list(X.columns))
    m.run(X, y, day)
    acts = [d["action"] for d in m.decisions]
    assert acts.count("reject") > 30 and acts.count("accept") <= 3


def test_psi_and_model_health():
    rng = np.random.default_rng(0)
    ref = pd.DataFrame(rng.standard_normal((2000, 3)), columns=["a", "b", "c"])
    rec = pd.DataFrame(rng.standard_normal((600, 3)), columns=["a", "b", "c"])
    assert psi(ref["a"], ref["a"]) == pytest.approx(0.0, abs=1e-9) and 0 <= psi(ref["a"], rec["a"]) < 0.05
    rec["b"] += 1.0                                             # one-sigma shift
    table = feature_psi(ref, rec)
    assert table.iloc[0]["feature"] == "b" and table.iloc[0]["psi"] > 0.25 and table.iloc[0]["status"] == "major"
    assert set(table.loc[table["feature"] != "b", "status"]) == {"stable"}
    gaps = rec["a"].copy()
    gaps[:300] = np.nan
    assert psi(ref["a"], gaps) > 0.25                           # a jump in missingness registers
    y = (rng.random(600) < 0.3).astype(int)
    day = 20240101 + np.repeat(np.arange(30), 20)
    good = np.where(y == 1, 0.6, 0.2)
    rb = rolling_brier(good, y, day, window_days=10, baseline=0.3)
    assert rb["brier_roll"].iloc[-1] == pytest.approx(np.mean((good - y)[-200:] ** 2)) and rb["brier_roll"].isna().sum() == 9
    ok = model_health(ref, rec.assign(b=rec["b"] - 1.0), good, y, day, baseline=0.3)
    assert ok["status"] == "ok" and not ok["brier_latest"]["deteriorated"]
    bad = model_health(ref, rec.assign(b=rec["b"] - 1.0), 1 - good, y, day, baseline=0.3)
    assert bad["status"] == "alert" and bad["brier_latest"]["deteriorated"]
    assert model_health(ref, rec)["status"] == "alert" and model_health(ref, rec)["drifted_features"] == ["b"]


def test_checkpoint_roundtrip_and_refusals(planted, tmp_path):
    X, y, r, day, _ = planted
    model = fit_trade_model(X, y, day, "logit")
    meta = {"name": "gate", "train_day_range": [int(day.min()), int(day.max())], "dataset_hash": planted.hash,
            "metrics": {"auc": 0.78}}
    path = save_checkpoint(model, meta, tmp_path)
    side = json.loads((tmp_path / (path.name + ".json")).read_text())
    import sklearn
    assert side["feature_names"] == list(X.columns) and side["sklearn_version"] == sklearn.__version__
    assert len(side["sha256"]) == 64 and side["dataset_hash"] == planted.hash and side["metrics"] == {"auc": 0.78}
    loaded, got = load_checkpoint(path, expected_features=list(X.columns), expected_dataset_hash=planted.hash)
    assert got == side and np.array_equal(loaded.predict_proba(X), model.predict_proba(X))
    with pytest.raises(CheckpointError, match="feature list"):
        load_checkpoint(path, expected_features=list(X.columns)[::-1])
    with pytest.raises(CheckpointError, match="dataset hash"):
        load_checkpoint(path, expected_dataset_hash="0" * 64)
    sidecar = tmp_path / (path.name + ".json")
    sidecar.write_text(json.dumps(dict(side, feature_names=side["feature_names"][:-1])))
    with pytest.raises(CheckpointError, match="feature list"):
        load_checkpoint(path)
    sidecar.write_text(json.dumps(dict(side, sklearn_version="0.0")))
    with pytest.raises(CheckpointError, match="version"):
        load_checkpoint(path)
    assert load_checkpoint(path, allow_version_mismatch=True)[1]["sklearn_version"] == "0.0"
    sidecar.write_text(json.dumps(side))
    raw = bytearray(path.read_bytes())
    raw[len(raw) // 2] ^= 0xFF                                  # one corrupted byte
    path.write_bytes(bytes(raw))
    with pytest.raises(CheckpointError, match="sha256"):
        load_checkpoint(path)
    sidecar.unlink()
    with pytest.raises(CheckpointError, match="sidecar"):
        load_checkpoint(path)
