"""CLI script to initialize database tables, seed synthetic data, train 12 ML models, and sync notifications."""
from __future__ import annotations

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app import create_app
from app.extensions import db
from app.services.ai_service import retrain_all_models_from_db
from app.services.notification_service import sync_system_notifications
from app.services.seed_service import seed_from_csvs


def main() -> None:
    app = create_app()
    with app.app_context():
        print(f"Database backend: {app.config.get('DB_BACKEND_LABEL')}")
        db.create_all()
        counts = seed_from_csvs()
        print("Seeded records:", counts)
        metas = retrain_all_models_from_db()
        print(f"Trained & registered {len(metas)} AI/ML models.")
        notif_n = sync_system_notifications()
        print(f"Generated {notif_n} system notifications.")


if __name__ == "__main__":
    main()
