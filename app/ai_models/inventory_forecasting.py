"""Model 5: Inventory Forecasting using Random Forest / XGBoost Regression."""
from __future__ import annotations

from datetime import datetime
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

MODEL_KEY = "inventory_forecasting"
MODEL_NAME = "Inventory Forecasting"
TASK_TYPE = "Regression"
CATEGORIES = ["Food", "Clothes", "Medicines", "Educational materials", "Other resources"]

try:
    from xgboost import XGBRegressor
    HAS_XGB = True
except Exception:
    XGBRegressor = None
    HAS_XGB = False

ALGORITHM = "XGBoost Regression" if HAS_XGB else "Random Forest Regression"
FEATURE_COLS = ["month_sin", "month_cos", "lag_1", "lag_2", "avg_family_size", "avg_urgency", "cat_idx"]


def _build_cat_monthly(distributions_df: pd.DataFrame) -> pd.DataFrame:
    if distributions_df.empty:
        return pd.DataFrame()
    df = distributions_df.copy()
    df["distribution_date"] = pd.to_datetime(df["distribution_date"], errors="coerce")
    df = df.dropna(subset=["distribution_date"])
    df["quantity_distributed"] = pd.to_numeric(df["quantity_distributed"], errors="coerce").fillna(0.0)
    if "family_size" not in df.columns:
        df["family_size"] = 4.0
    if "urgency_score" not in df.columns:
        df["urgency_score"] = 2.0
    df["ym"] = df["distribution_date"].dt.to_period("M")

    grouped = (
        df.groupby(["category", "ym"])
        .agg(
            demand_qty=("quantity_distributed", "sum"),
            avg_family_size=("family_size", "mean"),
            avg_urgency=("urgency_score", "mean"),
        )
        .reset_index()
        .sort_values(["category", "ym"])
    )
    grouped["month"] = grouped["ym"].dt.month
    grouped["month_sin"] = np.sin(2 * np.pi * grouped["month"] / 12.0)
    grouped["month_cos"] = np.cos(2 * np.pi * grouped["month"] / 12.0)
    grouped["lag_1"] = grouped.groupby("category")["demand_qty"].shift(1)
    grouped["lag_2"] = grouped.groupby("category")["demand_qty"].shift(2)
    cat_map = {c: i for i, c in enumerate(CATEGORIES)}
    grouped["cat_idx"] = grouped["category"].map(lambda c: cat_map.get(c, len(CATEGORIES)))
    return grouped


def _make_model():
    if HAS_XGB:
        return XGBRegressor(
            n_estimators=180,
            max_depth=4,
            learning_rate=0.06,
            subsample=0.9,
            random_state=RANDOM_SEED,
        )
    return RandomForestRegressor(n_estimators=200, max_depth=8, random_state=RANDOM_SEED)


def train(distributions_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if distributions_df is None or distributions_df.empty:
        distributions_df = load_csv_fallback("distributions")
    monthly = _build_cat_monthly(distributions_df)
    model_df = monthly.dropna(subset=FEATURE_COLS).sort_values("ym").copy()

    if len(model_df) < 15:
        return {
            "model_key": MODEL_KEY,
            "model_name": MODEL_NAME,
            "algorithm": ALGORITHM,
            "task_type": TASK_TYPE,
            "dataset_size": int(len(model_df)),
            "metrics": {"note": "Insufficient distribution history for inventory forecasting."},
            "status": "Insufficient Data",
            "data_source_note": DATA_SOURCE_NOTE,
            "trained_at": datetime.utcnow().isoformat(),
        }

    split_idx = int(len(model_df) * 0.8)
    X_train, X_test = model_df[FEATURE_COLS].iloc[:split_idx], model_df[FEATURE_COLS].iloc[split_idx:]
    y_train, y_test = model_df["demand_qty"].iloc[:split_idx], model_df["demand_qty"].iloc[split_idx:]

    model = _make_model()
    model.fit(X_train, y_train)
    preds = model.predict(X_test)
    mae = mean_absolute_error(y_test, preds)
    rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
    r2 = r2_score(y_test, preds) if len(y_test) >= 2 else 0.0

    final_model = _make_model()
    final_model.fit(model_df[FEATURE_COLS], model_df["demand_qty"])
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
    save_artifact(MODEL_KEY, {"model": final_model, "feature_cols": FEATURE_COLS, "algorithm": ALGORITHM}, meta)
    return meta


def forecast_inventory(
    inventory_df: pd.DataFrame | None = None,
    distributions_df: pd.DataFrame | None = None,
) -> dict[str, Any]:
    if inventory_df is None or inventory_df.empty:
        inventory_df = load_csv_fallback("inventory")
    if distributions_df is None or distributions_df.empty:
        distributions_df = load_csv_fallback("distributions")

    monthly = _build_cat_monthly(distributions_df)
    payload, meta = load_artifact(MODEL_KEY)
    if payload is None and not monthly.empty:
        meta = train(distributions_df)
        payload, _ = load_artifact(MODEL_KEY)

    stock_by_cat = {}
    if not inventory_df.empty:
        inv = inventory_df.copy()
        inv["quantity"] = pd.to_numeric(inv["quantity"], errors="coerce").fillna(0.0)
        stock_by_cat = inv.groupby("category")["quantity"].sum().to_dict()

    cat_map = {c: i for i, c in enumerate(CATEGORIES)}
    next_month = (pd.Timestamp.today() + pd.DateOffset(months=1)).month
    results = []
    for cat in CATEGORIES:
        current_stock = float(stock_by_cat.get(cat, 0.0))
        sub = monthly[monthly["category"] == cat].sort_values("ym") if not monthly.empty else pd.DataFrame()
        if payload is not None and len(sub) >= 2:
            lag_1 = float(sub["demand_qty"].iloc[-1])
            lag_2 = float(sub["demand_qty"].iloc[-2])
            row = pd.DataFrame([{
                "month_sin": np.sin(2 * np.pi * next_month / 12.0),
                "month_cos": np.cos(2 * np.pi * next_month / 12.0),
                "lag_1": lag_1,
                "lag_2": lag_2,
                "avg_family_size": float(sub["avg_family_size"].tail(3).mean()),
                "avg_urgency": float(sub["avg_urgency"].tail(3).mean()),
                "cat_idx": cat_map.get(cat, len(CATEGORIES)),
            }])
            expected = max(0.0, float(payload["model"].predict(row)[0]))
            is_base = False
        else:
            expected = float(sub["demand_qty"].mean()) if not sub.empty else 0.0
            is_base = True

        shortage = max(0.0, expected - current_stock)
        restock_rec = round(shortage * 1.2, 1) if shortage > 0 else 0.0
        status = "Shortage Risk" if shortage > 0 else ("Tight" if current_stock < expected * 1.25 else "Healthy")
        results.append({
            "category": cat,
            "current_stock": sanitize_float(current_stock),
            "predicted_demand_30d": sanitize_float(expected),
            "projected_shortage": sanitize_float(shortage),
            "recommended_restock": sanitize_float(restock_rec),
            "status": status,
            "is_baseline": is_base,
        })

    return {
        "forecasts": results,
        "algorithm": (payload or {}).get("algorithm", ALGORITHM),
        "metrics": (meta or {}).get("metrics", {}),
        "feature_importance": (meta or {}).get("feature_importance", {}),
        "trained_at": (meta or {}).get("trained_at"),
    }
