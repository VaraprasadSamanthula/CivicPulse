"""Password hashing, opaque session token generation, and HMAC CSRF helpers."""

import hashlib
import hmac
import re
import secrets
import time
from typing import Literal
import uuid

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

PASSWORD_MIN_LENGTH = 15
CITIZEN_PILOT_PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128
PILOT_INVITE_MIN_LENGTH = 12

PasswordPolicyKind = Literal["privileged", "citizen_pilot"]

_SPECIAL_CHAR_RE = re.compile(r"[^A-Za-z0-9\s]")

# Curated static deny-list of commonly used or easily guessed passwords & cores.
_COMMON_WEAK_PASSWORDS = frozenset(
    {
        "password",
        "password1",
        "password12",
        "password123",
        "password@1",
        "password@123",
        "p@ssword",
        "p@ssw0rd",
        "passw0rd",
        "pass@123",
        "pass@1234",
        "qwerty",
        "qwerty123",
        "qwerty@123",
        "admin",
        "admin123",
        "admin@123",
        "admin@1234",
        "welcome",
        "welcome1",
        "welcome@1",
        "welcome@123",
        "civicpulse",
        "civicpulse1",
        "civicpulse123",
        "civicpulse@1",
        "civicpulse@123",
        "test1234",
        "test@123",
        "test@1234",
        "demo@123",
        "demo@1234",
        "user@123",
        "letmein",
        "changeme",
        "iloveyou",
        "12345678",
        "123456789",
        "1234567890",
        "abc12345",
        "abcd1234",
        "india@123",
    }
)

_WEAK_ALPHA_CORES = frozenset(
    {
        "password",
        "passwrd",
        "pass",
        "qwerty",
        "qwertyui",
        "qwertyuiop",
        "admin",
        "administrator",
        "welcome",
        "civicpulse",
        "letmein",
        "changeme",
        "iloveyou",
        "test",
        "testing",
        "demo",
        "sample",
        "user",
        "citizen",
        "worker",
        "asdf",
        "asdfgh",
        "zxcvbn",
        "abcdef",
        "abcdefgh",
        "india",
    }
)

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


def _is_common_weak_password(password: str) -> bool:
    """Return True if password matches common/predictable patterns or has very low variety."""
    lowered = password.strip().lower()
    if lowered in _COMMON_WEAK_PASSWORDS:
        return True
    if len(set(password)) <= 4:
        return True
    alpha_core = "".join(ch for ch in lowered if ch.isalpha())
    if alpha_core in _WEAK_ALPHA_CORES and len(password) < PASSWORD_MIN_LENGTH:
        return True
    if len(password) < PASSWORD_MIN_LENGTH and (
        "123456" in lowered or "abcdef" in lowered or "qwerty" in lowered
    ):
        return True
    return False


def validate_password_policy(
    password: str,
    *,
    policy: PasswordPolicyKind = "privileged",
) -> None:
    """Validate password strength according to role/registration policy without truncation."""
    if len(password) > PASSWORD_MAX_LENGTH:
        raise PasswordPolicyError(
            f"Password must not exceed {PASSWORD_MAX_LENGTH} characters."
        )

    if policy == "citizen_pilot":
        if len(password) < CITIZEN_PILOT_PASSWORD_MIN_LENGTH:
            raise PasswordPolicyError(
                f"Password must be at least {CITIZEN_PILOT_PASSWORD_MIN_LENGTH} characters long."
            )
        if not any(ch.isupper() for ch in password):
            raise PasswordPolicyError(
                "Password must include at least one uppercase letter."
            )
        if not any(ch.islower() for ch in password):
            raise PasswordPolicyError(
                "Password must include at least one lowercase letter."
            )
        if not any(ch.isdigit() for ch in password):
            raise PasswordPolicyError(
                "Password must include at least one number."
            )
        if not _SPECIAL_CHAR_RE.search(password):
            raise PasswordPolicyError(
                "Password must include at least one special character."
            )
        if _is_common_weak_password(password):
            raise PasswordPolicyError(
                "This password is too common or easily guessed. Please choose a stronger password."
            )
        return

    if len(password) < PASSWORD_MIN_LENGTH:
        raise PasswordPolicyError(
            f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
        )
    if _is_common_weak_password(password):
        raise PasswordPolicyError(
            "This password is too common or easily guessed. Please choose a stronger password."
        )


def hash_password(
    password: str,
    *,
    policy: PasswordPolicyKind = "privileged",
) -> str:
    """Hash a validated password with Argon2id."""
    validate_password_policy(password, policy=policy)
    return _password_hasher.hash(password)


def rehash_verified_password(plain_password: str) -> str:
    """Rehash an already-verified password without applying new composition rules during login."""
    if not plain_password or len(plain_password) > PASSWORD_MAX_LENGTH:
        raise PasswordPolicyError("Invalid password length for rehash.")
    return _password_hasher.hash(plain_password)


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
