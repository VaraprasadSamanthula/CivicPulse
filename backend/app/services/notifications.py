"""In-app notification listing, read tracking, and overdue escalation evaluation."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import desc, func, select, update
from sqlalchemy.orm import Session

from app.models.assignment import Assignment
from app.models.complaint import Complaint
from app.models.enums import ComplaintStatus
from app.models.notification import Notification
from app.models.user import User
from app.schemas.phase5 import (
    NotificationListResponse,
    NotificationMarkAllResponse,
    NotificationRead,
)
from app.services.complaints import DomainError
from app.services.lifecycle import (
    create_notification_idempotent,
    notify_active_admins,
)

TERMINAL_OR_RESOLVED_STATUSES = {
    ComplaintStatus.RESOLVED.value,
    ComplaintStatus.CLOSED.value,
    ComplaintStatus.REJECTED.value,
    ComplaintStatus.DUPLICATE.value,
}


def evaluate_overdue_escalations(db: Session, *, limit: int = 20) -> int:
    """Detect active overdue complaints once and send idempotent escalation notifications."""
    now_utc = datetime.now(timezone.utc)
    overdue_complaints = list(
        db.execute(
            select(Complaint)
            .where(
                Complaint.due_at.is_not(None),
                Complaint.due_at < now_utc,
                Complaint.overdue_notified_at.is_(None),
                Complaint.status.notin_(TERMINAL_OR_RESOLVED_STATUSES),
            )
            .limit(limit)
        ).scalars()
    )
    if not overdue_complaints:
        return 0

    escalated = 0
    for complaint in overdue_complaints:
        complaint.overdue_notified_at = now_utc
        notify_active_admins(
            db,
            notification_type="OVERDUE_ESCALATION",
            title=f"Overdue complaint: {complaint.reference_code}",
            message=(
                f"Complaint {complaint.reference_code} ({complaint.title}) passed its target due date."
            ),
            complaint_id=complaint.id,
            dedupe_key_prefix=f"overdue:{complaint.id}",
        )
        active_assignment = db.execute(
            select(Assignment).where(
                Assignment.complaint_id == complaint.id,
                Assignment.is_active.is_(True),
                Assignment.field_worker_id.is_not(None),
            )
        ).scalar_one_or_none()
        if active_assignment and active_assignment.field_worker_id:
            create_notification_idempotent(
                db,
                recipient_id=active_assignment.field_worker_id,
                complaint_id=complaint.id,
                notification_type="OVERDUE_TASK",
                title=f"Overdue task: {complaint.reference_code}",
                message=f"Assigned issue {complaint.reference_code} is overdue and needs attention.",
                dedupe_key=f"overdue:{complaint.id}:{active_assignment.field_worker_id}",
            )
        escalated += 1

    db.commit()
    return escalated


def list_user_notifications(
    db: Session,
    *,
    current_user: User,
    unread_only: bool = False,
    limit: int = 30,
) -> NotificationListResponse:
    """List notifications belonging strictly to current_user alongside live unread count."""
    conditions = [Notification.recipient_id == current_user.id]
    if unread_only:
        conditions.append(Notification.is_read.is_(False))

    unread_count = int(
        db.execute(
            select(func.count(Notification.id)).where(
                Notification.recipient_id == current_user.id,
                Notification.is_read.is_(False),
            )
        ).scalar_one()
    )
    total = int(
        db.execute(select(func.count(Notification.id)).where(*conditions)).scalar_one()
    )
    rows = list(
        db.execute(
            select(Notification)
            .where(*conditions)
            .order_by(desc(Notification.created_at))
            .limit(limit)
        ).scalars()
    )
    items = [
        NotificationRead(
            id=row.id,
            complaint_id=row.complaint_id,
            notification_type=row.notification_type,
            title=row.title,
            message=row.message,
            is_read=row.is_read,
            created_at=row.created_at,
            read_at=row.read_at,
        )
        for row in rows
    ]
    return NotificationListResponse(items=items, unread_count=unread_count, total=total)


def mark_notification_read(
    db: Session,
    *,
    notification_id: uuid.UUID,
    current_user: User,
) -> NotificationRead:
    """Mark one user-owned notification as read."""
    row = db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.recipient_id == current_user.id,
        )
    ).scalar_one_or_none()
    if row is None:
        raise DomainError("Notification not found.", status_code=404)

    if not row.is_read:
        row.is_read = True
        row.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(row)

    return NotificationRead(
        id=row.id,
        complaint_id=row.complaint_id,
        notification_type=row.notification_type,
        title=row.title,
        message=row.message,
        is_read=row.is_read,
        created_at=row.created_at,
        read_at=row.read_at,
    )


def mark_all_notifications_read(
    db: Session,
    *,
    current_user: User,
) -> NotificationMarkAllResponse:
    """Mark all unread notifications for current_user as read."""
    now_utc = datetime.now(timezone.utc)
    result = db.execute(
        update(Notification)
        .where(
            Notification.recipient_id == current_user.id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True, read_at=now_utc)
    )
    db.commit()
    return NotificationMarkAllResponse(
        updated_count=int(result.rowcount or 0),
        unread_count=0,
    )
