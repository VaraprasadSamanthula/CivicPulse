"""Authentication routes: CSRF bootstrap, citizen registration, login, logout, and profile."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies.auth import (
    AuthenticatedContext,
    get_authenticated_context,
    require_pre_auth_csrf,
    resolve_session_from_cookie,
    verify_request_origin_and_json,
)
from app.core.config import Settings, get_settings
from app.core.rate_limit import auth_rate_limiter, enforce_rate_limit, resolve_client_ip
from app.core.security import (
    PasswordPolicyError,
    PasswordPolicyKind,
    create_pre_auth_csrf_token,
    create_session_csrf_token,
    generate_session_token,
    hash_password,
    hash_session_token,
    normalize_email,
    rehash_verified_password,
    verify_dummy_password,
    verify_password,
    verify_pilot_invite_code,
    verify_session_csrf_token,
)
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.session import Session as SessionModel
from app.models.user import User
from app.schemas.auth import (
    AuthSessionResponse,
    ChangePasswordRequest,
    CsrfTokenResponse,
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    RegisterResponse,
    RegistrationConfigResponse,
    SafeUserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _apply_no_store_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


def _get_client_ip(request: Request, settings: Settings) -> str:
    return resolve_client_ip(request, settings)


@router.get(
    "/csrf",
    response_model=CsrfTokenResponse,
    summary="Issue pre-authentication CSRF token",
    description="Issues a signed double-submit CSRF token for login and registration.",
)
def get_csrf_token(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> CsrfTokenResponse:
    """Issue a signed pre-authentication CSRF cookie and matching header token."""
    _apply_no_store_headers(response)
    token = create_pre_auth_csrf_token(settings.AUTH_CSRF_SECRET)
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=token,
        max_age=settings.CSRF_PRE_AUTH_TTL_SECONDS,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )
    return CsrfTokenResponse(csrf_token=token)


@router.get(
    "/registration-config",
    response_model=RegistrationConfigResponse,
    summary="Check public citizen registration availability",
    description="Returns non-sensitive flags indicating whether registration is open or requires a pilot invite code.",
)
def get_registration_config(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> RegistrationConfigResponse:
    """Return secret-free citizen registration availability status."""
    _apply_no_store_headers(response)
    pilot_policy = settings.citizen_pilot_password_policy_required
    return RegistrationConfigResponse(
        registration_available=settings.registration_available,
        invite_code_required=settings.invite_code_required,
        password_min_length=8 if pilot_policy else 15,
        require_password_complexity=pilot_policy,
    )


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_pre_auth_csrf)],
    summary="Register a citizen account",
    description="Publicly registers a new citizen account with Argon2id password hashing.",
)
def register_citizen(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RegisterResponse:
    """Create a citizen account while preventing duplicate emails, uninvited signups, and role escalation."""
    _apply_no_store_headers(response)
    client_ip = _get_client_ip(request, settings)
    rate_decision = auth_rate_limiter.check_and_record(
        f"register:ip:{client_ip}",
        settings.AUTH_REGISTER_RATE_LIMIT_MAX_ATTEMPTS,
        settings.AUTH_REGISTER_RATE_LIMIT_WINDOW_SECONDS,
    )
    if not rate_decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many registration attempts. Please try again later.",
            headers={"Retry-After": str(rate_decision.retry_after_seconds)},
        )

    if not settings.registration_available:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Citizen registration is currently unavailable.",
        )

    if settings.invite_code_required and not verify_pilot_invite_code(
        payload.invite_code, settings.PILOT_INVITE_CODE
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing pilot invitation code.",
        )

    normalized_email = normalize_email(str(payload.email))
    password_policy: PasswordPolicyKind = (
        "citizen_pilot" if settings.citizen_pilot_password_policy_required else "privileged"
    )
    try:
        password_hash = hash_password(payload.password, policy=password_policy)
    except PasswordPolicyError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    existing = db.execute(
        select(User.id).where(User.email == normalized_email)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    # Always assign the citizen role server-side regardless of client input.
    new_user = User(
        full_name=payload.full_name,
        email=normalized_email,
        password_hash=password_hash,
        role=UserRole.CITIZEN.value,
        is_active=True,
    )
    try:
        with db.begin_nested():
            db.add(new_user)
            db.flush()
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        ) from exc

    db.commit()
    db.refresh(new_user)
    return RegisterResponse(
        user=SafeUserResponse.model_validate(new_user),
        message="Account created successfully. Please sign in.",
    )


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    dependencies=[Depends(require_pre_auth_csrf)],
    summary="Authenticate user and start database-backed session",
    description="Validates credentials with Argon2id, creates a new session, and sets an HTTP-only cookie.",
)
def login_user(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    """Authenticate a user and deliver a fresh opaque session token via HTTP-only cookie."""
    _apply_no_store_headers(response)
    client_ip = _get_client_ip(request, settings)
    normalized_email = normalize_email(str(payload.email))
    ip_bucket = f"login:ip:{client_ip}"
    acct_bucket = f"login:acct:{client_ip}:{normalized_email}"

    for bucket_key in (ip_bucket, acct_bucket):
        decision = auth_rate_limiter.check(
            bucket_key,
            settings.AUTH_LOGIN_RATE_LIMIT_MAX_ATTEMPTS,
            settings.AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS,
        )
        if not decision.allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many authentication attempts. Please try again later.",
                headers={"Retry-After": str(decision.retry_after_seconds)},
            )

    user = db.execute(select(User).where(User.email == normalized_email)).scalar_one_or_none()
    if user is None:
        verify_dummy_password(payload.password)
        auth_rate_limiter.record(ip_bucket, settings.AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS)
        auth_rate_limiter.record(acct_bucket, settings.AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    password_valid, needs_rehash = verify_password(payload.password, user.password_hash)
    if not password_valid:
        auth_rate_limiter.record(ip_bucket, settings.AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS)
        auth_rate_limiter.record(acct_bucket, settings.AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        auth_rate_limiter.record(ip_bucket, settings.AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive. Please contact support.",
        )

    auth_rate_limiter.clear_key(acct_bucket)

    if needs_rehash:
        user.password_hash = rehash_verified_password(payload.password)

    # Mitigate session fixation by revoking any prior active session on the incoming cookie.
    now_utc = datetime.now(timezone.utc)
    existing_raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if existing_raw_token:
        existing_hash = hash_session_token(existing_raw_token)
        old_session = db.execute(
            select(SessionModel).where(
                SessionModel.token_hash == existing_hash,
                SessionModel.revoked_at.is_(None),
            )
        ).scalar_one_or_none()
        if old_session is not None:
            old_session.revoked_at = now_utc

    raw_session_token = generate_session_token()
    session_record = SessionModel(
        user_id=user.id,
        token_hash=hash_session_token(raw_session_token),
        expires_at=now_utc + timedelta(hours=settings.SESSION_TTL_HOURS),
    )
    db.add(session_record)
    db.commit()
    db.refresh(session_record)
    db.refresh(user)

    session_csrf_token = create_session_csrf_token(
        session_record.id, settings.AUTH_CSRF_SECRET
    )
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=raw_session_token,
        max_age=settings.SESSION_TTL_HOURS * 3600,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )
    response.delete_cookie(
        key=settings.CSRF_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )
    return AuthSessionResponse(
        user=SafeUserResponse.model_validate(user),
        csrf_token=session_csrf_token,
    )


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Revoke active session and clear authentication cookie",
    description="Revokes the active PostgreSQL session, validates CSRF, and clears the session cookie.",
)
def logout_user(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LogoutResponse:
    """Revoke any active session, clear cookies, and enforce CSRF protection."""
    _apply_no_store_headers(response)
    verify_request_origin_and_json(request, settings)

    csrf_header = request.headers.get("x-csrf-token", "")
    ctx = resolve_session_from_cookie(request, db, settings)

    if ctx is not None:
        if not verify_session_csrf_token(
            csrf_header, ctx.session.id, settings.AUTH_CSRF_SECRET
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Missing or invalid session CSRF token.",
            )
        ctx.session.revoked_at = datetime.now(timezone.utc)
        db.commit()

    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )
    response.delete_cookie(
        key=settings.CSRF_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )
    return LogoutResponse(message="Signed out successfully.")


@router.get(
    "/me",
    response_model=AuthSessionResponse,
    summary="Get current authenticated user and session CSRF token",
    description="Validates the HTTP-only session cookie and returns safe user details.",
)
def read_current_user(
    response: Response,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    """Return the currently authenticated user profile and session CSRF token."""
    _apply_no_store_headers(response)
    session_csrf_token = create_session_csrf_token(
        ctx.session.id, settings.AUTH_CSRF_SECRET
    )
    return AuthSessionResponse(
        user=SafeUserResponse.model_validate(ctx.user),
        csrf_token=session_csrf_token,
    )


@router.post(
    "/change-password",
    response_model=LogoutResponse,
    summary="Update authenticated user password",
)
def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    request: Request,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LogoutResponse:
    """Allow an authenticated user (including admin-provisioned workers) to update their password."""
    _apply_no_store_headers(response)
    verify_request_origin_and_json(request, settings)
    client_ip = resolve_client_ip(request, settings)
    enforce_rate_limit(
        auth_rate_limiter,
        bucket_key=f"pw_change:{ctx.user.id}:{client_ip}",
        max_attempts=settings.PASSWORD_CHANGE_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.PASSWORD_CHANGE_RATE_LIMIT_WINDOW_SECONDS,
        detail="Too many password update attempts. Please try again later.",
    )
    csrf_header = request.headers.get("x-csrf-token", "")
    if not verify_session_csrf_token(
        csrf_header, ctx.session.id, settings.AUTH_CSRF_SECRET
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing or invalid session CSRF token.",
        )

    if not verify_password(payload.current_password, ctx.user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    password_policy: PasswordPolicyKind = (
        "citizen_pilot"
        if ctx.user.role == UserRole.CITIZEN.value and settings.citizen_pilot_password_policy_required
        else "privileged"
    )
    try:
        ctx.user.password_hash = hash_password(payload.new_password, policy=password_policy)
    except PasswordPolicyError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    ctx.user.must_change_password = False
    db.commit()
    return LogoutResponse(message="Password updated successfully.")
