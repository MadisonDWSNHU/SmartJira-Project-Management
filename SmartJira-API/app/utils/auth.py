"""Authentication helpers for password hashing, JWTs, and admin checks."""

import re
import smtplib
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt import InvalidTokenError
from pwdlib import PasswordHash

from app.database.grabbers import get_user_by_id
from app.database.setup import get_connection
from app.utils.env_config import (
    ALGORITHM, FROM_EMAIL, SECRET_KEY, SMTP_HOST,
    SMTP_PASS, SMTP_PORT, SMTP_USER, RESET_TOKEN_EXPIRY_MINUTES
)

password_hash = PasswordHash.recommended()
# Run the same verification work for unknown users as for known users.  This
# prevents the login endpoint from revealing whether an account exists through
# response timing.
DUMMY_HASH = password_hash.hash("dummy-password-for-timing-safety")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/users/login")


def validate_password_complexity(v: str) -> str:
    """Validate password complexity and return the original value."""
    if (
        len(v) < 8 or len(v) > 72
        or not re.search(r"[a-z]", v)
        or not re.search(r"[A-Z]", v)
        or not re.search(r"[!@#$%^&*(),.?\":{}|<>]", v)
    ):
        raise ValueError(
            "Invalid password used. "
            "Please ensure required password parameters are met."
        )

    return v


def hash_password(password: str) -> str:
    """Hash a plaintext password."""
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    """Verify a plaintext password against a stored hash."""
    return password_hash.verify(password, hashed)


# jwt -> json webt token
def create_access_token(data: dict, minutes: int) -> str:
    """Create a signed JWT access token with an expiration timestamp."""
    payload = data.copy()
    payload["exp"] = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


# HTTP response header + bearer token
def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    """Resolve the current authenticated user from a bearer token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )
        user_id = payload.get("sub")
        if not user_id:
            raise credentials_exception
    except InvalidTokenError as exc:
        raise credentials_exception from exc

    try:
        user_id_int = int(user_id)
    except (TypeError, ValueError) as exc:
        raise credentials_exception from exc

    conn = get_connection()
    user = get_user_by_id(user_id_int, conn)
    conn.close()

    if not user:
        raise credentials_exception

    return dict(user)


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    """Require the current user to have admin privileges."""
    if not user.get("users_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return user


def generate_refresh_token() -> str:
    """Generate a random refresh token."""
    return str(uuid.uuid4())


def refresh_token_expiry(minutes: int) -> datetime:
    """Return the UTC expiration time for a refresh token."""
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


def send_password_reset_email(to_email: str, token: str) -> None:
    """Send a password reset email with the provided token."""
    msg = EmailMessage()
    msg["Subject"] = "Your SmartJira password reset code"
    msg["From"] = FROM_EMAIL
    msg["To"] = to_email

    msg.set_content(
        "You requested a password reset for your SmartJira account.\n\n"
        "Your password reset code is:\n\n"
        f"{token}\n\n"
        f"This code will expire in {RESET_TOKEN_EXPIRY_MINUTES} minutes.\n\n"
        "If you did not request this reset, you can safely ignore this email."
    )

    # DEV fallback
    if not SMTP_USER or not SMTP_PASS:
        raise RuntimeError(
            "SMTP is not configured; cannot send password reset email."
        )

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)
