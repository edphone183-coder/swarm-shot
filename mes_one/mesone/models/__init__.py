"""MES One trade-quality ("meta-labelling") models. Simulation research only.

Rule-based strategies propose candidate trades; each candidate is simulated as a shadow trade;
this package estimates P(net win) and expected R for new candidates so that a gate can reject
low-quality ones -- and says plainly "no detectable skill" when that is what the data show.
"""
from .checkpoint import CheckpointError, file_sha256, load_checkpoint, save_checkpoint
from .dataset import (FORBIDDEN_SUBSTRINGS, FORBIDDEN_TOKENS, Dataset, align_features, build_dataset,
                      dataset_hash, forbidden_reason)
from .drift import feature_psi, model_health, psi, psi_noise_floor, rolling_brier
from .estimators import (DEFAULT_ALPHA_GRID, DEFAULT_C_GRID, DEFAULT_GBM_PARAMS, MODEL_KINDS,
                         CalibratedTradeModel, RidgeRModel, fit_r_model, fit_trade_model)
from .metrics import (auc_score, bootstrap_auc, brier_score, log_loss_score, reliability_table,
                      wilson_interval)
from .online import IncrementalTradeModel
from .splits import DaySplit, purged_kfold_days, walk_forward_day_splits
from .validation import (NO_SKILL, SKILL, GateResult, ImportanceResult, RWalkForwardResult, WalkForwardResult,
                         choose_threshold, feature_stability, permutation_importance_oof,
                         select_threshold_nested, walk_forward, walk_forward_r)

__all__ = [
    "build_dataset", "Dataset", "dataset_hash", "align_features", "forbidden_reason",
    "FORBIDDEN_SUBSTRINGS", "FORBIDDEN_TOKENS",
    "walk_forward", "WalkForwardResult", "walk_forward_r", "RWalkForwardResult",
    "select_threshold_nested", "GateResult", "choose_threshold",
    "permutation_importance_oof", "ImportanceResult", "feature_stability",
    "walk_forward_day_splits", "purged_kfold_days", "DaySplit",
    "fit_trade_model", "CalibratedTradeModel", "fit_r_model", "RidgeRModel",
    "MODEL_KINDS", "DEFAULT_C_GRID", "DEFAULT_ALPHA_GRID", "DEFAULT_GBM_PARAMS",
    "IncrementalTradeModel", "psi", "psi_noise_floor", "feature_psi", "rolling_brier", "model_health",
    "save_checkpoint", "load_checkpoint", "CheckpointError", "file_sha256",
    "brier_score", "log_loss_score", "auc_score", "bootstrap_auc", "reliability_table", "wilson_interval",
    "NO_SKILL", "SKILL",
]
