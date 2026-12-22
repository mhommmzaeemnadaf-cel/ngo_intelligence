"""Configuration classes for NGO Intelligence.

MySQL (ngo_intelligence_db) is the primary relational database.
SQLite is supported ONLY when explicitly enabled for offline testing
(USE_SQLITE_FALLBACK=true) or inside TestingConfig.
"""
from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _build_database_uri() -> tuple[str, str]:
    """Return (SQLALCHEMY_DATABASE_URI, human_readable_backend_label)."""
    explicit_url = os.getenv("DATABASE_URL", "").strip()
    use_sqlite = os.getenv("USE_SQLITE_FALLBACK", "false").lower() in {"1", "true", "yes"}

    if use_sqlite:
        sqlite_path = BASE_DIR / os.getenv("SQLITE_PATH", "ngo_intelligence_local.db")
        return f"sqlite:///{sqlite_path}", "SQLite (Offline Fallback)"

    if explicit_url and "YOUR_MYSQL_PASSWORD" not in explicit_url:
        label = "MySQL" if explicit_url.startswith("mysql") else explicit_url.split(":")[0]
        return explicit_url, label

    mysql_user = os.getenv("MYSQL_USER", "root")
    mysql_password = os.getenv("MYSQL_PASSWORD", "")
    mysql_host = os.getenv("MYSQL_HOST", "localhost")
    mysql_port = os.getenv("MYSQL_PORT", "3306")
    mysql_db = os.getenv("MYSQL_DATABASE", "ngo_intelligence_db")

    if mysql_password and mysql_password != "YOUR_MYSQL_PASSWORD":
        return (
            f"mysql+pymysql://{mysql_user}:{mysql_password}@{mysql_host}:{mysql_port}/{mysql_db}",
            "MySQL",
        )

    # Default configured target remains MySQL so misconfiguration is transparent
    return (
        f"mysql+pymysql://{mysql_user}@{mysql_host}:{mysql_port}/{mysql_db}",
        "MySQL (Unconfigured Password)",
    )


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-in-env-ngo-intelligence-2026")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    WTF_CSRF_ENABLED = os.getenv("WTF_CSRF_ENABLED", "true").lower() not in {"0", "false", "no"}
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() in {"1", "true", "yes"}
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", str(16 * 1024 * 1024)))

    # Project Paths
    BASE_DIR = BASE_DIR
    DATASETS_DIR = BASE_DIR / "datasets"
    TRAINED_MODELS_DIR = BASE_DIR / "trained_models"
    PLOTS_DIR = BASE_DIR / "trained_models" / "plots"

    # Privacy & AI Flags
    ANONYMIZE_BENEFICIARIES_BY_DEFAULT = (
        os.getenv("ANONYMIZE_BENEFICIARIES_BY_DEFAULT", "true").lower() in {"1", "true", "yes"}
    )
    RANDOM_SEED = int(os.getenv("RANDOM_SEED", "42"))
    MIN_DONATION_MONTHS_FOR_ML = int(os.getenv("MIN_DONATION_MONTHS_FOR_ML", "6"))
    ENABLE_TRANSFORMERS_SENTIMENT = (
        os.getenv("ENABLE_TRANSFORMERS_SENTIMENT", "false").lower() in {"1", "true", "yes"}
    )


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI, DB_BACKEND_LABEL = _build_database_uri()


class ProductionConfig(BaseConfig):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    SQLALCHEMY_DATABASE_URI, DB_BACKEND_LABEL = _build_database_uri()


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    DB_BACKEND_LABEL = "SQLite (In-Memory Test DB)"
    SQLALCHEMY_ENGINE_OPTIONS = {}


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
    "default": DevelopmentConfig,
}
