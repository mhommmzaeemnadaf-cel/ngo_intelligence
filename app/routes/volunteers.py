"""Volunteer management routes (profiles, skills, tasks, attendance, hours)."""
from __future__ import annotations

from datetime import date, datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.extensions import db
from app.models import Volunteer, VolunteerTask
from app.routes.decorators import permission_required
from app.services.audit_service import log_action

volunteers_bp = Blueprint("volunteers", __name__, url_prefix="/volunteers")


def _next_vol_code() -> str:
    n = Volunteer.query.count() + 1
    code = f"VOL-{n:04d}"
    while Volunteer.query.filter_by(volunteer_code=code).first():
        n += 1
        code = f"VOL-{n:04d}"
    return code


@volunteers_bp.route("/")
@login_required
def list_volunteers():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    query = Volunteer.query
    if q:
        like = f"%{q}%"
        query = query.filter((Volunteer.full_name.ilike(like)) | (Volunteer.skills.ilike(like)) | (Volunteer.city.ilike(like)))
    if status:
        query = query.filter(Volunteer.status == status)
    volunteers = query.order_by(Volunteer.total_hours.desc()).all()
    total_hours = sum(float(v.total_hours or 0) for v in volunteers)
    return render_template("volunteers/list.html", volunteers=volunteers, filters={"q": q, "status": status}, total_hours=total_hours)


@volunteers_bp.route("/add", methods=["GET", "POST"])
@permission_required("volunteers")
def add_volunteer():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        if not full_name:
            flash("Volunteer name is required.", "danger")
            return redirect(url_for("volunteers.add_volunteer"))
        vol = Volunteer(
            volunteer_code=_next_vol_code(),
            full_name=full_name,
            email=request.form.get("email", "").strip().lower() or None,
            phone=request.form.get("phone", "").strip(),
            city=request.form.get("city", "").strip(),
            skills=request.form.get("skills", "").strip(),
            availability=request.form.get("availability", "Weekends"),
            status=request.form.get("status", "Active"),
            joined_date=date.today(),
        )
        db.session.add(vol)
        db.session.commit()
        log_action("CREATE", "Volunteer", vol.id, f"Registered volunteer {vol.full_name}")
        flash(f"Volunteer {vol.full_name} registered.", "success")
        return redirect(url_for("volunteers.detail", vol_id=vol.id))
    return render_template("volunteers/form.html", volunteer=None)


@volunteers_bp.route("/<int:vol_id>/edit", methods=["GET", "POST"])
@permission_required("volunteers")
def edit_volunteer(vol_id: int):
    vol = db.session.get(Volunteer, vol_id)
    if not vol:
        flash("Volunteer not found.", "warning")
        return redirect(url_for("volunteers.list_volunteers"))
    if request.method == "POST":
        vol.full_name = request.form.get("full_name", vol.full_name).strip()
        vol.email = request.form.get("email", "").strip().lower() or None
        vol.phone = request.form.get("phone", "").strip()
        vol.city = request.form.get("city", "").strip()
        vol.skills = request.form.get("skills", "").strip()
        vol.availability = request.form.get("availability", vol.availability)
        vol.status = request.form.get("status", vol.status)
        db.session.commit()
        flash("Volunteer profile updated.", "success")
        return redirect(url_for("volunteers.detail", vol_id=vol.id))
    return render_template("volunteers/form.html", volunteer=vol)


@volunteers_bp.route("/<int:vol_id>")
@login_required
def detail(vol_id: int):
    vol = db.session.get(Volunteer, vol_id)
    if not vol:
        flash("Volunteer not found.", "warning")
        return redirect(url_for("volunteers.list_volunteers"))
    tasks = vol.tasks.order_by(VolunteerTask.scheduled_date.desc()).all()
    return render_template("volunteers/detail.html", volunteer=vol, tasks=tasks, today=date.today().isoformat())


@volunteers_bp.route("/<int:vol_id>/tasks", methods=["POST"])
@permission_required("volunteers")
def add_task(vol_id: int):
    vol = db.session.get(Volunteer, vol_id)
    if not vol:
        return redirect(url_for("volunteers.list_volunteers"))
    try:
        task = VolunteerTask(
            volunteer_id=vol.id,
            title=request.form.get("title", "Field Task").strip(),
            description=request.form.get("description", "").strip(),
            category=request.form.get("category", "Field Distribution"),
            scheduled_date=datetime.strptime(request.form.get("scheduled_date", date.today().isoformat()), "%Y-%m-%d").date(),
            hours_logged=max(0.0, float(request.form.get("hours_logged", 0))),
            attendance_status=request.form.get("attendance_status", "Scheduled"),
            task_status=request.form.get("task_status", "Assigned"),
        )
        db.session.add(task)
        db.session.flush()
        vol.recalculate_metrics()
        db.session.commit()
        log_action("ASSIGN_TASK", "Volunteer", vol.id, f"Assigned task: {task.title}")
        flash("Task & attendance logged.", "success")
    except (ValueError, TypeError) as exc:
        db.session.rollback()
        flash(f"Could not save task: {exc}", "danger")
    return redirect(url_for("volunteers.detail", vol_id=vol.id))
