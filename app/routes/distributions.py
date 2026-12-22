"""Resource distribution routes integrated with Smart Resource Allocation LP."""
from __future__ import annotations

from datetime import date
from flask import Blueprint, Response, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import (
    Beneficiary,
    BeneficiaryRequest,
    Distribution,
    INVENTORY_CATEGORIES,
    InventoryItem,
    InventoryTransaction,
    Volunteer,
)
from app.routes.decorators import permission_required
from app.services.audit_service import log_action
from app.services.report_service import export_csv_bytes

distributions_bp = Blueprint("distributions", __name__, url_prefix="/distributions")


def _next_dist_code() -> str:
    n = Distribution.query.count() + 1
    code = f"DST-{date.today().year}-{n:05d}"
    while Distribution.query.filter_by(distribution_code=code).first():
        n += 1
        code = f"DST-{date.today().year}-{n:05d}"
    return code


@distributions_bp.route("/")
@login_required
def list_distributions():
    category = request.args.get("category", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Distribution.query
    if category:
        query = query.filter(Distribution.category == category)
    pagination = query.order_by(Distribution.distribution_date.desc(), Distribution.id.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    pending_requests = BeneficiaryRequest.query.filter_by(status="Pending").order_by(
        BeneficiaryRequest.requested_date.asc()
    ).all()
    available_items = InventoryItem.query.filter(InventoryItem.quantity > 0).order_by(InventoryItem.category).all()
    return render_template(
        "distributions/list.html",
        distributions=pagination.items,
        pagination=pagination,
        pending_requests=pending_requests,
        available_items=available_items,
        categories=INVENTORY_CATEGORIES,
        selected_category=category,
    )


@distributions_bp.route("/add", methods=["GET", "POST"])
@permission_required("distributions")
def add_distribution():
    beneficiaries = Beneficiary.query.order_by(Beneficiary.urgency_score.desc()).all()
    items = InventoryItem.query.filter(InventoryItem.quantity > 0).order_by(InventoryItem.category, InventoryItem.item_name).all()
    volunteers = Volunteer.query.filter_by(status="Active").order_by(Volunteer.full_name).all()
    pending_requests = BeneficiaryRequest.query.filter_by(status="Pending").all()

    if request.method == "POST":
        try:
            ben = db.session.get(Beneficiary, int(request.form.get("beneficiary_id", 0)))
            item = db.session.get(InventoryItem, int(request.form.get("inventory_id", 0)))
            qty = max(0.1, float(request.form.get("quantity_distributed", 0)))
            req_id = request.form.get("request_id")
            vol_id = request.form.get("volunteer_id")

            if not ben or not item:
                flash("Select both a valid beneficiary and inventory item.", "danger")
                return redirect(url_for("distributions.add_distribution"))
            if float(item.quantity or 0) < qty:
                flash(f"Insufficient stock for {item.item_name} (available: {float(item.quantity):.1f} {item.unit}).", "danger")
                return redirect(url_for("distributions.add_distribution"))

            dist = Distribution(
                distribution_code=_next_dist_code(),
                beneficiary_id=ben.id,
                inventory_id=item.id,
                request_id=int(req_id) if req_id else None,
                volunteer_id=int(vol_id) if vol_id else None,
                category=item.category,
                quantity_distributed=qty,
                unit=item.unit,
                distribution_date=date.today(),
                status="Completed",
                allocation_source=request.form.get("allocation_source", "Manual"),
                approved_by_id=current_user.id,
                notes=request.form.get("notes", "").strip(),
            )
            item.quantity = float(item.quantity or 0) - qty
            item.refresh_status()
            ben.assistance_count = int(ben.assistance_count or 0) + 1

            db.session.add(dist)
            db.session.add(InventoryTransaction(
                inventory_id=item.id,
                transaction_type="OUT",
                quantity_change=-qty,
                balance_after=item.quantity,
                reference_note=f"Distribution {dist.distribution_code} to {ben.anonymized_id}",
                performed_by_id=current_user.id,
            ))
            if req_id:
                req = db.session.get(BeneficiaryRequest, int(req_id))
                if req:
                    req.status = "Fulfilled"
                    req.resolved_date = date.today()
            db.session.commit()
            log_action("DISTRIBUTE", "Distribution", dist.id, f"{qty} {item.unit} of {item.item_name} -> {ben.anonymized_id}")
            flash(f"Distribution {dist.distribution_code} recorded and inventory deducted.", "success")
            return redirect(url_for("distributions.list_distributions"))
        except (ValueError, TypeError) as exc:
            db.session.rollback()
            flash(f"Distribution error: {exc}", "danger")

    return render_template(
        "distributions/form.html",
        beneficiaries=beneficiaries,
        items=items,
        volunteers=volunteers,
        pending_requests=pending_requests,
    )


@distributions_bp.route("/approve-ai", methods=["POST"])
@permission_required("distributions")
def approve_ai_allocation():
    """Commit an administrator-approved LP optimization proposal row."""
    try:
        req_id = request.form.get("request_id")
        category = request.form.get("category", "Food")
        qty = float(request.form.get("quantity_allocated", 0))
        if not req_id or qty <= 0:
            flash("Simulation rows cannot be committed directly. Add a pending DB request first.", "info")
            return redirect(url_for("ai.resource_optimization_page", category=category))

        req = db.session.get(BeneficiaryRequest, int(req_id))
        if not req or req.status != "Pending":
            flash("Request is no longer pending.", "warning")
            return redirect(url_for("ai.resource_optimization_page", category=category))

        item = (
            InventoryItem.query.filter(InventoryItem.category == category, InventoryItem.quantity > 0)
            .order_by(InventoryItem.expiry_date.asc().nullslast())
            .first()
        )
        if not item:
            flash(f"No available stock in category '{category}'.", "danger")
            return redirect(url_for("ai.resource_optimization_page", category=category))

        actual_qty = min(qty, float(item.quantity or 0))
        dist = Distribution(
            distribution_code=_next_dist_code(),
            beneficiary_id=req.beneficiary_id,
            inventory_id=item.id,
            request_id=req.id,
            category=category,
            quantity_distributed=actual_qty,
            unit=item.unit,
            distribution_date=date.today(),
            status="Completed",
            allocation_source="AI Optimized (Approved)",
            approved_by_id=current_user.id,
            notes=f"Approved from SciPy LP allocation for {req.request_code}",
        )
        item.quantity = float(item.quantity or 0) - actual_qty
        item.refresh_status()
        req.status = "Fulfilled"
        req.resolved_date = date.today()
        if req.beneficiary:
            req.beneficiary.assistance_count = int(req.beneficiary.assistance_count or 0) + 1
        db.session.add(dist)
        db.session.add(InventoryTransaction(
            inventory_id=item.id,
            transaction_type="OUT",
            quantity_change=-actual_qty,
            balance_after=item.quantity,
            reference_note=f"AI LP Approved {dist.distribution_code}",
            performed_by_id=current_user.id,
        ))
        db.session.commit()
        log_action("AI_APPROVE_ALLOC", "Distribution", dist.id, f"Approved {actual_qty} {item.unit} for {req.request_code}")
        flash(f"Approved allocation {dist.distribution_code} ({actual_qty:.1f} {item.unit}) for {req.request_code}.", "success")
    except Exception as exc:
        db.session.rollback()
        flash(f"Approval failed: {exc}", "danger")
    return redirect(url_for("ai.resource_optimization_page", category=request.form.get("category", "Food")))


@distributions_bp.route("/export")
@login_required
def export_csv():
    rows = Distribution.query.order_by(Distribution.distribution_date.desc()).all()
    headers = ["Code", "Date", "Beneficiary (Anon)", "Item", "Category", "Qty", "Unit", "Source", "Status"]
    data = [
        [d.distribution_code, d.distribution_date.isoformat(), d.beneficiary.anonymized_id if d.beneficiary else "", d.inventory_item.item_name if d.inventory_item else "", d.category, float(d.quantity_distributed), d.unit, d.allocation_source, d.status]
        for d in rows
    ]
    return Response(
        export_csv_bytes(headers, data),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=ngo_distributions_export.csv"},
    )
