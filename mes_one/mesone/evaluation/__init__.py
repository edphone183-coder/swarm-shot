"""Evaluation: metrics, statistics, champion/challenger rules and the supplied-benchmark audit."""
from .benchmark_audit import audit_supplied_benchmarks
from .champion import (ModelRegistry, RegistryError, assess_candidate, assess_profiles, evidence_from_metrics,
                       version_id)
from .metrics import (OFFICIAL_TRADE_COUNT, PRELIMINARY_TEXT, compute_metrics, concentration_diagnostics, daily_pnl,
                      incremental_concentration, official_120k_winrate)
from .stats import (binomial_test_winrate, deflated_sharpe, expected_max_sharpe, expected_max_tstat,
                    min_track_record_length, pbo_cscv, probabilistic_sharpe, reality_check, required_sample_size,
                    required_sample_size_two_sample, stationary_bootstrap_ci, stationary_bootstrap_indices,
                    two_proportion_test, wilson_interval)

__all__ = [
    "compute_metrics", "daily_pnl", "concentration_diagnostics", "incremental_concentration",
    "official_120k_winrate", "OFFICIAL_TRADE_COUNT", "PRELIMINARY_TEXT",
    "wilson_interval", "stationary_bootstrap_ci", "stationary_bootstrap_indices", "probabilistic_sharpe",
    "deflated_sharpe", "expected_max_sharpe", "expected_max_tstat", "min_track_record_length", "pbo_cscv",
    "reality_check", "binomial_test_winrate", "two_proportion_test", "required_sample_size",
    "required_sample_size_two_sample",
    "assess_candidate", "assess_profiles", "evidence_from_metrics", "ModelRegistry", "RegistryError", "version_id",
    "audit_supplied_benchmarks",
]
