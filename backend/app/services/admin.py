"""Administrator governance, triage, smart priority, assignment, and resolution verification services."""

from datetime import datetime, timedelta, timezone
import uuid

from geoalchemy2 import Geometry
from geoalchemy2.functions import ST_X, ST_Y
from sqlalchemy import asc, cast, desc, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.security import PasswordPolicyError, hash_password, normalize_email
from app.models.assignment import Assignment
from app.models.audit_log import AuditLog
from app.models.category import Category
from app.models.complaint import Complaint
from app.models.complaint_image import ComplaintImage
from app.models.complaint_support import ComplaintSupport
from app.models.department import Department
from app.models.enums import (
    ComplaintPriority,
    ComplaintStatus,
    ImagePurpose,
    ReopenRequestStatus,
    ResolutionSubmissionStatus,
    UserRole,
)
from app.models.reopen_request import ReopenRequest
from app.models.resolution_submission import ResolutionSubmission
from app.models.session import Session as SessionModel
from app.models.user import User
from app.schemas.complaints import (
    ComplaintImageRead,
    ComplaintSummaryRead,
    FeedbackRead,
    ReopenRequestRead,
    StatusHistoryRead,
)
from app.schemas.phase5 import (
    AdminAssignRequest,
    AdminComplaintDetailRead,
    AdminComplaintListResponse,
    AdminDashboardResponse,
    AdminDuplicateLinkRequest,
    AdminDuplicateUnlinkRequest,
    AdminDueDateUpdateRequest,
    AdminPriorityUpdateRequest,
    AdminReopenDecisionRequest,
    AdminTriageRequest,
    AdminVerificationDecisionRequest,
    AssignmentSummaryRead,
    AuditLogRead,
    CategoryCreateRequest,
    CategoryManageItem,
    CategoryUpdateRequest,
    DepartmentCreateRequest,
    DepartmentManageItem,
    DepartmentUpdateRequest,
    DepartmentWorkloadItem,
    FieldWorkerManageItem,
    FieldWorkerProvisionRequest,
    FieldWorkerUpdateRequest,
    ResolutionSubmissionRead,
)
from app.services.complaints import (
    DomainError,
    _escape_like,
    _load_complaint_counts,
    _to_complaint_summary,
)
from app.services.lifecycle import (
    LifecycleTransitionError,
    create_notification_idempotent,
    notify_active_admins,
    record_audit_log,
    validate_and_apply_transition,
)
from app.services.notifications import TERMINAL_OR_RESOLVED_STATUSES, evaluate_overdue_escalations
from app.services.priority import calculate_priority_score

OPEN_WORKLOAD_STATUSES = {
    ComplaintStatus.REPORTED.value,
    ComplaintStatus.UNDER_REVIEW.value,
    ComplaintStatus.ASSIGNED.value,
    ComplaintStatus.IN_PROGRESS.value,
    ComplaintStatus.PENDING_VERIFICATION.value,
    ComplaintStatus.REOPENED.value,
}


def _recalculate_complaint_priority(
    db: Session,
    complaint: Complaint,
    *,
    now_utc: datetime | None = None,
) -> None:
    """Recompute deterministic priority score & breakdown; preserve manual override."""
    category = complaint.category or db.get(Category, complaint.category_id)
    support_count = int(
        db.execute(
            select(func.count(ComplaintSupport.id)).where(
                ComplaintSupport.complaint_id == complaint.id
            )
        ).scalar_one()
    )
    calc = calculate_priority_score(
        category_weight=category.default_severity_weight if category else 20,
        confirmed_severity=complaint.confirmed_severity,
        support_count=support_count,
        created_at=complaint.created_at,
        due_at=complaint.due_at,
        target_resolution_hours=category.target_resolution_hours if category else 72,
        status=complaint.status,
        reopened_count=complaint.reopened_count,
        now_utc=now_utc,
    )
    complaint.priority_score = calc.score
    complaint.suggested_priority = calc.suggested_priority.value
    complaint.priority_breakdown = calc.breakdown
    if complaint.priority_overridden_by_id is None:
        complaint.priority = calc.suggested_priority.value
        complaint.priority_updated_at = now_utc or datetime.now(timezone.utc)


def _is_complaint_overdue(complaint: Complaint, now_utc: datetime | None = None) -> bool:
    if complaint.due_at is None or complaint.status in TERMINAL_OR_RESOLVED_STATUSES:
        return False
    ref = now_utc or datetime.now(timezone.utc)
    due_aware = (
        complaint.due_at
        if complaint.due_at.tzinfo is not None
        else complaint.due_at.replace(tzinfo=timezone.utc)
    )
    return ref > due_aware


def _deactivate_active_assignments(
    db: Session, *, complaint_id: uuid.UUID, reason: str, now_utc: datetime
) -> list[uuid.UUID]:
    """Close any active assignment for complaint_id cleanly and return deactivated worker IDs."""
    active_rows = list(
        db.execute(
            select(Assignment).where(
                Assignment.complaint_id == complaint_id,
                Assignment.is_active.is_(True),
            )
        ).scalars()
    )
    worker_ids: list[uuid.UUID] = []
    for row in active_rows:
        row.is_active = False
        row.completed_at = now_utc
        row.reassignment_reason = reason
        if row.field_worker_id:
            worker_ids.append(row.field_worker_id)
    return worker_ids


def _load_full_admin_complaint(
    db: Session, complaint_id: uuid.UUID, *, lock_for_update: bool = False
) -> Complaint:
    stmt = (
        select(Complaint)
        .options(
            selectinload(Complaint.citizen),
            selectinload(Complaint.category),
            selectinload(Complaint.department),
            selectinload(Complaint.images),
            selectinload(Complaint.status_history),
            selectinload(Complaint.assignments).selectinload(Assignment.department),
            selectinload(Complaint.assignments).selectinload(Assignment.field_worker),
            selectinload(Complaint.assignments).selectinload(Assignment.assigned_by),
            selectinload(Complaint.resolution_submissions).selectinload(ResolutionSubmission.submitted_by),
            selectinload(Complaint.resolution_submissions).selectinload(ResolutionSubmission.reviewed_by),
            selectinload(Complaint.resolution_submissions).selectinload(ResolutionSubmission.images),
            selectinload(Complaint.feedback_entries),
            selectinload(Complaint.reopen_requests),
            selectinload(Complaint.audit_logs).selectinload(AuditLog.actor),
        )
        .where(Complaint.id == complaint_id)
    )
    if lock_for_update:
        stmt = stmt.with_for_update()
    complaint = db.execute(stmt).scalar_one_or_none()
    if complaint is None:
        raise DomainError("Complaint not found.", status_code=404)
    return complaint


def _serialize_admin_complaint_detail(
    db: Session, complaint: Complaint, api_prefix: str
) -> AdminComplaintDetailRead:
    geom_col = cast(Complaint.location, Geometry(geometry_type="POINT", srid=4326))
    coords = db.execute(
        select(ST_Y(geom_col), ST_X(geom_col)).where(Complaint.id == complaint.id)
    ).one()
    support_count = int(
        db.execute(
            select(func.count(ComplaintSupport.id)).where(
                ComplaintSupport.complaint_id == complaint.id
            )
        ).scalar_one()
    )
    now_utc = datetime.now(timezone.utc)

    images = [
        ComplaintImageRead(
            id=img.id,
            complaint_id=img.complaint_id,
            content_type=img.content_type,
            file_size_bytes=img.file_size_bytes,
            width=img.width,
            height=img.height,
            purpose=ImagePurpose(img.purpose),
            image_url=f"{api_prefix}/admin/complaints/{complaint.id}/images/{img.id}",
            created_at=img.created_at,
        )
        for img in complaint.images
    ]
    image_by_id = {img.id: img for img in images}

    assignments = [
        AssignmentSummaryRead(
            id=a.id,
            complaint_id=a.complaint_id,
            department_id=a.department_id,
            department_name=a.department.name if a.department else "Unknown",
            field_worker_id=a.field_worker_id,
            field_worker_name=a.field_worker.full_name if a.field_worker else None,
            field_worker_email=a.field_worker.email if a.field_worker else None,
            assigned_by_id=a.assigned_by_id,
            assigned_by_name=a.assigned_by.full_name if a.assigned_by else "Admin",
            assigned_at=a.assigned_at,
            completed_at=a.completed_at,
            due_at=a.due_at,
            is_active=a.is_active,
            notes=a.notes,
            reassignment_reason=a.reassignment_reason,
        )
        for a in sorted(complaint.assignments, key=lambda x: x.assigned_at, reverse=True)
    ]

    submissions = [
        ResolutionSubmissionRead(
            id=s.id,
            complaint_id=s.complaint_id,
            assignment_id=s.assignment_id,
            submitted_by_id=s.submitted_by_id,
            submitted_by_name=s.submitted_by.full_name if s.submitted_by else "Worker",
            attempt_number=s.attempt_number,
            resolution_notes=s.resolution_notes,
            photo_exception_reason=s.photo_exception_reason,
            status=ResolutionSubmissionStatus(s.status),
            reviewed_by_id=s.reviewed_by_id,
            reviewed_by_name=s.reviewed_by.full_name if s.reviewed_by else None,
            review_notes=s.review_notes,
            submitted_at=s.submitted_at,
            reviewed_at=s.reviewed_at,
            images=[image_by_id[img.id] for img in s.images if img.id in image_by_id],
        )
        for s in sorted(complaint.resolution_submissions, key=lambda x: x.attempt_number, reverse=True)
    ]

    audit_logs = [
        AuditLogRead(
            id=log.id,
            complaint_id=log.complaint_id,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            actor_id=log.actor_id,
            actor_name=log.actor.full_name if log.actor else "System",
            actor_role=log.actor.role if log.actor else "admin",
            action_type=log.action_type,
            reason=log.reason,
            details=log.details,
            created_at=log.created_at,
        )
        for log in sorted(complaint.audit_logs, key=lambda x: x.created_at, reverse=True)
    ]

    return AdminComplaintDetailRead(
        id=complaint.id,
        reference_code=complaint.reference_code,
        title=complaint.title,
        description=complaint.description,
        status=ComplaintStatus(complaint.status),
        priority=ComplaintPriority(complaint.priority),
        confirmed_severity=(
            ComplaintPriority(complaint.confirmed_severity)
            if complaint.confirmed_severity
            else None
        ),
        suggested_priority=ComplaintPriority(complaint.suggested_priority),
        priority_score=complaint.priority_score,
        priority_breakdown=complaint.priority_breakdown,
        priority_override_reason=complaint.priority_override_reason,
        priority_updated_at=complaint.priority_updated_at,
        category_id=complaint.category_id,
        category_name=complaint.category.name if complaint.category else "Unknown",
        department_id=complaint.department_id,
        department_name=complaint.department.name if complaint.department else None,
        address_text=complaint.address_text,
        is_community_visible=complaint.is_community_visible,
        support_count=support_count,
        image_count=len(images),
        citizen_id=complaint.citizen_id,
        citizen_name=complaint.citizen.full_name if complaint.citizen else "Citizen",
        citizen_email=complaint.citizen.email if complaint.citizen else "",
        latitude=float(coords[0]),
        longitude=float(coords[1]),
        due_at=complaint.due_at,
        is_overdue=_is_complaint_overdue(complaint, now_utc),
        reopened_count=complaint.reopened_count,
        reopened_at=complaint.reopened_at,
        rejected_reason=complaint.rejected_reason,
        internal_notes=complaint.internal_notes,
        duplicate_of_id=complaint.duplicate_of_id,
        duplicate_link_reason=complaint.duplicate_link_reason,
        duplicate_linked_at=complaint.duplicate_linked_at,
        requires_resolution_photo=(
            complaint.category.requires_resolution_photo if complaint.category else True
        ),
        images=images,
        status_history=[
            StatusHistoryRead(
                id=h.id,
                previous_status=(
                    ComplaintStatus(h.previous_status) if h.previous_status else None
                ),
                new_status=ComplaintStatus(h.new_status),
                remarks=h.remarks,
                created_at=h.created_at,
            )
            for h in complaint.status_history
        ],
        assignments=assignments,
        resolution_submissions=submissions,
        feedback_entries=[
            FeedbackRead(
                id=f.id,
                complaint_id=f.complaint_id,
                citizen_id=f.citizen_id,
                resolution_cycle=f.resolution_cycle,
                rating=f.rating,
                comment=f.comment,
                created_at=f.created_at,
            )
            for f in complaint.feedback_entries
        ],
        reopen_requests=[
            ReopenRequestRead(
                id=r.id,
                complaint_id=r.complaint_id,
                requested_by_id=r.requested_by_id,
                reason=r.reason,
                status=ReopenRequestStatus(r.status),
                review_reason=r.review_reason,
                created_at=r.created_at,
                reviewed_at=r.reviewed_at,
            )
            for r in complaint.reopen_requests
        ],
        audit_logs=audit_logs,
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
        resolved_at=complaint.resolved_at,
    )


def get_admin_dashboard(db: Session) -> AdminDashboardResponse:
    """Compute real database metrics and triage queues for the administrator dashboard."""
    evaluate_overdue_escalations(db)
    now_utc = datetime.now(timezone.utc)

    status_rows = db.execute(
        select(Complaint.status, func.count(Complaint.id)).group_by(Complaint.status)
    ).all()
    counts_by_status = {status_val: int(cnt) for status_val, cnt in status_rows}
    total = sum(counts_by_status.values())
    reported = counts_by_status.get(ComplaintStatus.REPORTED.value, 0)
    under_review = counts_by_status.get(ComplaintStatus.UNDER_REVIEW.value, 0)
    reopened = counts_by_status.get(ComplaintStatus.REOPENED.value, 0)
    assigned = counts_by_status.get(ComplaintStatus.ASSIGNED.value, 0)
    in_progress = counts_by_status.get(ComplaintStatus.IN_PROGRESS.value, 0)
    pending_verif = counts_by_status.get(ComplaintStatus.PENDING_VERIFICATION.value, 0)
    resolved = counts_by_status.get(ComplaintStatus.RESOLVED.value, 0) + counts_by_status.get(
        ComplaintStatus.CLOSED.value, 0
    )

    overdue_count = int(
        db.execute(
            select(func.count(Complaint.id)).where(
                Complaint.due_at.is_not(None),
                Complaint.due_at < now_utc,
                Complaint.status.notin_(TERMINAL_OR_RESOLVED_STATUSES),
            )
        ).scalar_one()
    )
    high_priority_count = int(
        db.execute(
            select(func.count(Complaint.id)).where(
                Complaint.priority.in_(
                    [ComplaintPriority.HIGH.value, ComplaintPriority.CRITICAL.value]
                ),
                Complaint.status.in_(OPEN_WORKLOAD_STATUSES),
            )
        ).scalar_one()
    )
    active_workers = int(
        db.execute(
            select(func.count(User.id)).where(
                User.role == UserRole.FIELD_WORKER.value,
                User.is_active.is_(True),
            )
        ).scalar_one()
    )

    # Department workload summary
    departments = list(
        db.execute(select(Department).order_by(asc(Department.name))).scalars()
    )
    dept_open_rows = db.execute(
        select(Complaint.department_id, func.count(Complaint.id))
        .where(Complaint.status.in_(OPEN_WORKLOAD_STATUSES))
        .group_by(Complaint.department_id)
    ).all()
    dept_open_map = {did: int(cnt) for did, cnt in dept_open_rows if did}

    dept_overdue_rows = db.execute(
        select(Complaint.department_id, func.count(Complaint.id))
        .where(
            Complaint.due_at.is_not(None),
            Complaint.due_at < now_utc,
            Complaint.status.notin_(TERMINAL_OR_RESOLVED_STATUSES),
        )
        .group_by(Complaint.department_id)
    ).all()
    dept_overdue_map = {did: int(cnt) for did, cnt in dept_overdue_rows if did}

    dept_worker_rows = db.execute(
        select(User.department_id, func.count(User.id))
        .where(
            User.role == UserRole.FIELD_WORKER.value,
            User.is_active.is_(True),
        )
        .group_by(User.department_id)
    ).all()
    dept_worker_map = {did: int(cnt) for did, cnt in dept_worker_rows if did}

    workload = [
        DepartmentWorkloadItem(
            department_id=d.id,
            department_name=d.name,
            is_active=d.is_active,
            open_complaints=dept_open_map.get(d.id, 0),
            overdue_complaints=dept_overdue_map.get(d.id, 0),
            active_workers=dept_worker_map.get(d.id, 0),
        )
        for d in departments
    ]

    recent = list(
        db.execute(
            select(Complaint)
            .options(selectinload(Complaint.category), selectinload(Complaint.department))
            .order_by(desc(Complaint.created_at))
            .limit(5)
        ).scalars()
    )
    prio = list(
        db.execute(
            select(Complaint)
            .options(selectinload(Complaint.category), selectinload(Complaint.department))
            .where(Complaint.status.in_(OPEN_WORKLOAD_STATUSES))
            .order_by(desc(Complaint.priority_score), asc(Complaint.created_at))
            .limit(5)
        ).scalars()
    )
    verif = list(
        db.execute(
            select(Complaint)
            .options(selectinload(Complaint.category), selectinload(Complaint.department))
            .where(Complaint.status == ComplaintStatus.PENDING_VERIFICATION.value)
            .order_by(asc(Complaint.updated_at))
            .limit(5)
        ).scalars()
    )

    all_ids = list({c.id for c in recent + prio + verif})
    sup_map, img_map = _load_complaint_counts(db, all_ids)

    return AdminDashboardResponse(
        total_complaints=total,
        reported_complaints=reported,
        awaiting_triage_complaints=reported + under_review + reopened,
        assigned_complaints=assigned,
        in_progress_complaints=in_progress,
        pending_verification_complaints=pending_verif,
        resolved_complaints=resolved,
        reopened_complaints=reopened,
        overdue_complaints=overdue_count,
        high_priority_complaints=high_priority_count,
        active_field_workers=active_workers,
        department_workload=workload,
        recent_complaints=[
            _to_complaint_summary(c, sup_map.get(c.id, 0), img_map.get(c.id, 0))
            for c in recent
        ],
        priority_queue=[
            _to_complaint_summary(c, sup_map.get(c.id, 0), img_map.get(c.id, 0))
            for c in prio
        ],
        verification_queue=[
            _to_complaint_summary(c, sup_map.get(c.id, 0), img_map.get(c.id, 0))
            for c in verif
        ],
    )


def list_admin_complaints(
    db: Session,
    *,
    search: str | None = None,
    category_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    priority: ComplaintPriority | None = None,
    status_filter: ComplaintStatus | None = None,
    overdue_only: bool = False,
    reopened_only: bool = False,
    sort: str = "priority_desc",
    page: int = 1,
    page_size: int = 15,
) -> AdminComplaintListResponse:
    """List paginated complaints across the organization for administrator triage."""
    now_utc = datetime.now(timezone.utc)
    conditions = []
    if category_id is not None:
        conditions.append(Complaint.category_id == category_id)
    if department_id is not None:
        conditions.append(Complaint.department_id == department_id)
    if priority is not None:
        conditions.append(Complaint.priority == priority.value)
    if status_filter is not None:
        conditions.append(Complaint.status == status_filter.value)
    if overdue_only:
        conditions.extend(
            [
                Complaint.due_at.is_not(None),
                Complaint.due_at < now_utc,
                Complaint.status.notin_(TERMINAL_OR_RESOLVED_STATUSES),
            ]
        )
    if reopened_only:
        conditions.append(
            or_(
                Complaint.status == ComplaintStatus.REOPENED.value,
                Complaint.reopened_count > 0,
            )
        )
    if search:
        cleaned = search.strip()
        if cleaned:
            pattern = f"%{_escape_like(cleaned)}%"
            conditions.append(
                or_(
                    Complaint.reference_code.ilike(pattern, escape="\\"),
                    Complaint.title.ilike(pattern, escape="\\"),
                )
            )

    total = int(
        db.execute(select(func.count(Complaint.id)).where(*conditions)).scalar_one()
    )
    order_clauses = (
        [asc(Complaint.created_at)]
        if sort == "oldest"
        else [asc(Complaint.due_at), desc(Complaint.priority_score)]
        if sort == "due_soon"
        else [desc(Complaint.created_at)]
        if sort == "newest"
        else [desc(Complaint.priority_score), asc(Complaint.created_at)]
    )
    rows = list(
        db.execute(
            select(Complaint)
            .options(selectinload(Complaint.category), selectinload(Complaint.department))
            .where(*conditions)
            .order_by(*order_clauses)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).scalars()
    )
    sup_map, img_map = _load_complaint_counts(db, [c.id for c in rows])
    items: list[ComplaintSummaryRead] = [
        _to_complaint_summary(c, sup_map.get(c.id, 0), img_map.get(c.id, 0))
        for c in rows
    ]
    return AdminComplaintListResponse(items=items, total=total, page=page, page_size=page_size)


def get_admin_complaint_detail(
    db: Session, *, complaint_id: uuid.UUID, api_prefix: str
) -> AdminComplaintDetailRead:
    complaint = _load_full_admin_complaint(db, complaint_id)
    return _serialize_admin_complaint_detail(db, complaint, api_prefix)


def get_admin_complaint_image_record(
    db: Session, *, complaint_id: uuid.UUID, image_id: uuid.UUID
) -> ComplaintImage:
    row = db.execute(
        select(ComplaintImage).where(
            ComplaintImage.id == image_id,
            ComplaintImage.complaint_id == complaint_id,
        )
    ).scalar_one_or_none()
    if row is None:
        raise DomainError("Complaint image not found.", status_code=404)
    return row


def triage_complaint(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    admin_user: User,
    payload: AdminTriageRequest,
    api_prefix: str,
) -> AdminComplaintDetailRead:
    """Execute admin triage action: start review, transfer department, update internal notes, or reject."""
    now_utc = datetime.now(timezone.utc)
    complaint = _load_full_admin_complaint(db, complaint_id, lock_for_update=True)

    if payload.internal_notes is not None:
        complaint.internal_notes = payload.internal_notes.strip() or None

    try:
        if payload.action == "start_review":
            if payload.confirmed_severity is not None:
                complaint.confirmed_severity = payload.confirmed_severity.value
            if complaint.status in {
                ComplaintStatus.REPORTED.value,
                ComplaintStatus.REOPENED.value,
            }:
                validate_and_apply_transition(
                    db,
                    complaint=complaint,
                    new_status=ComplaintStatus.UNDER_REVIEW,
                    actor=admin_user,
                    remarks=payload.reason or "Complaint moved to administrative review.",
                )
            _recalculate_complaint_priority(db, complaint, now_utc=now_utc)
            record_audit_log(
                db,
                complaint_id=complaint.id,
                entity_type="complaint",
                entity_id=complaint.id,
                actor_id=admin_user.id,
                action_type="COMPLAINT_REVIEWED",
                reason=payload.reason,
                details={"confirmed_severity": complaint.confirmed_severity},
            )
            create_notification_idempotent(
                db,
                recipient_id=complaint.citizen_id,
                complaint_id=complaint.id,
                notification_type="COMPLAINT_UNDER_REVIEW",
                title=f"Complaint under review: {complaint.reference_code}",
                message="An administrator has started reviewing your submitted civic issue.",
                dedupe_key=f"review:{complaint.id}:{complaint.reopened_count}",
            )
        elif payload.action == "transfer_department":
            if not payload.department_id:
                raise DomainError("Target department_id is required.", status_code=400)
            dept = db.execute(
                select(Department).where(
                    Department.id == payload.department_id,
                    Department.is_active.is_(True),
                )
            ).scalar_one_or_none()
            if dept is None:
                raise DomainError("Active target department was not found.", status_code=404)
            prev_dept_id = str(complaint.department_id) if complaint.department_id else None
            complaint.department_id = dept.id
            complaint.department = dept
            record_audit_log(
                db,
                complaint_id=complaint.id,
                entity_type="complaint",
                entity_id=complaint.id,
                actor_id=admin_user.id,
                action_type="DEPARTMENT_TRANSFERRED",
                reason=payload.reason or "Transferred to appropriate department.",
                details={"previous_department_id": prev_dept_id, "new_department_id": str(dept.id)},
            )
        elif payload.action == "reject":
            reason = (payload.reason or "").strip()
            if len(reason) < 5:
                raise DomainError("A mandatory rejection reason (>= 5 chars) is required.", status_code=400)
            unassigned_workers = _deactivate_active_assignments(
                db,
                complaint_id=complaint.id,
                reason="Complaint rejected by administrator.",
                now_utc=now_utc,
            )
            validate_and_apply_transition(
                db,
                complaint=complaint,
                new_status=ComplaintStatus.REJECTED,
                actor=admin_user,
                remarks=reason,
            )
            complaint.rejected_reason = reason
            record_audit_log(
                db,
                complaint_id=complaint.id,
                entity_type="complaint",
                entity_id=complaint.id,
                actor_id=admin_user.id,
                action_type="COMPLAINT_REJECTED",
                reason=reason,
            )
            create_notification_idempotent(
                db,
                recipient_id=complaint.citizen_id,
                complaint_id=complaint.id,
                notification_type="COMPLAINT_REJECTED",
                title=f"Complaint update: {complaint.reference_code}",
                message=f"Your complaint could not be processed: {reason}",
                dedupe_key=f"rejected:{complaint.id}:{complaint.reopened_count}",
            )
            for wid in unassigned_workers:
                create_notification_idempotent(
                    db,
                    recipient_id=wid,
                    complaint_id=complaint.id,
                    notification_type="ASSIGNMENT_CANCELLED",
                    title=f"Task cancelled: {complaint.reference_code}",
                    message=f"Complaint {complaint.reference_code} was closed/rejected by an administrator.",
                    dedupe_key=f"cancel:{complaint.id}:{wid}:{int(now_utc.timestamp())}",
                )
        elif payload.action == "update_notes":
            record_audit_log(
                db,
                complaint_id=complaint.id,
                entity_type="complaint",
                entity_id=complaint.id,
                actor_id=admin_user.id,
                action_type="INTERNAL_NOTES_UPDATED",
                reason=payload.reason or "Internal administrative notes updated.",
            )
    except LifecycleTransitionError as exc:
        raise DomainError(exc.message, status_code=exc.status_code) from exc

    db.commit()
    refreshed = _load_full_admin_complaint(db, complaint.id)
    return _serialize_admin_complaint_detail(db, refreshed, api_prefix)


def update_complaint_priority(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    admin_user: User,
    payload: AdminPriorityUpdateRequest,
    api_prefix: str,
) -> AdminComplaintDetailRead:
    """Recalculate priority score or apply an audited administrator priority override."""
    now_utc = datetime.now(timezone.utc)
    complaint = _load_full_admin_complaint(db, complaint_id, lock_for_update=True)
    prev_priority = complaint.priority

    if payload.confirmed_severity is not None:
        complaint.confirmed_severity = payload.confirmed_severity.value

    if payload.override_priority is not None and not payload.recalculate_only:
        complaint.priority_overridden_by_id = admin_user.id
        complaint.priority_override_reason = payload.reason.strip()
        complaint.priority = payload.override_priority.value
        complaint.priority_updated_at = now_utc
        _recalculate_complaint_priority(db, complaint, now_utc=now_utc)
        action_type = "PRIORITY_OVERRIDDEN"
    else:
        if payload.recalculate_only:
            complaint.priority_overridden_by_id = None
            complaint.priority_override_reason = None
        _recalculate_complaint_priority(db, complaint, now_utc=now_utc)
        action_type = "PRIORITY_RECALCULATED"

    record_audit_log(
        db,
        complaint_id=complaint.id,
        entity_type="complaint",
        entity_id=complaint.id,
        actor_id=admin_user.id,
        action_type=action_type,
        reason=payload.reason.strip(),
        details={
            "previous_priority": prev_priority,
            "new_priority": complaint.priority,
            "suggested_priority": complaint.suggested_priority,
            "priority_score": complaint.priority_score,
        },
    )
    db.commit()
    refreshed = _load_full_admin_complaint(db, complaint.id)
    return _serialize_admin_complaint_detail(db, refreshed, api_prefix)


def link_complaint_duplicate(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    admin_user: User,
    payload: AdminDuplicateLinkRequest,
    api_prefix: str,
) -> AdminComplaintDetailRead:
    """Link a complaint to a canonical complaint safely with cycle checks and assignment cleanup."""
    if complaint_id == payload.canonical_complaint_id:
        raise DomainError("A complaint cannot be linked as a duplicate of itself.", status_code=400)

    now_utc = datetime.now(timezone.utc)
    complaint = _load_full_admin_complaint(db, complaint_id, lock_for_update=True)
    canonical = db.execute(
        select(Complaint).where(Complaint.id == payload.canonical_complaint_id)
    ).scalar_one_or_none()
    if canonical is None:
        raise DomainError("Canonical complaint not found.", status_code=404)
    if canonical.status in {ComplaintStatus.REJECTED.value, ComplaintStatus.DUPLICATE.value}:
        raise DomainError(
            "Canonical complaint cannot be rejected or already marked as a duplicate.",
            status_code=400,
        )

    # Walk parent duplicate chain to prevent cycles cleanly.
    visited: set[uuid.UUID] = {complaint.id}
    cursor: Complaint | None = canonical
    for _ in range(25):
        if cursor is None:
            break
        if cursor.id in visited:
            raise DomainError("Linking these complaints would create a duplicate cycle.", status_code=400)
        visited.add(cursor.id)
        if cursor.duplicate_of_id is None:
            break
        cursor = db.get(Complaint, cursor.duplicate_of_id)

    unassigned_workers = _deactivate_active_assignments(
        db,
        complaint_id=complaint.id,
        reason="Linked as duplicate to canonical complaint.",
        now_utc=now_utc,
    )
    try:
        validate_and_apply_transition(
            db,
            complaint=complaint,
            new_status=ComplaintStatus.DUPLICATE,
            actor=admin_user,
            remarks=f"Linked as duplicate to {canonical.reference_code}: {payload.reason.strip()}",
        )
    except LifecycleTransitionError as exc:
        raise DomainError(exc.message, status_code=exc.status_code) from exc

    complaint.duplicate_of_id = canonical.id
    complaint.duplicate_linked_by_id = admin_user.id
    complaint.duplicate_link_reason = payload.reason.strip()
    complaint.duplicate_linked_at = now_utc

    record_audit_log(
        db,
        complaint_id=complaint.id,
        entity_type="complaint",
        entity_id=complaint.id,
        actor_id=admin_user.id,
        action_type="DUPLICATE_LINKED",
        reason=payload.reason.strip(),
        details={
            "canonical_complaint_id": str(canonical.id),
            "canonical_reference_code": canonical.reference_code,
        },
    )
    create_notification_idempotent(
        db,
        recipient_id=complaint.citizen_id,
        complaint_id=complaint.id,
        notification_type="COMPLAINT_DUPLICATE_LINKED",
        title=f"Complaint linked: {complaint.reference_code}",
        message=(
            f"Your complaint was linked to existing active issue {canonical.reference_code} "
            "for coordinated resolution."
        ),
        dedupe_key=f"dup_link:{complaint.id}:{canonical.id}",
    )
    for wid in unassigned_workers:
        create_notification_idempotent(
            db,
            recipient_id=wid,
            complaint_id=complaint.id,
            notification_type="ASSIGNMENT_CANCELLED",
            title=f"Assignment closed: {complaint.reference_code}",
            message=f"Complaint {complaint.reference_code} was linked as a duplicate.",
            dedupe_key=f"dup_cancel:{complaint.id}:{wid}:{int(now_utc.timestamp())}",
        )

    db.commit()
    refreshed = _load_full_admin_complaint(db, complaint.id)
    return _serialize_admin_complaint_detail(db, refreshed, api_prefix)


def unlink_complaint_duplicate(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    admin_user: User,
    payload: AdminDuplicateUnlinkRequest,
    api_prefix: str,
) -> AdminComplaintDetailRead:
    """Reverse a duplicate link cleanly through an audited administrative action."""
    complaint = _load_full_admin_complaint(db, complaint_id, lock_for_update=True)
    if complaint.status != ComplaintStatus.DUPLICATE.value:
        raise DomainError("Complaint is not currently marked as a duplicate.", status_code=400)

    prev_canonical = str(complaint.duplicate_of_id) if complaint.duplicate_of_id else None
    try:
        validate_and_apply_transition(
            db,
            complaint=complaint,
            new_status=ComplaintStatus.UNDER_REVIEW,
            actor=admin_user,
            remarks=f"Duplicate link reversed: {payload.reason.strip()}",
        )
    except LifecycleTransitionError as exc:
        raise DomainError(exc.message, status_code=exc.status_code) from exc

    complaint.duplicate_of_id = None
    complaint.duplicate_linked_by_id = None
    complaint.duplicate_link_reason = None
    complaint.duplicate_linked_at = None

    record_audit_log(
        db,
        complaint_id=complaint.id,
        entity_type="complaint",
        entity_id=complaint.id,
        actor_id=admin_user.id,
        action_type="DUPLICATE_UNLINKED",
        reason=payload.reason.strip(),
        details={"previous_canonical_complaint_id": prev_canonical},
    )
    create_notification_idempotent(
        db,
        recipient_id=complaint.citizen_id,
        complaint_id=complaint.id,
        notification_type="COMPLAINT_UNDER_REVIEW",
        title=f"Complaint reopened for review: {complaint.reference_code}",
        message="Your complaint was unlinked from the duplicate group and moved back under review.",
    )
    db.commit()
    refreshed = _load_full_admin_complaint(db, complaint.id)
    return _serialize_admin_complaint_detail(db, refreshed, api_prefix)


def update_complaint_due_date(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    admin_user: User,
    payload: AdminDueDateUpdateRequest,
    api_prefix: str,
) -> AdminComplaintDetailRead:
    """Update operational target due date with preserved prior value in audit logs."""
    complaint = _load_full_admin_complaint(db, complaint_id, lock_for_update=True)
    new_due = (
        payload.due_at
        if payload.due_at.tzinfo is not None
        else payload.due_at.replace(tzinfo=timezone.utc)
    )
    prev_due = complaint.due_at.isoformat() if complaint.due_at else None
    complaint.due_at = new_due
    complaint.overdue_notified_at = None

    active_assignment = db.execute(
        select(Assignment).where(
            Assignment.complaint_id == complaint.id,
            Assignment.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if active_assignment is not None:
        active_assignment.due_at = new_due

    _recalculate_complaint_priority(db, complaint)
    record_audit_log(
        db,
        complaint_id=complaint.id,
        entity_type="complaint",
        entity_id=complaint.id,
        actor_id=admin_user.id,
        action_type="DUE_DATE_UPDATED",
        reason=payload.reason.strip(),
        details={"previous_due_at": prev_due, "new_due_at": new_due.isoformat()},
    )
    db.commit()
    refreshed = _load_full_admin_complaint(db, complaint.id)
    return _serialize_admin_complaint_detail(db, refreshed, api_prefix)


def assign_or_reassign_complaint(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    admin_user: User,
    payload: AdminAssignRequest,
    api_prefix: str,
) -> AdminComplaintDetailRead:
    """Atomically assign or reassign a complaint using single-active assignment partial index."""
    now_utc = datetime.now(timezone.utc)
    complaint = _load_full_admin_complaint(db, complaint_id, lock_for_update=True)

    department = db.execute(
        select(Department).where(
            Department.id == payload.department_id,
            Department.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if department is None:
        raise DomainError("Active department was not found.", status_code=404)

    worker = db.execute(
        select(User).where(
            User.id == payload.field_worker_id,
            User.role == UserRole.FIELD_WORKER.value,
            User.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if worker is None:
        raise DomainError("Selected active field worker was not found.", status_code=404)
    if worker.department_id != department.id:
        raise DomainError(
            "Selected field worker does not belong to the specified department.",
            status_code=400,
        )

    existing_active = db.execute(
        select(Assignment).where(
            Assignment.complaint_id == complaint.id,
            Assignment.is_active.is_(True),
        )
    ).scalar_one_or_none()

    is_reassignment = existing_active is not None
    if is_reassignment and not (payload.reassignment_reason and len(payload.reassignment_reason.strip()) >= 5):
        raise DomainError(
            "A reassignment reason (>= 5 characters) is required when reassigning an active task.",
            status_code=400,
        )

    prev_worker_id = existing_active.field_worker_id if existing_active else None
    if existing_active is not None:
        existing_active.is_active = False
        existing_active.completed_at = now_utc
        existing_active.reassignment_reason = payload.reassignment_reason.strip()  # type: ignore[union-attr]
        db.flush()

    effective_due_at = payload.due_at or complaint.due_at
    if effective_due_at and effective_due_at.tzinfo is None:
        effective_due_at = effective_due_at.replace(tzinfo=timezone.utc)
    if effective_due_at is not None:
        complaint.due_at = effective_due_at

    complaint.department_id = department.id
    new_assignment = Assignment(
        complaint_id=complaint.id,
        department_id=department.id,
        field_worker_id=worker.id,
        assigned_by_id=admin_user.id,
        due_at=effective_due_at,
        is_active=True,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(new_assignment)

    remark_text = (
        f"Reassigned to {worker.full_name} ({department.name}): {payload.reassignment_reason.strip()}"
        if is_reassignment
        else f"Assigned to {worker.full_name} ({department.name})."
    )
    try:
        validate_and_apply_transition(
            db,
            complaint=complaint,
            new_status=ComplaintStatus.ASSIGNED,
            actor=admin_user,
            remarks=remark_text,
        )
    except LifecycleTransitionError as exc:
        raise DomainError(exc.message, status_code=exc.status_code) from exc

    record_audit_log(
        db,
        complaint_id=complaint.id,
        entity_type="assignment",
        entity_id=new_assignment.id,
        actor_id=admin_user.id,
        action_type="COMPLAINT_REASSIGNED" if is_reassignment else "COMPLAINT_ASSIGNED",
        reason=(payload.reassignment_reason or payload.notes),
        details={
            "department_id": str(department.id),
            "field_worker_id": str(worker.id),
            "previous_worker_id": str(prev_worker_id) if prev_worker_id else None,
        },
    )

    create_notification_idempotent(
        db,
        recipient_id=worker.id,
        complaint_id=complaint.id,
        notification_type="TASK_ASSIGNED",
        title=f"New task assigned: {complaint.reference_code}",
        message=f"You were assigned {complaint.reference_code} ({complaint.title}).",
        dedupe_key=f"assign:{complaint.id}:{worker.id}:{int(now_utc.timestamp())}",
    )
    if prev_worker_id and prev_worker_id != worker.id:
        create_notification_idempotent(
            db,
            recipient_id=prev_worker_id,
            complaint_id=complaint.id,
            notification_type="ASSIGNMENT_REASSIGNED",
            title=f"Task reassigned: {complaint.reference_code}",
            message=f"Task {complaint.reference_code} was reassigned: {payload.reassignment_reason}",
            dedupe_key=f"reassign:{complaint.id}:{prev_worker_id}:{int(now_utc.timestamp())}",
        )
    create_notification_idempotent(
        db,
        recipient_id=complaint.citizen_id,
        complaint_id=complaint.id,
        notification_type="COMPLAINT_ASSIGNED",
        title=f"Complaint assigned: {complaint.reference_code}",
        message=f"Your complaint has been assigned to {department.name} for field inspection.",
        dedupe_key=f"cit_assign:{complaint.id}:{complaint.reopened_count}",
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(
            "Concurrent assignment conflict detected. Please refresh and try again.",
            status_code=409,
        ) from exc

    refreshed = _load_full_admin_complaint(db, complaint.id)
    return _serialize_admin_complaint_detail(db, refreshed, api_prefix)


def verify_resolution_submission(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    admin_user: User,
    payload: AdminVerificationDecisionRequest,
    api_prefix: str,
) -> AdminComplaintDetailRead:
    """Approve or reject a field-worker's pending resolution submission atomically."""
    now_utc = datetime.now(timezone.utc)
    complaint = _load_full_admin_complaint(db, complaint_id, lock_for_update=True)
    if complaint.status != ComplaintStatus.PENDING_VERIFICATION.value:
        raise DomainError(
            "Complaint does not have a resolution awaiting verification.",
            status_code=400,
        )

    submission = db.execute(
        select(ResolutionSubmission)
        .where(
            ResolutionSubmission.complaint_id == complaint.id,
            ResolutionSubmission.status == ResolutionSubmissionStatus.PENDING_VERIFICATION.value,
        )
        .order_by(desc(ResolutionSubmission.attempt_number))
    ).scalar_one_or_none()
    if submission is None:
        raise DomainError("Pending resolution submission record not found.", status_code=404)
    if submission.submitted_by_id == admin_user.id:
        raise DomainError("Workers cannot verify their own resolution submission.", status_code=403)

    reason = payload.reason.strip()
    if payload.decision == "approve":
        submission.status = ResolutionSubmissionStatus.APPROVED.value
        submission.reviewed_by_id = admin_user.id
        submission.review_notes = reason
        submission.reviewed_at = now_utc

        # Reveal approved resolution evidence images strictly to complaint owner now.
        db.execute(
            update(ComplaintImage)
            .where(ComplaintImage.resolution_submission_id == submission.id)
            .values(is_citizen_visible=True)
        )
        _deactivate_active_assignments(
            db,
            complaint_id=complaint.id,
            reason="Resolution verified and approved by administrator.",
            now_utc=now_utc,
        )
        validate_and_apply_transition(
            db,
            complaint=complaint,
            new_status=ComplaintStatus.RESOLVED,
            actor=admin_user,
            remarks=f"Resolution verified and approved: {reason}",
        )
        complaint.resolved_at = now_utc
        record_audit_log(
            db,
            complaint_id=complaint.id,
            entity_type="resolution_submission",
            entity_id=submission.id,
            actor_id=admin_user.id,
            action_type="RESOLUTION_APPROVED",
            reason=reason,
            details={"attempt_number": submission.attempt_number},
        )
        create_notification_idempotent(
            db,
            recipient_id=complaint.citizen_id,
            complaint_id=complaint.id,
            notification_type="COMPLAINT_RESOLVED",
            title=f"Complaint resolved: {complaint.reference_code}",
            message="Your civic issue resolution has been verified and approved. You can now review evidence and submit feedback.",
            dedupe_key=f"resolved:{complaint.id}:{complaint.reopened_count}",
        )
        # Notify linked duplicate complaint owners as well without revealing canonical private data.
        dup_owners = list(
            db.execute(
                select(Complaint.id, Complaint.citizen_id, Complaint.reference_code).where(
                    Complaint.duplicate_of_id == complaint.id
                )
            ).all()
        )
        for dup_id, dup_citizen_id, dup_ref in dup_owners:
            create_notification_idempotent(
                db,
                recipient_id=dup_citizen_id,
                complaint_id=dup_id,
                notification_type="COMPLAINT_RESOLVED",
                title=f"Linked issue resolved: {dup_ref}",
                message=f"Canonical issue {complaint.reference_code} was verified resolved. You may review resolution summary or submit feedback.",
                dedupe_key=f"dup_resolved:{dup_id}:{complaint.reopened_count}",
            )
    else:
        submission.status = ResolutionSubmissionStatus.REJECTED.value
        submission.reviewed_by_id = admin_user.id
        submission.review_notes = reason
        submission.reviewed_at = now_utc

        validate_and_apply_transition(
            db,
            complaint=complaint,
            new_status=ComplaintStatus.IN_PROGRESS,
            actor=admin_user,
            remarks=f"Resolution returned for correction: {reason}",
        )
        record_audit_log(
            db,
            complaint_id=complaint.id,
            entity_type="resolution_submission",
            entity_id=submission.id,
            actor_id=admin_user.id,
            action_type="RESOLUTION_RETURNED",
            reason=reason,
            details={"attempt_number": submission.attempt_number},
        )
        create_notification_idempotent(
            db,
            recipient_id=submission.submitted_by_id,
            complaint_id=complaint.id,
            notification_type="RESOLUTION_RETURNED",
            title=f"Correction requested: {complaint.reference_code}",
            message=f"Administrator returned resolution attempt #{submission.attempt_number}: {reason}",
            dedupe_key=f"res_ret:{submission.id}",
        )

    db.commit()
    refreshed = _load_full_admin_complaint(db, complaint.id)
    return _serialize_admin_complaint_detail(db, refreshed, api_prefix)


def review_reopen_request(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    admin_user: User,
    payload: AdminReopenDecisionRequest,
    api_prefix: str,
) -> AdminComplaintDetailRead:
    """Approve or reject a pending citizen complaint reopening request."""
    now_utc = datetime.now(timezone.utc)
    complaint = _load_full_admin_complaint(db, complaint_id, lock_for_update=True)
    req = db.execute(
        select(ReopenRequest).where(
            ReopenRequest.complaint_id == complaint.id,
            ReopenRequest.status == ReopenRequestStatus.PENDING.value,
        )
    ).scalar_one_or_none()
    if req is None:
        raise DomainError("No pending reopen request exists for this complaint.", status_code=404)

    reason = payload.reason.strip()
    req.reviewed_by_id = admin_user.id
    req.review_reason = reason
    req.reviewed_at = now_utc

    if payload.decision == "approve":
        req.status = ReopenRequestStatus.APPROVED.value
        complaint.reopened_count += 1
        complaint.reopened_at = now_utc
        complaint.resolved_at = None
        validate_and_apply_transition(
            db,
            complaint=complaint,
            new_status=ComplaintStatus.REOPENED,
            actor=admin_user,
            remarks=f"Reopening request approved: {reason}",
        )
        _recalculate_complaint_priority(db, complaint, now_utc=now_utc)
        record_audit_log(
            db,
            complaint_id=complaint.id,
            entity_type="reopen_request",
            entity_id=req.id,
            actor_id=admin_user.id,
            action_type="REOPEN_APPROVED",
            reason=reason,
        )
        create_notification_idempotent(
            db,
            recipient_id=req.requested_by_id,
            complaint_id=complaint.id,
            notification_type="REOPEN_APPROVED",
            title=f"Reopen approved: {complaint.reference_code}",
            message=f"Your request to reopen {complaint.reference_code} was approved: {reason}",
            dedupe_key=f"reopen_app:{req.id}",
        )
    else:
        req.status = ReopenRequestStatus.REJECTED.value
        record_audit_log(
            db,
            complaint_id=complaint.id,
            entity_type="reopen_request",
            entity_id=req.id,
            actor_id=admin_user.id,
            action_type="REOPEN_REJECTED",
            reason=reason,
        )
        create_notification_idempotent(
            db,
            recipient_id=req.requested_by_id,
            complaint_id=complaint.id,
            notification_type="REOPEN_REJECTED",
            title=f"Reopen declined: {complaint.reference_code}",
            message=f"Your request to reopen {complaint.reference_code} was declined: {reason}",
            dedupe_key=f"reopen_rej:{req.id}",
        )

    db.commit()
    refreshed = _load_full_admin_complaint(db, complaint.id)
    return _serialize_admin_complaint_detail(db, refreshed, api_prefix)


# --- Department, Category, and Worker Management ---


def list_admin_departments(db: Session) -> list[DepartmentManageItem]:
    depts = list(db.execute(select(Department).order_by(asc(Department.name))).scalars())
    worker_rows = db.execute(
        select(User.department_id, func.count(User.id))
        .where(User.role == UserRole.FIELD_WORKER.value, User.is_active.is_(True))
        .group_by(User.department_id)
    ).all()
    open_rows = db.execute(
        select(Complaint.department_id, func.count(Complaint.id))
        .where(Complaint.status.in_(OPEN_WORKLOAD_STATUSES))
        .group_by(Complaint.department_id)
    ).all()
    worker_map = {did: int(cnt) for did, cnt in worker_rows if did}
    open_map = {did: int(cnt) for did, cnt in open_rows if did}
    return [
        DepartmentManageItem(
            id=d.id,
            name=d.name,
            description=d.description,
            is_active=d.is_active,
            active_workers_count=worker_map.get(d.id, 0),
            open_complaints_count=open_map.get(d.id, 0),
            created_at=d.created_at,
            updated_at=d.updated_at,
        )
        for d in depts
    ]


def create_department(
    db: Session, *, admin_user: User, payload: DepartmentCreateRequest
) -> DepartmentManageItem:
    cleaned_name = " ".join(payload.name.strip().split())
    existing = db.execute(
        select(Department.id).where(func.lower(Department.name) == cleaned_name.lower())
    ).scalar_one_or_none()
    if existing:
        raise DomainError("A department with this name already exists.", status_code=409)

    dept = Department(
        name=cleaned_name,
        description=payload.description.strip(),
        is_active=True,
    )
    db.add(dept)
    db.flush()
    record_audit_log(
        db,
        entity_type="department",
        entity_id=dept.id,
        actor_id=admin_user.id,
        action_type="DEPARTMENT_CREATED",
        details={"name": dept.name},
    )
    db.commit()
    db.refresh(dept)
    return DepartmentManageItem(
        id=dept.id,
        name=dept.name,
        description=dept.description,
        is_active=dept.is_active,
        active_workers_count=0,
        open_complaints_count=0,
        created_at=dept.created_at,
        updated_at=dept.updated_at,
    )


def update_department(
    db: Session,
    *,
    department_id: uuid.UUID,
    admin_user: User,
    payload: DepartmentUpdateRequest,
) -> DepartmentManageItem:
    dept = db.get(Department, department_id)
    if dept is None:
        raise DomainError("Department not found.", status_code=404)

    if payload.name is not None:
        cleaned = " ".join(payload.name.strip().split())
        dup = db.execute(
            select(Department.id).where(
                func.lower(Department.name) == cleaned.lower(),
                Department.id != dept.id,
            )
        ).scalar_one_or_none()
        if dup:
            raise DomainError("Another department already uses this name.", status_code=409)
        dept.name = cleaned
    if payload.description is not None:
        dept.description = payload.description.strip()
    if payload.is_active is not None:
        dept.is_active = payload.is_active

    record_audit_log(
        db,
        entity_type="department",
        entity_id=dept.id,
        actor_id=admin_user.id,
        action_type=(
            "DEPARTMENT_DEACTIVATED"
            if payload.is_active is False
            else "DEPARTMENT_UPDATED"
        ),
        details={"is_active": dept.is_active},
    )
    db.commit()
    return next(item for item in list_admin_departments(db) if item.id == dept.id)


def list_admin_categories(db: Session) -> list[CategoryManageItem]:
    rows = db.execute(
        select(Category, Department.name)
        .outerjoin(Department, Category.default_department_id == Department.id)
        .order_by(asc(Category.name))
    ).all()
    return [
        CategoryManageItem(
            id=c.id,
            name=c.name,
            name_te=c.name_te,
            description=c.description,
            default_department_id=c.default_department_id,
            default_department_name=dname,
            default_severity_weight=c.default_severity_weight,
            target_resolution_hours=c.target_resolution_hours,
            requires_resolution_photo=c.requires_resolution_photo,
            is_active=c.is_active,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c, dname in rows
    ]


def create_category(
    db: Session, *, admin_user: User, payload: CategoryCreateRequest
) -> CategoryManageItem:
    cleaned_name = " ".join(payload.name.strip().split())
    existing = db.execute(
        select(Category.id).where(func.lower(Category.name) == cleaned_name.lower())
    ).scalar_one_or_none()
    if existing:
        raise DomainError("A category with this name already exists.", status_code=409)

    dept = db.execute(
        select(Department).where(
            Department.id == payload.default_department_id,
            Department.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if dept is None:
        raise DomainError("Valid active default department is required.", status_code=400)

    cat = Category(
        name=cleaned_name,
        name_te=payload.name_te.strip() if payload.name_te else None,
        description=payload.description.strip(),
        default_department_id=dept.id,
        default_severity_weight=payload.default_severity_weight,
        target_resolution_hours=payload.target_resolution_hours,
        requires_resolution_photo=payload.requires_resolution_photo,
        is_active=True,
    )
    db.add(cat)
    db.flush()
    record_audit_log(
        db,
        entity_type="category",
        entity_id=cat.id,
        actor_id=admin_user.id,
        action_type="CATEGORY_CREATED",
        details={"name": cat.name},
    )
    db.commit()
    return next(item for item in list_admin_categories(db) if item.id == cat.id)


def update_category(
    db: Session,
    *,
    category_id: uuid.UUID,
    admin_user: User,
    payload: CategoryUpdateRequest,
) -> CategoryManageItem:
    cat = db.get(Category, category_id)
    if cat is None:
        raise DomainError("Category not found.", status_code=404)

    if payload.name is not None:
        cleaned = " ".join(payload.name.strip().split())
        dup = db.execute(
            select(Category.id).where(
                func.lower(Category.name) == cleaned.lower(),
                Category.id != cat.id,
            )
        ).scalar_one_or_none()
        if dup:
            raise DomainError("Another category already uses this name.", status_code=409)
        cat.name = cleaned
    if payload.name_te is not None:
        cat.name_te = payload.name_te.strip() or None
    if payload.description is not None:
        cat.description = payload.description.strip()
    if payload.default_department_id is not None:
        dept = db.execute(
            select(Department).where(
                Department.id == payload.default_department_id,
                Department.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if dept is None:
            raise DomainError("Valid active default department is required.", status_code=400)
        cat.default_department_id = dept.id
    if payload.default_severity_weight is not None:
        cat.default_severity_weight = payload.default_severity_weight
    if payload.target_resolution_hours is not None:
        cat.target_resolution_hours = payload.target_resolution_hours
    if payload.requires_resolution_photo is not None:
        cat.requires_resolution_photo = payload.requires_resolution_photo
    if payload.is_active is not None:
        cat.is_active = payload.is_active

    record_audit_log(
        db,
        entity_type="category",
        entity_id=cat.id,
        actor_id=admin_user.id,
        action_type=(
            "CATEGORY_DEACTIVATED" if payload.is_active is False else "CATEGORY_UPDATED"
        ),
        details={"is_active": cat.is_active},
    )
    db.commit()
    return next(item for item in list_admin_categories(db) if item.id == cat.id)


def list_field_workers(
    db: Session, *, department_id: uuid.UUID | None = None
) -> list[FieldWorkerManageItem]:
    conditions = [User.role == UserRole.FIELD_WORKER.value]
    if department_id is not None:
        conditions.append(User.department_id == department_id)

    rows = db.execute(
        select(User, Department.name)
        .outerjoin(Department, User.department_id == Department.id)
        .where(*conditions)
        .order_by(desc(User.is_active), asc(User.full_name))
    ).all()

    active_counts = db.execute(
        select(Assignment.field_worker_id, func.count(Assignment.id))
        .where(Assignment.is_active.is_(True), Assignment.field_worker_id.is_not(None))
        .group_by(Assignment.field_worker_id)
    ).all()
    completed_counts = db.execute(
        select(Assignment.field_worker_id, func.count(Assignment.id))
        .join(Complaint, Assignment.complaint_id == Complaint.id)
        .where(
            Assignment.field_worker_id.is_not(None),
            Complaint.status.in_([ComplaintStatus.RESOLVED.value, ComplaintStatus.CLOSED.value]),
        )
        .group_by(Assignment.field_worker_id)
    ).all()
    active_map = {wid: int(cnt) for wid, cnt in active_counts if wid}
    done_map = {wid: int(cnt) for wid, cnt in completed_counts if wid}

    return [
        FieldWorkerManageItem(
            id=u.id,
            full_name=u.full_name,
            email=u.email,
            department_id=u.department_id,
            department_name=dname,
            is_active=u.is_active,
            must_change_password=u.must_change_password,
            active_task_count=active_map.get(u.id, 0),
            completed_task_count=done_map.get(u.id, 0),
            created_at=u.created_at,
        )
        for u, dname in rows
    ]


def provision_field_worker_account(
    db: Session, *, admin_user: User, payload: FieldWorkerProvisionRequest
) -> FieldWorkerManageItem:
    """Securely provision a field_worker account with initial password & password-change flag."""
    dept = db.execute(
        select(Department).where(
            Department.id == payload.department_id,
            Department.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if dept is None:
        raise DomainError("Valid active department is required for field workers.", status_code=400)

    normalized = normalize_email(str(payload.email))
    existing = db.execute(
        select(User.id).where(User.email == normalized)
    ).scalar_one_or_none()
    if existing is not None:
        raise DomainError("An account with this email address already exists.", status_code=409)

    try:
        pw_hash = hash_password(payload.initial_password)
    except PasswordPolicyError as exc:
        raise DomainError(str(exc), status_code=400) from exc

    worker = User(
        full_name=payload.full_name,
        email=normalized,
        password_hash=pw_hash,
        role=UserRole.FIELD_WORKER.value,
        department_id=dept.id,
        is_active=True,
        must_change_password=True,
    )
    db.add(worker)
    db.flush()
    record_audit_log(
        db,
        entity_type="user",
        entity_id=worker.id,
        actor_id=admin_user.id,
        action_type="FIELD_WORKER_PROVISIONED",
        details={"department_id": str(dept.id)},
    )
    db.commit()
    return next(item for item in list_field_workers(db) if item.id == worker.id)


def update_field_worker_account(
    db: Session,
    *,
    worker_id: uuid.UUID,
    admin_user: User,
    payload: FieldWorkerUpdateRequest,
) -> FieldWorkerManageItem:
    """Update worker department or activation status (revoking sessions & unassigning active tasks cleanly)."""
    now_utc = datetime.now(timezone.utc)
    worker = db.execute(
        select(User).where(
            User.id == worker_id,
            User.role == UserRole.FIELD_WORKER.value,
        )
    ).scalar_one_or_none()
    if worker is None:
        raise DomainError("Field worker account not found.", status_code=404)

    if payload.department_id is not None:
        dept = db.execute(
            select(Department).where(
                Department.id == payload.department_id,
                Department.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if dept is None:
            raise DomainError("Valid active department is required.", status_code=400)
        worker.department_id = dept.id

    if payload.is_active is not None:
        worker.is_active = payload.is_active
        if not payload.is_active:
            # Immediately revoke active sessions for deactivated worker.
            db.execute(
                update(SessionModel)
                .where(
                    SessionModel.user_id == worker.id,
                    SessionModel.revoked_at.is_(None),
                )
                .values(revoked_at=now_utc)
            )
            # Release any active assignments so complaints never remain silently stranded.
            stranded_assignments = list(
                db.execute(
                    select(Assignment).where(
                        Assignment.field_worker_id == worker.id,
                        Assignment.is_active.is_(True),
                    )
                ).scalars()
            )
            for asg in stranded_assignments:
                asg.is_active = False
                asg.completed_at = now_utc
                asg.reassignment_reason = "Worker account deactivated by administrator."
                comp = db.get(Complaint, asg.complaint_id)
                if comp and comp.status in {
                    ComplaintStatus.ASSIGNED.value,
                    ComplaintStatus.IN_PROGRESS.value,
                    ComplaintStatus.PENDING_VERIFICATION.value,
                }:
                    prev = comp.status
                    comp.status = ComplaintStatus.UNDER_REVIEW.value
                    from app.models.status_history import StatusHistory

                    db.add(
                        StatusHistory(
                            complaint_id=comp.id,
                            previous_status=prev,
                            new_status=ComplaintStatus.UNDER_REVIEW.value,
                            changed_by_id=admin_user.id,
                            remarks="Returned to review queue because assigned worker was deactivated.",
                        )
                    )
                    notify_active_admins(
                        db,
                        notification_type="WORKER_DEACTIVATED_REASSIGN_NEEDED",
                        title=f"Reassignment needed: {comp.reference_code}",
                        message=f"Worker {worker.full_name} was deactivated; {comp.reference_code} returned to Under Review.",
                        complaint_id=comp.id,
                        dedupe_key_prefix=f"w_deact:{comp.id}:{int(now_utc.timestamp())}",
                    )

    record_audit_log(
        db,
        entity_type="user",
        entity_id=worker.id,
        actor_id=admin_user.id,
        action_type=(
            "FIELD_WORKER_DEACTIVATED"
            if payload.is_active is False
            else "FIELD_WORKER_UPDATED"
        ),
        details={"is_active": worker.is_active, "department_id": str(worker.department_id) if worker.department_id else None},
    )
    db.commit()
    return next(item for item in list_field_workers(db) if item.id == worker.id)
