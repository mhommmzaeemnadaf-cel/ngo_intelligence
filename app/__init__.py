"""Flask application factory for NGO Intelligence."""
from __future__ import annotations

import os
from flask import Flask, render_template
from flask_login import current_user

from app.config import CONFIG_MAP
from app.extensions import csrf, db, login_manager, migrate
from app.models import Notification, User
from app.routes import ALL_BLUEPRINTS


def create_app(config_name: str | None = None) -> Flask:
    env_name = config_name or os.getenv("FLASK_ENV", "development")
    cfg = CONFIG_MAP.get(env_name, CONFIG_MAP["default"])

    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(cfg)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)

    @app.context_processor
    def inject_globals():
        unread = 0
        recent_notifs = []
        if current_user.is_authenticated:
            try:
                unread = Notification.query.filter_by(is_read=False).count()
                recent_notifs = (
                    Notification.query.order_by(Notification.is_read.asc(), Notification.created_at.desc())
                    .limit(5)
                    .all()
                )
            except Exception:
                pass
        return {
            "unread_notifications": unread,
            "topbar_notifications": recent_notifs,
            "db_backend_label": app.config.get("DB_BACKEND_LABEL", "MySQL"),
        }

    @app.template_filter("inr")
    def format_inr(value) -> str:
        try:
            return f"₹{float(value or 0):,.0f}"
        except (TypeError, ValueError):
            return "₹0"

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_err):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    return app
