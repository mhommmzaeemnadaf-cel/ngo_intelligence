"""Dashboard & analytics aggregation service reading live database records."""
from __future__ import annotations

from datetime import date, timedelta
from sqlalchemy import func

from app.extensions import db
from app.models import (
    Beneficiary,
    Distribution,
    Donation,
    Donor,
    InventoryItem,
    Volunteer,
    VolunteerTask,
)


def _pct_change(current: float, previous: float) -> float:
    if previous <= 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / previous) * 100.0, 1)


def get_dashboard_data() -> dict:
    today = date.today()
    last_30 = today - timedelta(days=30)
    prev_30 = today - timedelta(days=60)

    # KPI 1: Total Donations
    total_donations = float(
        db.session.query(func.coalesce(func.sum(Donation.amount), 0))
        .filter(Donation.status != "Cancelled")
        .scalar()
        or 0
    )
    don_last_30 = float(
        db.session.query(func.coalesce(func.sum(Donation.amount), 0))
        .filter(Donation.status != "Cancelled", Donation.donation_date >= last_30)
        .scalar()
        or 0
    )
    don_prev_30 = float(
        db.session.query(func.coalesce(func.sum(Donation.amount), 0))
        .filter(
            Donation.status != "Cancelled",
            Donation.donation_date >= prev_30,
            Donation.donation_date < last_30,
        )
        .scalar()
        or 0
    )

    # KPI 2: Total Donors
    total_donors = Donor.query.count()
    new_donors_30 = Donor.query.filter(Donor.joined_date >= last_30).count()
    new_donors_prev = Donor.query.filter(Donor.joined_date >= prev_30, Donor.joined_date < last_30).count()

    # KPI 3: Active Volunteers
    active_volunteers = Volunteer.query.filter_by(status="Active").count()
    total_vol_hours = float(db.session.query(func.coalesce(func.sum(Volunteer.total_hours), 0)).scalar() or 0)

    # KPI 4: Total Beneficiaries
    total_beneficiaries = Beneficiary.query.count()
    ben_30 = Beneficiary.query.filter(Beneficiary.registered_date >= last_30).count()
    ben_prev = Beneficiary.query.filter(Beneficiary.registered_date >= prev_30, Beneficiary.registered_date < last_30).count()

    # KPI 5: Available Inventory
    inv_items = InventoryItem.query.all()
    available_inv_units = round(sum(float(i.quantity or 0) for i in inv_items), 1)
    low_stock_count = sum(1 for i in inv_items if i.is_low_stock)
    expiring_soon_count = sum(1 for i in inv_items if i.days_to_expiry is not None and 0 <= i.days_to_expiry <= 30)

    # KPI 6: Resources Distributed
    total_distributed = float(
        db.session.query(func.coalesce(func.sum(Distribution.quantity_distributed), 0)).scalar() or 0
    )
    dist_30 = float(
        db.session.query(func.coalesce(func.sum(Distribution.quantity_distributed), 0))
        .filter(Distribution.distribution_date >= last_30)
        .scalar()
        or 0
    )
    dist_prev = float(
        db.session.query(func.coalesce(func.sum(Distribution.quantity_distributed), 0))
        .filter(Distribution.distribution_date >= prev_30, Distribution.distribution_date < last_30)
        .scalar()
        or 0
    )

    # Chart 1: Monthly Donation Trends (last 12 months)
    donations_all = (
        db.session.query(Donation.donation_date, Donation.amount, Donation.category)
        .filter(Donation.status != "Cancelled")
        .all()
    )
    monthly_map: dict[str, float] = {}
    cat_map: dict[str, float] = {}
    for d_date, amt, cat in donations_all:
        if d_date:
            ym = d_date.strftime("%Y-%m")
            monthly_map[ym] = monthly_map.get(ym, 0.0) + float(amt or 0)
        cat_map[cat] = cat_map.get(cat, 0.0) + float(amt or 0)

    sorted_months = sorted(monthly_map.keys())[-12:]
    donation_trend = {
        "labels": sorted_months,
        "values": [round(monthly_map[m], 2) for m in sorted_months],
    }
    donation_categories = {
        "labels": list(cat_map.keys()),
        "values": [round(v, 2) for v in cat_map.values()],
    }

    # Chart 3: Inventory Consumption (distributions by category)
    dist_rows = db.session.query(
        Distribution.category, func.sum(Distribution.quantity_distributed)
    ).group_by(Distribution.category).all()
    inv_consumption = {
        "labels": [r[0] for r in dist_rows],
        "values": [round(float(r[1] or 0), 1) for r in dist_rows],
    }

    # Chart 4: Beneficiary Growth (cumulative by month, last 12 months)
    ben_dates = [r[0] for r in db.session.query(Beneficiary.registered_date).all() if r[0]]
    ben_month_counts: dict[str, int] = {}
    for bd in ben_dates:
        ym = bd.strftime("%Y-%m")
        ben_month_counts[ym] = ben_month_counts.get(ym, 0) + 1
    running = 0
    ben_cum: dict[str, int] = {}
    for ym in sorted(ben_month_counts.keys()):
        running += ben_month_counts[ym]
        ben_cum[ym] = running
    ben_labels = sorted(ben_cum.keys())[-12:]
    beneficiary_growth = {
        "labels": ben_labels,
        "values": [ben_cum[m] for m in ben_labels],
    }

    # Chart 5: Volunteer Participation by City / Hours
    vol_rows = db.session.query(Volunteer.city, func.sum(Volunteer.total_hours)).group_by(Volunteer.city).all()
    volunteer_participation = {
        "labels": [r[0] or "Other" for r in vol_rows],
        "values": [round(float(r[1] or 0), 1) for r in vol_rows],
    }

    # Recent donations table
    recent_donations = Donation.query.order_by(Donation.donation_date.desc(), Donation.id.desc()).limit(6).all()

    return {
        "kpis": {
            "total_donations": round(total_donations, 2),
            "donations_change": _pct_change(don_last_30, don_prev_30),
            "total_donors": total_donors,
            "donors_change": _pct_change(new_donors_30, new_donors_prev),
            "active_volunteers": active_volunteers,
            "total_vol_hours": round(total_vol_hours, 1),
            "total_beneficiaries": total_beneficiaries,
            "beneficiaries_change": _pct_change(ben_30, ben_prev),
            "available_inventory": available_inv_units,
            "low_stock_count": low_stock_count,
            "expiring_soon_count": expiring_soon_count,
            "resources_distributed": round(total_distributed, 1),
            "distributed_change": _pct_change(dist_30, dist_prev),
        },
        "charts": {
            "donation_trend": donation_trend,
            "donation_categories": donation_categories,
            "inv_consumption": inv_consumption,
            "beneficiary_growth": beneficiary_growth,
            "volunteer_participation": volunteer_participation,
        },
        "recent_donations": recent_donations,
    }
