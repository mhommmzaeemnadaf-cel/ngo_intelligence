"""Model 11: Category Demand Forecasting using Gradient Boosting Regression."""
from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from app.ai_models.common import (
    DATA_SOURCE_NOTE,
    RANDOM_SEED,
    load_artifact,
    load_csv_fallback,
    sanitize_float,
    save_artifact,
)

MODEL_KEY = "demand_forecasting"
MODEL_NAME = "Category Demand Forecasting"
ALGORITHM = "Gradient Boosting Regression"
TASK_TYPE = "Regression"
TARGET_CATEGORIES = ["Food", "Clothes", "Medicines", "Educational materials"]
FEATURE_COLS = ["cat_idx", "month_sin", "month_cos", "lag_1", "lag_2", "rolling_3m", "tx_count"]


def _build_monthly_demand(distributions_df: pd.DataFrame) -> pd.DataFrame:
    if distributions_df.empty:
        return pd.DataFrame()
    df = distributions_df.copy()
    df["distribution_date"] = pd.to_datetime(df["distribution_date"], errors="coerce")
    df = df.dropna(subset=["distribution_date"])
    df = df[df["category"].isin(TARGET_CATEGORIES)].copy()
    df["quantity_distributed"] = pd.to_numeric(df["quantity_distributed"], errors="coerce").fillna(0.0)
    df["ym"] = df["distribution_date"].dt.to_period("M")

    agg = (
        df.groupby(["category", "ym"])
        .agg(total_demand=("quantity_distributed", "sum"), tx_count=("quantity_distributed", "count"))
        .reset_index()
        .sort_values(["category", "ym"])
    )
    cat_map = {c: i for i, c in enumerate(TARGET_CATEGORIES)}
    agg["cat_idx"] = agg["category"].map(cat_map)
    agg["month"] = agg["ym"].dt.month
    agg["month_sin"] = np.sin(2 * np.pi * agg["month"] / 12.0)
    agg["month_cos"] = np.cos(2 * np.pi * agg["month"] / 12.0)
    agg["lag_1"] = agg.groupby("category")["total_demand"].shift(1)
    agg["lag_2"] = agg.groupby("category")["total_demand"].shift(2)
    agg["rolling_3m"] = agg.groupby("category")["total_demand"].shift(1).rolling(3).mean().reset_index(level=0, drop=True)
    return agg


def train(distributions_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if distributions_df is None or distributions_df.empty:
        distributions_df = load_csv_fallback("distributions")
    agg = _build_monthly_demand(distributions_df)
    model_df = agg.dropna(subset=FEATURE_COLS).sort_values("ym").copy()

    if len(model_df) < 16:
        return {
            "model_key": MODEL_KEY,
            "model_name": MODEL_NAME,
            "algorithm": ALGORITHM,
            "task_type": TASK_TYPE,
            "dataset_size": int(len(model_df)),
            "metrics": {"note": "Insufficient category demand history for Gradient Boosting training."},
            "status": "Insufficient Data",
            "data_source_note": DATA_SOURCE_NOTE,
            "trained_at": datetime.utcnow().isoformat(),
        }

    split_idx = int(len(model_df) * 0.8)
    X_train, X_test = model_df[FEATURE_COLS].iloc[:split_idx], model_df[FEATURE_COLS].iloc[split_idx:]
    y_train, y_test = model_df["total_demand"].iloc[:split_idx], model_df["total_demand"].iloc[split_idx:]

    model = GradientBoostingRegressor(n_estimators=150, learning_rate=0.06, max_depth=3, random_state=RANDOM_SEED)
    model.fit(X_train, y_train)
    preds = model.predict(X_test)
    mae = mean_absolute_error(y_test, preds)
    rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
    r2 = r2_score(y_test, preds) if len(y_test) >= 2 else 0.0

    final_model = GradientBoostingRegressor(n_estimators=150, learning_rate=0.06, max_depth=3, random_state=RANDOM_SEED)
    final_model.fit(model_df[FEATURE_COLS], model_df["total_demand"])
    feat_imp = {
        col: sanitize_float(imp)
        for col, imp in sorted(zip(FEATURE_COLS, final_model.feature_importances_), key=lambda x: x[1], reverse=True)
    }

    meta = {
        "model_key": MODEL_KEY,
        "model_name": MODEL_NAME,
        "algorithm": ALGORITHM,
        "task_type": TASK_TYPE,
        "dataset_size": int(len(model_df)),
        "metrics": {"MAE": sanitize_float(mae), "RMSE": sanitize_float(rmse), "R2": sanitize_float(r2)},
        "feature_importance": feat_imp,
        "status": "Trained",
        "data_source_note": DATA_SOURCE_NOTE,
        "trained_at": datetime.utcnow().isoformat(),
    }
    save_artifact(MODEL_KEY, {"model": final_model, "feature_cols": FEATURE_COLS}, meta)
    return meta


def forecast_categories(distributions_df: pd.DataFrame | None = None, horizon_months: int = 3) -> dict[str, Any]:
    if distributions_df is None or distributions_df.empty:
        distributions_df = load_csv_fallback("distributions")
    agg = _build_monthly_demand(distributions_df)
    payload, meta = load_artifact(MODEL_KEY)
    if payload is None and not agg.empty:
        meta = train(distributions_df)
        payload, _ = load_artifact(MODEL_KEY)

    cat_map = {c: i for i, c in enumerate(TARGET_CATEGORIES)}
    series = {}
    warnings = []
    for cat in TARGET_CATEGORIES:
        sub = agg[agg["category"] == cat].sort_values("ym") if not agg.empty else pd.DataFrame()
        hist_vals = sub["total_demand"].tolist()
        hist_points = [{"period": str(r["ym"]), "value": sanitize_float(r["total_demand"])} for _, r in sub.tail(6).iterrows()]
        future_points = []
        if not sub.empty and len(hist_vals) >= 3 and payload is not None:
            last_p = sub["ym"].iloc[-1]
            avg_tx = float(sub["tx_count"].tail(3).mean())
            rolling = list(hist_vals)
            for s in range(1, horizon_months + 1):
                tp = last_p + s
                row = pd.DataFrame([{
                    "cat_idx": cat_map[cat],
                    "month_sin": np.sin(2 * np.pi * tp.month / 12.0),
                    "month_cos": np.cos(2 * np.pi * tp.month / 12.0),
                    "lag_1": rolling[-1],
                    "lag_2": rolling[-2],
                    "rolling_3m": float(np.mean(rolling[-3:])),
                    "tx_count": avg_tx,
                }])
                pred = max(0.0, float(payload["model"].predict(row)[0]))
                rolling.append(pred)
                future_points.append({"period": str(tp), "value": sanitize_float(pred)})
            if future_points[0]["value"] > np.mean(hist_vals[-3:]) * 1.15:
                warnings.append(f"{cat}: Expected demand surge (+{round((future_points[0]['value']/max(np.mean(hist_vals[-3:]),1)-1)*100,1)}%) next month.")
        series[cat] = {"history": hist_points, "forecast": future_points}

    return {
        "categories": series,
        "warnings": warnings,
        "metrics": (meta or {}).get("metrics", {}),
        "feature_importance": (meta or {}).get("feature_importance", {}),
        "trained_at": (meta or {}).get("trained_at"),
    }
