"""Main dashboard and global search routes."""
from __future__ import annotations

from datetime import date
from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required

from app.models import Beneficiary, Donation, Donor, InventoryItem, Volunteer
from app.services.ai_service import get_dashboard_ai_insights
from app.services.analytics_service import get_dashboard_data

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
@dashboard_bp.route("/dashboard")
@login_required
def index():
    data = get_dashboard_data()
    ai_insights = get_dashboard_ai_insights()
    return render_template(
        "dashboard/index.html",
        kpis=data["kpis"],
        charts=data["charts"],
        recent_donations=data["recent_donations"],
        ai_insights=ai_insights,
        today_str=date.today().strftime("%A, %d %B %Y"),
    )


@dashboard_bp.route("/api/dashboard-stats")
@login_required
def api_stats():
    data = get_dashboard_data()
    return jsonify({"kpis": data["kpis"], "charts": data["charts"]})


@dashboard_bp.route("/global-search")
@login_required
def global_search():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"results": []})
    like = f"%{q}%"
    results = []
    for d in Donor.query.filter((Donor.full_name.ilike(like)) | (Donor.donor_code.ilike(like))).limit(4):
        results.append({"type": "Donor", "label": f"{d.full_name} ({d.donor_code})", "url": f"/donors/{d.id}"})
    for don in Donation.query.filter((Donation.receipt_number.ilike(like)) | (Donation.category.ilike(like))).limit(4):
        results.append({"type": "Donation", "label": f"{don.receipt_number} — ₹{float(don.amount):,.0f}", "url": f"/donations/{don.id}/receipt"})
    for inv in InventoryItem.query.filter((InventoryItem.item_name.ilike(like)) | (InventoryItem.item_code.ilike(like))).limit(4):
        results.append({"type": "Inventory", "label": f"{inv.item_name} ({float(inv.quantity):.0f} {inv.unit})", "url": f"/inventory/{inv.id}"})
    for vol in Volunteer.query.filter(Volunteer.full_name.ilike(like)).limit(3):
        results.append({"type": "Volunteer", "label": f"{vol.full_name} ({vol.city or ''})", "url": f"/volunteers/{vol.id}"})
    for ben in Beneficiary.query.filter((Beneficiary.anonymized_id.ilike(like)) | (Beneficiary.location.ilike(like))).limit(3):
        results.append({"type": "Beneficiary", "label": f"{ben.anonymized_id} ({ben.location})", "url": f"/beneficiaries/{ben.id}"})
    return jsonify({"results": results})
