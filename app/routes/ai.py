"""AI Intelligence Center routes connecting all 12 real Python ML modules."""
from __future__ import annotations

from datetime import date
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import login_required

from app.ai_models import sentiment_analysis
from app.extensions import db
from app.models import (
    DONATION_CATEGORIES,
    Feedback,
    INVENTORY_CATEGORIES,
    ModelPerformance,
    Prediction,
)
from app.routes.decorators import roles_required
from app.services import ai_service
from app.services.audit_service import log_action

ai_bp = Blueprint("ai", __name__, url_prefix="/ai")


@ai_bp.route("/overview")
@login_required
def overview():
    models = ModelPerformance.query.order_by(ModelPerformance.id).all()
    insights = ai_service.get_dashboard_ai_insights()
    exp_ai = ai_service.get_explainability()
    recent_preds = Prediction.query.order_by(Prediction.created_at.desc()).limit(10).all()
    return render_template(
        "ai/overview.html",
        models=models,
        insights=insights,
        explainability=exp_ai,
        recent_preds=recent_preds,
    )


@ai_bp.route("/donation-prediction")
@login_required
def donation_prediction_page():
    horizon = request.args.get("horizon", 3, type=int)
    horizon = max(1, min(12, horizon))
    result = ai_service.get_donation_forecast(horizon=horizon)
    explain = ai_service.get_explainability().get("donation_explanation", {})
    return render_template("ai/donation_prediction.html", data=result, explain=explain, horizon=horizon)


@ai_bp.route("/donor-intelligence")
@login_required
def donor_intelligence_page():
    intel = ai_service.get_donor_intelligence()
    explain = ai_service.get_explainability().get("retention_explanation", {})
    return render_template("ai/donor_intelligence.html", intel=intel, explain=explain)


@ai_bp.route("/inventory-forecasting")
@login_required
def inventory_forecasting_page():
    intel = ai_service.get_inventory_intelligence()
    explain = ai_service.get_explainability().get("expiry_explanation", {})
    return render_template("ai/inventory_forecasting.html", intel=intel, explain=explain)


@ai_bp.route("/beneficiary-analytics")
@login_required
def beneficiary_analytics_page():
    data = ai_service.get_beneficiary_intelligence()
    return render_template("ai/beneficiary_analytics.html", data=data)


@ai_bp.route("/sentiment-analysis", methods=["GET", "POST"])
@login_required
def sentiment_analysis_page():
    if request.method == "POST":
        msg = request.form.get("message", "").strip()
        src = request.form.get("source_type", "Donor")
        cat = request.form.get("category", "General")
        if msg:
            lbl, sc = sentiment_analysis.score_text(msg)
            db.session.add(Feedback(
                source_type=src,
                source_reference=f"{src[:3].upper()}-LIVE",
                category=cat,
                message=msg,
                sentiment_label=lbl,
                sentiment_score=sc,
                submitted_date=date.today(),
                is_anonymized=True,
            ))
            db.session.commit()
            log_action("ANALYZE_FEEDBACK", "Feedback", None, f"Classified as {lbl} ({sc})")
            flash(f"Feedback analyzed & saved: {lbl} (compound score: {sc:+.3f}).", "success")
            return redirect(url_for("ai.sentiment_analysis_page"))
    data = ai_service.get_sentiment_intelligence()
    return render_template("ai/sentiment_analysis.html", data=data)


@ai_bp.route("/smart-recommendations")
@login_required
def smart_recommendations_page():
    pref = request.args.get("preferred", "").strip() or None
    data = ai_service.get_recommendations(preferred_category=pref)
    return render_template("ai/smart_recommendations.html", data=data, categories=DONATION_CATEGORIES)


@ai_bp.route("/resource-optimization")
@login_required
def resource_optimization_page():
    category = request.args.get("category", "Food").strip()
    cap_raw = request.args.get("capacity", "").strip()
    cap = float(cap_raw) if cap_raw else None
    data = ai_service.get_resource_optimization(category=category, capacity_limit=cap)
    return render_template(
        "ai/resource_optimization.html",
        data=data,
        categories=INVENTORY_CATEGORIES,
        selected_category=category,
        capacity=cap_raw,
    )


@ai_bp.route("/model-performance")
@login_required
def model_performance_page():
    models = ModelPerformance.query.order_by(ModelPerformance.id).all()
    explain = ai_service.get_explainability()
    return render_template("ai/model_performance.html", models=models, explainability=explain)


@ai_bp.route("/retrain", methods=["POST"])
@roles_required("Super Admin", "NGO Administrator")
def retrain_models():
    metas = ai_service.retrain_all_models_from_db()
    log_action("RETRAIN_MODELS", "AI", None, f"Retrained {len(metas)} models on live DB data")
    flash(f"All {len(metas)} AI/ML models were retrained and synced to the database.", "success")
    return redirect(request.referrer or url_for("ai.model_performance_page"))


# JSON APIs for dynamic UI & automated verification
@ai_bp.route("/api/models")
@login_required
def api_models():
    models = ModelPerformance.query.order_by(ModelPerformance.id).all()
    return jsonify({
        "models": [
            {
                "model_key": m.model_key,
                "model_name": m.model_name,
                "algorithm": m.algorithm,
                "task_type": m.task_type,
                "dataset_size": m.dataset_size,
                "status": m.status,
                "metrics": m.metrics,
                "trained_at": m.trained_at.isoformat() if m.trained_at else None,
            }
            for m in models
        ]
    })


@ai_bp.route("/api/sentiment", methods=["POST"])
@login_required
def api_sentiment():
    payload = request.get_json(silent=True) or {}
    text = payload.get("text", "")
    lbl, sc = sentiment_analysis.score_text(text)
    return jsonify({"label": lbl, "score": sc, "algorithm": sentiment_analysis.ALGORITHM})


@ai_bp.route("/api/donation-forecast")
@login_required
def api_donation_forecast():
    horizon = request.args.get("horizon", 3, type=int)
    return jsonify(ai_service.get_donation_forecast(horizon=max(1, min(12, horizon))))


@ai_bp.route("/api/recommendations")
@login_required
def api_recommendations():
    pref = request.args.get("preferred") or None
    return jsonify(ai_service.get_recommendations(preferred_category=pref))
