"""Role-based access control decorators."""
from __future__ import annotations

from functools import wraps
from flask import abort
from flask_login import current_user, login_required


def permission_required(permission: str):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if not current_user.has_permission(permission):
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def roles_required(*allowed_roles: str):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if current_user.role_name not in allowed_roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator
