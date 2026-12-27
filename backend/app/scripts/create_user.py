"""Authorized bootstrap CLI for creating administrator and field worker accounts.

Security design:
- Passwords are never accepted as command-line arguments (prompted interactively via getpass).
- No default privileged credentials are hardcoded anywhere.
- Requires explicit interactive confirmation before inserting a privileged user.
- Validates department assignment for field workers.
"""

import argparse
import getpass
import sys
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import PasswordPolicyError, hash_password, normalize_email
from app.db.session import DatabaseNotConfiguredError, session_scope
from app.models.department import Department
from app.models.enums import UserRole
from app.models.user import User


class ProvisioningError(ValueError):
    """Raised when privileged account provisioning fails validation."""


def resolve_department_id(db: Session, department_identifier: str | None) -> uuid.UUID | None:
    """Resolve a department by UUID or exact case-insensitive name."""
    if not department_identifier:
        return None

    cleaned = department_identifier.strip()
    try:
        dept_uuid = uuid.UUID(cleaned)
        dept = db.execute(
            select(Department).where(Department.id == dept_uuid, Department.is_active.is_(True))
        ).scalar_one_or_none()
    except ValueError:
        dept = db.execute(
            select(Department).where(
                Department.name.ilike(cleaned),
                Department.is_active.is_(True),
            )
        ).scalar_one_or_none()

    if dept is None:
        raise ProvisioningError(f"Active department {department_identifier!r} was not found.")
    return dept.id


def provision_privileged_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
    role: UserRole,
    department_identifier: str | None = None,
) -> User:
    """Create a privileged admin or field_worker account with validated inputs and Argon2id hash."""
    if role not in (UserRole.ADMIN, UserRole.FIELD_WORKER):
        raise ProvisioningError(
            "Only 'admin' and 'field_worker' roles may be provisioned with this utility."
        )

    cleaned_name = " ".join(full_name.split())
    if len(cleaned_name) < 2:
        raise ProvisioningError("Full name must be at least 2 characters.")

    normalized_email = normalize_email(email)
    if "@" not in normalized_email or "." not in normalized_email.split("@")[-1]:
        raise ProvisioningError("A valid email address is required.")

    existing = db.execute(
        select(User.id).where(User.email == normalized_email)
    ).scalar_one_or_none()
    if existing is not None:
        raise ProvisioningError(
            f"An account with email {normalized_email!r} already exists."
        )

    department_id: uuid.UUID | None = None
    if role == UserRole.FIELD_WORKER:
        if not department_identifier:
            raise ProvisioningError(
                "A valid --department (name or UUID) is required for field_worker accounts."
            )
        department_id = resolve_department_id(db, department_identifier)
    elif department_identifier:
        department_id = resolve_department_id(db, department_identifier)

    try:
        password_hash = hash_password(password)
    except PasswordPolicyError as exc:
        raise ProvisioningError(str(exc)) from exc

    user = User(
        full_name=cleaned_name,
        email=normalized_email,
        password_hash=password_hash,
        role=role.value,
        department_id=department_id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Provision an authorized CivicPulse administrator or field_worker account."
    )
    parser.add_argument(
        "--role",
        required=True,
        choices=[UserRole.ADMIN.value, UserRole.FIELD_WORKER.value],
        help="Privileged role to assign (admin or field_worker).",
    )
    parser.add_argument("--email", required=True, help="Account email address.")
    parser.add_argument("--full-name", required=True, help="Full name of the account holder.")
    parser.add_argument(
        "--department",
        default=None,
        help="Department name or UUID (required for field_worker).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Interactive CLI entrypoint for privileged user provisioning."""
    args = _build_parser().parse_args(argv)
    role = UserRole(args.role)
    normalized_email = normalize_email(args.email)

    password = getpass.getpass("Enter password (min 15 chars): ")
    confirm_password = getpass.getpass("Confirm password: ")
    if password != confirm_password:
        print("Error: Passwords do not match.", file=sys.stderr)
        return 1

    print(
        f"About to provision privileged account:\n"
        f"  Role: {role.value}\n"
        f"  Email: {normalized_email}\n"
        f"  Full Name: {' '.join(args.full_name.split())}"
    )
    if args.department:
        print(f"  Department: {args.department}")

    confirmation = input("Type 'CREATE' to confirm: ").strip()
    if confirmation != "CREATE":
        print("Provisioning cancelled.")
        return 1

    settings = get_settings()
    try:
        with session_scope(settings) as db:
            user = provision_privileged_user(
                db,
                full_name=args.full_name,
                email=normalized_email,
                password=password,
                role=role,
                department_identifier=args.department,
            )
            created_id = user.id
    except DatabaseNotConfiguredError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except ProvisioningError as exc:
        print(f"Validation error: {exc}", file=sys.stderr)
        return 1

    print(f"Provisioned {role.value} account {normalized_email} (id={created_id}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
