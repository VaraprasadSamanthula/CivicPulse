"""Field worker task portal services: dashboard, assigned tasks, progress, and resolution submissions."""

from datetime import datetime, timezone
import uuid

from geoalchemy2 import Geometry
from geoalchemy2.functions import ST_X, ST_Y
from sqlalchemy import asc, cast, desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.models.assignment import Assignment
from app.models.complaint import Complaint
from app.models.complaint_image import ComplaintImage
from app.models.department import Department
from app.models.enums import (
    ComplaintPriority,
    ComplaintStatus,
    ImagePurpose,
    ResolutionSubmissionStatus,
)
from app.models.resolution_submission import ResolutionSubmission
from app.models.user import User
from app.schemas.complaints import ComplaintImageRead, StatusHistoryRead
from app.schemas.phase5 import (
    ResolutionSubmissionRead,
    WorkerDashboardResponse,
    WorkerStartRequest,
    WorkerSubmitResolutionRequest,
    WorkerTaskDetailRead,
    WorkerTaskSummaryRead,
)
from app.services.complaints import DomainError
from app.services.lifecycle import (
    LifecycleTransitionError,
    notify_active_admins,
    record_audit_log,
    validate_and_apply_transition,
)
from app.services.notifications import TERMINAL_OR_RESOLVED_STATUSES

WORKER_EDITABLE_STATUSES = {
    ComplaintStatus.ASSIGNED.value,
    ComplaintStatus.IN_PROGRESS.value,
}


def _is_overdue(complaint: Complaint, due_at: datetime | None, now_utc: datetime) -> bool:
    target = due_at or complaint.due_at
    if target is None or complaint.status in TERMINAL_OR_RESOLVED_STATUSES:
        return False
    aware = target if target.tzinfo is not None else target.replace(tzinfo=timezone.utc)
    return now_utc > aware


def _to_task_summary(assignment: Assignment, now_utc: datetime) -> WorkerTaskSummaryRead:
    c = assignment.complaint
    effective_due = assignment.due_at or c.due_at
    return WorkerTaskSummaryRead(
        assignment_id=assignment.id,
        complaint_id=c.id,
        reference_code=c.reference_code,
        title=c.title,
        category_name=c.category.name if c.category else "Unknown",
        category_name_te=c.category.name_te if c.category else None,
        department_name=assignment.department.name if assignment.department else "Department",
        status=ComplaintStatus(c.status),
        priority=ComplaintPriority(c.priority),
        address_text=c.address_text,
        due_at=effective_due,
        is_overdue=_is_overdue(c, effective_due, now_utc),
        assigned_at=assignment.assigned_at,
        completed_at=assignment.completed_at,
        is_active=assignment.is_active,
        notes=assignment.notes,
    )


def get_worker_dashboard(db: Session, *, current_worker: User) -> WorkerDashboardResponse:
    """Compute field worker dashboard metrics strictly from their active and historical assignments."""
    now_utc = datetime.now(timezone.utc)
    active_assignments = list(
        db.execute(
            select(Assignment)
            .join(Complaint, Assignment.complaint_id == Complaint.id)
            .options(
                selectinload(Assignment.department),
                selectinload(Assignment.complaint).selectinload(Complaint.category),
            )
            .where(
                Assignment.field_worker_id == current_worker.id,
                Assignment.is_active.is_(True),
            )
            .order_by(asc(Assignment.due_at), desc(Complaint.priority_score))
        ).scalars()
    )

    pending = 0
    in_progress = 0
    awaiting_verif = 0
    overdue = 0
    for a in active_assignments:
        st = a.complaint.status
        if st == ComplaintStatus.ASSIGNED.value:
            pending += 1
        elif st == ComplaintStatus.IN_PROGRESS.value:
            in_progress += 1
        elif st == ComplaintStatus.PENDING_VERIFICATION.value:
            awaiting_verif += 1
        if _is_overdue(a.complaint, a.due_at, now_utc):
            overdue += 1

    completed_count = int(
        db.execute(
            select(func.count(Assignment.id))
            .join(Complaint, Assignment.complaint_id == Complaint.id)
            .where(
                Assignment.field_worker_id == current_worker.id,
                Complaint.status.in_([ComplaintStatus.RESOLVED.value, ComplaintStatus.CLOSED.value]),
            )
        ).scalar_one()
    )

    department_name: str | None = None
    if current_worker.department_id is not None:
        department_name = db.execute(
            select(Department.name).where(Department.id == current_worker.department_id)
        ).scalar_one_or_none()

    return WorkerDashboardResponse(
        department_name=department_name,
        assigned_complaints=len(active_assignments),
        pending_tasks=pending,
        in_progress_tasks=in_progress,
        awaiting_verification_tasks=awaiting_verif,
        completed_tasks=completed_count,
        overdue_tasks=overdue,
        active_tasks=[_to_task_summary(a, now_utc) for a in active_assignments[:10]],
    )


def list_worker_tasks(
    db: Session,
    *,
    current_worker: User,
    include_history: bool = False,
) -> list[WorkerTaskSummaryRead]:
    """List current active tasks or full assignment history authorized for current_worker."""
    now_utc = datetime.now(timezone.utc)
    conditions = [Assignment.field_worker_id == current_worker.id]
    if not include_history:
        conditions.append(Assignment.is_active.is_(True))

    rows = list(
        db.execute(
            select(Assignment)
            .join(Complaint, Assignment.complaint_id == Complaint.id)
            .options(
                selectinload(Assignment.department),
                selectinload(Assignment.complaint).selectinload(Complaint.category),
            )
            .where(*conditions)
            .order_by(desc(Assignment.is_active), desc(Assignment.assigned_at))
            .limit(50)
        ).scalars()
    )
    return [_to_task_summary(a, now_utc) for a in rows]


def _load_authorized_active_assignment(
    db: Session, *, complaint_id: uuid.UUID, current_worker: User
) -> Assignment:
    """Ensure current_worker holds the active assignment for complaint_id (blocks reassigned workers)."""
    assignment = db.execute(
        select(Assignment)
        .options(
            selectinload(Assignment.department),
            selectinload(Assignment.complaint).selectinload(Complaint.category),
            selectinload(Assignment.complaint).selectinload(Complaint.images),
            selectinload(Assignment.complaint).selectinload(Complaint.status_history),
            selectinload(Assignment.complaint)
            .selectinload(Complaint.resolution_submissions)
            .selectinload(ResolutionSubmission.submitted_by),
            selectinload(Assignment.complaint)
            .selectinload(Complaint.resolution_submissions)
            .selectinload(ResolutionSubmission.reviewed_by),
            selectinload(Assignment.complaint)
            .selectinload(Complaint.resolution_submissions)
            .selectinload(ResolutionSubmission.images),
        )
        .where(
            Assignment.complaint_id == complaint_id,
            Assignment.field_worker_id == current_worker.id,
            Assignment.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if assignment is None:
        raise DomainError("Active assigned task not found.", status_code=404)
    return assignment


def get_worker_task_detail(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    current_worker: User,
    api_prefix: str,
) -> WorkerTaskDetailRead:
    """Return authorized complaint details for the currently assigned field worker."""
    assignment = _load_authorized_active_assignment(
        db, complaint_id=complaint_id, current_worker=current_worker
    )
    c = assignment.complaint
    now_utc = datetime.now(timezone.utc)
    geom_col = cast(Complaint.location, Geometry(geometry_type="POINT", srid=4326))
    coords = db.execute(
        select(ST_Y(geom_col), ST_X(geom_col)).where(Complaint.id == c.id)
    ).one()

    all_images = [
        ComplaintImageRead(
            id=img.id,
            complaint_id=img.complaint_id,
            content_type=img.content_type,
            file_size_bytes=img.file_size_bytes,
            width=img.width,
            height=img.height,
            purpose=ImagePurpose(img.purpose),
            image_url=f"{api_prefix}/worker/tasks/{c.id}/images/{img.id}",
            created_at=img.created_at,
        )
        for img in c.images
    ]
    img_map = {img.id: img for img in all_images}
    reported_imgs = [i for i in all_images if i.purpose == ImagePurpose.REPORTED_EVIDENCE]
    resolution_imgs = [i for i in all_images if i.purpose == ImagePurpose.RESOLUTION_EVIDENCE]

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
            images=[img_map[img.id] for img in s.images if img.id in img_map],
        )
        for s in sorted(c.resolution_submissions, key=lambda x: x.attempt_number, reverse=True)
    ]

    effective_due = assignment.due_at or c.due_at
    return WorkerTaskDetailRead(
        assignment_id=assignment.id,
        complaint_id=c.id,
        reference_code=c.reference_code,
        title=c.title,
        description=c.description,
        category_name=c.category.name if c.category else "Unknown",
        category_name_te=c.category.name_te if c.category else None,
        department_name=assignment.department.name if assignment.department else "Department",
        status=ComplaintStatus(c.status),
        priority=ComplaintPriority(c.priority),
        address_text=c.address_text,
        due_at=effective_due,
        is_overdue=_is_overdue(c, effective_due, now_utc),
        assigned_at=assignment.assigned_at,
        completed_at=assignment.completed_at,
        is_active=assignment.is_active,
        notes=assignment.notes,
        latitude=float(coords[0]),
        longitude=float(coords[1]),
        requires_resolution_photo=c.category.requires_resolution_photo if c.category else True,
        reported_images=reported_imgs,
        resolution_images=resolution_imgs,
        resolution_submissions=submissions,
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
            for h in c.status_history
        ],
    )


def get_worker_task_image_record(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    image_id: uuid.UUID,
    current_worker: User,
) -> ComplaintImage:
    """Authorize that current_worker holds the active assignment before streaming complaint images."""
    _load_authorized_active_assignment(
        db, complaint_id=complaint_id, current_worker=current_worker
    )
    row = db.execute(
        select(ComplaintImage).where(
            ComplaintImage.id == image_id,
            ComplaintImage.complaint_id == complaint_id,
        )
    ).scalar_one_or_none()
    if row is None:
        raise DomainError("Complaint image not found.", status_code=404)
    return row


def get_worker_active_complaint_for_upload(
    db: Session, *, complaint_id: uuid.UUID, current_worker: User
) -> Complaint:
    """Verify worker holds active IN_PROGRESS/ASSIGNED task before accepting resolution evidence."""
    assignment = _load_authorized_active_assignment(
        db, complaint_id=complaint_id, current_worker=current_worker
    )
    if assignment.complaint.status not in WORKER_EDITABLE_STATUSES:
        raise DomainError(
            "Resolution photos can only be uploaded while the task is Assigned or In Progress.",
            status_code=400,
        )
    return assignment.complaint


def start_worker_task(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    current_worker: User,
    payload: WorkerStartRequest,
    api_prefix: str,
) -> WorkerTaskDetailRead:
    """Move assigned task to IN_PROGRESS."""
    assignment = _load_authorized_active_assignment(
        db, complaint_id=complaint_id, current_worker=current_worker
    )
    c = assignment.complaint
    try:
        validate_and_apply_transition(
            db,
            complaint=c,
            new_status=ComplaintStatus.IN_PROGRESS,
            actor=current_worker,
            remarks=(payload.remarks.strip() if payload.remarks else None)
            or "Field work started on-site.",
        )
    except LifecycleTransitionError as exc:
        raise DomainError(exc.message, status_code=exc.status_code) from exc

    record_audit_log(
        db,
        complaint_id=c.id,
        entity_type="assignment",
        entity_id=assignment.id,
        actor_id=current_worker.id,
        action_type="WORKER_STARTED_TASK",
        reason=payload.remarks,
    )
    db.commit()
    return get_worker_task_detail(
        db, complaint_id=c.id, current_worker=current_worker, api_prefix=api_prefix
    )


def submit_worker_resolution(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    current_worker: User,
    payload: WorkerSubmitResolutionRequest,
    api_prefix: str,
) -> WorkerTaskDetailRead:
    """Submit field resolution notes + evidence photos for administrator verification."""
    assignment = _load_authorized_active_assignment(
        db, complaint_id=complaint_id, current_worker=current_worker
    )
    c = assignment.complaint
    if c.status != ComplaintStatus.IN_PROGRESS.value:
        raise DomainError(
            "Task must be IN_PROGRESS before submitting resolution for verification.",
            status_code=400,
        )

    cleaned_notes = " ".join(payload.resolution_notes.strip().split())
    if len(cleaned_notes) < 10:
        raise DomainError(
            "Meaningful resolution notes (at least 10 characters) are required.",
            status_code=400,
        )

    # Validate uploaded unlinked resolution evidence images belonging to this complaint & worker
    selected_images: list[ComplaintImage] = []
    if payload.image_ids:
        selected_images = list(
            db.execute(
                select(ComplaintImage).where(
                    ComplaintImage.id.in_(payload.image_ids),
                    ComplaintImage.complaint_id == c.id,
                    ComplaintImage.uploaded_by_id == current_worker.id,
                    ComplaintImage.purpose == ImagePurpose.RESOLUTION_EVIDENCE.value,
                    ComplaintImage.resolution_submission_id.is_(None),
                )
            ).scalars()
        )
        if len(selected_images) != len(set(payload.image_ids)):
            raise DomainError(
                "One or more selected resolution images are invalid or already linked.",
                status_code=400,
            )

    requires_photo = c.category.requires_resolution_photo if c.category else True
    exception_reason = (
        payload.photo_exception_reason.strip()
        if payload.photo_exception_reason
        else None
    )
    if len(selected_images) == 0:
        if requires_photo:
            raise DomainError(
                "At least one uploaded resolution evidence photo is required before requesting verification.",
                status_code=400,
            )
        if not exception_reason or len(exception_reason) < 10:
            raise DomainError(
                "A documented explanation (>= 10 characters) is required when submitting without photos for this exception category.",
                status_code=400,
            )

    max_attempt = int(
        db.execute(
            select(func.coalesce(func.max(ResolutionSubmission.attempt_number), 0)).where(
                ResolutionSubmission.complaint_id == c.id
            )
        ).scalar_one()
    )
    submission = ResolutionSubmission(
        complaint_id=c.id,
        assignment_id=assignment.id,
        submitted_by_id=current_worker.id,
        attempt_number=max_attempt + 1,
        resolution_notes=cleaned_notes,
        photo_exception_reason=exception_reason,
        status=ResolutionSubmissionStatus.PENDING_VERIFICATION.value,
    )
    db.add(submission)
    db.flush()

    for img in selected_images:
        img.resolution_submission_id = submission.id
        img.is_citizen_visible = False

    try:
        validate_and_apply_transition(
            db,
            complaint=c,
            new_status=ComplaintStatus.PENDING_VERIFICATION,
            actor=current_worker,
            remarks=f"Field resolution attempt #{submission.attempt_number} submitted for admin review.",
        )
    except LifecycleTransitionError as exc:
        raise DomainError(exc.message, status_code=exc.status_code) from exc

    record_audit_log(
        db,
        complaint_id=c.id,
        entity_type="resolution_submission",
        entity_id=submission.id,
        actor_id=current_worker.id,
        action_type="RESOLUTION_SUBMITTED",
        reason=cleaned_notes,
        details={
            "attempt_number": submission.attempt_number,
            "image_count": len(selected_images),
        },
    )
    notify_active_admins(
        db,
        notification_type="RESOLUTION_PENDING_VERIFICATION",
        title=f"Verification needed: {c.reference_code}",
        message=f"Field worker {current_worker.full_name} submitted resolution attempt #{submission.attempt_number} for {c.reference_code}.",
        complaint_id=c.id,
        dedupe_key_prefix=f"verif_req:{submission.id}",
    )

    db.commit()
    return get_worker_task_detail(
        db, complaint_id=c.id, current_worker=current_worker, api_prefix=api_prefix
    )
