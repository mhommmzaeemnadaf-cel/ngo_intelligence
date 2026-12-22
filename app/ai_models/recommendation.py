"""Model 8: Content-Based Donation Recommendation System."""
from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from app.ai_models.common import (
    DATA_SOURCE_NOTE,
    load_csv_fallback,
    sanitize_float,
    save_artifact,
)

MODEL_KEY = "recommendation"
MODEL_NAME = "Donation Recommendation System"
ALGORITHM = "Content-Based Cosine Similarity"
TASK_TYPE = "Recommendation"
CATEGORIES = ["Food", "Clothes", "Medicines", "Educational materials", "Other resources", "Money"]


def _need_vector(inventory_df: pd.DataFrame, beneficiaries_df: pd.DataFrame) -> tuple[np.ndarray, dict[str, dict[str, float]]]:
    details: dict[str, dict[str, float]] = {}
    scores = []
    for cat in CATEGORIES:
        if cat == "Money":
            # Flexible emergency liquidity always carries a moderate base score
            inv_gap = 0.45
            ben_demand = 0.40
            raw_qty, raw_min, ben_count = 0.0, 0.0, 0
        else:
            inv_sub = inventory_df[inventory_df["category"] == cat] if not inventory_df.empty else pd.DataFrame()
            raw_qty = float(pd.to_numeric(inv_sub["quantity"], errors="coerce").sum()) if not inv_sub.empty else 0.0
            raw_min = float(pd.to_numeric(inv_sub["minimum_stock"], errors="coerce").sum()) if not inv_sub.empty else 50.0
            # Higher gap when stock is near/below minimum
            inv_gap = float(np.clip(1.0 - (raw_qty / max(raw_min * 2.0, 1.0)), 0.0, 1.0))

            ben_sub = beneficiaries_df[beneficiaries_df["primary_need"] == cat] if not beneficiaries_df.empty else pd.DataFrame()
            ben_count = int(len(ben_sub))
            urg_sum = float(pd.to_numeric(ben_sub.get("urgency_score", pd.Series(dtype=float)), errors="coerce").sum()) if not ben_sub.empty else 0.0
            ben_demand = float(np.clip(urg_sum / max(len(beneficiaries_df) * 1.2, 1.0), 0.0, 1.0))

        need_score = round(0.55 * inv_gap + 0.45 * ben_demand, 4)
        scores.append(need_score)
        details[cat] = {
            "stock_qty": round(raw_qty, 1),
            "min_stock_total": round(raw_min, 1),
            "beneficiary_count": ben_count,
            "inventory_gap_score": sanitize_float(inv_gap),
            "demand_score": sanitize_float(ben_demand),
            "urgency_index": sanitize_float(need_score),
        }
    return np.array(scores, dtype=float), details


def train(
    inventory_df: pd.DataFrame | None = None,
    beneficiaries_df: pd.DataFrame | None = None,
) -> dict[str, Any]:
    if inventory_df is None or inventory_df.empty:
        inventory_df = load_csv_fallback("inventory")
    if beneficiaries_df is None or beneficiaries_df.empty:
        beneficiaries_df = load_csv_fallback("beneficiaries")
    need_vec, details = _need_vector(inventory_df, beneficiaries_df)
    top_cat = CATEGORIES[int(np.argmax(need_vec))]
    meta = {
        "model_key": MODEL_KEY,
        "model_name": MODEL_NAME,
        "algorithm": ALGORITHM,
        "task_type": TASK_TYPE,
        "dataset_size": int(len(inventory_df) + len(beneficiaries_df)),
        "metrics": {
            "top_priority_category": top_cat,
            "top_urgency_index": sanitize_float(np.max(need_vec)),
            "categories_evaluated": len(CATEGORIES),
        },
        "feature_importance": {"Inventory Shortage Gap": 0.55, "Beneficiary Urgency Demand": 0.45},
        "status": "Trained",
        "data_source_note": DATA_SOURCE_NOTE,
        "trained_at": datetime.utcnow().isoformat(),
    }
    save_artifact(MODEL_KEY, {"need_vector": need_vec.tolist(), "details": details}, meta)
    return meta


def recommend(
    inventory_df: pd.DataFrame | None = None,
    beneficiaries_df: pd.DataFrame | None = None,
    donors_df: pd.DataFrame | None = None,
    preferred_category: str | None = None,
) -> dict[str, Any]:
    if inventory_df is None or inventory_df.empty:
        inventory_df = load_csv_fallback("inventory")
    if beneficiaries_df is None or beneficiaries_df.empty:
        beneficiaries_df = load_csv_fallback("beneficiaries")
    if donors_df is None or donors_df.empty:
        donors_df = load_csv_fallback("donors")

    need_vec, details = _need_vector(inventory_df, beneficiaries_df)
    # Build preference vector (for global view or specific donor preference)
    if preferred_category and preferred_category in CATEGORIES:
        pref_vec = np.array([1.0 if c == preferred_category else 0.2 for c in CATEGORIES])
    elif not donors_df.empty and "preferred_category" in donors_df.columns:
        counts = donors_df["preferred_category"].value_counts()
        pref_vec = np.array([float(counts.get(c, 1)) for c in CATEGORIES])
        pref_vec = pref_vec / (np.max(pref_vec) or 1.0)
    else:
        pref_vec = np.ones(len(CATEGORIES))

    recommendations = []
    for i, cat in enumerate(CATEGORIES):
        info = details[cat]
        # Content-based match combining current NGO need vector & donor affinity
        cat_vec = np.zeros(len(CATEGORIES))
        cat_vec[i] = 1.0
        sim_need = float(cosine_similarity(cat_vec.reshape(1, -1), need_vec.reshape(1, -1))[0][0]) if np.linalg.norm(need_vec) > 0 else 0.0
        final_score = round((0.7 * info["urgency_index"] + 0.3 * pref_vec[i]) * 100.0, 1)

        reasons = []
        if cat == "Money":
            reasons.append("Flexible funds cover urgent procurement gaps across all categories")
        else:
            if info["stock_qty"] <= info["min_stock_total"]:
                reasons.append(f"Current stock ({info['stock_qty']}) is at/below minimum threshold ({info['min_stock_total']})")
            elif info["inventory_gap_score"] >= 0.45:
                reasons.append(f"Inventory buffer is narrowing ({info['stock_qty']} units available)")
            if info["beneficiary_count"] > 0:
                reasons.append(f"{info['beneficiary_count']} registered beneficiary households list {cat} as primary need")
        if preferred_category and cat == preferred_category:
            reasons.append("Matches selected donor's historical giving preference")
        if not reasons:
            reasons.append("Balanced stock; helpful as proactive replenishment")

        priority = "Critical" if info["urgency_index"] >= 0.65 else ("High" if info["urgency_index"] >= 0.45 else "Moderate")
        recommendations.append({
            "category": cat,
            "score": sanitize_float(final_score),
            "priority": priority,
            "stock_qty": info["stock_qty"],
            "min_stock_total": info["min_stock_total"],
            "beneficiary_count": info["beneficiary_count"],
            "urgency_index": info["urgency_index"],
            "cosine_alignment": sanitize_float(sim_need),
            "reasons": reasons,
        })

    recommendations.sort(key=lambda x: x["score"], reverse=True)
    return {
        "recommendations": recommendations,
        "top_category": recommendations[0]["category"] if recommendations else "Food",
        "preferred_category": preferred_category,
        "algorithm": ALGORITHM,
    }
