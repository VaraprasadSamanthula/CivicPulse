"""Live PostgreSQL integration tests for authentication, sessions, CSRF, RBAC, and CLI bootstrap."""

from collections.abc import Generator
from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.rate_limit import auth_rate_limiter
from app.core.security import hash_password, hash_session_token
from app.db.seed import seed_reference_data
from app.db.session import create_db_engine, get_db
from app.db.session_cleanup import cleanup_expired_or_revoked_sessions
from app.main import app
from app.models.enums import UserRole
from app.models.session import Session as SessionModel
from app.models.user import User
from app.scripts.create_user import ProvisioningError, provision_privileged_user

pytestmark = pytest.mark.integration


@pytest.fixture
def auth_client() -> Generator[tuple[TestClient, Session], None, None]:
    """Provide a FastAPI TestClient backed by a rolled-back PostgreSQL transaction."""
    settings = get_settings()
    if not settings.DATABASE_URL:
        pytest.skip("DATABASE_URL is not configured; live auth integration tests skipped.")

    auth_rate_limiter.reset()
    engine = create_db_engine(settings)
    connection = engine.connect()
    outer_tx = connection.begin()
    db_session = Session(bind=connection, join_transaction_mode="create_savepoint")

    # Prevent route handlers calling db.commit() from committing the outer test transaction;
    # flush within the active savepoint instead so outer_tx.rollback() cleans up all rows.
    db_session.commit = db_session.flush  # type: ignore[method-assign]

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    open_dev_settings = settings.model_copy(
        update={"ENVIRONMENT": "test", "REGISTRATION_MODE": "open"}
    )
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = lambda: open_dev_settings
    client = TestClient(app)
    try:
        yield client, db_session
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_settings, None)
        auth_rate_limiter.reset()
        db_session.close()
        if outer_tx.is_active:
            outer_tx.rollback()
        connection.close()
        engine.dispose()


def _get_pre_auth_csrf(client: TestClient) -> str:
    res = client.get("/api/auth/csrf")
    assert res.status_code == 200
    assert res.headers.get("cache-control") == "no-store"
    return res.json()["csrf_token"]


def test_citizen_registration_and_security_validations(
    auth_client: tuple[TestClient, Session],
) -> None:
    """Public registration creates citizen-only accounts and rejects escalation/duplicates."""
    client, db = auth_client
    csrf = _get_pre_auth_csrf(client)
    email = f"Citizen.{uuid.uuid4().hex[:8]}@Example.com"
    password = "CivicPulse-Citizen-Passphrase-2026!"

    # Missing CSRF rejected
    no_csrf_res = client.post(
        "/api/auth/register",
        json={"full_name": "Test User", "email": email, "password": password},
    )
    assert no_csrf_res.status_code == 403

    # Role escalation field rejected
    esc_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={
            "full_name": "Escalation Attempt",
            "email": email,
            "password": password,
            "role": "admin",
        },
    )
    assert esc_res.status_code == 422

    # Short password rejected
    short_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "Short Pass", "email": email, "password": "too-short"},
    )
    assert short_res.status_code == 422

    # Valid citizen registration succeeds
    ok_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "  Asha   Rao ", "email": email, "password": password},
    )
    assert ok_res.status_code == 201
    assert ok_res.headers.get("cache-control") == "no-store"
    body = ok_res.json()
    assert body["user"]["full_name"] == "Asha Rao"
    assert body["user"]["email"] == email.lower()
    assert body["user"]["role"] == "citizen"
    assert "password_hash" not in body["user"]

    stored_user = db.execute(select(User).where(User.email == email.lower())).scalar_one()
    assert stored_user.password_hash.startswith("$argon2id$")

    # Duplicate email conflict
    dup_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "Duplicate", "email": email.upper(), "password": password},
    )
    assert dup_res.status_code == 409


def test_login_session_lifecycle_cookies_expiration_and_logout(
    auth_client: tuple[TestClient, Session],
) -> None:
    """Login creates hashed DB sessions & HTTP-only cookies; logout/expiry invalidate access."""
    client, db = auth_client
    settings = get_settings()
    csrf = _get_pre_auth_csrf(client)
    email = f"session.{uuid.uuid4().hex[:8]}@example.com"
    password = "CivicPulse-Long-Passphrase-Session!"

    reg_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "Session Tester", "email": email, "password": password},
    )
    assert reg_res.status_code == 201

    # Generic 401 for wrong password and unknown email
    bad_pw = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": email, "password": "wrong-password-attempt-123"},
    )
    unknown_pw = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": "nobody@example.com", "password": "wrong-password-attempt-123"},
    )
    assert bad_pw.status_code == 401
    assert unknown_pw.status_code == 401
    assert bad_pw.json()["detail"] == unknown_pw.json()["detail"]

    # Valid login sets HTTP-only cookie and returns session CSRF token
    login_res = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200
    assert login_res.headers.get("cache-control") == "no-store"
    set_cookie_headers = login_res.headers.get_list("set-cookie")
    session_cookie_header = next(
        h for h in set_cookie_headers if h.startswith(f"{settings.SESSION_COOKIE_NAME}=")
    )
    assert "HttpOnly" in session_cookie_header
    assert "SameSite=lax" in session_cookie_header
    assert "Path=/" in session_cookie_header

    raw_cookie_token = client.cookies.get(settings.SESSION_COOKIE_NAME)
    assert raw_cookie_token
    session_csrf = login_res.json()["csrf_token"]
    assert raw_cookie_token not in login_res.text

    stored_session = db.execute(
        select(SessionModel).where(
            SessionModel.token_hash == hash_session_token(raw_cookie_token)
        )
    ).scalar_one()
    assert stored_session.revoked_at is None

    # /api/auth/me restores user & CSRF
    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.headers.get("cache-control") == "no-store"
    assert me_res.json()["user"]["email"] == email

    # Session fixation protection: re-login revokes prior session and issues new token
    csrf2 = _get_pre_auth_csrf(client)
    relogin_res = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf2},
        json={"email": email, "password": password},
    )
    assert relogin_res.status_code == 200
    db.refresh(stored_session)
    assert stored_session.revoked_at is not None
    new_session_csrf = relogin_res.json()["csrf_token"]

    # Logout requires valid session CSRF token
    bad_logout = client.post("/api/auth/logout", json={})
    assert bad_logout.status_code == 403

    ok_logout = client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": new_session_csrf},
        json={},
    )
    assert ok_logout.status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    # Expired session is rejected
    csrf3 = _get_pre_auth_csrf(client)
    login3 = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf3},
        json={"email": email, "password": password},
    )
    assert login3.status_code == 200
    active_raw = client.cookies.get(settings.SESSION_COOKIE_NAME)
    assert active_raw
    active_row = db.execute(
        select(SessionModel).where(SessionModel.token_hash == hash_session_token(active_raw))
    ).scalar_one()
    active_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db.flush()
    assert client.get("/api/auth/me").status_code == 401


def test_inactive_account_and_origin_csrf_protections(
    auth_client: tuple[TestClient, Session],
) -> None:
    """Inactive users are rejected and cross-origin / non-JSON requests are blocked."""
    client, db = auth_client
    email = f"inactive.{uuid.uuid4().hex[:8]}@example.com"
    password = "CivicPulse-Inactive-Account-Test!"
    user = User(
        full_name="Inactive Citizen",
        email=email,
        password_hash=hash_password(password),
        role=UserRole.CITIZEN.value,
        is_active=False,
    )
    db.add(user)
    db.flush()

    csrf = _get_pre_auth_csrf(client)

    # Cross-origin Origin rejected
    evil_origin = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf, "Origin": "https://evil.example"},
        json={"email": email, "password": password},
    )
    assert evil_origin.status_code == 403

    # Non-JSON Content-Type rejected
    form_attempt = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf, "Content-Type": "application/x-www-form-urlencoded"},
        content=f"email={email}&password={password}",
    )
    assert form_attempt.status_code == 415

    # Inactive user rejected
    inactive_res = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": email, "password": password},
    )
    assert inactive_res.status_code == 403


def test_rate_limiting_returns_429(auth_client: tuple[TestClient, Session]) -> None:
    """Repeated login failures trigger HTTP 429 with Retry-After."""
    client, _ = auth_client
    settings = get_settings()
    csrf = _get_pre_auth_csrf(client)

    for _ in range(settings.AUTH_LOGIN_RATE_LIMIT_MAX_ATTEMPTS):
        res = client.post(
            "/api/auth/login",
            headers={"X-CSRF-Token": csrf},
            json={
                "email": f"ratelimit.{uuid.uuid4().hex[:6]}@example.com",
                "password": "invalid-attempt-password",
            },
        )
        assert res.status_code == 401

    limited = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": "another@example.com", "password": "invalid-attempt-password"},
    )
    assert limited.status_code == 429
    assert "retry-after" in limited.headers


def test_privileged_provisioning_and_role_based_portals(
    auth_client: tuple[TestClient, Session],
) -> None:
    """Bootstrap creates admin/field_worker and backend strictly enforces role permissions."""
    client, db = auth_client
    seed_reference_data(db)
    db.flush()

    # Unauthenticated portal access denied
    assert client.get("/api/portals/citizen").status_code == 401
    assert client.get("/api/portals/admin").status_code == 401
    assert client.get("/api/portals/worker").status_code == 401

    # Field worker without department fails validation
    with pytest.raises(ProvisioningError):
        provision_privileged_user(
            db,
            full_name="No Dept Worker",
            email=f"nodept.{uuid.uuid4().hex[:6]}@example.com",
            password="Worker-Secure-Passphrase-2026!",
            role=UserRole.FIELD_WORKER,
        )

    admin_email = f"admin.{uuid.uuid4().hex[:8]}@example.com"
    admin_pw = "Admin-Secure-Passphrase-2026!"
    provision_privileged_user(
        db,
        full_name="Civic Admin",
        email=admin_email,
        password=admin_pw,
        role=UserRole.ADMIN,
    )

    worker_email = f"worker.{uuid.uuid4().hex[:8]}@example.com"
    worker_pw = "Worker-Secure-Passphrase-2026!"
    provision_privileged_user(
        db,
        full_name="Field Officer",
        email=worker_email,
        password=worker_pw,
        role=UserRole.FIELD_WORKER,
        department_identifier="Roads & Public Works",
    )

    citizen_email = f"citizen.{uuid.uuid4().hex[:8]}@example.com"
    citizen_pw = "Citizen-Secure-Passphrase-2026!"
    csrf = _get_pre_auth_csrf(client)
    assert (
        client.post(
            "/api/auth/register",
            headers={"X-CSRF-Token": csrf},
            json={
                "full_name": "Portal Citizen",
                "email": citizen_email,
                "password": citizen_pw,
            },
        ).status_code
        == 201
    )

    # Verify citizen permissions
    assert (
        client.post(
            "/api/auth/login",
            headers={"X-CSRF-Token": _get_pre_auth_csrf(client)},
            json={"email": citizen_email, "password": citizen_pw},
        ).status_code
        == 200
    )
    assert client.get("/api/portals/citizen").status_code == 200
    assert client.get("/api/portals/admin").status_code == 403
    assert client.get("/api/portals/worker").status_code == 403

    # Verify admin permissions
    assert (
        client.post(
            "/api/auth/login",
            headers={"X-CSRF-Token": _get_pre_auth_csrf(client)},
            json={"email": admin_email, "password": admin_pw},
        ).status_code
        == 200
    )
    assert client.get("/api/portals/admin").status_code == 200
    assert client.get("/api/portals/citizen").status_code == 403
    assert client.get("/api/portals/worker").status_code == 403

    # Verify field_worker permissions
    assert (
        client.post(
            "/api/auth/login",
            headers={"X-CSRF-Token": _get_pre_auth_csrf(client)},
            json={"email": worker_email, "password": worker_pw},
        ).status_code
        == 200
    )
    assert client.get("/api/portals/worker").status_code == 200
    assert client.get("/api/portals/admin").status_code == 403
    assert client.get("/api/portals/citizen").status_code == 403


def test_session_cleanup_removes_expired_and_revoked_sessions(
    auth_client: tuple[TestClient, Session],
) -> None:
    """cleanup_expired_or_revoked_sessions deletes stale rows while preserving active ones."""
    _, db = auth_client
    email = f"cleanup.{uuid.uuid4().hex[:8]}@example.com"
    user = User(
        full_name="Cleanup User",
        email=email,
        password_hash=hash_password("Cleanup-Secure-Passphrase-2026!"),
        role=UserRole.CITIZEN.value,
        is_active=True,
    )
    db.add(user)
    db.flush()

    now = datetime.now(timezone.utc)
    active_sess = SessionModel(
        user_id=user.id,
        token_hash=hash_session_token(f"active-{uuid.uuid4()}"),
        expires_at=now + timedelta(hours=2),
    )
    expired_sess = SessionModel(
        user_id=user.id,
        token_hash=hash_session_token(f"expired-{uuid.uuid4()}"),
        expires_at=now - timedelta(minutes=1),
    )
    revoked_sess = SessionModel(
        user_id=user.id,
        token_hash=hash_session_token(f"revoked-{uuid.uuid4()}"),
        expires_at=now + timedelta(hours=2),
        revoked_at=now - timedelta(minutes=1),
    )
    db.add_all([active_sess, expired_sess, revoked_sess])
    db.flush()

    removed = cleanup_expired_or_revoked_sessions(db, now=now)
    db.flush()
    assert removed >= 2

    remaining_ids = set(
        db.execute(select(SessionModel.id).where(SessionModel.user_id == user.id))
        .scalars()
        .all()
    )
    assert active_sess.id in remaining_ids
    assert expired_sess.id not in remaining_ids
    assert revoked_sess.id not in remaining_ids


def test_invite_registration_modes_and_security_controls(
    auth_client: tuple[TestClient, Session],
) -> None:
    """Verify invite, disabled, and fail-closed registration modes against live PostgreSQL."""
    client, db = auth_client
    base_settings = get_settings()
    unit_invite_secret = f"Integration-Test-Invite-{uuid.uuid4().hex[:8]}"

    # 1. Invite mode: missing/wrong rejected, valid creates citizen only, role escalation rejected
    invite_settings: Settings = base_settings.model_copy(
        update={
            "ENVIRONMENT": "production",
            "AUTH_CSRF_SECRET": "I" * 40,
            "COOKIE_SECURE": False,
            "REGISTRATION_MODE": "invite",
            "PILOT_INVITE_CODE": unit_invite_secret,
        }
    )
    app.dependency_overrides[get_settings] = lambda: invite_settings

    cfg_res = client.get("/api/auth/registration-config")
    assert cfg_res.status_code == 200
    assert cfg_res.json() == {
        "registration_available": True,
        "invite_code_required": True,
        "password_min_length": 8,
        "require_password_complexity": True,
    }
    assert unit_invite_secret not in cfg_res.text

    csrf = _get_pre_auth_csrf(client)
    pw = "CivicPulse-Invite-Citizen-2026!"

    bad_email = f"uninvited.{uuid.uuid4().hex[:8]}@example.com"
    miss_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "No Invite", "email": bad_email, "password": pw},
    )
    assert miss_res.status_code == 403
    assert db.execute(select(User.id).where(User.email == bad_email)).scalar_one_or_none() is None

    wrong_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={
            "full_name": "Wrong Invite",
            "email": bad_email,
            "password": pw,
            "invite_code": "wrong-code-attempt",
        },
    )
    assert wrong_res.status_code == 403
    assert unit_invite_secret not in wrong_res.text
    assert db.execute(select(User.id).where(User.email == bad_email)).scalar_one_or_none() is None

    # Valid invite code cannot be used to register admin or field_worker
    for forbidden_role in ("admin", "field_worker"):
        esc = client.post(
            "/api/auth/register",
            headers={"X-CSRF-Token": csrf},
            json={
                "full_name": "Esc Role",
                "email": bad_email,
                "password": pw,
                "invite_code": unit_invite_secret,
                "role": forbidden_role,
            },
        )
        assert esc.status_code == 422

    # Valid invite code registers citizen
    ok_email = f"invited.{uuid.uuid4().hex[:8]}@example.com"
    ok_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={
            "full_name": "Invited Citizen",
            "email": ok_email,
            "password": pw,
            "invite_code": unit_invite_secret,
        },
    )
    assert ok_res.status_code == 201
    assert ok_res.json()["user"]["role"] == "citizen"
    assert unit_invite_secret not in ok_res.text

    # 2. Disabled mode blocks new signups while preserving login for existing citizens
    disabled_settings: Settings = invite_settings.model_copy(
        update={"REGISTRATION_MODE": "disabled"}
    )
    app.dependency_overrides[get_settings] = lambda: disabled_settings
    auth_rate_limiter.reset()

    assert client.get("/api/auth/registration-config").json() == {
        "registration_available": False,
        "invite_code_required": False,
        "password_min_length": 15,
        "require_password_complexity": False,
    }
    blocked = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": _get_pre_auth_csrf(client)},
        json={
            "full_name": "Blocked User",
            "email": f"blocked.{uuid.uuid4().hex[:8]}@example.com",
            "password": pw,
            "invite_code": unit_invite_secret,
        },
    )
    assert blocked.status_code == 403

    existing_login = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": _get_pre_auth_csrf(client)},
        json={"email": ok_email, "password": pw},
    )
    assert existing_login.status_code == 200
    assert existing_login.json()["user"]["email"] == ok_email

    # 3. Production fail-closed when PILOT_INVITE_CODE is unset in invite mode
    fail_closed_settings: Settings = invite_settings.model_copy(
        update={"REGISTRATION_MODE": "invite", "PILOT_INVITE_CODE": ""}
    )
    app.dependency_overrides[get_settings] = lambda: fail_closed_settings
    assert client.get("/api/auth/registration-config").json() == {
        "registration_available": False,
        "invite_code_required": False,
        "password_min_length": 15,
        "require_password_complexity": False,
    }
    fail_closed_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": _get_pre_auth_csrf(client)},
        json={
            "full_name": "Blocked Fail Closed",
            "email": f"fc.{uuid.uuid4().hex[:8]}@example.com",
            "password": pw,
        },
    )
    assert fail_closed_res.status_code == 403


def test_citizen_pilot_password_policy_and_legacy_login_compat(
    auth_client: tuple[TestClient, Session],
) -> None:
    """Invite pilot enforces 8-char complexity + weak rejection, keeps 15-char for admin/worker/open, and preserves legacy login."""
    client, db = auth_client
    base_settings = get_settings()
    unit_invite_secret = f"Policy-Test-Invite-{uuid.uuid4().hex[:8]}"

    invite_settings: Settings = base_settings.model_copy(
        update={
            "ENVIRONMENT": "production",
            "AUTH_CSRF_SECRET": "P" * 40,
            "COOKIE_SECURE": False,
            "REGISTRATION_MODE": "invite",
            "PILOT_INVITE_CODE": unit_invite_secret,
        }
    )
    app.dependency_overrides[get_settings] = lambda: invite_settings
    auth_rate_limiter.reset()

    csrf = _get_pre_auth_csrf(client)
    weak_email = f"policy.weak.{uuid.uuid4().hex[:6]}@example.com"
    for bad_pw in ("Short#1", "pilot#123", "PILOT#123", "PilotPass#!", "PilotPass12", "Password@123"):
        auth_rate_limiter.reset()
        r = client.post(
            "/api/auth/register",
            headers={"X-CSRF-Token": csrf},
            json={
                "full_name": "Policy Tester",
                "email": weak_email,
                "password": bad_pw,
                "invite_code": unit_invite_secret,
            },
        )
        assert r.status_code == 422, f"Expected 422 for {bad_pw!r}, got {r.status_code}"

    # Valid 9-char citizen pilot password succeeds and signs in
    pilot_email = f"policy.ok.{uuid.uuid4().hex[:6]}@example.com"
    pilot_pw = "MyTown#26"
    auth_rate_limiter.reset()
    ok_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={
            "full_name": "Pilot Citizen",
            "email": pilot_email,
            "password": pilot_pw,
            "invite_code": unit_invite_secret,
        },
    )
    assert ok_res.status_code == 201
    login_ok = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": _get_pre_auth_csrf(client)},
        json={"email": pilot_email, "password": pilot_pw},
    )
    assert login_ok.status_code == 200

    # Unrestricted open registration keeps 15-char minimum
    open_settings: Settings = base_settings.model_copy(
        update={"ENVIRONMENT": "test", "REGISTRATION_MODE": "open"}
    )
    app.dependency_overrides[get_settings] = lambda: open_settings
    auth_rate_limiter.reset()
    open_short = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": _get_pre_auth_csrf(client)},
        json={
            "full_name": "Open User",
            "email": f"open.{uuid.uuid4().hex[:6]}@example.com",
            "password": pilot_pw,
        },
    )
    assert open_short.status_code == 422

    # Admin & field_worker provisioning preserve 15-char minimum
    seed_reference_data(db)
    db.flush()
    for role, dept in ((UserRole.ADMIN, None), (UserRole.FIELD_WORKER, "Roads & Public Works")):
        with pytest.raises(ProvisioningError, match="15"):
            provision_privileged_user(
                db,
                full_name="Short Priv",
                email=f"priv.{role.value}.{uuid.uuid4().hex[:6]}@example.com",
                password=pilot_pw,
                role=role,
                department_identifier=dept,
            )

    # Existing legacy user without uppercase/special character still logs in cleanly
    from app.core.security import rehash_verified_password

    legacy_email = f"legacy.{uuid.uuid4().hex[:6]}@example.com"
    legacy_pw = "alllowercaselegacypassword"
    db.add(
        User(
            full_name="Legacy Citizen",
            email=legacy_email,
            password_hash=rehash_verified_password(legacy_pw),
            role=UserRole.CITIZEN.value,
            is_active=True,
        )
    )
    db.flush()
    legacy_login = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": _get_pre_auth_csrf(client)},
        json={"email": legacy_email, "password": legacy_pw},
    )
    assert legacy_login.status_code == 200


def test_testing_registration_mode_live_lifecycle(
    auth_client: tuple[TestClient, Session],
) -> None:
    """REGISTRATION_MODE=testing registers citizens without invite code using 8-char complexity, blocks duplicates & role escalation."""
    client, db = auth_client
    base_settings = get_settings()

    testing_settings: Settings = base_settings.model_copy(
        update={
            "ENVIRONMENT": "production",
            "AUTH_CSRF_SECRET": "T" * 40,
            "COOKIE_SECURE": False,
            "REGISTRATION_MODE": "testing",
            "PILOT_INVITE_CODE": "",
        }
    )
    app.dependency_overrides[get_settings] = lambda: testing_settings
    auth_rate_limiter.reset()

    cfg = client.get("/api/auth/registration-config")
    assert cfg.status_code == 200
    assert cfg.json() == {
        "registration_available": True,
        "invite_code_required": False,
        "password_min_length": 8,
        "require_password_complexity": True,
    }

    csrf = _get_pre_auth_csrf(client)
    test_email = f"testing.mode.{uuid.uuid4().hex[:6]}@example.com"

    # Rejects 7-char, missing char classes, common weak, and privileged roles
    for bad_pw in ("Town#26", "town#26a", "TOWN#26A", "Town#abc", "Town123a", "Password@123"):
        auth_rate_limiter.reset()
        r = client.post(
            "/api/auth/register",
            headers={"X-CSRF-Token": csrf},
            json={"full_name": "Testing User", "email": test_email, "password": bad_pw},
        )
        assert r.status_code == 422

    for bad_role in ("admin", "field_worker"):
        esc = client.post(
            "/api/auth/register",
            headers={"X-CSRF-Token": csrf},
            json={
                "full_name": "Esc User",
                "email": test_email,
                "password": "Town#26a",
                "role": bad_role,
            },
        )
        assert esc.status_code == 422

    # Exactly 8 valid chars registers citizen without invite code
    auth_rate_limiter.reset()
    ok_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "Testing Citizen", "email": test_email, "password": "Town#26a"},
    )
    assert ok_res.status_code == 201
    assert ok_res.json()["user"]["role"] == "citizen"

    # Duplicate email conflict still enforced
    dup_res = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "Duplicate Testing", "email": test_email.upper(), "password": "Town#26a"},
    )
    assert dup_res.status_code == 409

    # Citizen login and password change respect 8-char complexity; admin/worker stay 15-char
    login_res = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": _get_pre_auth_csrf(client)},
        json={"email": test_email, "password": "Town#26a"},
    )
    assert login_res.status_code == 200
    sess_csrf = login_res.json()["csrf_token"]
    pw_change = client.post(
        "/api/auth/change-password",
        headers={"X-CSRF-Token": sess_csrf},
        json={"current_password": "Town#26a", "new_password": "NewPw#9z"},
    )
    assert pw_change.status_code == 200

    assert db.execute(select(User.role).where(User.email == test_email)).scalar_one() == "citizen"
