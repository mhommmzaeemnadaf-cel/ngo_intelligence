"""All 12 AI/ML modules for NGO Intelligence."""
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

__all__ = [
    "donation_prediction",
    "donor_segmentation",
    "retention_prediction",
    "anomaly_detection",
    "inventory_forecasting",
    "beneficiary_segmentation",
    "sentiment_analysis",
    "recommendation",
    "resource_optimization",
    "expiry_prediction",
    "demand_forecasting",
    "explainable_ai",
]
