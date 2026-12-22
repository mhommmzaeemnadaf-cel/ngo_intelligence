"""Idempotent database seeding service from reproducible synthetic CSV datasets."""
from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from app.extensions import db
from app.models import (
    Beneficiary,
    BeneficiaryRequest,
    Distribution,
    Donation,
    Donor,
    Feedback,
    InventoryItem,
    InventoryTransaction,
    ROLE_PERMISSIONS,
    Role,
    User,
    Volunteer,
    VolunteerTask,
)

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATASETS_DIR = BASE_DIR / "datasets"


def seed_roles_and_users() -> None:
    role_defs = [
        ("Super Admin", "Full platform, user management, security and AI control"),
        ("NGO Administrator", "Operations, approvals, reporting, and AI analytics"),
        ("Staff Member", "Day-to-day donations, inventory, beneficiary and distribution entry"),
        ("Volunteer", "View assigned tasks, inventory availability, and notifications"),
    ]
    roles = {}
    for name, desc in role_defs:
        r = Role.query.filter_by(name=name).first()
        if not r:
            r = Role(name=name, description=desc, permissions_json=json.dumps(ROLE_PERMISSIONS[name]))
            db.session.add(r)
            db.session.flush()
        roles[name] = r

    demo_users = [
        ("Super Admin", "Aarav Admin", os.getenv("DEMO_SUPERADMIN_EMAIL", "admin@ngointelligence.org"), os.getenv("DEMO_SUPERADMIN_PASSWORD", "Admin@NGO2026!"), "Executive"),
        ("NGO Administrator", "Meera Nair", os.getenv("DEMO_NGOADMIN_EMAIL", "manager@ngointelligence.org"), os.getenv("DEMO_NGOADMIN_PASSWORD", "Manager@NGO2026!"), "Operations"),
        ("Staff Member", "Rohan Kulkarni", os.getenv("DEMO_STAFF_EMAIL", "staff@ngointelligence.org"), os.getenv("DEMO_STAFF_PASSWORD", "Staff@NGO2026!"), "Field Ops"),
        ("Volunteer", "Ananya Rao", os.getenv("DEMO_VOLUNTEER_EMAIL", "volunteer@ngointelligence.org"), os.getenv("DEMO_VOLUNTEER_PASSWORD", "Volunteer@NGO2026!"), "Community"),
    ]
    for role_name, full_name, email, pwd, dept in demo_users:
        if not User.query.filter_by(email=email).first():
            u = User(role_id=roles[role_name].id, full_name=full_name, email=email, department=dept, is_active=True)
            u.set_password(pwd)
            db.session.add(u)
    db.session.commit()


def seed_from_csvs() -> dict[str, int]:
    from scripts.generate_datasets import generate_all

    if not (DATASETS_DIR / "donations.csv").exists():
        generate_all(42)

    seed_roles_and_users()
    counts: dict[str, int] = {}

    if Donor.query.count() == 0:
        df = pd.read_csv(DATASETS_DIR / "donors.csv")
        for _, r in df.iterrows():
            last_dt = pd.to_datetime(r.get("last_donation_date"), errors="coerce")
            db.session.add(Donor(
                donor_code=str(r["donor_code"]),
                full_name=str(r["full_name"]),
                donor_type=str(r["donor_type"]),
                email=str(r["email"]) if pd.notna(r.get("email")) else None,
                phone=str(r.get("phone", "")),
                city=str(r.get("city", "")),
                preferred_category=str(r.get("preferred_category", "Money")),
                joined_date=pd.to_datetime(r["joined_date"]).date(),
                total_contributed=float(r.get("total_contributed", 0)),
                donation_count=int(r.get("donation_count", 0)),
                last_donation_date=last_dt.date() if pd.notna(last_dt) else None,
            ))
        db.session.commit()
    counts["donors"] = Donor.query.count()

    if Donation.query.count() == 0:
        donor_map = {d.donor_code: d.id for d in Donor.query.all()}
        admin = User.query.filter_by(email=os.getenv("DEMO_SUPERADMIN_EMAIL", "admin@ngointelligence.org")).first()
        df = pd.read_csv(DATASETS_DIR / "donations.csv")
        for _, r in df.iterrows():
            did = donor_map.get(str(r["donor_code"]))
            if not did:
                continue
            db.session.add(Donation(
                receipt_number=str(r["receipt_number"]),
                donor_id=did,
                category=str(r["category"]),
                amount=float(r["amount"]),
                quantity=float(r["quantity"]),
                unit=str(r.get("unit", "INR")),
                donation_date=pd.to_datetime(r["donation_date"]).date(),
                payment_method=str(r.get("payment_method", "Bank Transfer")),
                status=str(r.get("status", "Completed")),
                description=str(r.get("description", "")),
                recorded_by_id=admin.id if admin else None,
            ))
        db.session.commit()
    counts["donations"] = Donation.query.count()

    if InventoryItem.query.count() == 0:
        df = pd.read_csv(DATASETS_DIR / "inventory.csv")
        for _, r in df.iterrows():
            exp = pd.to_datetime(r.get("expiry_date"), errors="coerce")
            item = InventoryItem(
                item_code=str(r["item_code"]),
                item_name=str(r["item_name"]),
                category=str(r["category"]),
                quantity=float(r["quantity"]),
                unit=str(r["unit"]),
                expiry_date=exp.date() if pd.notna(exp) else None,
                storage_location=str(r.get("storage_location", "Main Warehouse")),
                minimum_stock=float(r.get("minimum_stock", 10)),
                date_received=pd.to_datetime(r["date_received"]).date(),
                avg_daily_consumption=float(r.get("avg_daily_consumption", 1.0)),
            )
            item.refresh_status()
            db.session.add(item)
            db.session.flush()
            db.session.add(InventoryTransaction(
                inventory_id=item.id,
                transaction_type="IN",
                quantity_change=item.quantity,
                balance_after=item.quantity,
                reference_note="Initial synthetic stock seed",
            ))
        db.session.commit()
    counts["inventory"] = InventoryItem.query.count()

    if Volunteer.query.count() == 0:
        df = pd.read_csv(DATASETS_DIR / "volunteers.csv")
        today = date.today()
        for _, r in df.iterrows():
            vol = Volunteer(
                volunteer_code=str(r["volunteer_code"]),
                full_name=str(r["full_name"]),
                email=str(r["email"]) if pd.notna(r.get("email")) else None,
                phone=str(r.get("phone", "")),
                city=str(r.get("city", "")),
                skills=str(r.get("skills", "")),
                availability=str(r.get("availability", "Weekends")),
                status=str(r.get("status", "Active")),
                total_hours=float(r.get("total_hours", 0)),
                attendance_rate=float(r.get("attendance_rate", 90)),
                joined_date=pd.to_datetime(r["joined_date"]).date(),
            )
            db.session.add(vol)
            db.session.flush()
            db.session.add(VolunteerTask(
                volunteer_id=vol.id,
                title="Community Aid Dispatch",
                description="Support local relief kit verification and distribution",
                category="Field Distribution",
                scheduled_date=today - timedelta(days=int(vol.id % 14)),
                hours_logged=6.0,
                attendance_status="Present",
                task_status="Completed",
            ))
        db.session.commit()
    counts["volunteers"] = Volunteer.query.count()

    if Beneficiary.query.count() == 0:
        df = pd.read_csv(DATASETS_DIR / "beneficiaries.csv")
        for _, r in df.iterrows():
            db.session.add(Beneficiary(
                beneficiary_code=str(r["beneficiary_code"]),
                display_name=str(r["display_name"]),
                anonymized_id=str(r["anonymized_id"]),
                location=str(r["location"]),
                family_size=int(r["family_size"]),
                primary_need=str(r["primary_need"]),
                requirements_detail=str(r.get("requirements_detail", "")),
                urgency_level=str(r["urgency_level"]),
                urgency_score=int(r["urgency_score"]),
                assistance_count=int(r.get("assistance_count", 0)),
                current_status=str(r.get("current_status", "Active")),
                registered_date=pd.to_datetime(r["registered_date"]).date(),
            ))
        db.session.commit()
    counts["beneficiaries"] = Beneficiary.query.count()

    if BeneficiaryRequest.query.count() == 0:
        bens = Beneficiary.query.limit(22).all()
        today = date.today()
        for idx, b in enumerate(bens, start=1):
            db.session.add(BeneficiaryRequest(
                request_code=f"REQ-{today.year}-{idx:04d}",
                beneficiary_id=b.id,
                category=b.primary_need,
                quantity_requested=round(max(6.0, b.family_size * (7.5 if b.primary_need == "Food" else 3.5)), 1),
                unit="kg" if b.primary_need == "Food" else "units",
                urgency_level=b.urgency_level,
                status="Pending",
                notes=f"Routine assistance request for {b.anonymized_id}",
                requested_date=today - timedelta(days=idx % 10),
            ))
        db.session.commit()
    counts["beneficiary_requests"] = BeneficiaryRequest.query.count()

    if Distribution.query.count() == 0:
        ben_map = {b.beneficiary_code: b.id for b in Beneficiary.query.all()}
        inv_map = {i.item_code: i.id for i in InventoryItem.query.all()}
        vols = Volunteer.query.all()
        df = pd.read_csv(DATASETS_DIR / "distributions.csv")
        for idx, r in df.iterrows():
            bid = ben_map.get(str(r["beneficiary_code"]))
            iid = inv_map.get(str(r["item_code"]))
            if not bid or not iid:
                continue
            vid = vols[idx % len(vols)].id if vols else None
            db.session.add(Distribution(
                distribution_code=str(r["distribution_code"]),
                beneficiary_id=bid,
                inventory_id=iid,
                volunteer_id=vid,
                category=str(r["category"]),
                quantity_distributed=float(r["quantity_distributed"]),
                unit=str(r.get("unit", "units")),
                distribution_date=pd.to_datetime(r["distribution_date"]).date(),
                status=str(r.get("status", "Completed")),
                allocation_source=str(r.get("allocation_source", "Manual")),
            ))
        db.session.commit()
    counts["distributions"] = Distribution.query.count()

    if Feedback.query.count() == 0:
        df = pd.read_csv(DATASETS_DIR / "feedback.csv")
        for _, r in df.iterrows():
            db.session.add(Feedback(
                source_type=str(r["source_type"]),
                source_reference=str(r.get("source_reference", "ANON")),
                category=str(r.get("category", "General")),
                message=str(r["message"]),
                submitted_date=pd.to_datetime(r["submitted_date"]).date(),
                is_anonymized=True,
            ))
        db.session.commit()
    counts["feedback"] = Feedback.query.count()

    return counts
