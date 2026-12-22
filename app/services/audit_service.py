"""Audit logging helper service."""
from __future__ import annotations

from flask import request
from flask_login import current_user

from app.extensions import db
from app.models import AuditLog


def log_action(action: str, entity_type: str, entity_id: str | int | None = None, details: str = "") -> None:
    try:
        uid = current_user.id if current_user and getattr(current_user, "is_authenticated", False) else None
        ip = request.remote_addr if request else None
        entry = AuditLog(
            user_id=uid,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            details=details[:1000] if details else None,
            ip_address=ip,
        )
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()
