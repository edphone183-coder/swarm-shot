"""Walk-forward validation, verdicts and the nested gate. All data are SYNTHETIC (see test_models_helpers)."""
import json

import numpy as np
import pytest

from mesone.models import NO_SKILL, SKILL, choose_threshold, select_threshold_nested, walk_forward
from tests.test_models_helpers import dataset

NULL_SEEDS = (0, 1, 2, 3, 4)


@pytest.fixture(scope="module")
def planted():
    return dataset(0, 0.6)


@pytest.fixture(scope="module")
def planted_logit(planted):
    X, y, r, day, _ = planted
    return walk_forward(X, y, r, day, model="logit", return_models=True)


def test_oof_probabilities_are_aligned_and_untested_rows_are_nan(planted, planted_logit):
    X, y, r, day, _ = planted
    res, u = planted_logit, np.unique(day)
    assert np.array_equal(res.tested, day >= u[20 + 1])        # min_train_days + embargo_days
    assert np.isnan(res.oof_proba[~res.tested]).all()
    p = res.oof_proba[res.tested]
    assert np.isfinite(p).all() and p.min() >= 0.001 and p.max() <= 0.999
    for sp, f in zip(res.splits, res.folds):
        assert (res.fold_id[sp.test_idx] == sp.fold).all()
        assert day[sp.train_idx].max() < day[sp.test_idx].min()
        assert np.allclose(res.oof_baseline[sp.test_idx], y[sp.train_idx].mean())   # causal reference
    json.dumps(res.to_dict(), allow_nan=False)


def test_no_row_is_predicted_by_a_model_that_saw_its_own_or_a_later_day(planted, planted_logit):
    """Rewrite everything dated after a fold's last training day (labels flipped, features of all
    non-test rows replaced): that fold's out-of-fold predictions must not move."""
    X, y, r, day, _ = planted
    rng = np.random.default_rng(5)
    for sp in planted_logit.splits:
        later = day > sp.train_days[-1]
        y2 = np.where(later, 1 - y, y)
        X2 = X.copy()
        other = later.copy()
        other[sp.test_idx] = False
        X2.loc[other, :] = rng.standard_normal((int(other.sum()), X.shape[1])) * 50
        res2 = walk_forward(X2, y2, r, day, model="logit", n_boot=50)
        assert np.allclose(res2.oof_proba[sp.test_idx], planted_logit.oof_proba[sp.test_idx], rtol=0, atol=1e-12)
    first = planted_logit.splits[0]                             # power check: training labels DO matter
    y3 = y.copy()
    y3[first.train_idx] = 1 - y3[first.train_idx]
    res3 = walk_forward(X, y3, r, day, model="logit", n_boot=50)
    assert not np.allclose(res3.oof_proba[first.test_idx], planted_logit.oof_proba[first.test_idx], atol=1e-3)


def test_preprocessing_is_fitted_on_the_training_fold_only(planted):
    X, y, r, day, _ = planted
    kw = dict(model="logit", return_models=True, max_features=None, n_boot=50)
    clean = walk_forward(X, y, r, day, **kw)
    hit = clean.splits[-1].test_idx[:5]
    X2 = X.copy()
    X2.iloc[hit[0], X.columns.get_loc("planted")] = 1e12        # monstrous outlier in the last TEST fold
    X2.iloc[hit[1:], X.columns.get_loc("noise_0")] = np.nan
    dirty = walk_forward(X2, y, r, day, **kw)
    for sp, mc, md in zip(clean.splits, clean.models, dirty.models):
        a, b = mc.members_["logit"].named_steps, md.members_["logit"].named_steps
        assert np.array_equal(a["impute"].statistics_, b["impute"].statistics_)
        assert np.array_equal(a["scale"].mean_, b["scale"].mean_) and np.array_equal(a["scale"].scale_, b["scale"].scale_)
        proper = sp.train_idx[day[sp.train_idx] <= mc.info["proper_day_last"]]
        assert np.allclose(a["impute"].statistics_, np.nanmedian(X.to_numpy()[proper], axis=0))
        assert mc.info["calibration_day_first"] > mc.info["proper_day_last"]
    same = np.ones(len(y), dtype=bool)
    same[hit] = False
    assert np.array_equal(clean.oof_proba[same], dirty.oof_proba[same], equal_nan=True)
    assert np.isfinite(dirty.oof_proba[hit]).all()


def test_null_features_give_no_detectable_skill():
    verdicts = []
    for seed in NULL_SEEDS:
        X, y, r, day, _ = dataset(seed, 0.0)
        res = walk_forward(X, y, r, day, model="logit", seed=seed)
        verdicts.append(res.verdict)
        assert 0.40 < res.pooled["auc"] < 0.60 and abs(res.pooled["brier_skill"]) < 0.03
    assert verdicts.count(NO_SKILL) >= len(NULL_SEEDS) - 1     # ~2.5% false-positive chance per seed
    X, y, r, day, _ = dataset(0, 0.0)
    assert walk_forward(X, y, r, day, model="gbm", n_boot=300).verdict == NO_SKILL
    base = walk_forward(X, y, r, day, model="baserate", n_boot=300)
    assert base.verdict == NO_SKILL and base.pooled["brier_skill"] == 0.0


@pytest.mark.parametrize("model", ["logit", "gbm", "ensemble"])
def test_planted_signal_is_detected_and_calibrated(planted, model):
    X, y, r, day, _ = planted
    res = walk_forward(X, y, r, day, model=model)
    pooled, t = res.pooled, res.reliability
    assert res.verdict == SKILL and res.has_skill and pooled["auc_ci_low"] > 0.5
    assert 0.72 < pooled["auc"] < 0.85                          # theory for delta=0.6: ~0.80
    assert pooled["brier_skill"] > 0.10 and pooled["brier_skill_ci_low"] > 0
    assert (np.abs(t["observed"] - t["mean_pred"]) < 0.08).all() and t["within_wilson"].sum() >= 4
    assert np.all(np.diff(t["observed"]) > 0) and pooled["ece"] < 0.05


def test_outcome_leak_would_be_obvious_and_thin_samples_get_no_verdict(planted):
    X, y, r, day, _ = dataset(0, 0.0)
    leaky = X.copy()
    leaky["sneaky"] = r + np.random.default_rng(0).normal(0, 0.01, len(r))
    res = walk_forward(leaky, y, r, day, model="logit", n_boot=200)
    assert res.pooled["auc"] > 0.97                             # the red flag an outcome leak produces
    X, y, r, day, _ = planted
    keep = day <= np.unique(day)[27]                            # only 7 test days
    thin = walk_forward(X[keep], y[keep], r[keep], day[keep], model="logit", n_splits=3)
    assert thin.verdict == NO_SKILL and "insufficient" in thin.verdict_detail


def test_choose_threshold_respects_min_keep_and_prefers_keeping_everything():
    score = np.arange(100, dtype=float)
    ch = choose_threshold(score, np.where(score >= 90, 3.0, -1.0), min_keep_fraction=0.3)
    assert ch["n_kept"] >= 30 and ch["keep_quantile"] == pytest.approx(0.7)
    assert choose_threshold(score, np.ones(100))["threshold"] == -np.inf
    assert choose_threshold(score, np.zeros(100))["threshold"] == -np.inf


def test_gate_on_noise_is_not_distinguishable_from_zero():
    raw, sel = [], []
    for seed in NULL_SEEDS:
        X, y, r, day, _ = dataset(seed, 0.0)
        g = select_threshold_nested(X, y, r, day, model="logit", seed=seed)
        raw.append(g.diff_total_r_ci[0] <= 0.0 <= g.diff_total_r_ci[1])
        sel.append(g.selection_r_ci[0] <= 0.0 <= g.selection_r_ci[1])
        assert not (g.improvement_distinguishable and g.selection_distinguishable)
    assert sum(raw) >= len(NULL_SEEDS) - 1 and sum(sel) >= len(NULL_SEEDS) - 1


def test_gate_on_a_losing_book_is_not_mistaken_for_selection_skill():
    X, y, r, day, _ = dataset(0, 0.0, 700)                      # with costs the synthetic book loses
    g = select_threshold_nested(X, y, r, day, model="logit")
    assert g.ungated["mean_r"] < -0.1 and g.diff_total_r > 0 and not g.selection_distinguishable
    if g.improvement_distinguishable:
        assert "selection effect not distinguishable" in g.verdict


def test_gate_on_planted_signal_improves_total_r_and_never_uses_the_test_fold(planted):
    X, y, r, day, _ = planted
    g = select_threshold_nested(X, y, r, day, model="logit")
    assert g.mask.dtype == bool and not g.mask[~g.tested].any()
    assert g.gated["total_r"] == pytest.approx(r[g.mask].sum()) and g.gated["total_r"] > g.ungated["total_r"]
    assert g.diff_total_r_ci[0] > 0 and g.improvement_distinguishable and g.selection_distinguishable
    assert g.verdict.startswith("gate improvement distinguishable from zero") and 0.25 <= g.keep_fraction < 1
    last = day >= np.unique(day)[-8]                            # scramble the last outer TEST block
    r2, y2 = r.copy(), 1 - y
    r2[last] = 5.0
    y2 = np.where(last, y2, y)
    other = select_threshold_nested(X, y2, r2, day, model="logit", n_boot=50)
    assert [t["threshold"] for t in g.thresholds] == [t["threshold"] for t in other.thresholds]
    assert np.array_equal(g.mask, other.mask)
