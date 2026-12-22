"""Train and evaluate all 12 NGO Intelligence AI/ML models and save artifacts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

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
from app.ai_models.common import PLOTS_DIR, TRAINED_MODELS_DIR, ensure_dirs
from scripts.generate_datasets import generate_all


def _generate_offline_plots() -> None:
    """Create offline matplotlib/seaborn analysis charts saved under trained_models/plots."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import seaborn as sns
    except Exception:
        return

    ensure_dirs()
    sns.set_theme(style="darkgrid")

    # Donation prediction actual vs predicted plot
    dp = donation_prediction.predict_future(horizon_months=3)
    comp = dp.get("test_comparison", {})
    if comp.get("labels"):
        fig, ax = plt.subplots(figsize=(8, 4.2), facecolor="#080E1C")
        ax.set_facecolor("#0B1426")
        ax.plot(comp["labels"], comp["actual"], marker="o", color="#67E8F9", label="Actual Donations", linewidth=2)
        ax.plot(comp["labels"], comp["predicted"], marker="s", color="#2563EB", linestyle="--", label="Predicted (RF)", linewidth=2)
        ax.set_title("Model 1: Donation Prediction Holdout Evaluation", color="#F8FAFC", fontweight="bold")
        ax.tick_params(colors="#94A3B8", rotation=20)
        ax.legend(facecolor="#0B1426", edgecolor="#1E293B", labelcolor="#F8FAFC")
        for s in ax.spines.values():
            s.set_color("#1E293B")
        plt.tight_layout()
        plt.savefig(PLOTS_DIR / "donation_prediction_eval.png", dpi=130, facecolor="#080E1C")
        plt.close(fig)

    # Retention confusion matrix
    ret = retention_prediction.predict_retention()
    cm = ret.get("metrics", {}).get("confusion_matrix")
    if cm:
        fig, ax = plt.subplots(figsize=(4.8, 4.0), facecolor="#080E1C")
        sns.heatmap(
            cm, annot=True, fmt="d", cmap="Blues",
            xticklabels=["Inactive", "Retained"], yticklabels=["Inactive", "Retained"], ax=ax
        )
        ax.set_title("Model 3: Retention Confusion Matrix", color="#F8FAFC")
        ax.set_xlabel("Predicted", color="#94A3B8")
        ax.set_ylabel("Actual", color="#94A3B8")
        ax.tick_params(colors="#94A3B8")
        plt.tight_layout()
        plt.savefig(PLOTS_DIR / "retention_confusion_matrix.png", dpi=130, facecolor="#080E1C")
        plt.close(fig)


def train_all() -> dict[str, dict]:
    ensure_dirs()
    if not (BASE_DIR / "datasets" / "donations.csv").exists():
        print("Datasets not found — generating reproducible synthetic datasets (seed=42)...")
        generate_all(42)

    results = {}
    steps = [
        ("1. Donation Prediction (RF Reg)", lambda: donation_prediction.train()),
        ("2. Donor Segmentation (K-Means)", lambda: donor_segmentation.train()),
        ("3. Donor Retention (Logistic Reg)", lambda: retention_prediction.train()),
        ("4. Anomaly Detection (Isolation Forest)", lambda: anomaly_detection.train()),
        ("5. Inventory Forecasting (XGB/RF)", lambda: inventory_forecasting.train()),
        ("6. Beneficiary Segmentation (K-Means)", lambda: beneficiary_segmentation.train()),
        ("7. Sentiment Analysis (VADER/NLP)", lambda: sentiment_analysis.train()),
        ("8. Donation Recommendation (Content)", lambda: recommendation.train()),
        ("9. Smart Resource Allocation (LP)", lambda: resource_optimization.train()),
        ("10. Expiry Risk (RF Cls + Rules)", lambda: expiry_prediction.train()),
        ("11. Demand Forecasting (GBR)", lambda: demand_forecasting.train()),
        ("12. Explainable AI (SHAP)", lambda: explainable_ai.train()),
    ]
    for label, fn in steps:
        meta = fn()
        results[meta["model_key"]] = meta
        print(f"  [OK] {label}: status={meta['status']} n={meta['dataset_size']} metrics={meta['metrics']}")

    report_path = TRAINED_MODELS_DIR / "evaluation_report.json"
    report_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    _generate_offline_plots()
    print(f"\nSaved evaluation report to {report_path}")
    return results


if __name__ == "__main__":
    train_all()
