"""Model checkpoints: joblib payload + sha256 + JSON sidecar, verified on load.

SECURITY NOTE: joblib/pickle files execute code when loaded. The sha256 in the sidecar detects
corruption and accidental mix-ups (wrong file, stale model, changed feature list); it is NOT a
defence against someone who can rewrite both files. Only load checkpoints this project wrote.
The hash is verified BEFORE anything is unpickled.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
from pathlib import Path
from typing import Any, Sequence

import joblib
import numpy as np
import sklearn

SIDECAR_SUFFIX = ".json"
FORMAT_VERSION = 1


class CheckpointError(ValueError):
    """Raised when a checkpoint fails verification. The model is NOT returned in that case."""


def file_sha256(path: str | os.PathLike) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _json_default(o: Any) -> Any:
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"meta value of type {type(o).__name__} is not JSON-serialisable")


def _sidecar(path: Path) -> Path:
    return path.with_name(path.name + SIDECAR_SUFFIX)


def save_checkpoint(model: Any, meta: dict[str, Any], dir: str | os.PathLike) -> Path:
    """Write ``<dir>/<name>-<sha12>.joblib`` and ``<same>.joblib.json``; return the model path.

    ``meta`` is copied into the sidecar. Recognised keys: ``name`` (file stem, default
    ``"trade_model"``), ``feature_names`` (default ``model.feature_names``), ``train_day_range``
    ``[first, last]``, ``dataset_hash``, ``metrics``; anything else JSON-serialisable is kept as
    is. Added automatically: ``sha256``, ``file``, ``bytes``, ``sklearn_version``, ``numpy_version``,
    ``joblib_version``, ``python_version``, ``format_version``, ``model_class``. No wall-clock
    timestamp is written (pass ``created_utc`` in ``meta`` if you want one) so that saving is
    reproducible. Both files are written atomically.
    """
    meta = dict(meta or {})
    feats = meta.get("feature_names", getattr(model, "feature_names", None))
    if feats is None:
        raise CheckpointError("feature_names missing: pass meta['feature_names'] or give the model a "
                              "feature_names attribute")
    feats = [str(c) for c in feats]
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(meta.get("name", "trade_model"))) or "trade_model"
    out = Path(dir)
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / f".{name}.tmp-{os.getpid()}"
    try:
        joblib.dump(model, tmp, compress=3)
        sha = file_sha256(tmp)
        path = out / f"{name}-{sha[:12]}.joblib"
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    side = dict(meta)
    side.update({
        "name": name, "file": path.name, "sha256": sha, "bytes": path.stat().st_size,
        "feature_names": feats, "n_features": len(feats),
        "train_day_range": meta.get("train_day_range"), "dataset_hash": meta.get("dataset_hash"),
        "metrics": meta.get("metrics", {}),
        "sklearn_version": sklearn.__version__, "numpy_version": np.__version__,
        "joblib_version": joblib.__version__, "python_version": platform.python_version(),
        "format_version": FORMAT_VERSION, "model_class": type(model).__name__,
    })
    text = json.dumps(side, indent=2, sort_keys=True, default=_json_default, allow_nan=False)
    stmp = out / f".{name}.json.tmp-{os.getpid()}"
    try:
        stmp.write_text(text + "\n", encoding="utf-8")
        os.replace(stmp, _sidecar(path))
    finally:
        if stmp.exists():
            stmp.unlink()
    return path


def load_checkpoint(path: str | os.PathLike, *, expected_features: Sequence[str] | None = None,
                    expected_dataset_hash: str | None = None,
                    allow_version_mismatch: bool = False) -> tuple[Any, dict[str, Any]]:
    """Load and verify a checkpoint; returns ``(model, meta)``.

    Refuses (``CheckpointError``) when: the sidecar is missing or unreadable; the file's sha256
    differs from the sidecar; the scikit-learn version differs (unless
    ``allow_version_mismatch=True``); the loaded model's ``feature_names`` differ from the
    sidecar's; or ``expected_features`` / ``expected_dataset_hash`` are given and do not match.
    ``path`` may be the ``.joblib`` file or its ``.json`` sidecar.
    """
    p = Path(path)
    if p.name.endswith(".joblib" + SIDECAR_SUFFIX):
        p = p.with_name(p.name[: -len(SIDECAR_SUFFIX)])
    side = _sidecar(p)
    if not p.is_file():
        raise CheckpointError(f"checkpoint file not found: {p}")
    if not side.is_file():
        raise CheckpointError(f"sidecar metadata not found: {side} (refusing to load an unverifiable model)")
    try:
        meta = json.loads(side.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CheckpointError(f"sidecar unreadable: {side}: {exc}") from exc
    if not isinstance(meta, dict) or "sha256" not in meta or "feature_names" not in meta:
        raise CheckpointError(f"sidecar {side} lacks sha256 / feature_names")
    actual = file_sha256(p)
    if actual != meta["sha256"]:
        raise CheckpointError(f"sha256 mismatch for {p.name}: file {actual[:16]}..., sidecar "
                              f"{str(meta['sha256'])[:16]}... (file corrupted or replaced)")
    if meta.get("sklearn_version") != sklearn.__version__ and not allow_version_mismatch:
        raise CheckpointError(f"scikit-learn version mismatch: checkpoint {meta.get('sklearn_version')}, "
                              f"running {sklearn.__version__} (pass allow_version_mismatch=True to override)")
    feats = [str(c) for c in meta["feature_names"]]
    if expected_features is not None and [str(c) for c in expected_features] != feats:
        raise CheckpointError("feature list mismatch: the checkpoint was trained on a different feature list "
                              f"({len(feats)} features) than expected ({len(list(expected_features))})")
    if expected_dataset_hash is not None and expected_dataset_hash != meta.get("dataset_hash"):
        raise CheckpointError("dataset hash mismatch between the checkpoint and the expected dataset")
    model = joblib.load(p)
    model_feats = getattr(model, "feature_names", None)
    if model_feats is not None and [str(c) for c in model_feats] != feats:
        raise CheckpointError("feature list mismatch between the stored model and its sidecar")
    return model, meta
