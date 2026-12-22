"""Model 4: Donation Anomaly Detection using Isolation Forest.

IMPORTANT: Flags unusual transactions for human audit review ONLY.
Never automatically classifies any donor as fraudulent.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from app.ai_models.common import (
    DATA_SOURCE_NOTE,
    RANDOM_SEED,
    load_artifact,
    load_csv_fallback,
    sanitize_float,
    save_artifact,
)

MODEL_KEY = "anomaly_detection"
MODEL_NAME = "Donation Anomaly Detection"
ALGORITHM = "Isolation Forest"
TASK_TYPE = "Anomaly Detection"
FEATURE_COLS = ["amount", "amount_zscore", "donor_tx_freq", "days_since_prev_donor_tx"]


def _engineer(donations_df: pd.DataFrame) -> pd.DataFrame:
    df = donations_df.copy()
    if df.empty:
        return df
    df["donation_date"] = pd.to_datetime(df["donation_date"], errors="coerce")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    if "status" in df.columns:
        df = df[df["status"] != "Cancelled"].copy()
    donor_col = "donor_id" if "donor_id" in df.columns else "donor_code"
    df = df.sort_values([donor_col, "donation_date"]).reset_index(drop=True)

    mean_amt = df["amount"].mean()
    std_amt = df["amount"].std() or 1.0
    df["amount_zscore"] = (df["amount"] - mean_amt) / std_amt
    df["donor_tx_freq"] = df.groupby(donor_col)["amount"].transform("count")
    df["days_since_prev_donor_tx"] = df.groupby(donor_col)["donation_date"].diff().dt.days.fillna(30.0).clip(0, 730)
    return df


def train(donations_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if donations_df is None or donations_df.empty:
        donations_df = load_csv_fallback("donations")
    df = _engineer(donations_df)
    if len(df) < 20:
        return {
            "model_key": MODEL_KEY,
            "model_name": MODEL_NAME,
            "algorithm": ALGORITHM,
            "task_type": TASK_TYPE,
            "dataset_size": int(len(df)),
            "metrics": {"note": "Need at least 20 donations for Isolation Forest anomaly detection."},
            "status": "Insufficient Data",
            "data_source_note": DATA_SOURCE_NOTE,
            "trained_at": datetime.utcnow().isoformat(),
        }

    scaler = StandardScaler()
    X_s = scaler.fit_transform(df[FEATURE_COLS])
    model = IsolationForest(n_estimators=180, contamination=0.025, random_state=RANDOM_SEED)
    preds = model.fit_predict(X_s)
    scores = model.decision_function(X_s)
    n_flagged = int((preds == -1).sum())

    meta = {
        "model_key": MODEL_KEY,
        "model_name": MODEL_NAME,
        "algorithm": ALGORITHM,
        "task_type": TASK_TYPE,
        "dataset_size": int(len(df)),
        "metrics": {
            "flagged_records": n_flagged,
            "flagged_pct": sanitize_float((n_flagged / len(df)) * 100.0),
            "mean_score": sanitize_float(np.mean(scores)),
            "min_score": sanitize_float(np.min(scores)),
            "max_score": sanitize_float(np.max(scores)),
        },
        "feature_importance": {c: 0.25 for c in FEATURE_COLS},
        "status": "Trained",
        "data_source_note": DATA_SOURCE_NOTE,
        "trained_at": datetime.utcnow().isoformat(),
    }
    save_artifact(
        MODEL_KEY,
        {
            "scaler": scaler,
            "model": model,
            "amount_mean": float(df["amount"].mean()),
            "amount_std": float(df["amount"].std() or 1.0),
        },
        meta,
    )
    return meta


def detect(donations_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if donations_df is None or donations_df.empty:
        donations_df = load_csv_fallback("donations")
    df = _engineer(donations_df)
    if df.empty:
        return {"flagged": [], "score_histogram": [], "metrics": {}}

    payload, meta = load_artifact(MODEL_KEY)
    if payload is None:
        meta = train(donations_df)
        payload, _ = load_artifact(MODEL_KEY)
    if payload is None:
        return {"flagged": [], "score_histogram": [], "metrics": (meta or {}).get("metrics", {})}

    X_s = payload["scaler"].transform(df[FEATURE_COLS])
    preds = payload["model"].predict(X_s)
    scores = payload["model"].decision_function(X_s)
    df["is_anomaly"] = preds == -1
    df["anomaly_score"] = np.round(scores, 4)

    mean_a = payload["amount_mean"]
    std_a = payload["amount_std"]

    def build_reason(row: pd.Series) -> str:
        reasons = []
        if row["amount"] > mean_a + 2.5 * std_a:
            reasons.append("Unusually high transaction amount relative to history")
        if row["donor_tx_freq"] >= 20:
            reasons.append("High transaction frequency for a single donor")
        if row["days_since_prev_donor_tx"] == 0:
            reasons.append("Same-day repeat contribution")
        if not reasons:
            reasons.append("Multivariate pattern deviates from baseline distribution")
        return "; ".join(reasons) + " (Review only — not a fraud classification)"

    flagged_df = df[df["is_anomaly"]].sort_values("anomaly_score")
    flagged = []
    for _, r in flagged_df.iterrows():
        flagged.append({
            "id": int(r["id"]) if "id" in r and pd.notna(r["id"]) else None,
            "receipt_number": str(r.get("receipt_number", "")),
            "donor_code": str(r.get("donor_code", r.get("donor_id", ""))),
            "category": str(r.get("category", "")),
            "amount": sanitize_float(r["amount"]),
            "donation_date": r["donation_date"].strftime("%Y-%m-%d") if pd.notna(r["donation_date"]) else "",
            "anomaly_score": sanitize_float(r["anomaly_score"]),
            "reason": build_reason(r),
        })

    counts, bin_edges = np.histogram(scores, bins=10)
    histogram = [
        {"bin": f"{bin_edges[i]:.2f} to {bin_edges[i+1]:.2f}", "count": int(counts[i])}
        for i in range(len(counts))
    ]
    return {
        "flagged": flagged,
        "total_scanned": int(len(df)),
        "score_histogram": histogram,
        "metrics": (meta or {}).get("metrics", {}),
        "trained_at": (meta or {}).get("trained_at"),
    }
