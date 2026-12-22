"""Unit tests for all 12 AI/ML modules and synthetic dataset generator."""
from scripts.generate_datasets import generate_all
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


def test_generate_and_run_all_12_ai_models():
    dfs = generate_all(42)
    assert len(dfs["donations"]) > 500
    assert len(dfs["donors"]) == 160

    m1 = donation_prediction.train(dfs["donations"])
    assert m1["status"] == "Trained"
    fc = donation_prediction.predict_future(dfs["donations"], horizon_months=3)
    assert len(fc["forecasts"]) == 3

    m2 = donor_segmentation.train(dfs["donors"], dfs["donations"])
    assert m2["status"] == "Trained"
    seg = donor_segmentation.segment_donors(dfs["donors"], dfs["donations"])
    assert len(seg["donors"]) == 160

    m3 = retention_prediction.train(dfs["donors"], dfs["donations"])
    assert m3["status"] == "Trained"
    assert "accuracy" in m3["metrics"]

    m4 = anomaly_detection.train(dfs["donations"])
    assert m4["status"] == "Trained"
    anom = anomaly_detection.detect(dfs["donations"])
    assert anom["total_scanned"] > 0

    m5 = inventory_forecasting.train(dfs["distributions"])
    assert m5["status"] == "Trained"
    inv_fc = inventory_forecasting.forecast_inventory(dfs["inventory"], dfs["distributions"])
    assert len(inv_fc["forecasts"]) == 5

    m6 = beneficiary_segmentation.train(dfs["beneficiaries"])
    assert m6["status"] == "Trained"

    m7 = sentiment_analysis.train(dfs["feedback"])
    assert m7["status"] == "Trained"
    lbl_pos, _ = sentiment_analysis.score_text("Excellent transparent service, thank you!")
    lbl_neg, _ = sentiment_analysis.score_text("Terrible delay and poor frustrating communication!")
    assert lbl_pos == "Positive"
    assert lbl_neg == "Negative"

    m8 = recommendation.train(dfs["inventory"], dfs["beneficiaries"])
    assert m8["status"] == "Trained"
    recs = recommendation.recommend(dfs["inventory"], dfs["beneficiaries"], dfs["donors"])
    assert len(recs["recommendations"]) == 6

    m9 = resource_optimization.train()
    assert m9["status"] == "Ready"
    opt = resource_optimization.optimize(dfs["inventory"], category="Food")
    assert opt["total_allocated"] <= opt["available_stock"] + 1e-3

    m10 = expiry_prediction.train(dfs["inventory"])
    assert m10["status"] == "Trained"
    exp = expiry_prediction.predict_risks(dfs["inventory"])
    assert len(exp["items"]) > 0

    m11 = demand_forecasting.train(dfs["distributions"])
    assert m11["status"] == "Trained"

    m12 = explainable_ai.train()
    assert m12["status"] == "Trained"
