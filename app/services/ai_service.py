"""Unified AI orchestration service connecting live MySQL/SQLAlchemy data to all 12 ML modules."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import pandas as pd

from app.ai_models import (
    anomaly_detection,
    beneficiary_segmentation,
    demand_forecasting,
    donation_prediction,
    donor_segmentation,
    explainable_ai,
    expiry_prediction,
    inventory_forecasting,
    recommendation,
    resource_optimization,
    retention_prediction,
    sentiment_analysis,
)
from app.extensions import db
from app.models import (
    Beneficiary,
    BeneficiaryRequest,
    Distribution,
    Donation,
    Donor,
    Feedback,
    InventoryItem,
    ModelPerformance,
    Prediction,
)


def _donors_df() -> pd.DataFrame:
    rows = Donor.query.all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "id": d.id,
            "donor_code": d.donor_code,
            "full_name": d.full_name,
            "donor_type": d.donor_type,
            "city": d.city,
            "preferred_category": d.preferred_category,
            "joined_date": d.joined_date.isoformat() if d.joined_date else None,
            "total_contributed": float(d.total_contributed or 0),
            "donation_count": int(d.donation_count or 0),
            "last_donation_date": d.last_donation_date.isoformat() if d.last_donation_date else None,
        }
        for d in rows
    ])


def _donations_df() -> pd.DataFrame:
    rows = Donation.query.all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "id": d.id,
            "receipt_number": d.receipt_number,
            "donor_id": d.donor_id,
            "donor_code": d.donor.donor_code if d.donor else str(d.donor_id),
            "category": d.category,
            "amount": float(d.amount or 0),
            "quantity": float(d.quantity or 0),
            "unit": d.unit,
            "donation_date": d.donation_date.isoformat() if d.donation_date else None,
            "payment_method": d.payment_method,
            "status": d.status,
        }
        for d in rows
    ])


def _inventory_df() -> pd.DataFrame:
    rows = InventoryItem.query.all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "id": i.id,
            "item_code": i.item_code,
            "item_name": i.item_name,
            "category": i.category,
            "quantity": float(i.quantity or 0),
            "unit": i.unit,
            "expiry_date": i.expiry_date.isoformat() if i.expiry_date else "",
            "minimum_stock": float(i.minimum_stock or 0),
            "avg_daily_consumption": float(i.avg_daily_consumption or 1.0),
        }
        for i in rows
    ])


def _beneficiaries_df() -> pd.DataFrame:
    rows = Beneficiary.query.all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "id": b.id,
            "beneficiary_code": b.beneficiary_code,
            "anonymized_id": b.anonymized_id,
            "location": b.location,
            "family_size": int(b.family_size or 1),
            "primary_need": b.primary_need,
            "urgency_level": b.urgency_level,
            "urgency_score": int(b.urgency_score or 2),
            "assistance_count": int(b.assistance_count or 0),
            "current_status": b.current_status,
        }
        for b in rows
    ])


def _distributions_df() -> pd.DataFrame:
    rows = Distribution.query.all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "id": d.id,
            "category": d.category,
            "quantity_distributed": float(d.quantity_distributed or 0),
            "distribution_date": d.distribution_date.isoformat() if d.distribution_date else None,
            "family_size": int(d.beneficiary.family_size) if d.beneficiary else 3,
            "urgency_score": int(d.beneficiary.urgency_score) if d.beneficiary else 2,
        }
        for d in rows
    ])


def _feedback_df() -> pd.DataFrame:
    rows = Feedback.query.all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "id": f.id,
            "source_type": f.source_type,
            "source_reference": f.source_reference or "ANON",
            "category": f.category,
            "message": f.message,
            "submitted_date": f.submitted_date.isoformat() if f.submitted_date else None,
        }
        for f in rows
    ])


def _pending_requests_df(category: str) -> pd.DataFrame:
    reqs = BeneficiaryRequest.query.filter_by(category=category, status="Pending").all()
    if not reqs:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "request_id": r.id,
            "request_code": r.request_code,
            "beneficiary_id": r.beneficiary_id,
            "anonymized_id": r.beneficiary.anonymized_id if r.beneficiary else f"BEN-{r.beneficiary_id}",
            "urgency_level": r.urgency_level,
            "urgency_score": {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}.get(r.urgency_level, 2),
            "family_size": int(r.beneficiary.family_size) if r.beneficiary else 3,
            "quantity_requested": float(r.quantity_requested or 0),
            "unit": r.unit,
        }
        for r in reqs
    ])


def _record_model_meta(meta: dict[str, Any]) -> None:
    key = meta.get("model_key")
    if not key:
        return
    mp = ModelPerformance.query.filter_by(model_key=key).first()
    if mp is None:
        mp = ModelPerformance(model_key=key)
        db.session.add(mp)
    mp.model_name = meta.get("model_name", key)
    mp.algorithm = meta.get("algorithm", "Unknown")
    mp.task_type = meta.get("task_type", "ML")
    mp.dataset_size = int(meta.get("dataset_size", 0))
    mp.metrics_json = json.dumps(meta.get("metrics", {}))
    mp.feature_importance_json = json.dumps(meta.get("feature_importance", {}))
    mp.status = meta.get("status", "Trained")
    mp.data_source_note = meta.get("data_source_note", "Synthetic Demonstration Dataset")
    mp.trained_at = datetime.utcnow()
    mp.artifact_path = f"trained_models/{key}.joblib"
    db.session.commit()


def _touch_last_prediction(model_key: str) -> None:
    mp = ModelPerformance.query.filter_by(model_key=model_key).first()
    if mp:
        mp.last_prediction_at = datetime.utcnow()
        db.session.commit()


def _save_prediction_log(model_name: str, target_entity: str, period: str, value: float | None, label: str | None, note: str, is_baseline: bool = False) -> None:
    p = Prediction(
        model_name=model_name,
        target_entity=target_entity,
        prediction_period=period,
        predicted_value=value,
        predicted_label=label,
        confidence_note=note[:250] if note else None,
        is_baseline=is_baseline,
    )
    db.session.add(p)
    db.session.commit()


def retrain_all_models_from_db() -> list[dict[str, Any]]:
    donors = _donors_df()
    donations = _donations_df()
    inv = _inventory_df()
    ben = _beneficiaries_df()
    dist = _distributions_df()
    fb = _feedback_df()

    metas = [
        donation_prediction.train(donations),
        donor_segmentation.train(donors, donations),
        retention_prediction.train(donors, donations),
        anomaly_detection.train(donations),
        inventory_forecasting.train(dist),
        beneficiary_segmentation.train(ben),
        sentiment_analysis.train(fb),
        recommendation.train(inv, ben),
        resource_optimization.train(),
        expiry_prediction.train(inv),
        demand_forecasting.train(dist),
        explainable_ai.train(),
    ]
    for m in metas:
        _record_model_meta(m)

    # Sync enriched AI tags back into MySQL/SQLAlchemy tables
    sync_ai_annotations_to_db()
    return metas


def sync_ai_annotations_to_db() -> None:
    donors_df = _donors_df()
    donations_df = _donations_df()
    inv_df = _inventory_df()
    ben_df = _beneficiaries_df()
    fb_df = _feedback_df()

    if not donors_df.empty:
        seg = donor_segmentation.segment_donors(donors_df, donations_df)
        seg_map = {r["donor_code"]: r["segment"] for r in seg.get("donors", [])}
        ret = retention_prediction.predict_retention(donors_df, donations_df)
        ret_map = {r["donor_code"]: r["retention_probability"] for r in ret.get("donors", [])}
        for d in Donor.query.all():
            if d.donor_code in seg_map:
                d.segment_label = seg_map[d.donor_code]
            if d.donor_code in ret_map:
                d.retention_probability = ret_map[d.donor_code]

    if not donations_df.empty:
        anom = anomaly_detection.detect(donations_df)
        flagged_map = {f["id"]: f for f in anom.get("flagged", []) if f.get("id")}
        for don in Donation.query.all():
            if don.id in flagged_map:
                don.is_anomaly = True
                don.anomaly_score = flagged_map[don.id]["anomaly_score"]
                don.anomaly_reason = flagged_map[don.id]["reason"][:250]
            else:
                don.is_anomaly = False
                don.anomaly_score = None
                don.anomaly_reason = None

    if not inv_df.empty:
        exp = expiry_prediction.predict_risks(inv_df)
        risk_map = {x["id"]: x["risk_level"] for x in exp.get("items", []) if x.get("id")}
        for item in InventoryItem.query.all():
            if item.id in risk_map:
                item.expiry_risk_level = risk_map[item.id]

    if not ben_df.empty:
        bseg = beneficiary_segmentation.segment_beneficiaries(ben_df)
        cmap = {x["anonymized_id"]: x["cluster_label"] for x in bseg.get("beneficiaries", [])}
        for b in Beneficiary.query.all():
            if b.anonymized_id in cmap:
                b.cluster_label = cmap[b.anonymized_id]

    if not fb_df.empty:
        for f in Feedback.query.all():
            lbl, sc = sentiment_analysis.score_text(f.message)
            f.sentiment_label = lbl
            f.sentiment_score = sc

    db.session.commit()


# Public convenience methods used by routes
def get_donation_forecast(horizon: int = 3) -> dict[str, Any]:
    res = donation_prediction.predict_future(_donations_df(), horizon_months=horizon)
    _touch_last_prediction(donation_prediction.MODEL_KEY)
    if res.get("forecasts"):
        top = res["forecasts"][0]
        _save_prediction_log(
            "Donation Prediction", "Monthly Total", top["period"],
            top["predicted_amount"], f"{res['expected_growth_pct']}% growth",
            res.get("confidence_note", ""), res.get("is_baseline", False),
        )
    return res


def get_donor_intelligence() -> dict[str, Any]:
    donors, donations = _donors_df(), _donations_df()
    seg = donor_segmentation.segment_donors(donors, donations)
    ret = retention_prediction.predict_retention(donors, donations)
    anom = anomaly_detection.detect(donations)
    _touch_last_prediction(donor_segmentation.MODEL_KEY)
    _touch_last_prediction(retention_prediction.MODEL_KEY)
    _touch_last_prediction(anomaly_detection.MODEL_KEY)
    return {"segmentation": seg, "retention": ret, "anomalies": anom}


def get_inventory_intelligence() -> dict[str, Any]:
    inv, dist = _inventory_df(), _distributions_df()
    fc = inventory_forecasting.forecast_inventory(inv, dist)
    exp = expiry_prediction.predict_risks(inv)
    dem = demand_forecasting.forecast_categories(dist)
    _touch_last_prediction(inventory_forecasting.MODEL_KEY)
    _touch_last_prediction(expiry_prediction.MODEL_KEY)
    _touch_last_prediction(demand_forecasting.MODEL_KEY)
    return {"forecast": fc, "expiry": exp, "demand": dem}


def get_beneficiary_intelligence() -> dict[str, Any]:
    res = beneficiary_segmentation.segment_beneficiaries(_beneficiaries_df())
    _touch_last_prediction(beneficiary_segmentation.MODEL_KEY)
    return res


def get_sentiment_intelligence() -> dict[str, Any]:
    res = sentiment_analysis.analyze_dataframe(_feedback_df())
    _touch_last_prediction(sentiment_analysis.MODEL_KEY)
    return res


def get_recommendations(preferred_category: str | None = None) -> dict[str, Any]:
    res = recommendation.recommend(_inventory_df(), _beneficiaries_df(), _donors_df(), preferred_category)
    _touch_last_prediction(recommendation.MODEL_KEY)
    return res


def get_resource_optimization(category: str = "Food", capacity_limit: float | None = None) -> dict[str, Any]:
    res = resource_optimization.optimize(
        _inventory_df(), _pending_requests_df(category), category=category, capacity_limit=capacity_limit
    )
    _touch_last_prediction(resource_optimization.MODEL_KEY)
    return res


def get_explainability() -> dict[str, Any]:
    res = explainable_ai.generate_explanations()
    _touch_last_prediction(explainable_ai.MODEL_KEY)
    return res


def get_dashboard_ai_insights() -> list[dict[str, str]]:
    """Generate concise, genuine AI insight cards for the main dashboard."""
    insights: list[dict[str, str]] = []
    try:
        dp = donation_prediction.predict_future(_donations_df(), horizon_months=1)
        if dp.get("forecasts"):
            next_f = dp["forecasts"][0]
            g = dp.get("expected_growth_pct", 0.0)
            tag = "Baseline Forecast" if dp.get("is_baseline") else "RF Model Prediction"
            insights.append({
                "title": f"Next Month Donations ({next_f['period']})",
                "value": f"₹{next_f['predicted_amount']:,.0f}",
                "detail": f"{g:+.1f}% vs trailing 3-month average ({tag})",
                "severity": "success" if g >= 0 else "warning",
                "link": "/ai/donation-prediction",
            })

        inv_fc = inventory_forecasting.forecast_inventory(_inventory_df(), _distributions_df())
        shortages = [x for x in inv_fc.get("forecasts", []) if x["projected_shortage"] > 0]
        if shortages:
            top_s = max(shortages, key=lambda x: x["projected_shortage"])
            insights.append({
                "title": f"Potential {top_s['category']} Shortage",
                "value": f"-{top_s['projected_shortage']:.0f} units",
                "detail": f"Restock recommendation: {top_s['recommended_restock']:.0f} units",
                "severity": "danger",
                "link": "/ai/inventory-forecasting",
            })

        at_risk = Donor.query.filter(Donor.retention_probability.isnot(None), Donor.retention_probability < 0.45).count()
        if at_risk:
            insights.append({
                "title": "Donors Requiring Engagement",
                "value": f"{at_risk} donors",
                "detail": "Logistic Regression flagged <45% estimated return likelihood",
                "severity": "warning",
                "link": "/ai/donor-intelligence",
            })

        exp = expiry_prediction.predict_risks(_inventory_df())
        high_exp = exp.get("counts", {}).get("High", 0)
        if high_exp:
            insights.append({
                "title": "High Expiry Risk Batches",
                "value": f"{high_exp} batches",
                "detail": "Prioritize dispatch via Smart Resource Allocation",
                "severity": "danger",
                "link": "/ai/inventory-forecasting",
            })

        rec = recommendation.recommend(_inventory_df(), _beneficiaries_df(), _donors_df())
        if rec.get("recommendations"):
            top_r = rec["recommendations"][0]
            insights.append({
                "title": "Top Recommended Category",
                "value": top_r["category"],
                "detail": top_r["reasons"][0],
                "severity": "info",
                "link": "/ai/smart-recommendations",
            })
    except Exception:
        pass
    return insights
