"""Model 6: Beneficiary Segmentation using K-Means Clustering.

ETHICS NOTE: Results are strictly for administrative planning & resource grouping.
Never use clustering as the sole basis for denying assistance to any beneficiary.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from app.ai_models.common import (
    DATA_SOURCE_NOTE,
    RANDOM_SEED,
    load_artifact,
    load_csv_fallback,
    sanitize_float,
    save_artifact,
)

MODEL_KEY = "beneficiary_segmentation"
MODEL_NAME = "Beneficiary Segmentation"
ALGORITHM = "K-Means Clustering"
TASK_TYPE = "Clustering"
FEATURE_COLS = ["family_size", "urgency_score", "assistance_count", "need_weight"]
NEED_WEIGHT_MAP = {"Medicines": 4, "Food": 3, "Educational materials": 2, "Clothes": 2, "Other resources": 1}


def _prep(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if out.empty:
        return out
    out["family_size"] = pd.to_numeric(out["family_size"], errors="coerce").fillna(1)
    out["urgency_score"] = pd.to_numeric(out.get("urgency_score", 2), errors="coerce").fillna(2)
    out["assistance_count"] = pd.to_numeric(out.get("assistance_count", 0), errors="coerce").fillna(0)
    out["need_weight"] = out["primary_need"].map(lambda x: NEED_WEIGHT_MAP.get(str(x), 1))
    return out


def _label_clusters(df: pd.DataFrame, labels: np.ndarray) -> dict[int, str]:
    tmp = df.copy()
    tmp["cluster"] = labels
    stats = tmp.groupby("cluster")[["urgency_score", "family_size", "assistance_count"]].mean()
    ordered = stats.sort_values(["urgency_score", "family_size"], ascending=False).index.tolist()
    names = ["High-Priority Families", "Sustained Care Group", "Standard Support", "Preventive Outreach"]
    return {int(c): names[i] if i < len(names) else f"Planning Group {i+1}" for i, c in enumerate(ordered)}


def train(beneficiaries_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if beneficiaries_df is None or beneficiaries_df.empty:
        beneficiaries_df = load_csv_fallback("beneficiaries")
    df = _prep(beneficiaries_df)
    if len(df) < 8:
        return {
            "model_key": MODEL_KEY,
            "model_name": MODEL_NAME,
            "algorithm": ALGORITHM,
            "task_type": TASK_TYPE,
            "dataset_size": int(len(df)),
            "metrics": {"note": "Need at least 8 beneficiaries for clustering."},
            "status": "Insufficient Data",
            "data_source_note": DATA_SOURCE_NOTE,
            "trained_at": datetime.utcnow().isoformat(),
        }

    scaler = StandardScaler()
    X_s = scaler.fit_transform(df[FEATURE_COLS])
    n_clusters = min(4, max(2, len(df) // 5))
    kmeans = KMeans(n_clusters=n_clusters, n_init=20, random_state=RANDOM_SEED)
    labels = kmeans.fit_predict(X_s)
    sil = float(silhouette_score(X_s, labels))
    label_map = _label_clusters(df, labels)

    meta = {
        "model_key": MODEL_KEY,
        "model_name": MODEL_NAME,
        "algorithm": ALGORITHM,
        "task_type": TASK_TYPE,
        "dataset_size": int(len(df)),
        "metrics": {"silhouette_score": sanitize_float(sil), "n_clusters": int(n_clusters), "inertia": sanitize_float(kmeans.inertia_)},
        "feature_importance": {c: 0.25 for c in FEATURE_COLS},
        "status": "Trained",
        "data_source_note": DATA_SOURCE_NOTE,
        "trained_at": datetime.utcnow().isoformat(),
    }
    save_artifact(MODEL_KEY, {"scaler": scaler, "model": kmeans, "label_map": label_map}, meta)
    return meta


def segment_beneficiaries(beneficiaries_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if beneficiaries_df is None or beneficiaries_df.empty:
        beneficiaries_df = load_csv_fallback("beneficiaries")
    df = _prep(beneficiaries_df)
    if df.empty:
        return {"groups": {}, "summary": [], "beneficiaries": [], "metrics": {}}

    payload, meta = load_artifact(MODEL_KEY)
    if payload is None:
        meta = train(beneficiaries_df)
        payload, _ = load_artifact(MODEL_KEY)

    if payload is None:
        df["cluster_label"] = "Planning Group 1"
    else:
        X_s = payload["scaler"].transform(df[FEATURE_COLS])
        preds = payload["model"].predict(X_s)
        df["cluster_label"] = [payload["label_map"].get(int(c), "Planning Group") for c in preds]

    summary = (
        df.groupby("cluster_label")
        .agg(
            count=("anonymized_id", "count"),
            avg_family_size=("family_size", "mean"),
            avg_urgency=("urgency_score", "mean"),
            avg_assistance=("assistance_count", "mean"),
        )
        .round(2)
        .reset_index()
        .to_dict(orient="records")
    )
    records = df[["anonymized_id", "location", "family_size", "primary_need", "urgency_level", "assistance_count", "cluster_label"]].to_dict(orient="records")
    return {
        "groups": df["cluster_label"].value_counts().to_dict(),
        "summary": summary,
        "beneficiaries": records,
        "metrics": (meta or {}).get("metrics", {}),
        "trained_at": (meta or {}).get("trained_at"),
        "ethics_note": "Administrative planning only. Clustering must never be the sole basis for denying assistance.",
    }
