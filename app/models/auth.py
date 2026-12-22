"""Authentication, RBAC roles, and audit logging models."""
from __future__ import annotations

import json
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


ROLE_PERMISSIONS = {
    "Super Admin": ["all"],
    "NGO Administrator": [
        "dashboard", "donations", "donors", "inventory", "volunteers",
        "beneficiaries", "distributions", "ai", "reports", "notifications",
        "users_view", "settings", "delete_records",
    ],
    "Staff Member": [
        "dashboard", "donations", "donors", "inventory", "volunteers",
        "beneficiaries", "distributions", "ai", "reports", "notifications",
    ],
    "Volunteer": [
        "dashboard", "inventory_view", "volunteers_view", "distributions_view",
        "notifications", "ai_view",
    ],
}


class Role(db.Model):
    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(255))
    permissions_json = db.Column(db.Text, default="[]")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    users = db.relationship("User", back_populates="role", lazy="dynamic")

    @property
    def permissions(self) -> list[str]:
        try:
            return json.loads(self.permissions_json or "[]")
        except (TypeError, ValueError):
            return []

    def __repr__(self) -> str:
        return f"<Role {self.name}>"


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(30))
    department = db.Column(db.String(80))
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    last_login_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    role = db.relationship("Role", back_populates="users")
    audit_logs = db.relationship("AuditLog", back_populates="user", lazy="dynamic")

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password, method="pbkdf2:sha256")

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    @property
    def role_name(self) -> str:
        return self.role.name if self.role else "Volunteer"

    def has_permission(self, permission: str) -> bool:
        perms = set(ROLE_PERMISSIONS.get(self.role_name, []))
        if "all" in perms:
            return True
        if permission in perms:
            return True
        if self.role and permission in self.role.permissions:
            return True
        return False

    def is_admin(self) -> bool:
        return self.role_name in {"Super Admin", "NGO Administrator"}

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role_name})>"


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    action = db.Column(db.String(80), nullable=False)
    entity_type = db.Column(db.String(60), nullable=False, index=True)
    entity_id = db.Column(db.String(40))
    details = db.Column(db.Text)
    ip_address = db.Column(db.String(60))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    user = db.relationship("User", back_populates="audit_logs")

    def __repr__(self) -> str:
        return f"<AuditLog {self.action} {self.entity_type}:{self.entity_id}>"
