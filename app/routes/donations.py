"""Donation management routes (CRUD, search, filter, receipt, CSV export)."""
from __future__ import annotations

from datetime import date, datetime
from flask import Blueprint, Response, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import (
    DONATION_CATEGORIES,
    DONATION_STATUSES,
    PAYMENT_METHODS,
    Donation,
    Donor,
)
from app.routes.decorators import permission_required
from app.services.audit_service import log_action
from app.services.notification_service import create_event_notification
from app.services.report_service import export_csv_bytes

donations_bp = Blueprint("donations", __name__, url_prefix="/donations")


def _next_receipt() -> str:
    yr = date.today().year
    count = Donation.query.count() + 1
    code = f"RCPT-{yr}-{count:05d}"
    while Donation.query.filter_by(receipt_number=code).first():
        count += 1
        code = f"RCPT-{yr}-{count:05d}"
    return code


@donations_bp.route("/")
@permission_required("donations")
def list_donations():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip()
    anomaly_only = request.args.get("anomaly", "") == "1"
    page = request.args.get("page", 1, type=int)

    query = Donation.query.join(Donor)
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Donation.receipt_number.ilike(like))
            | (Donor.full_name.ilike(like))
            | (Donation.description.ilike(like))
        )
    if category:
        query = query.filter(Donation.category == category)
    if status:
        query = query.filter(Donation.status == status)
    if anomaly_only:
        query = query.filter(Donation.is_anomaly.is_(True))

    pagination = query.order_by(Donation.donation_date.desc(), Donation.id.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    total_filtered = sum(float(d.amount or 0) for d in query.all() if d.status != "Cancelled")

    return render_template(
        "donations/list.html",
        donations=pagination.items,
        pagination=pagination,
        categories=DONATION_CATEGORIES,
        statuses=DONATION_STATUSES,
        filters={"q": q, "category": category, "status": status, "anomaly": anomaly_only},
        total_filtered=total_filtered,
    )


@donations_bp.route("/add", methods=["GET", "POST"])
@permission_required("donations")
def add_donation():
    donors = Donor.query.order_by(Donor.full_name).all()
    if request.method == "POST":
        try:
            donor_id = int(request.form.get("donor_id", 0))
            donor = db.session.get(Donor, donor_id)
            if not donor:
                flash("Please select a valid donor.", "danger")
                return redirect(url_for("donations.add_donation"))
            amount = max(0.0, float(request.form.get("amount", 0)))
            quantity = max(0.0, float(request.form.get("quantity", amount)))
            category = request.form.get("category", "Money")
            tx_date = datetime.strptime(request.form.get("donation_date", date.today().isoformat()), "%Y-%m-%d").date()

            donation = Donation(
                receipt_number=_next_receipt(),
                donor_id=donor.id,
                category=category,
                amount=amount,
                quantity=quantity,
                unit=request.form.get("unit", "INR" if category == "Money" else "units").strip() or "INR",
                donation_date=tx_date,
                payment_method=request.form.get("payment_method", "Bank Transfer"),
                status=request.form.get("status", "Completed"),
                description=request.form.get("description", "").strip(),
                recorded_by_id=current_user.id,
            )
            db.session.add(donation)
            db.session.flush()
            donor.recalculate_stats()
            db.session.commit()

            log_action("CREATE", "Donation", donation.id, f"Recorded {donation.receipt_number} ₹{amount:,.2f} from {donor.full_name}")
            create_event_notification(
                title=f"New Donation: {donation.receipt_number}",
                message=f"₹{amount:,.0f} ({category}) recorded from {donor.full_name}.",
                category="Donations",
                severity="success",
                link_url=f"/donations/{donation.id}/receipt",
            )
            flash(f"Donation {donation.receipt_number} saved successfully.", "success")
            return redirect(url_for("donations.receipt", donation_id=donation.id))
        except (ValueError, TypeError) as exc:
            db.session.rollback()
            flash(f"Invalid donation input: {exc}", "danger")

    return render_template(
        "donations/form.html",
        donation=None,
        donors=donors,
        categories=DONATION_CATEGORIES,
        methods=PAYMENT_METHODS,
        statuses=DONATION_STATUSES,
        today=date.today().isoformat(),
    )


@donations_bp.route("/<int:donation_id>/edit", methods=["GET", "POST"])
@permission_required("donations")
def edit_donation(donation_id: int):
    donation = db.session.get(Donation, donation_id)
    if not donation:
        flash("Donation not found.", "warning")
        return redirect(url_for("donations.list_donations"))
    donors = Donor.query.order_by(Donor.full_name).all()

    if request.method == "POST":
        try:
            old_donor = donation.donor
            donation.donor_id = int(request.form.get("donor_id", donation.donor_id))
            donation.category = request.form.get("category", donation.category)
            donation.amount = max(0.0, float(request.form.get("amount", donation.amount)))
            donation.quantity = max(0.0, float(request.form.get("quantity", donation.quantity)))
            donation.unit = request.form.get("unit", donation.unit).strip() or "INR"
            donation.donation_date = datetime.strptime(request.form.get("donation_date"), "%Y-%m-%d").date()
            donation.payment_method = request.form.get("payment_method", donation.payment_method)
            donation.status = request.form.get("status", donation.status)
            donation.description = request.form.get("description", "").strip()
            db.session.flush()
            if old_donor:
                old_donor.recalculate_stats()
            if donation.donor and donation.donor != old_donor:
                donation.donor.recalculate_stats()
            db.session.commit()
            log_action("UPDATE", "Donation", donation.id, f"Updated {donation.receipt_number}")
            flash("Donation updated.", "success")
            return redirect(url_for("donations.list_donations"))
        except (ValueError, TypeError) as exc:
            db.session.rollback()
            flash(f"Update failed: {exc}", "danger")

    return render_template(
        "donations/form.html",
        donation=donation,
        donors=donors,
        categories=DONATION_CATEGORIES,
        methods=PAYMENT_METHODS,
        statuses=DONATION_STATUSES,
        today=date.today().isoformat(),
    )


@donations_bp.route("/<int:donation_id>/delete", methods=["POST"])
@permission_required("delete_records")
def delete_donation(donation_id: int):
    donation = db.session.get(Donation, donation_id)
    if donation:
        rcpt = donation.receipt_number
        donor = donation.donor
        db.session.delete(donation)
        db.session.flush()
        if donor:
            donor.recalculate_stats()
        db.session.commit()
        log_action("DELETE", "Donation", donation_id, f"Deleted {rcpt}")
        flash(f"Donation {rcpt} deleted.", "info")
    return redirect(url_for("donations.list_donations"))


@donations_bp.route("/<int:donation_id>/receipt")
@login_required
def receipt(donation_id: int):
    donation = db.session.get(Donation, donation_id)
    if not donation:
        flash("Receipt not found.", "warning")
        return redirect(url_for("donations.list_donations"))
    return render_template("donations/receipt.html", donation=donation)


@donations_bp.route("/export")
@permission_required("donations")
def export_csv():
    rows = Donation.query.order_by(Donation.donation_date.desc()).all()
    headers = ["Receipt", "Date", "Donor", "Category", "Amount", "Quantity", "Unit", "Method", "Status", "Anomaly Flag"]
    data = [
        [d.receipt_number, d.donation_date.isoformat(), d.donor.full_name if d.donor else "", d.category, float(d.amount), float(d.quantity), d.unit, d.payment_method, d.status, "Review" if d.is_anomaly else "No"]
        for d in rows
    ]
    return Response(
        export_csv_bytes(headers, data),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=ngo_donations_export.csv"},
    )
