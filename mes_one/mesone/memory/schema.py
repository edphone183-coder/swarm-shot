"""SQLite schema for the MES One memory store: versioned, forward-only migrations.

Every data table is APPEND-ONLY: triggers abort any UPDATE or DELETE. ``trades`` and
``shadow_trades`` additionally refuse an INSERT unless a matching decision row (same experiment,
same sha256, decision bar earlier than the entry) was committed under an EARLIER audit-log
sequence number -- the database-level form of "prediction frozen before the outcome is revealed".
"""
from __future__ import annotations

CATEGORIES: tuple[str, ...] = (
    "historical_oos", "training", "research_sim", "monte_carlo", "synthetic_stress",
    "forward_paper", "shadow",
)
_CAT_SQL = ", ".join(f"'{c}'" for c in CATEGORIES)

GENESIS_HASH = "0" * 64

# Outcome columns shared by ``trades`` and ``shadow_trades`` (order is part of the row digest).
TRADE_COLUMNS: tuple[str, ...] = (
    "experiment_id", "decision_id", "decision_sha256", "audit_seq",
    "side", "strategy", "decision_idx",
    "entry_ticks", "stop_ticks", "target_ticks", "risk_ticks", "reward_ticks", "qty",
    "gross_risk_cents", "gross_reward_cents", "net_risk_cents", "net_reward_cents", "planned_rr",
    "fill_idx", "exit_idx", "entry_ts", "exit_ts", "exit_ticks", "exit_reason", "ambiguous_same_bar",
    "pnl_ticks", "gross_pnl_cents", "cost_cents", "net_pnl_cents", "mfe_ticks", "mae_ticks", "bars_held",
    "realised_r", "win", "marks_blob", "extra_json", "recorded_at", "row_sha256",
)

_TRADE_BODY = """
    id INTEGER PRIMARY KEY,
    experiment_id INTEGER NOT NULL REFERENCES experiments(id),
    decision_id INTEGER NOT NULL REFERENCES decisions(id),
    decision_sha256 TEXT NOT NULL,
    audit_seq INTEGER NOT NULL REFERENCES audit_log(seq),
    side INTEGER NOT NULL CHECK (side IN (1, -1)),
    strategy TEXT NOT NULL,
    decision_idx INTEGER NOT NULL,
    entry_ticks INTEGER NOT NULL, stop_ticks INTEGER NOT NULL, target_ticks INTEGER NOT NULL,
    risk_ticks INTEGER NOT NULL, reward_ticks INTEGER NOT NULL,
    qty INTEGER NOT NULL CHECK (qty >= 1),
    gross_risk_cents INTEGER NOT NULL, gross_reward_cents INTEGER NOT NULL,
    net_risk_cents INTEGER NOT NULL CHECK (net_risk_cents > 0), net_reward_cents INTEGER NOT NULL,
    planned_rr REAL NOT NULL,
    fill_idx INTEGER NOT NULL, exit_idx INTEGER NOT NULL,
    entry_ts INTEGER NOT NULL, exit_ts INTEGER NOT NULL CHECK (exit_ts >= entry_ts),
    exit_ticks INTEGER NOT NULL, exit_reason TEXT NOT NULL,
    ambiguous_same_bar INTEGER NOT NULL CHECK (ambiguous_same_bar IN (0, 1)),
    pnl_ticks INTEGER NOT NULL, gross_pnl_cents INTEGER NOT NULL, cost_cents INTEGER NOT NULL,
    net_pnl_cents INTEGER NOT NULL, mfe_ticks INTEGER NOT NULL, mae_ticks INTEGER NOT NULL,
    bars_held INTEGER NOT NULL,
    realised_r REAL NOT NULL,
    win INTEGER NOT NULL CHECK (win IN (0, 1)),
    marks_blob BLOB NOT NULL,
    extra_json TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    row_sha256 TEXT NOT NULL
"""


def _append_only(table: str) -> list[str]:
    return [
        f"CREATE TRIGGER {table}_no_update BEFORE UPDATE ON {table} "
        f"BEGIN SELECT RAISE(ABORT, 'append-only: UPDATE on {table} is forbidden'); END",
        f"CREATE TRIGGER {table}_no_delete BEFORE DELETE ON {table} "
        f"BEGIN SELECT RAISE(ABORT, 'append-only: DELETE on {table} is forbidden'); END",
    ]


def _frozen_before_reveal(table: str) -> str:
    return f"""CREATE TRIGGER {table}_frozen_before_reveal BEFORE INSERT ON {table}
BEGIN
    SELECT RAISE(ABORT, 'frozen-before-reveal: no earlier frozen decision matches this {table} row')
    WHERE NOT EXISTS (
        SELECT 1 FROM decisions d JOIN audit_log a ON a.seq = d.audit_seq
        WHERE d.id = NEW.decision_id AND d.experiment_id = NEW.experiment_id
          AND d.sha256 = NEW.decision_sha256 AND d.decision_ts < NEW.entry_ts
          AND d.audit_seq < NEW.audit_seq);
END"""


_V1: list[str] = [
    f"""CREATE TABLE experiments (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ({_CAT_SQL})),
    config_json TEXT NOT NULL,
    dataset_hash TEXT NOT NULL,
    code_version TEXT NOT NULL,
    created_at TEXT NOT NULL)""",
    """CREATE TABLE audit_log (
    seq INTEGER PRIMARY KEY,
    ts TEXT NOT NULL,
    event_json TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    hash TEXT NOT NULL UNIQUE)""",
    """CREATE TABLE decisions (
    id INTEGER PRIMARY KEY,
    experiment_id INTEGER NOT NULL REFERENCES experiments(id),
    decision_ts INTEGER NOT NULL,
    decision_idx INTEGER NOT NULL,
    side INTEGER NOT NULL CHECK (side IN (1, -1)),
    strategy TEXT NOT NULL,
    stop_ticks INTEGER NOT NULL,
    level_ticks INTEGER,
    target_hint_ticks INTEGER,
    max_reward_ticks INTEGER,
    expiry_bars INTEGER NOT NULL,
    features_json TEXT NOT NULL,
    frozen_prediction_json TEXT NOT NULL,
    signal_sha256 TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    audit_seq INTEGER NOT NULL REFERENCES audit_log(seq),
    recorded_at TEXT NOT NULL)""",
    f"CREATE TABLE trades ({_TRADE_BODY}, UNIQUE (decision_id))",
    """CREATE TABLE rejections (
    id INTEGER PRIMARY KEY,
    experiment_id INTEGER NOT NULL REFERENCES experiments(id),
    decision_id INTEGER REFERENCES decisions(id),
    decision_ts INTEGER,
    reason TEXT NOT NULL,
    detail TEXT NOT NULL,
    signal_json TEXT NOT NULL,
    signal_sha256 TEXT NOT NULL,
    recorded_at TEXT NOT NULL)""",
    "CREATE INDEX decisions_experiment ON decisions (experiment_id, decision_ts)",
    "CREATE INDEX trades_experiment ON trades (experiment_id, entry_ts)",
    "CREATE INDEX trades_exit_ts ON trades (exit_ts)",
    "CREATE INDEX rejections_experiment ON rejections (experiment_id, reason)",
    _frozen_before_reveal("trades"),
    *_append_only("experiments"), *_append_only("audit_log"), *_append_only("decisions"),
    *_append_only("trades"), *_append_only("rejections"),
]

_V2: list[str] = [
    f"CREATE TABLE shadow_trades ({_TRADE_BODY}, scenario TEXT NOT NULL, UNIQUE (decision_id, scenario))",
    """CREATE TABLE model_registry (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    version TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    path TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (name, version))""",
    """CREATE TABLE promotions (
    id INTEGER PRIMARY KEY,
    model_id INTEGER NOT NULL REFERENCES model_registry(id),
    decision TEXT NOT NULL CHECK (decision IN ('promoted', 'rejected', 'retired')),
    from_role TEXT NOT NULL,
    to_role TEXT NOT NULL,
    reasons_json TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    created_at TEXT NOT NULL)""",
    """CREATE TABLE risk_events (
    id INTEGER PRIMARY KEY,
    experiment_id INTEGER REFERENCES experiments(id),
    ts INTEGER,
    kind TEXT NOT NULL,
    reason TEXT NOT NULL,
    detail TEXT NOT NULL,
    recorded_at TEXT NOT NULL)""",
    """CREATE TABLE learning_notes (
    id INTEGER PRIMARY KEY,
    experiment_id INTEGER REFERENCES experiments(id),
    trade_id INTEGER REFERENCES trades(id),
    category TEXT NOT NULL,
    note TEXT NOT NULL,
    uses_hindsight INTEGER NOT NULL CHECK (uses_hindsight IN (0, 1)),
    data_json TEXT NOT NULL,
    created_at TEXT NOT NULL)""",
    """CREATE TABLE research_runs (
    id INTEGER PRIMARY KEY,
    experiment_id INTEGER NOT NULL REFERENCES experiments(id),
    unique_market_dates INTEGER NOT NULL CHECK (unique_market_dates >= 0),
    unique_signals INTEGER NOT NULL CHECK (unique_signals >= 0),
    unique_trades INTEGER NOT NULL CHECK (unique_trades >= 0),
    training_examples INTEGER NOT NULL CHECK (training_examples >= 0),
    simulated_scenarios INTEGER NOT NULL CHECK (simulated_scenarios >= 0),
    bootstrap_paths INTEGER NOT NULL CHECK (bootstrap_paths >= 0),
    notes TEXT NOT NULL,
    created_at TEXT NOT NULL)""",
    "CREATE INDEX shadow_trades_experiment ON shadow_trades (experiment_id, entry_ts)",
    "CREATE INDEX risk_events_experiment ON risk_events (experiment_id, ts)",
    _frozen_before_reveal("shadow_trades"),
    *_append_only("shadow_trades"), *_append_only("model_registry"), *_append_only("promotions"),
    *_append_only("risk_events"), *_append_only("learning_notes"), *_append_only("research_runs"),
]

#: (version, description, statements). Forward-only; never edit a released migration.
MIGRATIONS: list[tuple[int, str, list[str]]] = [
    (1, "experiments, hash-chained audit log, frozen decisions, append-only trades, rejections", _V1),
    (2, "shadow trades, model registry, promotions, risk events, learning notes, research-run counters", _V2),
]
LATEST_VERSION = MIGRATIONS[-1][0]
