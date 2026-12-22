"""In-app Notification Center routes."""
from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.extensions import db
from app.models import Notification
from app.services.notification_service import sync_system_notifications

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@notifications_bp.route("/")
@login_required
def index():
    filter_cat = request.args.get("category", "").strip()
    query = Notification.query
    if filter_cat:
        query = query.filter_by(category=filter_cat)
    items = query.order_by(Notification.is_read.asc(), Notification.created_at.desc()).limit(100).all()
    unread = Notification.query.filter_by(is_read=False).count()
    return render_template("notifications/index.html", notifications=items, unread=unread, selected_category=filter_cat)


@notifications_bp.route("/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_read(notif_id: int):
    n = db.session.get(Notification, notif_id)
    if n:
        n.is_read = True
        db.session.commit()
    return redirect(url_for("notifications.index"))


@notifications_bp.route("/mark-all-read", methods=["POST"])
@login_required
def mark_all_read():
    Notification.query.filter_by(is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("notifications.index"))


@notifications_bp.route("/scan", methods=["POST"])
@login_required
def scan_alerts():
    created = sync_system_notifications()
    flash(f"Alert scan completed ({created} new notification(s) generated).", "info")
    return redirect(url_for("notifications.index"))
