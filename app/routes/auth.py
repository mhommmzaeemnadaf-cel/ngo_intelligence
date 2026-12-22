"""Authentication routes: login, register, logout, profile, change password."""
from __future__ import annotations

from datetime import datetime
from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db
from app.models import Role, User
from app.services.audit_service import log_action

auth_bp = Blueprint("auth", __name__)


def _is_safe_redirect(target: str | None) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("auth/login.html"), 401
        if not user.is_active:
            flash("Your account has been deactivated. Contact an administrator.", "warning")
            return render_template("auth/login.html"), 403

        session.permanent = True
        login_user(user, remember=remember)
        user.last_login_at = datetime.utcnow()
        db.session.commit()
        log_action("LOGIN", "User", user.id, f"User signed in: {user.email}")
        flash(f"Welcome back, {user.full_name}!", "success")

        nxt = request.args.get("next")
        return redirect(nxt if _is_safe_redirect(nxt) else url_for("dashboard.index"))

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not full_name or not email or len(password) < 8:
            flash("Full name, valid email, and password (min 8 chars) are required.", "danger")
            return render_template("auth/register.html"), 400
        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html"), 400
        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "warning")
            return render_template("auth/register.html"), 409

        # Self-registration defaults strictly to least-privilege Volunteer role
        vol_role = Role.query.filter_by(name="Volunteer").first()
        if not vol_role:
            vol_role = Role(name="Volunteer", description="Default registered role", permissions_json="[]")
            db.session.add(vol_role)
            db.session.flush()

        user = User(
            role_id=vol_role.id,
            full_name=full_name,
            email=email,
            phone=phone,
            department="Community",
            is_active=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        log_action("REGISTER", "User", user.id, f"Self-registered volunteer account: {email}")
        flash("Account created successfully! Please sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    log_action("LOGOUT", "User", current_user.id, f"User signed out: {current_user.email}")
    logout_user()
    flash("You have been signed out securely.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        action = request.form.get("action", "update_profile")
        if action == "change_password":
            old_pwd = request.form.get("current_password", "")
            new_pwd = request.form.get("new_password", "")
            confirm_pwd = request.form.get("confirm_password", "")
            if not current_user.check_password(old_pwd):
                flash("Current password is incorrect.", "danger")
            elif len(new_pwd) < 8:
                flash("New password must be at least 8 characters long.", "danger")
            elif new_pwd != confirm_pwd:
                flash("New password confirmation does not match.", "danger")
            else:
                current_user.set_password(new_pwd)
                db.session.commit()
                log_action("CHANGE_PASSWORD", "User", current_user.id, "Password updated by user")
                flash("Password updated successfully.", "success")
        else:
            full_name = request.form.get("full_name", "").strip()
            if full_name:
                current_user.full_name = full_name
            current_user.phone = request.form.get("phone", "").strip()
            current_user.department = request.form.get("department", "").strip()
            db.session.commit()
            log_action("UPDATE_PROFILE", "User", current_user.id, "Profile details updated")
            flash("Profile saved.", "success")
        return redirect(url_for("auth.profile"))

    return render_template("auth/profile.html")
