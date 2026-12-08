"""User account and authentication routes."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import logging
from fastapi import BackgroundTasks, Form

from fastapi import Depends, HTTPException, Path, Request, status
from pydantic import EmailStr

from app.database.grabbers import (
    cleanup_password_reset_tokens, cleanup_expired_refresh_tokens,
    create_password_reset_records, create_refresh_token, create_user,
    delete_user_by_email, delete_user_by_id, get_all_users,
    get_refresh_token, get_user_by_email,
    get_user_by_id, get_user_by_username,
    consume_password_reset_token, consume_rate_limit,
    revoke_refresh_token, update_user_admin_fields,
    update_user_password, update_username
)

from app.database.setup import get_connection
from app.schemas.user import (
    AdminUserCreate, AdminUserUpdate, EmailRequest,
    MessageResponse,
    PasswordResetConfirm, RefreshTokenRequest,
    RegisterRequest, TokenResponse,
    UserFilterRequest, UserMe, UserOut,
    UserResetPassword, UserResetUsername
)
from app.utils.auth import (
    DUMMY_HASH,
    create_access_token, generate_refresh_token,
    get_current_user, hash_password,
    refresh_token_expiry, require_admin,
    send_password_reset_email, verify_password
)
from app.utils.env_config import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    LOGIN_ACCOUNT_LIMIT,
    LOGIN_IP_LIMIT,
    LOGIN_WINDOW_SECONDS,
    REFRESH_TOKEN_EXPIRE_MINUTES,
    RESET_TOKEN_EXPIRY_MINUTES,
)
from app.utils.router_errors import HandledAPIRouter

LOG = logging.getLogger(__name__)

router = HandledAPIRouter(prefix="/users", tags=["Users"])


def generate_reset_token() -> str:
    """Generate a 256-bit password reset token encoded as uppercase hex."""
    return secrets.token_hex(32).upper()


def hash_reset_token(token: str) -> str:
    """Hash a reset token after normalizing user input."""
    return hashlib.sha256(token.strip().upper().encode("utf-8")).hexdigest()


def _send_password_reset(email: str) -> None:
    """Check the account and send a reset email in the background."""
    conn = None
    try:
        conn = get_connection()

        user = get_user_by_email(email, conn)
        if not user:
            return

        allowed, _ = consume_rate_limit(
            conn,
            "reset_account",
            str(user["id"]),
            3,
            900,
        )
        if not allowed:
            return

        cleanup_password_reset_tokens(conn)

        token = generate_reset_token()
        requested_at = datetime.now(timezone.utc)
        expires_at = requested_at + timedelta(
            minutes=RESET_TOKEN_EXPIRY_MINUTES
        )

        create_password_reset_records(
            conn,
            user["id"],
            {
                "token": hash_reset_token(token),
                "expires_at": expires_at,
                "requested_at": requested_at,
                "email": user["email"],
            },
        )

        send_password_reset_email(user["email"], token)

    except Exception: # pylint: disable=broad-exception-caught
        # Don't log the email address, token, or SMTP exception contents.
        LOG.error("Background password-reset task failed")
    finally:
        if conn is not None:
            conn.close()


@router.get("/me", response_model=UserMe)
def get_me(current_user: dict = Depends(get_current_user)):
    """Return the current authenticated user's profile."""
    return UserMe(
        id=current_user["id"],
        username=current_user["username"],
        email=current_user["email"],
    )


@router.get("", response_model=list[UserOut])
def admin_get_users(
    filters: UserFilterRequest = Depends(),
    _: dict = Depends(require_admin),
):
    """Return users filtered by ID or email, or all users for admins."""
    conn = get_connection()
    try:
        if filters.user_id is not None:
            user = get_user_by_id(filters.user_id, conn)
            return [UserOut.model_validate(user)] if user else []

        if filters.email:
            user = get_user_by_email(filters.email, conn)
            return [UserOut.model_validate(user)] if user else []

        users = get_all_users(conn)
        return [UserOut.model_validate(user) for user in users]
    finally:
        conn.close()


@router.post("/admin", response_model=MessageResponse,
             status_code=status.HTTP_201_CREATED)
def admin_create_user(
    body: AdminUserCreate,
    _: dict = Depends(require_admin),
):
    """Create a user as an administrator."""
    conn = get_connection()
    try:
        if get_user_by_username(body.username, conn):
            raise HTTPException(400, "Username already exists")

        if get_user_by_email(body.email, conn):
            raise HTTPException(400, "Email already exists")

        create_user(
            conn=conn,
            email=body.email,
            username=body.username,
            hashed_password=hash_password(body.password),
            is_admin=body.users_admin,
        )
        return MessageResponse(detail="User created")
    finally:
        conn.close()


@router.patch("/{email}", response_model=MessageResponse)
def admin_update_user(
    body: AdminUserUpdate,
    email: EmailStr = Path(...),
    _: dict = Depends(require_admin),
):
    """Update an existing user by email as an administrator."""

    conn = get_connection()
    try:
        user = get_user_by_email(email, conn)

        if not user:
            raise HTTPException(404, "User not found")

        updates = body.model_dump(exclude_none=True)
        if not updates:
            raise HTTPException(400, "Provide fields to update")

        if "email" in updates:
            existing = get_user_by_email(updates["email"], conn)
            if existing and existing["id"] != user["id"]:
                raise HTTPException(400, "Email already exists")

        if "username" in updates:
            existing = get_user_by_username(updates["username"], conn)
            if existing and existing["id"] != user["id"]:
                raise HTTPException(400, "Username already exists")

        update_user_admin_fields(user["id"], updates, conn)
        return MessageResponse(detail="User updated")
    finally:
        conn.close()


@router.delete("", response_model=MessageResponse)
def admin_delete_user(
    filters: UserFilterRequest = Depends(),
    _: dict = Depends(require_admin),
):
    """Delete a user by ID or email as an administrator."""
    if not filters.user_id and not filters.email:
        raise HTTPException(400, "Provide user_id or email")

    conn = get_connection()
    try:
        if filters.user_id:
            user = get_user_by_id(filters.user_id, conn)
            if not user:
                raise HTTPException(404, "User not found")
            delete_user_by_id(filters.user_id, conn)
        else:
            user = get_user_by_email(filters.email, conn)
            if not user:
                raise HTTPException(404, "User not found")
            delete_user_by_email(filters.email, conn)

        return MessageResponse(detail=f"Deleted user: {user['username']}")
    finally:
        conn.close()


@router.post("/login", response_model=TokenResponse)
def login(
    request: Request,
    username: str | None = Form(None),
    email: EmailStr | None = Form(None),
    password: str = Form(...),
):
    """Authenticate a user with IP and account rate limits."""
    if not username and not email:
        raise HTTPException(400, "Provide username or email")

    identifier = username or str(email)
    conn = get_connection()
    try:
        cleanup_expired_refresh_tokens(conn)
        client_ip = request.client.host if request.client else "unknown"

        allowed, retry_after = consume_rate_limit(
            conn, "ip", client_ip, LOGIN_IP_LIMIT, LOGIN_WINDOW_SECONDS
        )
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="Too many login attempts. Try again later.",
                headers={"Retry-After": str(retry_after)},
            )

        user = get_user_by_username(identifier, conn)
        if not user:
            user = get_user_by_email(identifier, conn)

        account_key = (
            f"user:{user['id']}"
            if user
            else f"unknown:{identifier.casefold()}"
        )
        allowed, retry_after = consume_rate_limit(
            conn,
            "account",
            account_key,
            LOGIN_ACCOUNT_LIMIT,
            LOGIN_WINDOW_SECONDS,
        )
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="Too many login attempts. Try again later.",
                headers={"Retry-After": str(retry_after)},
            )

        password_hash = user["hashed_password"] if user else DUMMY_HASH
        password_valid = verify_password(password, password_hash)
        if not user or not password_valid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )

        access_token = create_access_token(
            {"sub": str(user["id"])},
            ACCESS_TOKEN_EXPIRE_MINUTES,
        )
        refresh_token = generate_refresh_token()
        expires_at = refresh_token_expiry(REFRESH_TOKEN_EXPIRE_MINUTES)

        create_refresh_token(conn, user["id"], refresh_token, expires_at)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
        )
    finally:
        conn.close()


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshTokenRequest):
    """Rotate a refresh token and return a new token pair."""
    conn = get_connection()
    try:
        cleanup_expired_refresh_tokens(conn)
        row = get_refresh_token(conn, body.refresh_token)

        if not row:
            raise HTTPException(401, "Invalid refresh token")

        new_refresh = generate_refresh_token()
        new_expiry = refresh_token_expiry(REFRESH_TOKEN_EXPIRE_MINUTES)
        try:
            access_token = create_access_token(
                {"sub": str(row["user_id"])},
                ACCESS_TOKEN_EXPIRE_MINUTES,
            )
            revoke_refresh_token(conn, row["id"], commit=False)
            create_refresh_token(
                conn,
                row["user_id"],
                new_refresh,
                new_expiry,
                commit=False,
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise

        return TokenResponse(
            access_token=access_token,
            refresh_token=new_refresh,
        )
    finally:
        conn.close()


@router.post("", response_model=MessageResponse,
             status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
):
    """Register a new administrator for the personal SmartJira instance."""
    conn = get_connection()
    try:
        if get_user_by_username(body.username, conn):
            raise HTTPException(400, "User already exists")

        if get_user_by_email(body.email, conn):
            raise HTTPException(400, "Email already exists")

        create_user(
            conn=conn,
            username=body.username,
            email=body.email,
            hashed_password=hash_password(body.password),
        )
        return MessageResponse(detail="User created")
    finally:
        conn.close()


@router.post("/request-password-reset", response_model=MessageResponse)
def request_password_reset(
    request: Request,
    body: EmailRequest,
    background_tasks: BackgroundTasks,
):
    """Schedule a reset request with IP and global rate limits."""
    client_ip = request.client.host if request.client else "unknown"

    conn = get_connection()
    try:
        for scope, identifier, limit in (
            ("reset_ip", client_ip, 10),
            ("reset_global", "all", 100),
        ):
            allowed, retry_after = consume_rate_limit(
                conn,
                scope,
                identifier,
                limit,
                900,
            )
            if not allowed:
                raise HTTPException(
                    status_code=429,
                    detail="Too many reset requests. Try again later.",
                    headers={"Retry-After": str(retry_after)},
                )
    finally:
        conn.close()

    # Schedule for every admitted request, regardless of account existence.
    background_tasks.add_task(
        _send_password_reset,
        str(body.email),
    )

    return MessageResponse(
        detail=(
            "If the account exists, a reset code will be sent to your email."
        )
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(body: PasswordResetConfirm):
    """Confirm a password reset using a valid reset token."""
    conn = get_connection()
    try:
        with conn:
            row = consume_password_reset_token(
                conn, hash_reset_token(body.token)
            )
            if not row:
                raise HTTPException(400, "Invalid or expired reset code")

            expires_at = row["expires_at"]
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(
                    tzinfo=ZoneInfo("America/New_York")
                )
            if datetime.now(timezone.utc) >= expires_at:
                raise HTTPException(400, "Invalid or expired reset code")

            update_user_password(
                conn,
                row["user_id"],
                hash_password(body.new_password),
                commit=False,
            )
        return MessageResponse(detail="Password reset successfully")
    finally:
        conn.close()


@router.post("/{user_id}/reset-password", response_model=MessageResponse)
def admin_reset_password(
    user_id: int,
    body: UserResetPassword,
    _: dict = Depends(require_admin),
):
    """Reset any user's password as an administrator."""
    conn = get_connection()
    try:
        update_user_password(conn, user_id, hash_password(body.new_password))
        return MessageResponse(detail="Password reset")
    finally:
        conn.close()


@router.post("/reset-username", response_model=MessageResponse)
def reset_username(
    body: UserResetUsername,
    current_user: dict = Depends(get_current_user),
):
    """Allow the current user to change their username."""
    conn = get_connection()
    try:
        existing = get_user_by_username(body.new_username, conn)
        if existing and existing["id"] != current_user["id"]:
            raise HTTPException(400, "Username already exists")

        update_username(conn, current_user["id"], body.new_username)
        return MessageResponse(detail="Username updated")
    finally:
        conn.close()
