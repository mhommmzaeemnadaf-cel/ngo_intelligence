"""Shared helpers for NGO Intelligence AI/ML modules."""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATASETS_DIR = BASE_DIR / "datasets"
TRAINED_MODELS_DIR = BASE_DIR / "trained_models"
PLOTS_DIR = TRAINED_MODELS_DIR / "plots"

RANDOM_SEED = 42
DATA_SOURCE_NOTE = "Synthetic Demonstration Dataset (seed=42) - Not proof of real-world accuracy"


def ensure_dirs() -> None:
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    TRAINED_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)


def sanitize_float(val: Any, default: float = 0.0) -> float:
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return round(f, 4)
    except (TypeError, ValueError):
        return default


def sanitize_dict(d: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in d.items():
        if isinstance(v, (np.floating, float)):
            out[k] = sanitize_float(v)
        elif isinstance(v, (np.integer, int)):
            out[k] = int(v)
        elif isinstance(v, np.ndarray):
            out[k] = v.tolist()
        elif isinstance(v, dict):
            out[k] = sanitize_dict(v)
        elif isinstance(v, list):
            out[k] = [sanitize_dict(x) if isinstance(x, dict) else (sanitize_float(x) if isinstance(x, (np.floating, float)) else (int(x) if isinstance(x, np.integer) else x)) for x in v]
        else:
            out[k] = v
    return out


def save_artifact(model_key: str, payload: dict[str, Any], metadata: dict[str, Any]) -> str:
    ensure_dirs()
    artifact_path = TRAINED_MODELS_DIR / f"{model_key}.joblib"
    meta_path = TRAINED_MODELS_DIR / f"{model_key}_meta.json"
    joblib.dump(payload, artifact_path)
    meta_clean = sanitize_dict(metadata)
    meta_clean["saved_at"] = datetime.utcnow().isoformat()
    meta_clean["artifact_path"] = str(artifact_path.name)
    meta_path.write_text(json.dumps(meta_clean, indent=2), encoding="utf-8")
    return str(artifact_path)


def load_artifact(model_key: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    artifact_path = TRAINED_MODELS_DIR / f"{model_key}.joblib"
    meta_path = TRAINED_MODELS_DIR / f"{model_key}_meta.json"
    if not artifact_path.exists():
        return None, None
    payload = joblib.load(artifact_path)
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    return payload, meta


def load_csv_fallback(name: str) -> pd.DataFrame:
    path = DATASETS_DIR / f"{name}.csv"
    if path.exists():
        return pd.read_csv(path)
    return pd.DataFrame()
