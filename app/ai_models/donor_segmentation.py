"""Model 2: Donor Segmentation using K-Means Clustering."""
from __future__ import annotations

from datetime import date, datetime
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

MODEL_KEY = "donor_segmentation"
MODEL_NAME = "Donor Segmentation"
ALGORITHM = "K-Means Clustering"
TASK_TYPE = "Clustering"
FEATURE_COLS = ["total_donations", "frequency", "avg_contribution", "recency_days", "consistency"]


def _build_donor_features(donors_df: pd.DataFrame, donations_df: pd.DataFrame) -> pd.DataFrame:
    if donors_df.empty:
        return pd.DataFrame()
    today = pd.Timestamp(date.today())
    id_col = "id" if "id" in donors_df.columns and "donor_id" in donations_df.columns else "donor_code"
    don_fk = "donor_id" if "donor_id" in donations_df.columns else "donor_code"

    don_df = donations_df.copy()
    if not don_df.empty:
        don_df["donation_date"] = pd.to_datetime(don_df["donation_date"], errors="coerce")
        don_df["amount"] = pd.to_numeric(don_df["amount"], errors="coerce").fillna(0.0)
        if "status" in don_df.columns:
            don_df = don_df[don_df["status"] != "Cancelled"]

    rows = []
    for _, donor in donors_df.iterrows():
        key = donor[id_col]
        sub = don_df[don_df[don_fk] == key].sort_values("donation_date") if not don_df.empty else pd.DataFrame()
        joined = pd.to_datetime(donor.get("joined_date"), errors="coerce")
        tenure_days = max(1, (today - joined).days) if pd.notna(joined) else 180

        if sub.empty:
            total, freq, avg_c, recency, consistency = 0.0, 0.0, 0.0, float(tenure_days), 0.0
        else:
            total = float(sub["amount"].sum())
            freq = float(len(sub))
            avg_c = float(sub["amount"].mean())
            last_dt = sub["donation_date"].max()
            recency = float(max(0, (today - last_dt).days)) if pd.notna(last_dt) else float(tenure_days)
            if len(sub) >= 3:
                gaps = sub["donation_date"].diff().dt.days.dropna()
                std_gap = float(gaps.std()) if len(gaps) > 1 else 0.0
                consistency = float(1.0 / (1.0 + std_gap / 60.0))
            else:
                consistency = 0.35 if freq == 2 else 0.15

        rows.append(
            {
                "donor_key": key,
                "donor_code": str(donor.get("donor_code", key)),
                "full_name": str(donor.get("full_name", "Donor")),
                "total_donations": round(total, 2),
                "frequency": freq,
                "avg_contribution": round(avg_c, 2),
                "recency_days": recency,
                "consistency": round(consistency, 4),
                "tenure_days": tenure_days,
            }
        )
    return pd.DataFrame(rows)


def _label_clusters(df_feat: pd.DataFrame, labels: np.ndarray) -> dict[int, str]:
    tmp = df_feat.copy()
    tmp["cluster"] = labels
    stats = tmp.groupby("cluster")[["total_donations", "frequency", "recency_days", "tenure_days"]].mean()

    remaining = set(stats.index.tolist())
    mapping: dict[int, str] = {}

    if remaining:
        hv = max(remaining, key=lambda c: stats.loc[c, "total_donations"])
        mapping[hv] = "High-value"
        remaining.remove(hv)
    if remaining:
        inac = max(remaining, key=lambda c: stats.loc[c, "recency_days"])
        mapping[inac] = "Inactive"
        remaining.remove(inac)
    if remaining:
        new_c = min(remaining, key=lambda c: stats.loc[c, "tenure_days"])
        mapping[new_c] = "New"
        remaining.remove(new_c)
    if remaining:
        reg = max(remaining, key=lambda c: stats.loc[c, "frequency"])
        mapping[reg] = "Regular"
        remaining.remove(reg)
    for c in remaining:
        mapping[c] = "Occasional"
    return mapping


def train(donors_df: pd.DataFrame | None = None, donations_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if donors_df is None or donors_df.empty:
        donors_df = load_csv_fallback("donors")
    if donations_df is None or donations_df.empty:
        donations_df = load_csv_fallback("donations")

    feat_df = _build_donor_features(donors_df, donations_df)
    if len(feat_df) < 10:
        return {
            "model_key": MODEL_KEY,
            "model_name": MODEL_NAME,
            "algorithm": ALGORITHM,
            "task_type": TASK_TYPE,
            "dataset_size": int(len(feat_df)),
            "metrics": {"note": "Need at least 10 donors for 5-cluster K-Means segmentation."},
            "status": "Insufficient Data",
            "data_source_note": DATA_SOURCE_NOTE,
            "trained_at": datetime.utcnow().isoformat(),
        }

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(feat_df[FEATURE_COLS])
    n_clusters = min(5, max(2, len(feat_df) // 4))
    kmeans = KMeans(n_clusters=n_clusters, n_init=20, random_state=RANDOM_SEED)
    labels = kmeans.fit_predict(X_scaled)
    sil = float(silhouette_score(X_scaled, labels))
    label_map = _label_clusters(feat_df, labels)

    feat_df["segment"] = [label_map[c] for c in labels]
    distribution = feat_df["segment"].value_counts().to_dict()

    meta = {
        "model_key": MODEL_KEY,
        "model_name": MODEL_NAME,
        "algorithm": ALGORITHM,
        "task_type": TASK_TYPE,
        "dataset_size": int(len(feat_df)),
        "metrics": {
            "silhouette_score": sanitize_float(sil),
            "n_clusters": int(n_clusters),
            "inertia": sanitize_float(kmeans.inertia_),
        },
        "feature_importance": {c: 0.2 for c in FEATURE_COLS},
        "status": "Trained",
        "data_source_note": DATA_SOURCE_NOTE,
        "trained_at": datetime.utcnow().isoformat(),
    }
    save_artifact(
        MODEL_KEY,
        {"scaler": scaler, "model": kmeans, "label_map": label_map, "distribution": distribution},
        meta,
    )
    return meta


def segment_donors(donors_df: pd.DataFrame | None = None, donations_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if donors_df is None or donors_df.empty:
        donors_df = load_csv_fallback("donors")
    if donations_df is None or donations_df.empty:
        donations_df = load_csv_fallback("donations")

    feat_df = _build_donor_features(donors_df, donations_df)
    if feat_df.empty:
        return {"segments": {}, "donors": [], "cluster_summary": [], "metrics": {}}

    payload, meta = load_artifact(MODEL_KEY)
    if payload is None:
        meta = train(donors_df, donations_df)
        payload, _ = load_artifact(MODEL_KEY)

    if payload is None:
        feat_df["segment"] = "New"
        return {
            "segments": feat_df["segment"].value_counts().to_dict(),
            "donors": feat_df.to_dict(orient="records"),
            "cluster_summary": [],
            "metrics": {},
        }

    X_scaled = payload["scaler"].transform(feat_df[FEATURE_COLS])
    clusters = payload["model"].predict(X_scaled)
    label_map = payload["label_map"]
    feat_df["segment"] = [label_map.get(int(c), "Occasional") for c in clusters]

    summary = (
        feat_df.groupby("segment")
        .agg(
            count=("donor_code", "count"),
            avg_total=("total_donations", "mean"),
            avg_frequency=("frequency", "mean"),
            avg_recency=("recency_days", "mean"),
        )
        .round(2)
        .reset_index()
        .to_dict(orient="records")
    )

    return {
        "segments": feat_df["segment"].value_counts().to_dict(),
        "donors": feat_df.sort_values("total_donations", ascending=False).to_dict(orient="records"),
        "cluster_summary": summary,
        "metrics": (meta or {}).get("metrics", {}),
        "trained_at": (meta or {}).get("trained_at"),
    }
