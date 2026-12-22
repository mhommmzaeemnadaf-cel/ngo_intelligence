"""Beneficiary, request, and resource distribution ORM models."""
from __future__ import annotations

from datetime import date, datetime
from app.extensions import db

URGENCY_SCORE_MAP = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}


class Beneficiary(db.Model):
    __tablename__ = "beneficiaries"

    id = db.Column(db.Integer, primary_key=True)
    beneficiary_code = db.Column(db.String(30), unique=True, nullable=False)
    display_name = db.Column(db.String(120), nullable=False)
    anonymized_id = db.Column(db.String(40), unique=True, nullable=False)
    location = db.Column(db.String(120), nullable=False, index=True)
    family_size = db.Column(db.Integer, nullable=False, default=1)
    primary_need = db.Column(db.String(60), nullable=False, default="Food")
    requirements_detail = db.Column(db.Text)
    urgency_level = db.Column(db.String(20), nullable=False, default="Medium", index=True)
    urgency_score = db.Column(db.Integer, nullable=False, default=2)
    assistance_count = db.Column(db.Integer, nullable=False, default=0)
    cluster_label = db.Column(db.String(50), default="Unassigned", index=True)
    current_status = db.Column(db.String(30), nullable=False, default="Active")
    registered_date = db.Column(db.Date, nullable=False, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    requests = db.relationship(
        "BeneficiaryRequest",
        back_populates="beneficiary",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    distributions = db.relationship(
        "Distribution", back_populates="beneficiary", lazy="dynamic"
    )

    def public_label(self, anonymize: bool = True) -> str:
        return self.anonymized_id if anonymize else self.display_name

    def sync_urgency_score(self) -> None:
        self.urgency_score = URGENCY_SCORE_MAP.get(self.urgency_level, 2)

    def __repr__(self) -> str:
        return f"<Beneficiary {self.anonymized_id}>"


class BeneficiaryRequest(db.Model):
    __tablename__ = "beneficiary_requests"

    id = db.Column(db.Integer, primary_key=True)
    request_code = db.Column(db.String(35), unique=True, nullable=False)
    beneficiary_id = db.Column(
        db.Integer, db.ForeignKey("beneficiaries.id"), nullable=False, index=True
    )
    category = db.Column(db.String(50), nullable=False, index=True)
    quantity_requested = db.Column(db.Numeric(12, 2), nullable=False)
    unit = db.Column(db.String(30), nullable=False, default="units")
    urgency_level = db.Column(db.String(20), nullable=False, default="Medium")
    status = db.Column(db.String(30), nullable=False, default="Pending", index=True)
    notes = db.Column(db.Text)
    requested_date = db.Column(db.Date, nullable=False, default=date.today)
    resolved_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    beneficiary = db.relationship("Beneficiary", back_populates="requests")

    def __repr__(self) -> str:
        return f"<BeneficiaryRequest {self.request_code} {self.category}>"


class Distribution(db.Model):
    __tablename__ = "distributions"

    id = db.Column(db.Integer, primary_key=True)
    distribution_code = db.Column(db.String(35), unique=True, nullable=False)
    beneficiary_id = db.Column(
        db.Integer, db.ForeignKey("beneficiaries.id"), nullable=False, index=True
    )
    inventory_id = db.Column(
        db.Integer, db.ForeignKey("inventory.id"), nullable=False, index=True
    )
    request_id = db.Column(
        db.Integer, db.ForeignKey("beneficiary_requests.id"), nullable=True
    )
    volunteer_id = db.Column(db.Integer, db.ForeignKey("volunteers.id"), nullable=True)
    category = db.Column(db.String(50), nullable=False)
    quantity_distributed = db.Column(db.Numeric(12, 2), nullable=False)
    unit = db.Column(db.String(30), nullable=False, default="units")
    distribution_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    status = db.Column(db.String(30), nullable=False, default="Completed")
    allocation_source = db.Column(db.String(40), nullable=False, default="Manual")
    approved_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    beneficiary = db.relationship("Beneficiary", back_populates="distributions")
    inventory_item = db.relationship("InventoryItem", foreign_keys=[inventory_id])
    request = db.relationship("BeneficiaryRequest", foreign_keys=[request_id])
    volunteer = db.relationship("Volunteer", foreign_keys=[volunteer_id])
    approved_by = db.relationship("User", foreign_keys=[approved_by_id])

    def __repr__(self) -> str:
        return f"<Distribution {self.distribution_code} {self.category}>"
