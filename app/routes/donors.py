"""Donor management routes (CRUD, profile, history, analytics)."""
from __future__ import annotations

from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy import func

from app.extensions import db
from app.models import DONATION_CATEGORIES, Donation, Donor
from app.routes.decorators import permission_required
from app.services.audit_service import log_action

donors_bp = Blueprint("donors", __name__, url_prefix="/donors")


def _next_donor_code() -> str:
    n = Donor.query.count() + 1
    code = f"DNR-{n:04d}"
    while Donor.query.filter_by(donor_code=code).first():
        n += 1
        code = f"DNR-{n:04d}"
    return code


@donors_bp.route("/")
@permission_required("donors")
def list_donors():
    q = request.args.get("q", "").strip()
    segment = request.args.get("segment", "").strip()
    dtype = request.args.get("donor_type", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Donor.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Donor.full_name.ilike(like)) | (Donor.donor_code.ilike(like)) | (Donor.city.ilike(like)) | (Donor.email.ilike(like))
        )
    if segment:
        query = query.filter(Donor.segment_label == segment)
    if dtype:
        query = query.filter(Donor.donor_type == dtype)

    pagination = query.order_by(Donor.total_contributed.desc()).paginate(page=page, per_page=18, error_out=False)

    seg_stats = db.session.query(Donor.segment_label, func.count(Donor.id)).group_by(Donor.segment_label).all()
    type_stats = db.session.query(Donor.donor_type, func.sum(Donor.total_contributed)).group_by(Donor.donor_type).all()

    return render_template(
        "donors/list.html",
        donors=pagination.items,
        pagination=pagination,
        filters={"q": q, "segment": segment, "donor_type": dtype},
        seg_chart={"labels": [s[0] or "Unassigned" for s in seg_stats], "values": [s[1] for s in seg_stats]},
        type_chart={"labels": [t[0] for t in type_stats], "values": [round(float(t[1] or 0), 2) for t in type_stats]},
    )


@donors_bp.route("/add", methods=["GET", "POST"])
@permission_required("donors")
def add_donor():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        if not full_name:
            flash("Donor name is required.", "danger")
            return redirect(url_for("donors.add_donor"))
        email = request.form.get("email", "").strip().lower() or None
        if email and Donor.query.filter_by(email=email).first():
            flash("A donor with this email already exists.", "warning")
            return redirect(url_for("donors.add_donor"))

        donor = Donor(
            donor_code=_next_donor_code(),
            full_name=full_name,
            donor_type=request.form.get("donor_type", "Individual"),
            email=email,
            phone=request.form.get("phone", "").strip(),
            city=request.form.get("city", "").strip(),
            preferred_category=request.form.get("preferred_category", "Money"),
            joined_date=date.today(),
            notes=request.form.get("notes", "").strip(),
        )
        db.session.add(donor)
        db.session.commit()
        log_action("CREATE", "Donor", donor.id, f"Registered donor {donor.donor_code} ({donor.full_name})")
        flash(f"Donor {donor.full_name} registered.", "success")
        return redirect(url_for("donors.detail", donor_id=donor.id))

    return render_template("donors/form.html", donor=None, categories=DONATION_CATEGORIES)


@donors_bp.route("/<int:donor_id>/edit", methods=["GET", "POST"])
@permission_required("donors")
def edit_donor(donor_id: int):
    donor = db.session.get(Donor, donor_id)
    if not donor:
        flash("Donor not found.", "warning")
        return redirect(url_for("donors.list_donors"))
    if request.method == "POST":
        donor.full_name = request.form.get("full_name", donor.full_name).strip()
        donor.donor_type = request.form.get("donor_type", donor.donor_type)
        donor.email = request.form.get("email", "").strip().lower() or None
        donor.phone = request.form.get("phone", "").strip()
        donor.city = request.form.get("city", "").strip()
        donor.preferred_category = request.form.get("preferred_category", donor.preferred_category)
        donor.notes = request.form.get("notes", "").strip()
        db.session.commit()
        log_action("UPDATE", "Donor", donor.id, f"Updated donor {donor.donor_code}")
        flash("Donor profile updated.", "success")
        return redirect(url_for("donors.detail", donor_id=donor.id))
    return render_template("donors/form.html", donor=donor, categories=DONATION_CATEGORIES)


@donors_bp.route("/<int:donor_id>")
@permission_required("donors")
def detail(donor_id: int):
    donor = db.session.get(Donor, donor_id)
    if not donor:
        flash("Donor not found.", "warning")
        return redirect(url_for("donors.list_donors"))
    history = donor.donations.order_by(Donation.donation_date.desc()).all()
    avg_contrib = (float(donor.total_contributed or 0) / donor.donation_count) if donor.donation_count else 0.0
    return render_template("donors/detail.html", donor=donor, history=history, avg_contrib=avg_contrib)
