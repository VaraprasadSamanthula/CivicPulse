"""Centralized complaint lifecycle transition matrix, audit logging, and notification helpers."""

from datetime import datetime, timezone
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.complaint import Complaint
from app.models.enums import ComplaintStatus, UserRole
from app.models.notification import Notification
from app.models.status_history import StatusHistory
from app.models.user import User

ALLOWED_TRANSITIONS: dict[tuple[str, str], frozenset[str]] = {
    (ComplaintStatus.REPORTED.value, ComplaintStatus.UNDER_REVIEW.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.REPORTED.value, ComplaintStatus.ASSIGNED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.REPORTED.value, ComplaintStatus.REJECTED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.REPORTED.value, ComplaintStatus.DUPLICATE.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.UNDER_REVIEW.value, ComplaintStatus.ASSIGNED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.UNDER_REVIEW.value, ComplaintStatus.REJECTED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.UNDER_REVIEW.value, ComplaintStatus.DUPLICATE.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.REOPENED.value, ComplaintStatus.UNDER_REVIEW.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.REOPENED.value, ComplaintStatus.ASSIGNED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.REOPENED.value, ComplaintStatus.REJECTED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.REOPENED.value, ComplaintStatus.DUPLICATE.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.ASSIGNED.value, ComplaintStatus.IN_PROGRESS.value): frozenset(
        {UserRole.FIELD_WORKER.value, UserRole.ADMIN.value}
    ),
    (ComplaintStatus.ASSIGNED.value, ComplaintStatus.ASSIGNED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.ASSIGNED.value, ComplaintStatus.DUPLICATE.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.ASSIGNED.value, ComplaintStatus.REJECTED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.IN_PROGRESS.value, ComplaintStatus.PENDING_VERIFICATION.value): frozenset(
        {UserRole.FIELD_WORKER.value}
    ),
    (ComplaintStatus.IN_PROGRESS.value, ComplaintStatus.ASSIGNED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.PENDING_VERIFICATION.value, ComplaintStatus.RESOLVED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.PENDING_VERIFICATION.value, ComplaintStatus.IN_PROGRESS.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.PENDING_VERIFICATION.value, ComplaintStatus.ASSIGNED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.RESOLVED.value, ComplaintStatus.CLOSED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.RESOLVED.value, ComplaintStatus.REOPENED.value): frozenset({UserRole.ADMIN.value}),
    (ComplaintStatus.DUPLICATE.value, ComplaintStatus.UNDER_REVIEW.value): frozenset({UserRole.ADMIN.value}),
}


class LifecycleTransitionError(Exception):
    """Raised when a complaint state transition violates workflow or role rules."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_and_apply_transition(
    db: Session,
    *,
    complaint: Complaint,
    new_status: ComplaintStatus,
    actor: User,
    remarks: str | None = None,
) -> str:
    """Validate actor & lifecycle rules, mutate complaint.status, and append StatusHistory."""
    previous_status = complaint.status
    target_status = new_status.value
    allowed_roles = ALLOWED_TRANSITIONS.get((previous_status, target_status))

    if allowed_roles is None:
        raise LifecycleTransitionError(
            f"Invalid lifecycle transition from {previous_status} to {target_status}.",
            status_code=400,
        )
    if actor.role not in allowed_roles:
        raise LifecycleTransitionError(
            f"Role '{actor.role}' is not authorized for transition {previous_status} -> {target_status}.",
            status_code=403,
        )

    complaint.status = target_status
    if target_status == ComplaintStatus.RESOLVED.value and complaint.resolved_at is None:
        complaint.resolved_at = datetime.now(timezone.utc)

    history = StatusHistory(
        complaint_id=complaint.id,
        previous_status=previous_status,
        new_status=target_status,
        changed_by_id=actor.id,
        remarks=remarks,
    )
    db.add(history)
    return previous_status


def record_audit_log(
    db: Session,
    *,
    entity_type: str,
    entity_id: uuid.UUID | None,
    actor_id: uuid.UUID,
    action_type: str,
    complaint_id: uuid.UUID | None = None,
    reason: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an internal operational/governance audit entry."""
    entry = AuditLog(
        complaint_id=complaint_id,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_id=actor_id,
        action_type=action_type,
        reason=reason,
        details=details,
    )
    db.add(entry)
    return entry


def create_notification_idempotent(
    db: Session,
    *,
    recipient_id: uuid.UUID,
    notification_type: str,
    title: str,
    message: str,
    complaint_id: uuid.UUID | None = None,
    dedupe_key: str | None = None,
) -> None:
    """Insert an in-app notification safely with ON CONFLICT DO NOTHING deduplication."""
    stmt = pg_insert(Notification).values(
        recipient_id=recipient_id,
        complaint_id=complaint_id,
        notification_type=notification_type,
        dedupe_key=dedupe_key,
        title=title[:200],
        message=message,
        is_read=False,
    )
    if dedupe_key:
        stmt = stmt.on_conflict_do_nothing(
            index_elements=["recipient_id", "dedupe_key"],
            index_where=Notification.dedupe_key.is_not(None),
        )
    db.execute(stmt)


def notify_active_admins(
    db: Session,
    *,
    notification_type: str,
    title: str,
    message: str,
    complaint_id: uuid.UUID | None = None,
    dedupe_key_prefix: str | None = None,
) -> None:
    """Notify all active administrators safely without duplicate notifications on retries."""
    admin_ids = list(
        db.execute(
            select(User.id).where(
                User.role == UserRole.ADMIN.value,
                User.is_active.is_(True),
            )
        ).scalars()
    )
    for admin_id in admin_ids:
        dedupe_key = f"{dedupe_key_prefix}:{admin_id}" if dedupe_key_prefix else None
        create_notification_idempotent(
            db,
            recipient_id=admin_id,
            complaint_id=complaint_id,
            notification_type=notification_type,
            title=title,
            message=message,
            dedupe_key=dedupe_key,
        )
