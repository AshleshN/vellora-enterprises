import os
from pathlib import Path


def normalize_database_url(url):
    """Use the installed psycopg2 driver for Render PostgreSQL URLs."""
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg2://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


class Config:
    """Shared application configuration.

    Production deployments must provide secrets through environment variables.
    Local development gets a random per-process key rather than a committed key.
    """

    ENV = os.environ.get("VELLORA_ENV", os.environ.get("FLASK_ENV", "production" if os.environ.get("RENDER") else "development")).lower()
    DEBUG = ENV == "development"
    SECRET_KEY = os.environ.get("SECRET_KEY") or os.environ.get("secret_key")
    if not SECRET_KEY:
        if ENV == "production":
            raise RuntimeError("SECRET_KEY must be set in production.")
        import secrets
        SECRET_KEY = secrets.token_hex(32)

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = ENV == "production"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = ENV == "production"
    PREFERRED_URL_SCHEME = "https" if ENV == "production" else "http"

    SQLALCHEMY_DATABASE_URI = normalize_database_url(
        os.environ.get("DATABASE_URL", "sqlite:///vellora-dev.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Payment integration stays disabled until a real secret is configured.
    STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY")
    STRIPE_PUBLISHABLE_KEY = os.environ.get("STRIPE_PUBLISHABLE_KEY")
    STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET")

    # Resend API credentials. MAIL_PASSWORD remains a temporary fallback
    # for deployments that still store the Resend key under the old name.
    RESEND_API_KEY = os.environ.get("RESEND_API_KEY") or os.environ.get("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER") or "onboarding@resend.dev"
    TRANSACTIONAL_EMAIL_FROM = os.environ.get("TRANSACTIONAL_EMAIL_FROM")
    PUBLIC_SITE_URL = os.environ.get("PUBLIC_SITE_URL", "").rstrip("/")
    BRAND_NAME = os.environ.get("BRAND_NAME", "Vellora")
    EMAIL_VERIFICATION_TTL_MINUTES = int(os.environ.get("EMAIL_VERIFICATION_TTL_MINUTES", "10"))
    INITIAL_ADMIN_EMAIL = os.environ.get("INITIAL_ADMIN_EMAIL", "").strip().lower()
    WTF_CSRF_TIME_LIMIT = 3600
    WTF_CSRF_SSL_STRICT = ENV == "production"
