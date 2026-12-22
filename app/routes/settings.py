"""System Settings routes (DB status, privacy masking toggle, AI maintenance)."""
from __future__ import annotations

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import login_required

from app.models import (
    Beneficiary,
    Distribution,
    Donation,
    Donor,
    Feedback,
    InventoryItem,
    ModelPerformance,
    Volunteer,
)
from app.services.audit_service import log_action

settings_bp = Blueprint("settings", __name__, url_prefix="/settings")


@settings_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "toggle_privacy":
            current_val = session.get(
                "anonymize_beneficiaries",
                current_app.config.get("ANONYMIZE_BENEFICIARIES_BY_DEFAULT", True),
            )
            session["anonymize_beneficiaries"] = not bool(current_val)
            log_action("TOGGLE_PRIVACY", "Settings", None, f"Anonymization={session['anonymize_beneficiaries']}")
            flash(
                f"Beneficiary anonymization is now {'ENABLED' if session['anonymize_beneficiaries'] else 'DISABLED (Authorized View)'}.",
                "info",
            )
        return redirect(url_for("settings.index"))

    db_counts = {
        "Donors": Donor.query.count(),
        "Donations": Donation.query.count(),
        "Inventory Batches": InventoryItem.query.count(),
        "Volunteers": Volunteer.query.count(),
        "Beneficiaries": Beneficiary.query.count(),
        "Distributions": Distribution.query.count(),
        "Feedback Entries": Feedback.query.count(),
        "ML Models Registered": ModelPerformance.query.count(),
    }
    anonymize = session.get(
        "anonymize_beneficiaries",
        current_app.config.get("ANONYMIZE_BENEFICIARIES_BY_DEFAULT", True),
    )
    return render_template(
        "settings/index.html",
        db_backend=current_app.config.get("DB_BACKEND_LABEL", "MySQL"),
        db_counts=db_counts,
        anonymize=anonymize,
        csrf_enabled=current_app.config.get("WTF_CSRF_ENABLED", True),
        random_seed=current_app.config.get("RANDOM_SEED", 42),
    )
