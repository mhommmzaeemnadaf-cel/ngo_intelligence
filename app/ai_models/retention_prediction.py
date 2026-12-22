"""Model 3: Donor Retention Prediction using Logistic Regression."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from app.ai_models.common import (
    DATA_SOURCE_NOTE,
    RANDOM_SEED,
    load_artifact,
    load_csv_fallback,
    sanitize_float,
    save_artifact,
)

MODEL_KEY = "retention_prediction"
MODEL_NAME = "Donor Retention Prediction"
ALGORITHM = "Logistic Regression"
TASK_TYPE = "Classification"
FEATURE_COLS = ["total_donations", "frequency", "avg_contribution", "tenure_days", "prev_gap_days"]


def _build_temporal_dataset(donors_df: pd.DataFrame, donations_df: pd.DataFrame, cutoff_days: int = 180) -> pd.DataFrame:
    """Build leak-free retention features before cutoff and label if donor returned after cutoff."""
    if donors_df.empty or donations_df.empty:
        return pd.DataFrame()
    today = pd.Timestamp(date.today())
    cutoff = today - pd.Timedelta(days=cutoff_days)
    id_col = "id" if "id" in donors_df.columns and "donor_id" in donations_df.columns else "donor_code"
    don_fk = "donor_id" if "donor_id" in donations_df.columns else "donor_code"

    don_df = donations_df.copy()
    don_df["donation_date"] = pd.to_datetime(don_df["donation_date"], errors="coerce")
    don_df["amount"] = pd.to_numeric(don_df["amount"], errors="coerce").fillna(0.0)
    if "status" in don_df.columns:
        don_df = don_df[don_df["status"] != "Cancelled"]

    rows = []
    for _, donor in donors_df.iterrows():
        key = donor[id_col]
        joined = pd.to_datetime(donor.get("joined_date"), errors="coerce")
        if pd.isna(joined) or joined >= cutoff:
            continue
        hist = don_df[(don_df[don_fk] == key) & (don_df["donation_date"] < cutoff)].sort_values("donation_date")
        fut = don_df[(don_df[don_fk] == key) & (don_df["donation_date"] >= cutoff)]
        if hist.empty:
            continue
        gaps = hist["donation_date"].diff().dt.days.dropna()
        prev_gap = float(gaps.mean()) if not gaps.empty else float((cutoff - hist["donation_date"].max()).days)
        rows.append(
            {
                "donor_code": str(donor.get("donor_code", key)),
                "total_donations": float(hist["amount"].sum()),
                "frequency": float(len(hist)),
                "avg_contribution": float(hist["amount"].mean()),
                "tenure_days": float(max(1, (cutoff - joined).days)),
                "prev_gap_days": float(max(0.0, prev_gap)),
                "retained": 1 if len(fut) > 0 else 0,
            }
        )
    return pd.DataFrame(rows)


def _build_current_features(donors_df: pd.DataFrame, donations_df: pd.DataFrame) -> pd.DataFrame:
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
        joined = pd.to_datetime(donor.get("joined_date"), errors="coerce")
        tenure = float(max(1, (today - joined).days)) if pd.notna(joined) else 180.0
        sub = don_df[don_df[don_fk] == key].sort_values("donation_date") if not don_df.empty else pd.DataFrame()
        if sub.empty:
            rows.append({
                "donor_key": key, "donor_code": str(donor.get("donor_code", key)),
                "full_name": str(donor.get("full_name", "Donor")),
                "total_donations": 0.0, "frequency": 0.0, "avg_contribution": 0.0,
                "tenure_days": tenure, "prev_gap_days": tenure, "recency_days": int(tenure),
            })
        else:
            gaps = sub["donation_date"].diff().dt.days.dropna()
            recency = int(max(0, (today - sub["donation_date"].max()).days))
            prev_gap = float(gaps.mean()) if not gaps.empty else float(recency)
            rows.append({
                "donor_key": key, "donor_code": str(donor.get("donor_code", key)),
                "full_name": str(donor.get("full_name", "Donor")),
                "total_donations": round(float(sub["amount"].sum()), 2),
                "frequency": float(len(sub)),
                "avg_contribution": round(float(sub["amount"].mean()), 2),
                "tenure_days": tenure, "prev_gap_days": round(prev_gap, 1), "recency_days": recency,
            })
    return pd.DataFrame(rows)


def train(donors_df: pd.DataFrame | None = None, donations_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if donors_df is None or donors_df.empty:
        donors_df = load_csv_fallback("donors")
    if donations_df is None or donations_df.empty:
        donations_df = load_csv_fallback("donations")

    df = _build_temporal_dataset(donors_df, donations_df, cutoff_days=180)
    if len(df) < 20 or df["retained"].nunique() < 2:
        return {
            "model_key": MODEL_KEY,
            "model_name": MODEL_NAME,
            "algorithm": ALGORITHM,
            "task_type": TASK_TYPE,
            "dataset_size": int(len(df)),
            "metrics": {"note": "Insufficient class balance for leak-free temporal retention training."},
            "status": "Insufficient Data",
            "data_source_note": DATA_SOURCE_NOTE,
            "trained_at": datetime.utcnow().isoformat(),
        }

    X = df[FEATURE_COLS]
    y = df["retained"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=RANDOM_SEED, stratify=y
    )
    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    model = LogisticRegression(random_state=RANDOM_SEED, max_iter=1000)
    model.fit(X_train_s, y_train)
    preds = model.predict(X_test_s)

    acc = accuracy_score(y_test, preds)
    prec = precision_score(y_test, preds, zero_division=0)
    rec = recall_score(y_test, preds, zero_division=0)
    f1 = f1_score(y_test, preds, zero_division=0)
    cm = confusion_matrix(y_test, preds).tolist()

    # Refit on all data for live scoring
    scaler_full = StandardScaler()
    X_full_s = scaler_full.fit_transform(X)
    model_full = LogisticRegression(random_state=RANDOM_SEED, max_iter=1000)
    model_full.fit(X_full_s, y)

    coefs = {col: sanitize_float(abs(c)) for col, c in zip(FEATURE_COLS, model_full.coef_[0])}
    total_coef = sum(coefs.values()) or 1.0
    feat_imp = {col: sanitize_float(v / total_coef) for col, v in sorted(coefs.items(), key=lambda x: x[1], reverse=True)}

    meta = {
        "model_key": MODEL_KEY,
        "model_name": MODEL_NAME,
        "algorithm": ALGORITHM,
        "task_type": TASK_TYPE,
        "dataset_size": int(len(df)),
        "metrics": {
            "accuracy": sanitize_float(acc),
            "precision": sanitize_float(prec),
            "recall": sanitize_float(rec),
            "f1_score": sanitize_float(f1),
            "confusion_matrix": cm,
        },
        "feature_importance": feat_imp,
        "status": "Trained",
        "data_source_note": DATA_SOURCE_NOTE,
        "trained_at": datetime.utcnow().isoformat(),
    }
    save_artifact(MODEL_KEY, {"scaler": scaler_full, "model": model_full, "feature_cols": FEATURE_COLS}, meta)
    return meta


def predict_retention(donors_df: pd.DataFrame | None = None, donations_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if donors_df is None or donors_df.empty:
        donors_df = load_csv_fallback("donors")
    if donations_df is None or donations_df.empty:
        donations_df = load_csv_fallback("donations")

    cur = _build_current_features(donors_df, donations_df)
    if cur.empty:
        return {"donors": [], "at_risk": [], "metrics": {}}

    payload, meta = load_artifact(MODEL_KEY)
    if payload is None:
        meta = train(donors_df, donations_df)
        payload, _ = load_artifact(MODEL_KEY)

    if payload is None:
        # Transparent rule-based baseline if data is insufficient
        cur["retention_probability"] = np.clip(1.0 - (cur["recency_days"] / 365.0), 0.05, 0.95).round(4)
        is_baseline = True
    else:
        X_s = payload["scaler"].transform(cur[FEATURE_COLS])
        probs = payload["model"].predict_proba(X_s)[:, 1]
        cur["retention_probability"] = np.round(probs, 4)
        is_baseline = False

    def suggest(row: pd.Series) -> str:
        p = row["retention_probability"]
        if p < 0.35:
            return "Send personalized impact report & schedule re-engagement call"
        if p < 0.60:
            return "Share upcoming campaign update & invite to volunteer camp"
        return "Maintain quarterly thank-you digest & tax receipt summary"

    cur["risk_level"] = pd.cut(
        cur["retention_probability"], bins=[-0.1, 0.35, 0.60, 1.1], labels=["High Risk", "Medium Risk", "Low Risk"]
    ).astype(str)
    cur["suggested_action"] = cur.apply(suggest, axis=1)

    records = cur.sort_values("retention_probability").to_dict(orient="records")
    at_risk = [r for r in records if r["retention_probability"] < 0.50]

    return {
        "donors": records,
        "at_risk": at_risk,
        "avg_retention": sanitize_float(cur["retention_probability"].mean()),
        "is_baseline": is_baseline,
        "metrics": (meta or {}).get("metrics", {}),
        "feature_importance": (meta or {}).get("feature_importance", {}),
        "trained_at": (meta or {}).get("trained_at"),
    }
