"""Feedback, AI predictions, model performance, and notification ORM models."""
from __future__ import annotations

import json
from datetime import date, datetime
from app.extensions import db


class Feedback(db.Model):
    __tablename__ = "feedback"

    id = db.Column(db.Integer, primary_key=True)
    source_type = db.Column(db.String(30), nullable=False, default="Donor", index=True)
    source_reference = db.Column(db.String(60))
    category = db.Column(db.String(50), default="General")
    message = db.Column(db.Text, nullable=False)
    sentiment_label = db.Column(db.String(20), nullable=True, index=True)
    sentiment_score = db.Column(db.Numeric(6, 4), nullable=True)
    submitted_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    is_anonymized = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<Feedback {self.id} {self.source_type} {self.sentiment_label}>"


class Prediction(db.Model):
    __tablename__ = "predictions"

    id = db.Column(db.Integer, primary_key=True)
    model_name = db.Column(db.String(80), nullable=False, index=True)
    target_entity = db.Column(db.String(60))
    target_id = db.Column(db.Integer, nullable=True)
    prediction_period = db.Column(db.String(40))
    predicted_value = db.Column(db.Numeric(14, 4), nullable=True)
    predicted_label = db.Column(db.String(60), nullable=True)
    confidence_note = db.Column(db.String(255))
    is_baseline = db.Column(db.Boolean, default=False, nullable=False)
    explanation_json = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    @property
    def explanation(self) -> dict:
        try:
            return json.loads(self.explanation_json or "{}")
        except (TypeError, ValueError):
            return {}

    def __repr__(self) -> str:
        return f"<Prediction {self.model_name} {self.predicted_label or self.predicted_value}>"


class ModelPerformance(db.Model):
    __tablename__ = "model_performance"

    id = db.Column(db.Integer, primary_key=True)
    model_key = db.Column(db.String(60), unique=True, nullable=False)
    model_name = db.Column(db.String(100), nullable=False)
    algorithm = db.Column(db.String(100), nullable=False)
    task_type = db.Column(db.String(40), nullable=False)
    dataset_size = db.Column(db.Integer, nullable=False, default=0)
    metrics_json = db.Column(db.Text, nullable=False, default="{}")
    feature_importance_json = db.Column(db.Text, default="{}")
    status = db.Column(db.String(30), nullable=False, default="Ready")
    data_source_note = db.Column(
        db.String(255), default="Synthetic Demonstration Dataset"
    )
    trained_at = db.Column(db.DateTime, nullable=True)
    last_prediction_at = db.Column(db.DateTime, nullable=True)
    artifact_path = db.Column(db.String(255))
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    @property
    def metrics(self) -> dict:
        try:
            return json.loads(self.metrics_json or "{}")
        except (TypeError, ValueError):
            return {}

    @property
    def feature_importance(self) -> dict:
        try:
            return json.loads(self.feature_importance_json or "{}")
        except (TypeError, ValueError):
            return {}

    def __repr__(self) -> str:
        return f"<ModelPerformance {self.model_key} ({self.status})>"


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(40), nullable=False, default="info")
    category = db.Column(db.String(50), nullable=False, default="System")
    severity = db.Column(db.String(20), nullable=False, default="info")
    link_url = db.Column(db.String(255))
    is_read = db.Column(db.Boolean, default=False, nullable=False, index=True)
    dedup_key = db.Column(db.String(120), unique=True, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    def __repr__(self) -> str:
        return f"<Notification {self.title} read={self.is_read}>"
