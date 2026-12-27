"""Password hashing, opaque session token generation, and HMAC CSRF helpers."""

import hashlib
import hmac
import secrets
import time
import uuid

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

PASSWORD_MIN_LENGTH = 15
PASSWORD_MAX_LENGTH = 128
PILOT_INVITE_MIN_LENGTH = 12

# OWASP-aligned Argon2id parameters tuned for safe execution on 512 MB free-tier containers.
_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

# Precomputed dummy hash used when a login email does not exist to equalize verification timing.
_DUMMY_PASSWORD_HASH = _password_hasher.hash("CivicPulse-Timing-Equalizer-Secret-Value!")


class PasswordPolicyError(ValueError):
    """Raised when a password violates CivicPulse's length policy."""


def normalize_email(email: str) -> str:
    """Normalize an email address to stripped lowercase."""
    return email.strip().lower()


def validate_password_policy(password: str) -> None:
    """Validate minimum and maximum password length without truncating credentials."""
    if len(password) < PASSWORD_MIN_LENGTH:
        raise PasswordPolicyError(
            f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
        )
    if len(password) > PASSWORD_MAX_LENGTH:
        raise PasswordPolicyError(
            f"Password must not exceed {PASSWORD_MAX_LENGTH} characters."
        )


def hash_password(password: str) -> str:
    """Hash a validated password with Argon2id."""
    validate_password_policy(password)
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> tuple[bool, bool]:
    """Verify a password against an Argon2id hash and report whether rehashing is needed."""
    if not plain_password or len(plain_password) > PASSWORD_MAX_LENGTH:
        return False, False
    try:
        is_valid = _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, False
    return is_valid, _password_hasher.check_needs_rehash(password_hash)


def verify_dummy_password(plain_password: str) -> None:
    """Run Argon2id verification work for unknown emails to mitigate user-enumeration timing."""
    candidate = plain_password[:PASSWORD_MAX_LENGTH] if plain_password else "invalid"
    try:
        _password_hasher.verify(_DUMMY_PASSWORD_HASH, candidate)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        pass


def generate_session_token() -> str:
    """Generate a cryptographically random opaque session token (32 bytes of entropy)."""
    return secrets.token_urlsafe(32)


def hash_session_token(raw_token: str) -> str:
    """Compute the SHA-256 hex digest of an opaque session token for database storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_pre_auth_csrf_token(secret: str, *, issued_at: int | None = None) -> str:
    """Create a timestamped, HMAC-signed pre-authentication CSRF token."""
    nonce = secrets.token_urlsafe(24)
    ts = issued_at if issued_at is not None else int(time.time())
    payload = f"pre:{nonce}:{ts}"
    sig = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{nonce}.{ts}.{sig}"


def verify_pre_auth_csrf_token(
    token: str,
    secret: str,
    *,
    max_age_seconds: int,
    now_ts: int | None = None,
) -> bool:
    """Verify signature and age of a pre-authentication CSRF token."""
    parts = token.split(".")
    if len(parts) != 3:
        return False
    nonce, ts_str, provided_sig = parts
    if not nonce or not ts_str or not provided_sig:
        return False
    try:
        issued_at = int(ts_str)
    except ValueError:
        return False

    current = now_ts if now_ts is not None else int(time.time())
    if issued_at > current + 60 or (current - issued_at) > max_age_seconds:
        return False

    payload = f"pre:{nonce}:{issued_at}"
    expected_sig = hmac.new(
        secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(provided_sig, expected_sig)


def create_session_csrf_token(session_id: uuid.UUID, secret: str) -> str:
    """Derive a session-bound HMAC CSRF token without exposing the session token or hash."""
    payload = f"session:{session_id}"
    return hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_session_csrf_token(token: str, session_id: uuid.UUID, secret: str) -> bool:
    """Verify a session-bound CSRF token in constant time."""
    if not token:
        return False
    expected = create_session_csrf_token(session_id, secret)
    return hmac.compare_digest(token, expected)


def verify_pilot_invite_code(provided_code: str | None, configured_code: str) -> bool:
    """Verify a pilot invitation code in constant time via fixed-length SHA-256 digests."""
    cleaned_expected = configured_code.strip()
    if len(cleaned_expected) < PILOT_INVITE_MIN_LENGTH:
        return False
    cleaned_provided = (provided_code or "").strip()
    if not cleaned_provided:
        return False
    provided_digest = hashlib.sha256(cleaned_provided.encode("utf-8")).digest()
    expected_digest = hashlib.sha256(cleaned_expected.encode("utf-8")).digest()
    return hmac.compare_digest(provided_digest, expected_digest)
