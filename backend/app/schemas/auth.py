"""Pydantic schemas for authentication, CSRF, and role-protected portal responses."""

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH
from app.models.enums import UserRole


class RegisterRequest(BaseModel):
    """Citizen self-registration payload (role escalation fields are forbidden)."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=PASSWORD_MAX_LENGTH)
    invite_code: str | None = Field(default=None, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        """Trim and require a non-empty full name."""
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 non-whitespace characters.")
        return cleaned


class LoginRequest(BaseModel):
    """Credential login payload."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=PASSWORD_MAX_LENGTH)


class SafeUserResponse(BaseModel):
    """Publicly safe authenticated user profile (never exposes password hashes)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str
    role: UserRole
    department_id: uuid.UUID | None = None
    is_active: bool
    must_change_password: bool = False
    created_at: datetime


class CsrfTokenResponse(BaseModel):
    """Pre-authentication CSRF token response."""

    csrf_token: str


class RegistrationConfigResponse(BaseModel):
    """Public, secret-free citizen registration availability metadata."""

    registration_available: bool
    invite_code_required: bool
    password_min_length: int
    require_password_complexity: bool


class RegisterResponse(BaseModel):
    """Citizen registration response."""

    user: SafeUserResponse
    message: str


class AuthSessionResponse(BaseModel):
    """Authenticated user profile paired with session-bound CSRF token."""

    user: SafeUserResponse
    csrf_token: str


class LogoutResponse(BaseModel):
    """Logout confirmation response."""

    message: str


class PortalAccessResponse(BaseModel):
    """Minimal role-protected portal confirmation payload."""

    portal: str
    message: str
    user: SafeUserResponse


class ChangePasswordRequest(BaseModel):
    """Authenticated password update payload."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=PASSWORD_MAX_LENGTH)
    new_password: str = Field(..., min_length=1, max_length=PASSWORD_MAX_LENGTH)
