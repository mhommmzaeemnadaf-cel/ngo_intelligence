"""Beneficiary management routes with privacy-preserving anonymization."""
from __future__ import annotations

from datetime import date
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from app.extensions import db
from app.models import Beneficiary, BeneficiaryRequest, INVENTORY_CATEGORIES
from app.routes.decorators import permission_required
from app.services.audit_service import log_action

beneficiaries_bp = Blueprint("beneficiaries", __name__, url_prefix="/beneficiaries")


def _next_ben_codes() -> tuple[str, str]:
    n = Beneficiary.query.count() + 1
    code = f"BEN-{n:04d}"
    while Beneficiary.query.filter_by(beneficiary_code=code).first():
        n += 1
        code = f"BEN-{n:04d}"
    return code, f"HH-ANON-{n:04d}"


def _is_anonymized() -> bool:
    if "anonymize_beneficiaries" in session:
        return bool(session["anonymize_beneficiaries"])
    return bool(current_app.config.get("ANONYMIZE_BENEFICIARIES_BY_DEFAULT", True))


@beneficiaries_bp.route("/")
@permission_required("beneficiaries")
def list_beneficiaries():
    q = request.args.get("q", "").strip()
    urgency = request.args.get("urgency", "").strip()
    need = request.args.get("need", "").strip()

    query = Beneficiary.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Beneficiary.anonymized_id.ilike(like))
            | (Beneficiary.location.ilike(like))
            | (Beneficiary.beneficiary_code.ilike(like))
        )
    if urgency:
        query = query.filter(Beneficiary.urgency_level == urgency)
    if need:
        query = query.filter(Beneficiary.primary_need == need)

    beneficiaries = query.order_by(Beneficiary.urgency_score.desc(), Beneficiary.id.desc()).all()
    anonymize = _is_anonymized()
    return render_template(
        "beneficiaries/list.html",
        beneficiaries=beneficiaries,
        anonymize=anonymize,
        categories=INVENTORY_CATEGORIES,
        filters={"q": q, "urgency": urgency, "need": need},
    )


@beneficiaries_bp.route("/add", methods=["GET", "POST"])
@permission_required("beneficiaries")
def add_beneficiary():
    if request.method == "POST":
        code, anon_id = _next_ben_codes()
        ben = Beneficiary(
            beneficiary_code=code,
            display_name=request.form.get("display_name", f"Household {code}").strip(),
            anonymized_id=anon_id,
            location=request.form.get("location", "").strip(),
            family_size=max(1, int(request.form.get("family_size", 1))),
            primary_need=request.form.get("primary_need", "Food"),
            requirements_detail=request.form.get("requirements_detail", "").strip(),
            urgency_level=request.form.get("urgency_level", "Medium"),
            current_status=request.form.get("current_status", "Active"),
            registered_date=date.today(),
        )
        ben.sync_urgency_score()
        db.session.add(ben)
        db.session.commit()
        log_action("CREATE", "Beneficiary", ben.id, f"Registered {ben.anonymized_id}")
        flash(f"Beneficiary registered under privacy ID {ben.anonymized_id}.", "success")
        return redirect(url_for("beneficiaries.detail", ben_id=ben.id))
    return render_template("beneficiaries/form.html", beneficiary=None, categories=INVENTORY_CATEGORIES)


@beneficiaries_bp.route("/<int:ben_id>/edit", methods=["GET", "POST"])
@permission_required("beneficiaries")
def edit_beneficiary(ben_id: int):
    ben = db.session.get(Beneficiary, ben_id)
    if not ben:
        flash("Beneficiary not found.", "warning")
        return redirect(url_for("beneficiaries.list_beneficiaries"))
    if request.method == "POST":
        ben.display_name = request.form.get("display_name", ben.display_name).strip()
        ben.location = request.form.get("location", ben.location).strip()
        ben.family_size = max(1, int(request.form.get("family_size", ben.family_size)))
        ben.primary_need = request.form.get("primary_need", ben.primary_need)
        ben.requirements_detail = request.form.get("requirements_detail", "").strip()
        ben.urgency_level = request.form.get("urgency_level", ben.urgency_level)
        ben.current_status = request.form.get("current_status", ben.current_status)
        ben.sync_urgency_score()
        db.session.commit()
        log_action("UPDATE", "Beneficiary", ben.id, f"Updated {ben.anonymized_id}")
        flash("Beneficiary record updated.", "success")
        return redirect(url_for("beneficiaries.detail", ben_id=ben.id))
    return render_template("beneficiaries/form.html", beneficiary=ben, categories=INVENTORY_CATEGORIES)


@beneficiaries_bp.route("/<int:ben_id>")
@permission_required("beneficiaries")
def detail(ben_id: int):
    ben = db.session.get(Beneficiary, ben_id)
    if not ben:
        flash("Beneficiary not found.", "warning")
        return redirect(url_for("beneficiaries.list_beneficiaries"))
    requests_list = ben.requests.order_by(BeneficiaryRequest.requested_date.desc()).all()
    history = ben.distributions.order_by(db.text("distribution_date desc")).all()
    return render_template(
        "beneficiaries/detail.html",
        beneficiary=ben,
        requests_list=requests_list,
        history=history,
        anonymize=_is_anonymized(),
        categories=INVENTORY_CATEGORIES,
    )


@beneficiaries_bp.route("/<int:ben_id>/requests", methods=["POST"])
@permission_required("beneficiaries")
def add_request(ben_id: int):
    ben = db.session.get(Beneficiary, ben_id)
    if not ben:
        return redirect(url_for("beneficiaries.list_beneficiaries"))
    n = BeneficiaryRequest.query.count() + 1
    code = f"REQ-{date.today().year}-{n:04d}"
    while BeneficiaryRequest.query.filter_by(request_code=code).first():
        n += 1
        code = f"REQ-{date.today().year}-{n:04d}"

    req = BeneficiaryRequest(
        request_code=code,
        beneficiary_id=ben.id,
        category=request.form.get("category", ben.primary_need),
        quantity_requested=max(1.0, float(request.form.get("quantity_requested", 10))),
        unit=request.form.get("unit", "units").strip() or "units",
        urgency_level=request.form.get("urgency_level", ben.urgency_level),
        status="Pending",
        notes=request.form.get("notes", "").strip(),
        requested_date=date.today(),
    )
    db.session.add(req)
    db.session.commit()
    log_action("CREATE_REQUEST", "BeneficiaryRequest", req.id, f"{code} for {ben.anonymized_id}")
    flash(f"Assistance request {code} submitted.", "success")
    return redirect(url_for("beneficiaries.detail", ben_id=ben.id))
