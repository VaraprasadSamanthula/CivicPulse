"""Offline unit tests for Argon2id hashing, opaque sessions, CSRF tokens, rate limiting, and schemas."""

import uuid

from pydantic import ValidationError
import pytest

from app.core.config import Settings
from app.core.rate_limit import InMemoryRateLimiter
from app.core.security import (
    PasswordPolicyError,
    create_pre_auth_csrf_token,
    create_session_csrf_token,
    generate_session_token,
    hash_password,
    hash_session_token,
    normalize_email,
    verify_dummy_password,
    verify_password,
    verify_pre_auth_csrf_token,
    verify_session_csrf_token,
)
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
