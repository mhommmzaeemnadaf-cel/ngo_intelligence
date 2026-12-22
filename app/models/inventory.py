"""Inventory and transaction history ORM models."""
from __future__ import annotations

from datetime import date, datetime
from app.extensions import db

INVENTORY_CATEGORIES = [
    "Food",
    "Clothes",
    "Medicines",
    "Educational materials",
    "Other resources",
]


class InventoryItem(db.Model):
    __tablename__ = "inventory"

    id = db.Column(db.Integer, primary_key=True)
    item_code = db.Column(db.String(30), unique=True, nullable=False)
    item_name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(50), nullable=False, index=True)
    quantity = db.Column(db.Numeric(12, 2), nullable=False, default=0.00)
    unit = db.Column(db.String(30), nullable=False, default="units")
    expiry_date = db.Column(db.Date, nullable=True, index=True)
    storage_location = db.Column(db.String(120), nullable=False, default="Main Warehouse")
    minimum_stock = db.Column(db.Numeric(12, 2), nullable=False, default=10.00)
    date_received = db.Column(db.Date, nullable=False, default=date.today)
    avg_daily_consumption = db.Column(db.Numeric(10, 3), nullable=False, default=0.000)
    expiry_risk_level = db.Column(db.String(20), default="Low")
    status = db.Column(db.String(30), nullable=False, default="Available", index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    transactions = db.relationship(
        "InventoryTransaction",
        back_populates="item",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    @property
    def is_low_stock(self) -> bool:
        return float(self.quantity or 0) <= float(self.minimum_stock or 0)

    @property
    def days_to_expiry(self) -> int | None:
        if not self.expiry_date:
            return None
        return (self.expiry_date - date.today()).days

    def refresh_status(self) -> None:
        qty = float(self.quantity or 0)
        dte = self.days_to_expiry
        if qty <= 0:
            self.status = "Out of Stock"
        elif dte is not None and dte < 0:
            self.status = "Expired"
        elif dte is not None and dte <= 30:
            self.status = "Expiring Soon"
        elif self.is_low_stock:
            self.status = "Low Stock"
        else:
            self.status = "Available"

    def __repr__(self) -> str:
        return f"<InventoryItem {self.item_code} {self.item_name} qty={self.quantity}>"


class InventoryTransaction(db.Model):
    __tablename__ = "inventory_transactions"

    id = db.Column(db.Integer, primary_key=True)
    inventory_id = db.Column(
        db.Integer, db.ForeignKey("inventory.id"), nullable=False, index=True
    )
    transaction_type = db.Column(db.String(30), nullable=False)  # IN, OUT, ADJUST, EXPIRED
    quantity_change = db.Column(db.Numeric(12, 2), nullable=False)
    balance_after = db.Column(db.Numeric(12, 2), nullable=False)
    reference_note = db.Column(db.String(255))
    performed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    transaction_date = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False, index=True
    )

    item = db.relationship("InventoryItem", back_populates="transactions")
    performed_by = db.relationship("User", foreign_keys=[performed_by_id])

    def __repr__(self) -> str:
        return f"<InventoryTx {self.transaction_type} {self.quantity_change}>"
