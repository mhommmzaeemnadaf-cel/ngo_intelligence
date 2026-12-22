"""Model 1: Donation Prediction using Random Forest Regression."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from app.ai_models.common import (
    DATA_SOURCE_NOTE,
    RANDOM_SEED,
    load_artifact,
    load_csv_fallback,
    sanitize_float,
    save_artifact,
)

MODEL_KEY = "donation_prediction"
MODEL_NAME = "Donation Prediction"
ALGORITHM = "Random Forest Regression"
TASK_TYPE = "Regression"
FEATURE_COLS = ["lag_1", "lag_2", "lag_3", "rolling_3m", "donor_count", "tx_count", "month_sin", "month_cos"]


def _build_monthly_frame(donations_df: pd.DataFrame) -> pd.DataFrame:
    if donations_df.empty:
        return pd.DataFrame()
    df = donations_df.copy()
    df["donation_date"] = pd.to_datetime(df["donation_date"], errors="coerce")
    df = df.dropna(subset=["donation_date"])
    if "status" in df.columns:
        df = df[df["status"] != "Cancelled"]
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    df["year_month"] = df["donation_date"].dt.to_period("M")
    donor_col = "donor_id" if "donor_id" in df.columns else "donor_code"

    monthly = (
        df.groupby("year_month")
        .agg(
            total_amount=("amount", "sum"),
            donor_count=(donor_col, "nunique"),
            tx_count=("amount", "count"),
        )
        .sort_index()
        .reset_index()
    )
    monthly["month_date"] = monthly["year_month"].dt.to_timestamp()
    monthly["month"] = monthly["month_date"].dt.month
    monthly["month_sin"] = np.sin(2 * np.pi * monthly["month"] / 12.0)
    monthly["month_cos"] = np.cos(2 * np.pi * monthly["month"] / 12.0)
    monthly["lag_1"] = monthly["total_amount"].shift(1)
    monthly["lag_2"] = monthly["total_amount"].shift(2)
    monthly["lag_3"] = monthly["total_amount"].shift(3)
    monthly["rolling_3m"] = monthly["total_amount"].shift(1).rolling(3).mean()
    return monthly


def train(donations_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if donations_df is None or donations_df.empty:
        donations_df = load_csv_fallback("donations")
    monthly = _build_monthly_frame(donations_df)
    model_df = monthly.dropna(subset=FEATURE_COLS).copy()

    if len(model_df) < 8:
        meta = {
            "model_key": MODEL_KEY,
            "model_name": MODEL_NAME,
            "algorithm": ALGORITHM,
            "task_type": TASK_TYPE,
            "dataset_size": int(len(model_df)),
            "metrics": {"note": "Insufficient monthly history for ML training; baseline moving average used."},
            "feature_importance": {},
            "status": "Insufficient Data",
            "data_source_note": DATA_SOURCE_NOTE,
            "trained_at": datetime.utcnow().isoformat(),
        }
        return meta

    X = model_df[FEATURE_COLS]
    y = model_df["total_amount"]
    # Time-ordered split prevents future leakage
    split_idx = max(int(len(model_df) * 0.78), len(model_df) - 6)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    model = RandomForestRegressor(
        n_estimators=200,
        max_depth=8,
        min_samples_leaf=2,
        random_state=RANDOM_SEED,
    )
    model.fit(X_train, y_train)
    preds = model.predict(X_test)

    mae = mean_absolute_error(y_test, preds)
    rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
    r2 = r2_score(y_test, preds) if len(y_test) >= 2 else 0.0

    # Retrain on full history for forward forecasting while keeping honest holdout metrics
    final_model = RandomForestRegressor(
        n_estimators=200,
        max_depth=8,
        min_samples_leaf=2,
        random_state=RANDOM_SEED,
    )
    final_model.fit(X, y)
    feat_imp = {col: sanitize_float(imp) for col, imp in zip(FEATURE_COLS, final_model.feature_importances_)}

    meta = {
        "model_key": MODEL_KEY,
        "model_name": MODEL_NAME,
        "algorithm": ALGORITHM,
        "task_type": TASK_TYPE,
        "dataset_size": int(len(model_df)),
        "train_size": int(len(X_train)),
        "test_size": int(len(X_test)),
        "metrics": {
            "MAE": sanitize_float(mae),
            "RMSE": sanitize_float(rmse),
            "R2": sanitize_float(r2),
        },
        "feature_importance": dict(sorted(feat_imp.items(), key=lambda x: x[1], reverse=True)),
        "status": "Trained",
        "data_source_note": DATA_SOURCE_NOTE,
        "trained_at": datetime.utcnow().isoformat(),
    }
    save_artifact(
        MODEL_KEY,
        {
            "model": final_model,
            "feature_cols": FEATURE_COLS,
            "test_actual": [sanitize_float(v) for v in y_test.tolist()],
            "test_predicted": [sanitize_float(v) for v in preds.tolist()],
            "test_labels": model_df["year_month"].iloc[split_idx:].astype(str).tolist(),
        },
        meta,
    )
    return meta


def predict_future(donations_df: pd.DataFrame | None = None, horizon_months: int = 3) -> dict[str, Any]:
    if donations_df is None or donations_df.empty:
        donations_df = load_csv_fallback("donations")
    monthly = _build_monthly_frame(donations_df)

    history = [
        {"period": str(r["year_month"]), "actual_amount": sanitize_float(r["total_amount"]), "donor_count": int(r["donor_count"])}
        for _, r in monthly.tail(12).iterrows()
    ]
    if len(monthly) < 4:
        avg_val = float(monthly["total_amount"].mean()) if not monthly.empty else 0.0
        forecasts = []
        base_period = pd.Period(date.today().strftime("%Y-%m"), freq="M")
        for step in range(1, horizon_months + 1):
            p = base_period + step
            forecasts.append({"period": str(p), "predicted_amount": sanitize_float(avg_val), "lower": None, "upper": None})
        return {
            "history": history,
            "forecasts": forecasts,
            "expected_growth_pct": 0.0,
            "is_baseline": True,
            "warning": "Insufficient historical data (fewer than 4 months). Showing simple historical average baseline.",
            "metrics": {},
            "feature_importance": {},
        }

    payload, meta = load_artifact(MODEL_KEY)
    if payload is None:
        meta = train(donations_df)
        payload, _ = load_artifact(MODEL_KEY)

    if payload is None:
        avg_val = float(monthly["total_amount"].tail(3).mean())
        return {
            "history": history,
            "forecasts": [{"period": str(monthly["year_month"].iloc[-1] + s), "predicted_amount": sanitize_float(avg_val), "lower": None, "upper": None} for s in range(1, horizon_months + 1)],
            "expected_growth_pct": 0.0,
            "is_baseline": True,
            "warning": "Model artifact unavailable; showing 3-month moving average baseline.",
            "metrics": (meta or {}).get("metrics", {}),
            "feature_importance": {},
        }

    model: RandomForestRegressor = payload["model"]
    amounts = monthly["total_amount"].tolist()
    last_period = monthly["year_month"].iloc[-1]
    recent_donors = float(monthly["donor_count"].tail(3).mean())
    recent_tx = float(monthly["tx_count"].tail(3).mean())

    forecasts = []
    for step in range(1, horizon_months + 1):
        target_p = last_period + step
        m = target_p.month
        lag_1, lag_2, lag_3 = amounts[-1], amounts[-2], amounts[-3]
        row = pd.DataFrame(
            [{
                "lag_1": lag_1,
                "lag_2": lag_2,
                "lag_3": lag_3,
                "rolling_3m": float(np.mean([lag_1, lag_2, lag_3])),
                "donor_count": recent_donors,
                "tx_count": recent_tx,
                "month_sin": np.sin(2 * np.pi * m / 12.0),
                "month_cos": np.cos(2 * np.pi * m / 12.0),
            }]
        )
        # Valid uncertainty interval from Random Forest individual tree dispersion
        tree_preds = np.array([est.predict(row.values)[0] for est in model.estimators_])
        pred_val = float(np.mean(tree_preds))
        std_val = float(np.std(tree_preds))
        amounts.append(pred_val)
        forecasts.append({
            "period": str(target_p),
            "predicted_amount": sanitize_float(max(0.0, pred_val)),
            "lower": sanitize_float(max(0.0, pred_val - 1.28 * std_val)),
            "upper": sanitize_float(max(0.0, pred_val + 1.28 * std_val)),
        })

    prev_avg = float(np.mean(monthly["total_amount"].tail(3)))
    next_avg = float(np.mean([f["predicted_amount"] for f in forecasts]))
    growth = ((next_avg - prev_avg) / prev_avg * 100.0) if prev_avg > 0 else 0.0

    return {
        "history": history,
        "forecasts": forecasts,
        "expected_growth_pct": sanitize_float(growth),
        "is_baseline": False,
        "warning": None,
        "confidence_note": "80% tree-ensemble prediction interval across 200 Random Forest estimators",
        "metrics": (meta or {}).get("metrics", {}),
        "feature_importance": (meta or {}).get("feature_importance", {}),
        "test_comparison": {
            "labels": payload.get("test_labels", []),
            "actual": payload.get("test_actual", []),
            "predicted": payload.get("test_predicted", []),
        },
        "trained_at": (meta or {}).get("trained_at"),
    }
