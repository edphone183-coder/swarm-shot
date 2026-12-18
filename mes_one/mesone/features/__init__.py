"""Causal market features for MES One (simulation / research only).

Public API: ``compute_features(bars) -> DataFrame`` and ``assert_causal(fn, bars, n_checks, seed)``.
"""
from .causality import assert_causal
from .core import FEATURE_COLUMNS, PRICE_LEVEL_COLUMNS, FeatureParams, compute_features

__all__ = ["compute_features", "assert_causal", "FeatureParams", "FEATURE_COLUMNS", "PRICE_LEVEL_COLUMNS"]
