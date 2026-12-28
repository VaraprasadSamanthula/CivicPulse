"""Centralized environment configuration using Pydantic Settings."""

from functools import lru_cache
import secrets
from typing import Any, Literal
from urllib.parse import urlsplit, urlunsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.security import PILOT_INVITE_MIN_LENGTH


def normalize_postgres_url(url: str) -> str:
    """Normalize PostgreSQL URLs to use the Psycopg 3 SQLAlchemy dialect."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return f"postgresql+psycopg://{cleaned[len('postgres://'):]}"
    if cleaned.startswith("postgresql://"):
        return f"postgresql+psycopg://{cleaned[len('postgresql://'):]}"
    return cleaned


def mask_database_url(url: str | None) -> str | None:
    """Return a log-safe representation of a database URL with password redacted."""
    if not url:
        return None
    parts = urlsplit(url)
    if parts.password is None:
        return url
    host_part = parts.hostname or ""
    if parts.port:
        host_part = f"{host_part}:{parts.port}"
    user_part = f"{parts.username}:***@" if parts.username else "***@"
    return urlunsplit((parts.scheme, f"{user_part}{host_part}", parts.path, parts.query, ""))


class Settings(BaseSettings):
    """Application settings loaded from environment variables or a local .env file."""

    APP_NAME: str = "CivicPulse"
    APP_DESCRIPTION: str = (
        "Smart Civic Issue Management Platform — modular backend API for civic issue "
        "reporting, tracking, and municipal coordination."
    )
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = False
    API_PREFIX: str = "/api"
    ALLOWED_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Database & Supabase PostgreSQL/PostGIS configuration
    DATABASE_URL: str | None = Field(default=None, repr=False)
    DATABASE_MIGRATION_URL: str | None = Field(default=None, repr=False)
    DATABASE_SCHEMA: str = "civicpulse"
    POSTGIS_SCHEMA: str = "extensions"
    DATABASE_SSL_MODE: Literal[
        "disable",
        "allow",
        "prefer",
        "require",
        "verify-ca",
        "verify-full",
    ] = "require"
    DATABASE_SSL_ROOT_CERT: str | None = None
    DATABASE_CONNECT_TIMEOUT: int = Field(default=10, ge=1, le=60)
    DATABASE_POOL_SIZE: int = Field(default=5, ge=1, le=20)
    DATABASE_MAX_OVERFLOW: int = Field(default=5, ge=0, le=20)
    DATABASE_POOL_TIMEOUT: int = Field(default=30, ge=1, le=120)
    DATABASE_POOL_RECYCLE: int = Field(default=1800, ge=60, le=7200)
    DATABASE_POOL_PRE_PING: bool = True

    # Authentication, Session, CSRF, and Rate Limiting (Phase 3)
    AUTH_CSRF_SECRET: str = Field(default="", repr=False)
    SESSION_COOKIE_NAME: str = "civicpulse_session"
    CSRF_COOKIE_NAME: str = "civicpulse_csrf"
    SESSION_TTL_HOURS: int = Field(default=24, ge=1, le=720)
    CSRF_PRE_AUTH_TTL_SECONDS: int = Field(default=3600, ge=60, le=86400)
    COOKIE_SECURE: bool | None = None
    COOKIE_SAMESITE: Literal["lax", "strict"] = "lax"
    AUTH_LOGIN_RATE_LIMIT_MAX_ATTEMPTS: int = Field(default=5, ge=1, le=100)
    AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=300, ge=10, le=3600)
    AUTH_REGISTER_RATE_LIMIT_MAX_ATTEMPTS: int = Field(default=5, ge=1, le=100)
    AUTH_REGISTER_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=600, ge=10, le=3600)
    REGISTRATION_MODE: Literal["disabled", "invite", "testing", "open"] = "invite"
    PILOT_INVITE_CODE: str = Field(default="", repr=False)

    # Phase 4: Private Supabase Storage, image limits, and geospatial thresholds
    SUPABASE_URL: str = ""
    SUPABASE_SECRET_KEY: str = Field(default="", repr=False)
    SUPABASE_SERVICE_ROLE_KEY: str = Field(default="", repr=False)
    SUPABASE_STORAGE_BUCKET: str = "complaint-images"
    SUPABASE_STORAGE_TIMEOUT_SECONDS: int = Field(default=15, ge=1, le=60)
    MAX_IMAGES_PER_COMPLAINT: int = Field(default=3, ge=1, le=10)
    MAX_IMAGE_UPLOAD_BYTES: int = Field(default=2 * 1024 * 1024, ge=102400, le=10 * 1024 * 1024)
    MAX_IMAGE_DIMENSION: int = Field(default=4096, ge=256, le=8192)
    DUPLICATE_SEARCH_RADIUS_METERS: int = Field(default=50, ge=10, le=1000)
    DUPLICATE_LOOKBACK_DAYS: int = Field(default=90, ge=1, le=365)
    NEARBY_DEFAULT_RADIUS_METERS: int = Field(default=2000, ge=100, le=10000)
    NEARBY_MAX_RADIUS_METERS: int = Field(default=5000, ge=200, le=20000)
    GEOSPATIAL_RATE_LIMIT_MAX_ATTEMPTS: int = Field(default=30, ge=1, le=300)
    GEOSPATIAL_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=10, le=3600)
    COMPLAINT_SUBMIT_RATE_LIMIT_MAX_ATTEMPTS: int = Field(default=15, ge=1, le=120)
    COMPLAINT_SUBMIT_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=300, ge=10, le=3600)
    REOPEN_WINDOW_DAYS: int = Field(default=30, ge=1, le=180)

    # Phase 6: Spatial analytics, admin analytics, trusted proxy, and production SPA serving
    HOTSPOT_MIN_CLUSTER_SIZE: int = Field(default=5, ge=3, le=50)
    HOTSPOT_DEFAULT_GRID_METERS: int = Field(default=500, ge=250, le=5000)
    HOTSPOT_MAX_CLUSTERS: int = Field(default=100, ge=10, le=300)
    ANALYTICS_MAX_DAYS_SPAN: int = Field(default=365, ge=7, le=730)
    ANALYTICS_RATE_LIMIT_MAX_ATTEMPTS: int = Field(default=60, ge=5, le=500)
    ANALYTICS_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=10, le=3600)
    PASSWORD_CHANGE_RATE_LIMIT_MAX_ATTEMPTS: int = Field(default=10, ge=1, le=100)
    PASSWORD_CHANGE_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=600, ge=10, le=3600)
    IMAGE_UPLOAD_RATE_LIMIT_MAX_ATTEMPTS: int = Field(default=20, ge=1, le=200)
    IMAGE_UPLOAD_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=300, ge=10, le=3600)
    TRUSTED_PROXY_COUNT: int = Field(default=0, ge=0, le=5)
    TRUSTED_PROXY_CIDRS: list[str] = Field(default_factory=list)
    ENABLE_API_DOCS: bool | None = None
    SERVE_SPA: bool = False
    FRONTEND_DIST_DIR: str = "../frontend/dist"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("API_PREFIX")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        """Ensure the API prefix always starts with a leading slash and has no trailing slash."""
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            cleaned = f"/{cleaned}"
        return cleaned.rstrip("/") or "/api"

    @field_validator("ALLOWED_ORIGINS", "TRUSTED_PROXY_CIDRS", mode="before")
    @classmethod
    def parse_allowed_origins(cls, value: Any) -> list[str]:
        """Support either a JSON array or comma-separated string list in env files."""
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                import json

                parsed = json.loads(stripped)
                return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        return []

    @field_validator("REGISTRATION_MODE", mode="before")
    @classmethod
    def normalize_registration_mode(cls, value: Any) -> Any:
        """Normalize registration mode case and whitespace; fail closed on blank values."""
        if value is None:
            return "invite"
        if isinstance(value, str):
            cleaned = value.strip().lower()
            return cleaned or "disabled"
        return value

    @field_validator("DATABASE_URL", "DATABASE_MIGRATION_URL", mode="before")
    @classmethod
    def validate_database_url(cls, value: Any) -> str | None:
        """Validate and normalize PostgreSQL URLs to the Psycopg 3 SQLAlchemy dialect."""
        if value is None:
            return None
        cleaned = str(value).strip()
        if not cleaned:
            return None
        normalized = normalize_postgres_url(cleaned)
        if not normalized.startswith("postgresql+psycopg://"):
            raise ValueError(
                "Database URL must be a PostgreSQL connection string "
                "(postgresql+psycopg://, postgresql://, or postgres://)."
            )
        return normalized

    @field_validator("DATABASE_SCHEMA", "POSTGIS_SCHEMA")
    @classmethod
    def validate_pg_identifier(cls, value: str) -> str:
        """Ensure configured PostgreSQL schema names are safe SQL identifiers."""
        cleaned = value.strip()
        if not cleaned or not cleaned.replace("_", "").isalnum() or cleaned[0].isdigit():
            raise ValueError(f"Invalid PostgreSQL schema identifier: {value!r}")
        return cleaned

    @model_validator(mode="after")
    def validate_auth_secrets(self) -> "Settings":
        """Require explicit CSRF secret in production; generate ephemeral dev secret if unset."""
        secret = self.AUTH_CSRF_SECRET.strip()
        if self.ENVIRONMENT in ("production", "staging"):
            if len(secret) < 32:
                raise ValueError(
                    "AUTH_CSRF_SECRET must be set to at least 32 characters in production/staging."
                )
        elif not secret:
            secret = secrets.token_urlsafe(32)
        self.AUTH_CSRF_SECRET = secret
        return self

    @property
    def effective_cookie_secure(self) -> bool:
        """Return whether Secure cookie attribute must be enforced."""
        if self.COOKIE_SECURE is not None:
            return self.COOKIE_SECURE
        return self.ENVIRONMENT in ("production", "staging")

    @property
    def effective_enable_api_docs(self) -> bool:
        """Disable OpenAPI/Swagger endpoints by default in production/staging."""
        if self.ENABLE_API_DOCS is not None:
            return self.ENABLE_API_DOCS
        return self.ENVIRONMENT not in ("production", "staging")

    @property
    def effective_registration_mode(self) -> Literal["disabled", "invite", "testing", "open"]:
        """Resolve runtime registration mode while failing closed when invite secrets are missing."""
        if self.REGISTRATION_MODE == "disabled":
            return "disabled"
        if self.REGISTRATION_MODE == "invite":
            if len(self.PILOT_INVITE_CODE.strip()) < PILOT_INVITE_MIN_LENGTH:
                return "disabled"
            return "invite"
        if self.REGISTRATION_MODE == "testing":
            return "testing"
        return "open"

    @property
    def registration_available(self) -> bool:
        """Return True only when citizen registration is currently permitted."""
        return self.effective_registration_mode != "disabled"

    @property
    def invite_code_required(self) -> bool:
        """Return True when citizen registration enforces a pilot invite code."""
        return self.effective_registration_mode == "invite"

    @property
    def citizen_pilot_password_policy_required(self) -> bool:
        """Return True for invite and testing modes using the 8-char complexity citizen policy."""
        return self.effective_registration_mode in ("invite", "testing")

    def get_migration_database_url(self) -> str | None:
        """Return the migration connection URL, falling back to DATABASE_URL."""
        return self.DATABASE_MIGRATION_URL or self.DATABASE_URL


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
