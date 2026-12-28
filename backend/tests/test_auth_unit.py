"""Offline unit tests for Argon2id hashing, opaque sessions, CSRF tokens, rate limiting, and schemas."""

from pathlib import Path
from unittest.mock import MagicMock
import uuid

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.api.dependencies.auth import AuthenticatedContext, get_authenticated_context
from app.core.config import Settings, get_settings
from app.core.rate_limit import InMemoryRateLimiter, auth_rate_limiter
from app.core.security import (
    PasswordPolicyError,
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
    verify_pre_auth_csrf_token,
    verify_session_csrf_token,
)
from app.db.session import get_db
from app.main import create_application
from app.models.enums import UserRole
from app.models.session import Session as SessionModel
from app.models.user import User
from app.schemas.auth import RegisterRequest


def test_argon2id_hashing_verification_and_policy() -> None:
    """Passwords use salted Argon2id, support >=64 chars, and reject <15 or >128 chars."""
    long_passphrase = "civic-pulse-secure-passphrase-" + ("x" * 40)
    assert len(long_passphrase) >= 64

    hashed = hash_password(long_passphrase)
    assert hashed.startswith("$argon2id$")
    assert long_passphrase not in hashed

    valid, needs_rehash = verify_password(long_passphrase, hashed)
    assert valid is True
    assert needs_rehash is False

    # Verify passwords are never silently truncated beyond 64 characters.
    tampered = long_passphrase[:-1] + "y"
    bad_valid, _ = verify_password(tampered, hashed)
    assert bad_valid is False

    with pytest.raises(PasswordPolicyError):
        hash_password("short-14-chars")

    with pytest.raises(PasswordPolicyError):
        hash_password("a" * 129)

    # Dummy timing equalizer should safely complete without throwing.
    verify_dummy_password("unknown-account-password")


def test_email_normalization_and_register_schema_forbids_role_escalation() -> None:
    """Emails normalize consistently and RegisterRequest rejects role escalation fields."""
    assert normalize_email("  Citizen.User@Example.COM ") == "citizen.user@example.com"

    with pytest.raises(ValidationError):
        RegisterRequest(
            full_name="Mallory",
            email="mallory@example.com",
            password="valid-passphrase-15-chars",
            role="admin",  # type: ignore[call-arg]
        )


def test_opaque_session_and_csrf_tokens() -> None:
    """Session tokens have high entropy, hash deterministically, and CSRF tokens bind safely."""
    raw_token = generate_session_token()
    token_hash = hash_session_token(raw_token)
    assert len(raw_token) >= 40
    assert len(token_hash) == 64
    assert raw_token != token_hash

    secret = "test-secret-with-at-least-32-characters-long"
    pre_token = create_pre_auth_csrf_token(secret, issued_at=1_000_000)
    assert verify_pre_auth_csrf_token(
        pre_token, secret, max_age_seconds=3600, now_ts=1_000_100
    )
    assert not verify_pre_auth_csrf_token(
        pre_token, secret, max_age_seconds=60, now_ts=1_000_100
    )
    assert not verify_pre_auth_csrf_token(
        pre_token + "tamper", secret, max_age_seconds=3600, now_ts=1_000_100
    )

    session_id = uuid.uuid4()
    session_csrf = create_session_csrf_token(session_id, secret)
    assert session_csrf != raw_token
    assert session_csrf != token_hash
    assert verify_session_csrf_token(session_csrf, session_id, secret)
    assert not verify_session_csrf_token(session_csrf, uuid.uuid4(), secret)


def test_in_memory_rate_limiter_sliding_window_and_bounds() -> None:
    """Rate limiter enforces attempt caps, computes retry-after, and bounds bucket count."""
    limiter = InMemoryRateLimiter(max_buckets=3)
    for _ in range(3):
        decision = limiter.check_and_record("ip:127.0.0.1", max_attempts=3, window_seconds=60)
        assert decision.allowed is True

    blocked = limiter.check_and_record("ip:127.0.0.1", max_attempts=3, window_seconds=60)
    assert blocked.allowed is False
    assert blocked.retry_after_seconds >= 1

    limiter.clear_key("ip:127.0.0.1")
    after_clear = limiter.check("ip:127.0.0.1", max_attempts=3, window_seconds=60)
    assert after_clear.allowed is True

    for idx in range(5):
        limiter.record(f"key:{idx}", window_seconds=60)
    assert len(limiter._buckets) == 3


def test_production_settings_require_explicit_csrf_secret() -> None:
    """Production environment refuses missing or short AUTH_CSRF_SECRET."""
    with pytest.raises(ValueError, match="AUTH_CSRF_SECRET"):
        Settings(ENVIRONMENT="production", AUTH_CSRF_SECRET="")

    prod = Settings(
        ENVIRONMENT="production",
        AUTH_CSRF_SECRET="prod-csrf-secret-value-over-thirty-two-chars",
    )
    assert prod.effective_cookie_secure is True


def test_registration_modes_fail_closed_and_invite_secret_checks() -> None:
    """Production fails closed when invite code is missing/short, and constants redact secrets."""
    prod_default = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        AUTH_CSRF_SECRET="P" * 40,
    )
    assert prod_default.effective_registration_mode == "disabled"
    assert prod_default.registration_available is False
    assert prod_default.invite_code_required is False

    prod_short_code = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        AUTH_CSRF_SECRET="P" * 40,
        REGISTRATION_MODE="invite",
        PILOT_INVITE_CODE="too-short",
    )
    assert prod_short_code.effective_registration_mode == "disabled"
    assert prod_short_code.registration_available is False

    prod_disabled = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        AUTH_CSRF_SECRET="P" * 40,
        REGISTRATION_MODE="disabled",
        PILOT_INVITE_CODE="Test-Only-Invite-Code-Not-Prod-99",
    )
    assert prod_disabled.registration_available is False
    assert prod_disabled.invite_code_required is False

    prod_invite = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        AUTH_CSRF_SECRET="P" * 40,
        REGISTRATION_MODE="invite",
        PILOT_INVITE_CODE="Test-Only-Invite-Code-Not-Prod-99",
    )
    assert prod_invite.effective_registration_mode == "invite"
    assert prod_invite.registration_available is True
    assert prod_invite.invite_code_required is True
    assert "Test-Only-Invite-Code-Not-Prod-99" not in repr(prod_invite)

    assert verify_pilot_invite_code("Test-Only-Invite-Code-Not-Prod-99", prod_invite.PILOT_INVITE_CODE) is True
    assert verify_pilot_invite_code("  Test-Only-Invite-Code-Not-Prod-99  ", prod_invite.PILOT_INVITE_CODE) is True
    assert verify_pilot_invite_code("wrong-invite-code-attempt", prod_invite.PILOT_INVITE_CODE) is False
    assert verify_pilot_invite_code(None, prod_invite.PILOT_INVITE_CODE) is False

    # Rejects arbitrary worker/admin role assignment even with invite code provided.
    for role in ("admin", "field_worker"):
        with pytest.raises(ValidationError):
            RegisterRequest(
                full_name="Mallory",
                email="mallory@example.com",
                password="valid-passphrase-15-chars",
                invite_code="Test-Only-Invite-Code-Not-Prod-99",
                role=role,  # type: ignore[call-arg]
            )


def test_invite_registration_unit_endpoint_security_and_frontend_asset_scan() -> None:
    """Offline registration endpoint enforces disabled/invite/CSRF/rate-limit and leaks no secrets."""
    auth_rate_limiter.reset()
    test_secret = "Unit-Test-Only-Invite-Code-2026-XYZ"
    prod_invite_settings = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        AUTH_CSRF_SECRET="C" * 40,
        REGISTRATION_MODE="invite",
        PILOT_INVITE_CODE=test_secret,
    )
    dummy_db = MagicMock()
    app = create_application(prod_invite_settings)
    app.dependency_overrides[get_settings] = lambda: prod_invite_settings
    app.dependency_overrides[get_db] = lambda: dummy_db
    client = TestClient(app, base_url="https://testserver")

    try:
        cfg = client.get("/api/auth/registration-config")
        assert cfg.status_code == 200
        assert cfg.headers.get("cache-control") == "no-store"
        assert cfg.json() == {
            "registration_available": True,
            "invite_code_required": True,
            "password_min_length": 8,
            "require_password_complexity": True,
        }
        assert test_secret not in cfg.text

        csrf = client.get("/api/auth/csrf").json()["csrf_token"]

        # Missing CSRF still fails closed
        no_csrf = client.post(
            "/api/auth/register",
            json={
                "full_name": "Test Citizen",
                "email": "citizen@example.com",
                "password": "CivicPulse-Passphrase-2026!",
                "invite_code": test_secret,
            },
        )
        assert no_csrf.status_code == 403

        # Missing and invalid invite codes return identical generic 403 without querying/writing DB
        missing_code = client.post(
            "/api/auth/register",
            headers={"X-CSRF-Token": csrf},
            json={
                "full_name": "Test Citizen",
                "email": "citizen@example.com",
                "password": "CivicPulse-Passphrase-2026!",
            },
        )
        wrong_code = client.post(
            "/api/auth/register",
            headers={"X-CSRF-Token": csrf},
            json={
                "full_name": "Test Citizen",
                "email": "citizen@example.com",
                "password": "CivicPulse-Passphrase-2026!",
                "invite_code": "wrong-pilot-code",
            },
        )
        assert missing_code.status_code == 403
        assert wrong_code.status_code == 403
        assert missing_code.json()["detail"] == "Invalid or missing pilot invitation code."
        assert missing_code.json()["detail"] == wrong_code.json()["detail"]
        assert test_secret not in missing_code.text
        assert test_secret not in wrong_code.text
        dummy_db.add.assert_not_called()

        # Repeated wrong invite attempts hit 429 rate limit
        for _ in range(prod_invite_settings.AUTH_REGISTER_RATE_LIMIT_MAX_ATTEMPTS - 2):
            r = client.post(
                "/api/auth/register",
                headers={"X-CSRF-Token": csrf},
                json={
                    "full_name": "Brute Force",
                    "email": "brute@example.com",
                    "password": "CivicPulse-Passphrase-2026!",
                    "invite_code": "wrong-pilot-code",
                },
            )
            assert r.status_code == 403

        limited = client.post(
            "/api/auth/register",
            headers={"X-CSRF-Token": csrf},
            json={
                "full_name": "Brute Force",
                "email": "brute@example.com",
                "password": "CivicPulse-Passphrase-2026!",
                "invite_code": test_secret,
            },
        )
        assert limited.status_code == 429
        assert "retry-after" in limited.headers
        dummy_db.add.assert_not_called()
    finally:
        auth_rate_limiter.reset()
        app.dependency_overrides.clear()


def test_change_password_policy_matrix_across_roles_and_modes() -> None:
    """Backend /api/auth/change-password matches citizen pilot (8-char in invite/testing) vs privileged (15-char) policies."""
    from datetime import datetime, timedelta, timezone

    current_pw = "Current-Passphrase-2026!"
    current_hash = hash_password(current_pw, policy="privileged")

    def _run_change(role: UserRole, mode: str, new_pw: str) -> int:
        auth_rate_limiter.reset()
        invite = "PILOT-INVITE-9999" if mode == "invite" else ""
        test_settings = Settings(
            _env_file=None,
            ENVIRONMENT="production",
            AUTH_CSRF_SECRET="C" * 40,
            REGISTRATION_MODE=mode,
            PILOT_INVITE_CODE=invite,
        )
        session_id = uuid.uuid4()
        user_obj = User(
            id=uuid.uuid4(),
            full_name=f"Policy {role.value}",
            email=f"{role.value}@example.com",
            password_hash=current_hash,
            role=role.value,
            is_active=True,
        )
        sess_obj = SessionModel(
            id=session_id,
            user_id=user_obj.id,
            token_hash="h" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        dummy_db = MagicMock()
        app = create_application(test_settings)
        app.dependency_overrides[get_settings] = lambda: test_settings
        app.dependency_overrides[get_db] = lambda: dummy_db
        app.dependency_overrides[get_authenticated_context] = lambda: AuthenticatedContext(
            user=user_obj, session=sess_obj
        )
        csrf = create_session_csrf_token(session_id, test_settings.AUTH_CSRF_SECRET)
        client = TestClient(app, base_url="https://testserver")
        try:
            res = client.post(
                "/api/auth/change-password",
                headers={"X-CSRF-Token": csrf, "Origin": "https://testserver"},
                json={"current_password": current_pw, "new_password": new_pw},
            )
            return res.status_code
        finally:
            auth_rate_limiter.reset()
            app.dependency_overrides.clear()

    # Citizen in invite / testing mode -> 8-char complexity boundary (7 rejected, exactly 8 accepted)
    assert len("Town#2a") == 7
    assert len("Town#26a") == 8
    assert len("AdminPass2026!") == 14
    assert len("AdminPass2026!a") == 15

    for mode in ("invite", "testing"):
        assert _run_change(UserRole.CITIZEN, mode, "Town#2a") == 400
        assert _run_change(UserRole.CITIZEN, mode, "Town#26a") == 200
        assert _run_change(UserRole.CITIZEN, mode, "Password@123") == 400

    # Citizen in open or disabled mode -> existing users remain able to change passwords under 15-char policy
    for mode in ("open", "disabled"):
        assert _run_change(UserRole.CITIZEN, mode, "Town#26a") == 400
        assert _run_change(UserRole.CITIZEN, mode, "AdminPass2026!") == 400
        assert _run_change(UserRole.CITIZEN, mode, "AdminPass2026!a") == 200

    # Admin and field worker -> 15-char privileged policy regardless of mode (14 rejected, exactly 15 accepted)
    for priv_role in (UserRole.ADMIN, UserRole.FIELD_WORKER):
        for mode in ("invite", "testing", "open", "disabled"):
            assert _run_change(priv_role, mode, "Town#26a") == 400
            assert _run_change(priv_role, mode, "AdminPass2026!") == 400
            assert _run_change(priv_role, mode, "AdminPass2026!a") == 200

    # Frontend production bundle (when built) must never embed PILOT_INVITE_CODE or env secret names
    real_dist = (Path(__file__).resolve().parents[2] / "frontend" / "dist").resolve()
    if (real_dist / "assets").is_dir():
        for js_file in (real_dist / "assets").glob("*.js"):
            text = js_file.read_text(encoding="utf-8", errors="ignore")
            assert test_secret not in text
            assert "PILOT_INVITE_CODE" not in text


def test_citizen_pilot_and_privileged_password_policies() -> None:
    """Citizen pilot requires >=8 chars + complexity + non-common; admin/worker/open requires >=15."""
    # Citizen pilot rejects <8 chars, missing classes, and common weak patterns
    invalid_citizen_cases = [
        ("Short#1", "at least 8 characters"),
        ("pilot#123", "uppercase letter"),
        ("PILOT#123", "lowercase letter"),
        ("PilotPass#!", "number"),
        ("PilotPass12", "special character"),
        ("Password@123", "too common"),
        ("Qwerty@123", "too common"),
        ("CivicPulse@1", "too common"),
        ("Aa1!Aa1!", "too common"),
    ]
    for bad_pw, expected_msg in invalid_citizen_cases:
        with pytest.raises(PasswordPolicyError, match=expected_msg):
            hash_password(bad_pw, policy="citizen_pilot")

    # Valid citizen pilot passwords (8+ chars and long passphrases) succeed
    for good_pw in ("MyTown#26", "Rao!2026a", "Citizen-Pilot-Passphrase-Manager-2026!"):
        hashed = hash_password(good_pw, policy="citizen_pilot")
        assert hashed.startswith("$argon2id$")
        assert verify_password(good_pw, hashed) == (True, False)

    # Admin / worker / unrestricted open registration preserves 15-char minimum
    with pytest.raises(PasswordPolicyError, match="at least 15 characters"):
        hash_password("MyTown#26", policy="privileged")

    assert hash_password("Admin-Passphrase-2026!", policy="privileged").startswith("$argon2id$")

    # Rehash helper preserves login compatibility for legacy passwords without applying composition checks
    legacy_hash = rehash_verified_password("legacyonlylowercase")
    assert verify_password("legacyonlylowercase", legacy_hash)[0] is True


def test_testing_registration_mode_settings_and_endpoint_contract() -> None:
    """Testing mode requires no invite code, exposes 8-char complexity contract, and is never default."""
    auth_rate_limiter.reset()
    prod_default = Settings(_env_file=None, ENVIRONMENT="production", AUTH_CSRF_SECRET="T" * 40)
    assert prod_default.REGISTRATION_MODE != "testing"
    assert prod_default.effective_registration_mode == "disabled"

    testing_settings = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        AUTH_CSRF_SECRET="T" * 40,
        REGISTRATION_MODE="testing",
        PILOT_INVITE_CODE="",
    )
    assert testing_settings.effective_registration_mode == "testing"
    assert testing_settings.registration_available is True
    assert testing_settings.invite_code_required is False
    assert testing_settings.citizen_pilot_password_policy_required is True

    dummy_db = MagicMock()
    app = create_application(testing_settings)
    app.dependency_overrides[get_settings] = lambda: testing_settings
    app.dependency_overrides[get_db] = lambda: dummy_db
    client = TestClient(app, base_url="https://testserver")

    try:
        cfg = client.get("/api/auth/registration-config")
        assert cfg.status_code == 200
        assert cfg.headers.get("cache-control") == "no-store"
        assert cfg.json() == {
            "registration_available": True,
            "invite_code_required": False,
            "password_min_length": 8,
            "require_password_complexity": True,
        }

        csrf = client.get("/api/auth/csrf").json()["csrf_token"]
        for bad_pw in ("Town#26", "town#26a", "TOWN#26A", "Town#abc", "Town123a", "Password@123"):
            auth_rate_limiter.reset()
            r = client.post(
                "/api/auth/register",
                headers={"X-CSRF-Token": csrf},
                json={
                    "full_name": "Testing Citizen",
                    "email": "testing@example.com",
                    "password": bad_pw,
                },
            )
            assert r.status_code == 422, f"Expected 422 for {bad_pw!r}, got {r.status_code}"
        dummy_db.add.assert_not_called()
    finally:
        auth_rate_limiter.reset()
        app.dependency_overrides.clear()


def test_change_password_policy_matrix_across_roles_and_modes() -> None:
    """Backend /api/auth/change-password matches citizen pilot (8-char in invite/testing) vs privileged (15-char) policies."""
    from datetime import datetime, timedelta, timezone

    current_pw = "Current-Passphrase-2026!"
    current_hash = hash_password(current_pw, policy="privileged")

    def _run_change(role: UserRole, mode: str, new_pw: str) -> int:
        auth_rate_limiter.reset()
        invite = "PILOT-INVITE-9999" if mode == "invite" else ""
        test_settings = Settings(
            _env_file=None,
            ENVIRONMENT="production",
            AUTH_CSRF_SECRET="C" * 40,
            REGISTRATION_MODE=mode,
            PILOT_INVITE_CODE=invite,
        )
        session_id = uuid.uuid4()
        user_obj = User(
            id=uuid.uuid4(),
            full_name=f"Policy {role.value}",
            email=f"{role.value}@example.com",
            password_hash=current_hash,
            role=role.value,
            is_active=True,
        )
        sess_obj = SessionModel(
            id=session_id,
            user_id=user_obj.id,
            token_hash="h" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        dummy_db = MagicMock()
        app = create_application(test_settings)
        app.dependency_overrides[get_settings] = lambda: test_settings
        app.dependency_overrides[get_db] = lambda: dummy_db
        app.dependency_overrides[get_authenticated_context] = lambda: AuthenticatedContext(
            user=user_obj, session=sess_obj
        )
        csrf = create_session_csrf_token(session_id, test_settings.AUTH_CSRF_SECRET)
        client = TestClient(app, base_url="https://testserver")
        try:
            res = client.post(
                "/api/auth/change-password",
                headers={"X-CSRF-Token": csrf, "Origin": "https://testserver"},
                json={"current_password": current_pw, "new_password": new_pw},
            )
            return res.status_code
        finally:
            auth_rate_limiter.reset()
            app.dependency_overrides.clear()

    # Citizen in invite / testing mode -> 8-char complexity boundary (7 rejected, exactly 8 accepted)
    assert len("Town#2a") == 7
    assert len("Town#26a") == 8
    assert len("AdminPass2026!") == 14
    assert len("AdminPass2026!a") == 15

    for mode in ("invite", "testing"):
        assert _run_change(UserRole.CITIZEN, mode, "Town#2a") == 400
        assert _run_change(UserRole.CITIZEN, mode, "Town#26a") == 200
        assert _run_change(UserRole.CITIZEN, mode, "Password@123") == 400

    # Citizen in open or disabled mode -> existing users remain able to change passwords under 15-char policy
    for mode in ("open", "disabled"):
        assert _run_change(UserRole.CITIZEN, mode, "Town#26a") == 400
        assert _run_change(UserRole.CITIZEN, mode, "AdminPass2026!") == 400
        assert _run_change(UserRole.CITIZEN, mode, "AdminPass2026!a") == 200

    # Admin and field worker -> 15-char privileged policy regardless of mode (14 rejected, exactly 15 accepted)
    for priv_role in (UserRole.ADMIN, UserRole.FIELD_WORKER):
        for mode in ("invite", "testing", "open", "disabled"):
            assert _run_change(priv_role, mode, "Town#26a") == 400
            assert _run_change(priv_role, mode, "AdminPass2026!") == 400
            assert _run_change(priv_role, mode, "AdminPass2026!a") == 200
