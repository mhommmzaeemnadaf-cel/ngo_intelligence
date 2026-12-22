"""User Management & Audit Log routes (RBAC restricted)."""
from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.extensions import db
from app.models import AuditLog, Role, User
from app.routes.decorators import roles_required
from app.services.audit_service import log_action

users_bp = Blueprint("users", __name__, url_prefix="/users")


@users_bp.route("/")
@roles_required("Super Admin", "NGO Administrator")
def index():
    users = User.query.order_by(User.created_at.desc()).all()
    roles = Role.query.order_by(Role.id).all()
    audit_logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(30).all()
    return render_template("users/index.html", users=users, roles=roles, audit_logs=audit_logs)


@users_bp.route("/add", methods=["POST"])
@roles_required("Super Admin")
def add_user():
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    role_id = int(request.form.get("role_id", 0))
    if not full_name or not email or len(password) < 8:
        flash("Name, email, and password (min 8 chars) required.", "danger")
        return redirect(url_for("users.index"))
    if User.query.filter_by(email=email).first():
        flash("User with this email already exists.", "warning")
        return redirect(url_for("users.index"))
    user = User(
        full_name=full_name,
        email=email,
        role_id=role_id,
        department=request.form.get("department", "").strip(),
        is_active=True,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    log_action("CREATE_USER", "User", user.id, f"Created user {email}")
    flash(f"User {full_name} created.", "success")
    return redirect(url_for("users.index"))


@users_bp.route("/<int:user_id>/toggle", methods=["POST"])
@roles_required("Super Admin")
def toggle_user(user_id: int):
    user = db.session.get(User, user_id)
    if user:
        user.is_active = not user.is_active
        db.session.commit()
        log_action("TOGGLE_USER", "User", user.id, f"Set is_active={user.is_active}")
        flash(f"Account status updated for {user.email}.", "info")
    return redirect(url_for("users.index"))


@users_bp.route("/<int:user_id>/role", methods=["POST"])
@roles_required("Super Admin")
def change_role(user_id: int):
    user = db.session.get(User, user_id)
    role_id = int(request.form.get("role_id", 0))
    role = db.session.get(Role, role_id)
    if user and role:
        user.role_id = role.id
        db.session.commit()
        log_action("CHANGE_ROLE", "User", user.id, f"Changed role to {role.name}")
        flash(f"Role updated to {role.name} for {user.email}.", "success")
    return redirect(url_for("users.index"))
