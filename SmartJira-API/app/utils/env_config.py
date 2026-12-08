"""Load and parse application settings from environment variables."""

import hashlib
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def _env_int(name: str, default: int) -> int:
    """Use the default when an integer setting is unset or blank."""
    value = (os.getenv(name) or "").strip()
    if not value:
        return default
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer") from error


def _env_bool(name: str, value: str) -> bool:
    """Parse the usual boolean values used in an environment file."""
    value = value.casefold()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be true or false")


# Daemon and API
SECRET_KEY = os.getenv("SECRET_KEY") or None
ALGORITHM = os.getenv("ALGORITHM") or "HS256"
DAEMON_API_KEY = os.getenv("DAEMON_API_KEY") or (
    hashlib.sha256(f"mock-jira-scheduler:{SECRET_KEY}".encode()).hexdigest()
    if SECRET_KEY else secrets.token_urlsafe(32)
)
DAEMON_PORT = _env_int("DAEMON_PORT", 50051)
PORT_TO_RUN = _env_int("PORT_TO_RUN", 8000)

# Browser cookie settings for consumers of env_config.
_auth_cookie_secure = (os.getenv("AUTH_COOKIE_SECURE") or "").strip()
AUTH_COOKIE_SECURE = (
    _env_bool("AUTH_COOKIE_SECURE", _auth_cookie_secure)
    if _auth_cookie_secure
    else _env_bool("COOKIE_SECURE", (os.getenv("COOKIE_SECURE") or "").strip() or "false")
)
COOKIE_SECURE = AUTH_COOKIE_SECURE
AUTH_COOKIE_SAMESITE = (os.getenv("AUTH_COOKIE_SAMESITE") or "lax").strip().lower()
AUTH_COOKIE_DOMAIN = (os.getenv("AUTH_COOKIE_DOMAIN") or "").strip() or None

# Authentication
ACCESS_TOKEN_EXPIRE_MINUTES = _env_int("ACCESS_TOKEN_EXPIRE_MINUTES", 15)
REFRESH_TOKEN_EXPIRE_MINUTES = _env_int("REFRESH_TOKEN_EXPIRE_MINUTES", 10080)
RESET_TOKEN_EXPIRY_MINUTES = _env_int("RESET_TOKEN_EXPIRY_MINUTES", 30)
LOGIN_WINDOW_SECONDS = _env_int("LOGIN_WINDOW_SECONDS", 300)
LOGIN_IP_LIMIT = _env_int("LOGIN_IP_LIMIT", 20)
LOGIN_ACCOUNT_LIMIT = _env_int("LOGIN_ACCOUNT_LIMIT", 10)

# SMTP and frontend
SMTP_HOST = os.getenv("SMTP_HOST") or None
SMTP_PORT = _env_int("SMTP_PORT", 587)
SMTP_USER = os.getenv("SMTP_USER") or None
SMTP_PASS = os.getenv("SMTP_PASS") or None
FROM_EMAIL = os.getenv("FROM_EMAIL") or None
FRONTEND_URL = ((os.getenv("FRONTEND_URL") or "").strip() or "http://localhost:3000").rstrip("/")

# PostgreSQL
DB_HOST = os.getenv("DB_HOST")
DB_PORT = _env_int("DB_PORT", 5432)
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER") or None
DB_PASS = os.getenv("DB_PASS")

PYTEST_PASSWORD = os.getenv("PYTEST_PASSWORD")
