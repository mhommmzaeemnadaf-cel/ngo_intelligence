"""Donor and Donation ORM models."""
from __future__ import annotations

from datetime import date, datetime
from app.extensions import db

DONATION_CATEGORIES = [
    "Money",
    "Food",
    "Clothes",
    "Medicines",
    "Educational materials",
    "Other resources",
]

PAYMENT_METHODS = [
    "Bank Transfer",
    "UPI",
    "Card",
    "Cash",
    "Cheque",
    "In-Kind Dropoff",
]

DONATION_STATUSES = ["Completed", "Pending", "Pledged", "Verified", "Cancelled"]


class Donor(db.Model):
    __tablename__ = "donors"

    id = db.Column(db.Integer, primary_key=True)
    donor_code = db.Column(db.String(30), unique=True, nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    donor_type = db.Column(db.String(40), nullable=False, default="Individual")
    email = db.Column(db.String(150), unique=True, nullable=True)
    phone = db.Column(db.String(30))
    city = db.Column(db.String(80), index=True)
    preferred_category = db.Column(db.String(50), default="Money")
    joined_date = db.Column(db.Date, nullable=False, default=date.today)
    total_contributed = db.Column(db.Numeric(14, 2), nullable=False, default=0.00)
    donation_count = db.Column(db.Integer, nullable=False, default=0)
    last_donation_date = db.Column(db.Date, nullable=True, index=True)
    segment_label = db.Column(db.String(40), default="New", index=True)
    retention_probability = db.Column(db.Numeric(5, 4), nullable=True)
    notes = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    donations = db.relationship(
        "Donation", back_populates="donor", lazy="dynamic", cascade="all, delete-orphan"
    )

    def recalculate_stats(self) -> None:
        valid = self.donations.filter(Donation.status != "Cancelled").all()
        self.donation_count = len(valid)
        self.total_contributed = sum(float(d.amount or 0) for d in valid)
        dates = [d.donation_date for d in valid if d.donation_date]
        self.last_donation_date = max(dates) if dates else None

    def __repr__(self) -> str:
        return f"<Donor {self.donor_code} {self.full_name}>"


class Donation(db.Model):
    __tablename__ = "donations"

    id = db.Column(db.Integer, primary_key=True)
    receipt_number = db.Column(db.String(40), unique=True, nullable=False)
    donor_id = db.Column(db.Integer, db.ForeignKey("donors.id"), nullable=False, index=True)
    category = db.Column(db.String(50), nullable=False, index=True)
    amount = db.Column(db.Numeric(14, 2), nullable=False, default=0.00)
    quantity = db.Column(db.Numeric(12, 2), nullable=False, default=0.00)
    unit = db.Column(db.String(30), default="INR")
    donation_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    payment_method = db.Column(db.String(50), nullable=False, default="Bank Transfer")
    status = db.Column(db.String(30), nullable=False, default="Completed", index=True)
    description = db.Column(db.Text)
    is_anomaly = db.Column(db.Boolean, nullable=False, default=False, index=True)
    anomaly_score = db.Column(db.Numeric(8, 4), nullable=True)
    anomaly_reason = db.Column(db.String(255), nullable=True)
    recorded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    donor = db.relationship("Donor", back_populates="donations")
    recorded_by = db.relationship("User", foreign_keys=[recorded_by_id])

    def __repr__(self) -> str:
        return f"<Donation {self.receipt_number} {self.category} {self.amount}>"
