"""Model 10: Expiry Risk Prediction (Random Forest Classification + deterministic alerts)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split

from app.ai_models.common import (
    DATA_SOURCE_NOTE,
    RANDOM_SEED,
    load_artifact,
    load_csv_fallback,
    sanitize_float,
    save_artifact,
)

MODEL_KEY = "expiry_prediction"
MODEL_NAME = "Expiry Risk Prediction"
ALGORITHM = "Random Forest Classification + Deterministic Alerts"
TASK_TYPE = "Classification"
FEATURE_COLS = ["days_to_expiry", "quantity", "avg_daily_consumption", "days_of_supply", "waste_ratio"]


def _build_training_samples(seed: int = RANDOM_SEED, n: int = 360) -> pd.DataFrame:
    """Create reproducible physical shelf-life dynamics dataset for training the classifier."""
    rng = np.random.default_rng(seed)
    days_exp = rng.integers(3, 240, size=n).astype(float)
    qty = rng.uniform(5, 300, size=n)
    rate = rng.uniform(0.5, 8.0, size=n)
    days_of_supply = qty / np.maximum(rate, 0.2)
    waste_ratio = np.clip((days_of_supply - days_exp) / np.maximum(days_of_supply, 1.0), -2.0, 1.0)
    # Realistic risk label with minor operational variance
    noise = rng.normal(0, 0.08, size=n)
    eff = waste_ratio + noise
    labels = np.where((days_exp <= 14) | (eff > 0.22), "High", np.where((days_exp <= 45) | (eff > -0.15), "Medium", "Low"))
    return pd.DataFrame({
        "days_to_expiry": days_exp,
        "quantity": qty,
        "avg_daily_consumption": rate,
        "days_of_supply": days_of_supply,
        "waste_ratio": waste_ratio,
        "risk_label": labels,
    })


def train(inventory_df: pd.DataFrame | None = None) -> dict[str, Any]:
    df = _build_training_samples()
    X = df[FEATURE_COLS]
    y = df["risk_label"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=RANDOM_SEED, stratify=y
    )
    model = RandomForestClassifier(n_estimators=180, max_depth=8, random_state=RANDOM_SEED)
    model.fit(X_train, y_train)
    preds = model.predict(X_test)

    acc = accuracy_score(y_test, preds)
    prec = precision_score(y_test, preds, average="weighted", zero_division=0)
    rec = recall_score(y_test, preds, average="weighted", zero_division=0)
    f1 = f1_score(y_test, preds, average="weighted", zero_division=0)
    cm = confusion_matrix(y_test, preds, labels=["Low", "Medium", "High"]).tolist()

    final_model = RandomForestClassifier(n_estimators=180, max_depth=8, random_state=RANDOM_SEED)
    final_model.fit(X, y)
    feat_imp = {
        col: sanitize_float(imp)
        for col, imp in sorted(zip(FEATURE_COLS, final_model.feature_importances_), key=lambda x: x[1], reverse=True)
    }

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
            "labels": ["Low", "Medium", "High"],
        },
        "feature_importance": feat_imp,
        "status": "Trained",
        "data_source_note": DATA_SOURCE_NOTE,
        "trained_at": datetime.utcnow().isoformat(),
    }
    save_artifact(MODEL_KEY, {"model": final_model, "feature_cols": FEATURE_COLS}, meta)
    return meta


def predict_risks(inventory_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if inventory_df is None or inventory_df.empty:
        inventory_df = load_csv_fallback("inventory")
    if inventory_df.empty:
        return {"items": [], "counts": {"High": 0, "Medium": 0, "Low": 0}, "metrics": {}}

    payload, meta = load_artifact(MODEL_KEY)
    if payload is None:
        meta = train(inventory_df)
        payload, _ = load_artifact(MODEL_KEY)

    today = date.today()
    items = []
    counts = {"High": 0, "Medium": 0, "Low": 0}
    for _, r in inventory_df.iterrows():
        raw_exp = r.get("expiry_date")
        if pd.isna(raw_exp) or str(raw_exp).strip() == "":
            continue
        exp_dt = pd.to_datetime(raw_exp, errors="coerce")
        if pd.isna(exp_dt):
            continue
        dte = (exp_dt.date() - today).days
        qty = float(pd.to_numeric(r.get("quantity", 0), errors="coerce") or 0)
        rate = max(0.2, float(pd.to_numeric(r.get("avg_daily_consumption", 1.0), errors="coerce") or 1.0))
        days_supply = qty / rate
        waste_ratio = float(np.clip((days_supply - max(dte, 0)) / max(days_supply, 1.0), -2.0, 1.0))

        # Deterministic safety override for already expired or <= 10 days items
        det_alert = None
        if dte < 0:
            risk = "High"
            det_alert = "EXPIRED — Remove from active dispatch"
        elif dte <= 10:
            risk = "High"
            det_alert = f"Deterministic Alert: Expires in {dte} days"
        elif payload is not None:
            row = pd.DataFrame([{
                "days_to_expiry": float(max(dte, 0)),
                "quantity": qty,
                "avg_daily_consumption": rate,
                "days_of_supply": days_supply,
                "waste_ratio": waste_ratio,
            }])
            risk = str(payload["model"].predict(row)[0])
        else:
            risk = "High" if dte <= 21 else ("Medium" if dte <= 60 else "Low")

        counts[risk] = counts.get(risk, 0) + 1
        items.append({
            "id": int(r["id"]) if "id" in r and pd.notna(r["id"]) else None,
            "item_code": str(r.get("item_code", "")),
            "item_name": str(r.get("item_name", "")),
            "category": str(r.get("category", "")),
            "quantity": sanitize_float(qty),
            "unit": str(r.get("unit", "units")),
            "expiry_date": exp_dt.strftime("%Y-%m-%d"),
            "days_to_expiry": int(dte),
            "days_of_supply": sanitize_float(days_supply),
            "risk_level": risk,
            "deterministic_alert": det_alert,
        })

    items.sort(key=lambda x: (0 if x["risk_level"] == "High" else (1 if x["risk_level"] == "Medium" else 2), x["days_to_expiry"]))
    return {
        "items": items,
        "counts": counts,
        "metrics": (meta or {}).get("metrics", {}),
        "feature_importance": (meta or {}).get("feature_importance", {}),
        "trained_at": (meta or {}).get("trained_at"),
    }
