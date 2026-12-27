"""Authentication, session verification, CSRF protection, and RBAC dependencies."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
import hmac
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import (
    hash_session_token,
    verify_pre_auth_csrf_token,
    verify_session_csrf_token,
)
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.session import Session as SessionModel
from app.models.user import User


@dataclass(frozen=True)
class AuthenticatedContext:
    """Verified active database session and associated active user."""

    user: User
    session: SessionModel


def _extract_origin(url_value: str | None) -> str | None:
    if not url_value:
        return None
    parts = urlsplit(url_value.strip())
    if not parts.scheme or not parts.netloc:
        return None
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}"


def _allowed_request_origins(request: Request, settings: Settings) -> set[str]:
    allowed = {
        origin.rstrip("/").lower()
        for origin in settings.ALLOWED_ORIGINS
        if origin and origin != "*"
    }
    host = request.headers.get("host")
    if host:
        allowed.add(f"{request.url.scheme.lower()}://{host.lower()}")
    return allowed


def verify_request_origin(request: Request, settings: Settings) -> None:
    """Enforce same-origin / allowed-origin checks on state-changing requests."""
    sec_fetch_site = request.headers.get("sec-fetch-site", "").strip().lower()
    if sec_fetch_site == "cross-site":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-site state-changing requests are forbidden.",
        )

    allowed_origins = _allowed_request_origins(request, settings)
    origin_header = _extract_origin(request.headers.get("origin"))
    if origin_header is not None and origin_header not in allowed_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Origin validation failed.",
        )

    if origin_header is None:
        referer_origin = _extract_origin(request.headers.get("referer"))
        if referer_origin is not None and referer_origin not in allowed_origins:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Referer validation failed.",
            )


def verify_request_origin_and_json(request: Request, settings: Settings) -> None:
    """Enforce JSON content-type and same-origin / allowed-origin checks on mutations."""
    verify_request_origin(request, settings)
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type != "application/json":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Requests to this endpoint must use application/json.",
        )


def verify_request_origin_and_multipart(request: Request, settings: Settings) -> None:
    """Enforce multipart/form-data content-type and origin checks strictly for upload routes."""
    verify_request_origin(request, settings)
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type != "multipart/form-data":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File upload requests must use multipart/form-data.",
        )


def require_pre_auth_csrf(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Validate Origin/Referer, JSON content type, and signed pre-auth CSRF double-submit token."""
    verify_request_origin_and_json(request, settings)

    csrf_cookie = request.cookies.get(settings.CSRF_COOKIE_NAME, "")
    csrf_header = request.headers.get("x-csrf-token", "")
    if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing or invalid CSRF token.",
        )

    if not verify_pre_auth_csrf_token(
        csrf_header,
        settings.AUTH_CSRF_SECRET,
        max_age_seconds=settings.CSRF_PRE_AUTH_TTL_SECONDS,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Expired or invalid CSRF token.",
        )


def resolve_session_from_cookie(
    request: Request,
    db: Session,
    settings: Settings,
) -> AuthenticatedContext | None:
    """Look up an active, unexpired, non-revoked session and active user from cookie."""
    raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not raw_token:
        return None

    token_hash = hash_session_token(raw_token)
    now_utc = datetime.now(timezone.utc)
    stmt = (
        select(SessionModel, User)
        .join(User, SessionModel.user_id == User.id)
        .where(SessionModel.token_hash == token_hash)
    )
    row = db.execute(stmt).first()
    if row is None:
        return None

    session_record, user = row
    if session_record.revoked_at is not None:
        return None
    if session_record.expires_at <= now_utc:
        return None
    if not user.is_active:
        return None

    return AuthenticatedContext(user=user, session=session_record)


def get_authenticated_context(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedContext:
    """Require an active authenticated database session or raise HTTP 401."""
    ctx = resolve_session_from_cookie(request, db, settings)
    if ctx is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return ctx


def get_current_user(
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
) -> User:
    """Return the authenticated active User loaded from PostgreSQL."""
    return ctx.user


def require_authenticated_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Alias dependency ensuring an active authenticated user."""
    return current_user


def _verify_session_csrf_header(
    request: Request,
    ctx: AuthenticatedContext,
    settings: Settings,
) -> AuthenticatedContext:
    """Validate the session-bound CSRF header token."""
    csrf_header = request.headers.get("x-csrf-token", "")
    if not verify_session_csrf_token(
        csrf_header, ctx.session.id, settings.AUTH_CSRF_SECRET
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing or invalid session CSRF token.",
        )
    return ctx


def require_session_csrf(
    request: Request,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedContext:
    """Enforce Origin/Referer, JSON content-type, and session-bound CSRF token."""
    verify_request_origin_and_json(request, settings)
    return _verify_session_csrf_header(request, ctx, settings)


def require_session_csrf_multipart(
    request: Request,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedContext:
    """Enforce Origin/Referer, multipart/form-data content-type, and session CSRF token."""
    verify_request_origin_and_multipart(request, settings)
    return _verify_session_csrf_header(request, ctx, settings)


def require_session_csrf_bodyless(
    request: Request,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedContext:
    """Enforce Origin/Referer and session-bound CSRF token on bodyless DELETE requests."""
    verify_request_origin(request, settings)
    return _verify_session_csrf_header(request, ctx, settings)


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    """Build a FastAPI dependency enforcing database-backed role authorization."""
    allowed_values = {role.value for role in allowed_roles}

    def _role_guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return current_user

    return _role_guard
