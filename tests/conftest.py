"""Shared Pytest fixtures for NGO Intelligence."""
from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.extensions import db
from app.models import (
    Beneficiary,
    BeneficiaryRequest,
    Donation,
    Donor,
    Feedback,
    InventoryItem,
    Role,
    User,
    Volunteer,
)
from app.services.seed_service import seed_roles_and_users


@pytest.fixture()
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        seed_roles_and_users()

        # Minimal realistic fixtures
        d1 = Donor(donor_code="DNR-T001", full_name="Test Donor", donor_type="Individual", city="Bengaluru", joined_date=date(2024, 1, 1))
        db.session.add(d1)
        db.session.flush()
        db.session.add(Donation(receipt_number="RCPT-T001", donor_id=d1.id, category="Money", amount=5000, quantity=5000, unit="INR", donation_date=date.today(), payment_method="UPI", status="Completed"))
        d1.recalculate_stats()

        inv = InventoryItem(item_code="INV-T001", item_name="Test Rice", category="Food", quantity=100, unit="kg", minimum_stock=25, date_received=date.today(), avg_daily_consumption=4.0)
        inv.refresh_status()
        db.session.add(inv)

        ben = Beneficiary(beneficiary_code="BEN-T001", display_name="Real Private Name", anonymized_id="HH-ANON-T001", location="Ward 1", family_size=4, primary_need="Food", urgency_level="High", urgency_score=3, registered_date=date.today())
        db.session.add(ben)
        db.session.flush()
        db.session.add(BeneficiaryRequest(request_code="REQ-T001", beneficiary_id=ben.id, category="Food", quantity_requested=20, unit="kg", urgency_level="High", status="Pending", requested_date=date.today()))

        db.session.add(Volunteer(volunteer_code="VOL-T001", full_name="Test Volunteer", city="Pune", skills="Logistics", availability="Weekends", status="Active", total_hours=12, attendance_rate=95, joined_date=date.today()))
        db.session.add(Feedback(source_type="Donor", source_reference="DNR-ANON-1", category="Transparency", message="Excellent and transparent donation process!", submitted_date=date.today(), is_anonymized=True))
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def login_as(client, email: str, password: str):
    return client.post("/login", data={"email": email, "password": password}, follow_redirects=True)
