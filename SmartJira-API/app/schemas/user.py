"""Pydantic schemas for user authentication and account management."""

from typing import Annotated, Optional

from pydantic import AfterValidator, BaseModel, EmailStr, Field

from app.utils.auth import validate_password_complexity


class LoginRequest(BaseModel):
    """Login credentials submitted by a user."""

    username: Optional[str] = Field(default=None)
    email: Optional[EmailStr] = Field(default=None)
    password: str


class UserFilterRequest(BaseModel):
    """Optional filters for administrator user lookups and deletion."""

    user_id: int | None = Field(default=None, gt=0)
    email: EmailStr | None = None


class RefreshTokenRequest(BaseModel):
    """Refresh token submitted to rotate an access-token pair."""

    refresh_token: str = Field(..., min_length=1)


class EmailRequest(BaseModel):
    """Email address submitted for account recovery."""

    email: EmailStr


class MessageResponse(BaseModel):
    """Standard response containing a human-readable operation result."""

    detail: str


class RegisterRequest(BaseModel):
    """Payload for self-service user registration."""

    username: str = Field(..., min_length=4)
    email: EmailStr
    password: Annotated[str, AfterValidator(validate_password_complexity)]


class UserResetPassword(BaseModel):
    """Payload for confirming a password reset."""

    new_password: Annotated[
        str, AfterValidator(validate_password_complexity)
    ]


class UserResetUsername(BaseModel):
    """Payload for updating the current username."""

    new_username: str = Field(..., min_length=4)


class TokenResponse(BaseModel):
    """Token pair returned after authentication or refresh."""

    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"


class AdminUserCreate(BaseModel):
    """Payload for administrator-created users."""

    username: str = Field(..., min_length=3)
    email: EmailStr
    password: Annotated[str, AfterValidator(validate_password_complexity)]
    users_admin: bool = True


class AdminUserUpdate(BaseModel):
    """Partial update payload for administrator user edits."""

    username: Optional[str] = None
    email: Optional[EmailStr] = None
    users_admin: Optional[bool] = None


class UserOut(BaseModel):
    """Public user representation returned by the API."""

    id: int
    username: str
    email: EmailStr
    users_admin: bool


class UserMe(BaseModel):
    """Authenticated user profile returned by the /me endpoint."""

    id: int
    username: str
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Payload used to submit a password reset token and new password."""

    token: str
    new_password: Annotated[
        str, AfterValidator(validate_password_complexity)]
