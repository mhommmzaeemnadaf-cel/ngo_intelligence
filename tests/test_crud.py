"""CRUD, validation, privacy, and distribution workflow tests."""
from tests.conftest import login_as
from app.models import Donation, Donor, InventoryItem, Beneficiary


def test_donor_and_donation_crud(client, app):
    login_as(client, "admin@ngointelligence.org", "Admin@NGO2026!")

    res = client.post("/donors/add", data={
        "full_name": "Alpha Foundation",
        "donor_type": "Foundation",
        "email": "alpha@foundation.org",
        "city": "Mumbai",
        "preferred_category": "Food",
    }, follow_redirects=True)
    assert res.status_code == 200
    assert b"Alpha Foundation" in res.data

    with app.app_context():
        donor = Donor.query.filter_by(full_name="Alpha Foundation").first()
        assert donor is not None
        donor_id = donor.id

    res2 = client.post("/donations/add", data={
        "donor_id": donor_id,
        "category": "Food",
        "amount": 12000,
        "quantity": 60,
        "unit": "kg",
        "donation_date": "2026-12-10",
        "payment_method": "Bank Transfer",
        "status": "Completed",
        "description": "Winter rice drive",
    }, follow_redirects=True)
    assert res2.status_code == 200
    assert b"Official Contribution Acknowledgement" in res2.data

    with app.app_context():
        d = Donor.query.get(donor_id)
        assert float(d.total_contributed) == 12000.0
        assert d.donation_count == 1


def test_inventory_stock_adjustment_and_distribution(client, app):
    login_as(client, "admin@ngointelligence.org", "Admin@NGO2026!")
    with app.app_context():
        inv = InventoryItem.query.filter_by(item_code="INV-T001").first()
        ben = Beneficiary.query.filter_by(beneficiary_code="BEN-T001").first()
        inv_id, ben_id = inv.id, ben.id

    client.post(f"/inventory/{inv_id}/adjust", data={"transaction_type": "IN", "quantity": 50, "note": "Restock"}, follow_redirects=True)
    with app.app_context():
        assert float(InventoryItem.query.get(inv_id).quantity) == 150.0

    res = client.post("/distributions/add", data={
        "beneficiary_id": ben_id,
        "inventory_id": inv_id,
        "quantity_distributed": 25,
        "notes": "Test dispatch",
    }, follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        assert float(InventoryItem.query.get(inv_id).quantity) == 125.0


def test_beneficiary_anonymization_enabled_by_default(client):
    login_as(client, "admin@ngointelligence.org", "Admin@NGO2026!")
    res = client.get("/beneficiaries/")
    assert res.status_code == 200
    assert b"HH-ANON-T001" in res.data
    assert b"Real Private Name" not in res.data
