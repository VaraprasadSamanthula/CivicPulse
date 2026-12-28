"""Business logic, PostGIS queries, privacy projections, and DB transactions for Phase 4."""

from datetime import datetime, timedelta, timezone
import re
import uuid

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKTElement
from geoalchemy2.functions import ST_DWithin, ST_Distance, ST_X, ST_Y
from sqlalchemy import asc, cast, desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased, selectinload

from app.core.config import Settings
from app.models.category import Category
from app.models.complaint import Complaint
from app.models.complaint_feedback import ComplaintFeedback
from app.models.complaint_image import ComplaintImage
from app.models.complaint_support import ComplaintSupport
from app.models.department import Department
from app.models.enums import (
    ComplaintPriority,
    ComplaintStatus,
    ImagePurpose,
    ReopenRequestStatus,
    ResolutionSubmissionStatus,
)
from app.models.reopen_request import ReopenRequest
from app.models.resolution_submission import ResolutionSubmission
from app.models.status_history import StatusHistory
from app.models.user import User
from app.schemas.complaints import (
    CategoryRead,
    CitizenDashboardResponse,
    ComplaintCreateRequest,
    ComplaintDetailRead,
    ComplaintImageRead,
    ComplaintListResponse,
    ComplaintSummaryRead,
    DuplicateSuggestionRead,
    DuplicateSuggestionsRequest,
    DuplicateSuggestionsResponse,
    FeedbackCreateRequest,
    FeedbackRead,
    NearbyCommunityIssueRead,
    NearbyCommunityResponse,
    RecentStatusUpdateRead,
    ReopenRequestCreate,
    ReopenRequestRead,
    StatusHistoryRead,
    SupportActionResponse,
    SupportedIssueItemRead,
)
from app.services.lifecycle import (
    create_notification_idempotent,
    notify_active_admins,
    record_audit_log,
)
from app.services.priority import calculate_priority_score
from app.services.text_similarity import (
    compute_tfidf_cosine_similarities,
    tokenize_multilingual,
)

PENDING_STATUSES = {
    ComplaintStatus.REPORTED.value,
    ComplaintStatus.UNDER_REVIEW.value,
    ComplaintStatus.REOPENED.value,
}
IN_PROGRESS_STATUSES = {
    ComplaintStatus.ASSIGNED.value,
    ComplaintStatus.IN_PROGRESS.value,
    ComplaintStatus.PENDING_VERIFICATION.value,
}
RESOLVED_STATUSES = {
    ComplaintStatus.RESOLVED.value,
    ComplaintStatus.CLOSED.value,
}
ACTIVE_COMMUNITY_STATUSES = {
    ComplaintStatus.REPORTED.value,
    ComplaintStatus.UNDER_REVIEW.value,
    ComplaintStatus.ASSIGNED.value,
    ComplaintStatus.IN_PROGRESS.value,
    ComplaintStatus.PENDING_VERIFICATION.value,
    ComplaintStatus.REOPENED.value,
}

_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "near",
        "there",
        "here",
        "have",
        "been",
        "into",
        "very",
        "issue",
        "problem",
        "road",
        "area",
        "street",
    }
)
_WORD_RE = re.compile(r"[a-z0-9]{3,}")


class DomainError(Exception):
    """Structured domain exception mapped cleanly to HTTP error responses."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def tokenize_for_similarity(text: str | None) -> set[str]:
    """Extract normalized meaningful English and Telugu tokens for explainable similarity."""
    return set(tokenize_multilingual(text))


def compute_text_similarity(
    source_text: str | None,
    candidate_title: str,
    candidate_description: str,
) -> float:
    """Compute bounded multilingual TF-IDF cosine similarity (0.0 to 1.0)."""
    scored = compute_tfidf_cosine_similarities(
        source_text,
        [f"{candidate_title} {candidate_description}"],
    )
    return scored[0][0] if scored else 0.0


def format_distance_range_label(distance_meters: int) -> str:
    """Convert raw distance to a coarse human-readable band."""
    if distance_meters <= 15:
        return "Within 15 m"
    if distance_meters <= 30:
        return "Within 30 m"
    if distance_meters <= 50:
        return "Within 50 m"
    return f"Approx. {((distance_meters + 49) // 50) * 50} m away"


def build_approx_area_label(distance_meters: int, latitude: float, longitude: float) -> str:
    """Produce a privacy-safe coarse locality string without exposing raw citizen address."""
    rounded_lat = round(latitude, 3)
    rounded_lon = round(longitude, 3)
    if distance_meters < 50:
        return f"Same block (~{rounded_lat:.3f}, {rounded_lon:.3f})"
    if distance_meters < 250:
        return f"Immediate vicinity (~{rounded_lat:.3f}, {rounded_lon:.3f})"
    return f"Neighborhood zone (~{rounded_lat:.3f}, {rounded_lon:.3f})"


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def generate_reference_code(db: Session, created_at: datetime | None = None) -> str:
    """Generate a unique human-readable reference code from PostgreSQL sequence."""
    seq_value = db.execute(text_seq_query()).scalar_one()
    year = (created_at or datetime.now(timezone.utc)).year
    return f"CP-{year}-{int(seq_value):06d}"


def text_seq_query():
    """Return parameterized nextval expression for civicpulse.complaint_ref_seq."""
    from sqlalchemy import text

    return text("SELECT nextval('civicpulse.complaint_ref_seq')")


def make_geography_point(longitude: float, latitude: float) -> WKTElement:
    """Construct PostGIS WGS84 point in strict longitude-latitude order."""
    return WKTElement(f"POINT({longitude} {latitude})", srid=4326)


def list_active_categories(db: Session) -> list[CategoryRead]:
    """Return active seeded categories along with their default routed department."""
    stmt = (
        select(Category, Department.name)
        .outerjoin(Department, Category.default_department_id == Department.id)
        .where(Category.is_active.is_(True))
        .order_by(asc(Category.name))
    )
    rows = db.execute(stmt).all()
    return [
        CategoryRead(
            id=cat.id,
            name=cat.name,
            name_te=cat.name_te,
            description=cat.description,
            default_department_id=cat.default_department_id,
            default_department_name=dept_name,
            target_resolution_hours=cat.target_resolution_hours,
            requires_resolution_photo=cat.requires_resolution_photo,
        )
        for cat, dept_name in rows
    ]


def _load_complaint_counts(
    db: Session, complaint_ids: list[uuid.UUID]
) -> tuple[dict[uuid.UUID, int], dict[uuid.UUID, int]]:
    """Batch-load support counts and image counts to prevent N+1 queries."""
    if not complaint_ids:
        return {}, {}

    support_rows = db.execute(
        select(ComplaintSupport.complaint_id, func.count(ComplaintSupport.id))
        .where(ComplaintSupport.complaint_id.in_(complaint_ids))
        .group_by(ComplaintSupport.complaint_id)
    ).all()
    image_rows = db.execute(
        select(ComplaintImage.complaint_id, func.count(ComplaintImage.id))
        .where(ComplaintImage.complaint_id.in_(complaint_ids))
        .group_by(ComplaintImage.complaint_id)
    ).all()
    return (
        {cid: int(cnt) for cid, cnt in support_rows},
        {cid: int(cnt) for cid, cnt in image_rows},
    )


def _to_complaint_summary(
    complaint: Complaint,
    support_count: int,
    image_count: int,
) -> ComplaintSummaryRead:
    return ComplaintSummaryRead(
        id=complaint.id,
        reference_code=complaint.reference_code,
        title=complaint.title,
        status=ComplaintStatus(complaint.status),
        priority=ComplaintPriority(complaint.priority),
        category_id=complaint.category_id,
        category_name=complaint.category.name if complaint.category else "Unknown",
        department_id=complaint.department_id,
        department_name=complaint.department.name if complaint.department else None,
        address_text=complaint.address_text,
        is_community_visible=complaint.is_community_visible,
        support_count=support_count,
        image_count=image_count,
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
        resolved_at=complaint.resolved_at,
    )


def _to_complaint_detail(
    db: Session, complaint: Complaint, api_prefix: str
) -> ComplaintDetailRead:
    """Serialize owned complaint detail with extracted lat/lon, images, and timeline."""
    geom_col = cast(Complaint.location, Geometry(geometry_type="POINT", srid=4326))
    coords = db.execute(
        select(ST_Y(geom_col), ST_X(geom_col)).where(Complaint.id == complaint.id)
    ).one()
    latitude = float(coords[0])
    longitude = float(coords[1])

    support_count = int(
        db.execute(
            select(func.count(ComplaintSupport.id)).where(
                ComplaintSupport.complaint_id == complaint.id
            )
        ).scalar_one()
    )

    # Expose only reported evidence or admin-approved resolution evidence to the owning citizen.
    visible_images = [
        ComplaintImageRead(
            id=img.id,
            complaint_id=img.complaint_id,
            content_type=img.content_type,
            file_size_bytes=img.file_size_bytes,
            width=img.width,
            height=img.height,
            purpose=ImagePurpose(img.purpose),
            image_url=f"{api_prefix}/complaints/{complaint.id}/images/{img.id}",
            created_at=img.created_at,
        )
        for img in complaint.images
        if img.is_citizen_visible
    ]

    # Include approved resolution notes from either this complaint or its canonical parent (never exposing canonical citizen PII).
    target_for_resolution = complaint.duplicate_of_id or complaint.id
    approved_submission = db.execute(
        select(ResolutionSubmission)
        .where(
            ResolutionSubmission.complaint_id == target_for_resolution,
            ResolutionSubmission.status == ResolutionSubmissionStatus.APPROVED.value,
        )
        .order_by(desc(ResolutionSubmission.attempt_number))
    ).scalar_one_or_none()

    # For linked duplicate owners, surface only the approved resolution photo URL safely via their own complaint endpoint if approved
    if complaint.duplicate_of_id and approved_submission:
        canon_res_imgs = list(
            db.execute(
                select(ComplaintImage).where(
                    ComplaintImage.resolution_submission_id == approved_submission.id,
                    ComplaintImage.is_citizen_visible.is_(True),
                )
            ).scalars()
        )
        for cimg in canon_res_imgs:
            visible_images.append(
                ComplaintImageRead(
                    id=cimg.id,
                    complaint_id=complaint.id,
                    content_type=cimg.content_type,
                    file_size_bytes=cimg.file_size_bytes,
                    width=cimg.width,
                    height=cimg.height,
                    purpose=ImagePurpose(cimg.purpose),
                    image_url=f"{api_prefix}/complaints/{complaint.id}/images/{cimg.id}",
                    created_at=cimg.created_at,
                )
            )

    history = [
        StatusHistoryRead(
            id=entry.id,
            previous_status=(
                ComplaintStatus(entry.previous_status)
                if entry.previous_status
                else None
            ),
            new_status=ComplaintStatus(entry.new_status),
            remarks=entry.remarks,
            created_at=entry.created_at,
        )
        for entry in complaint.status_history
    ]

    now_utc = datetime.now(timezone.utc)
    is_overdue = False
    if complaint.due_at and complaint.status not in {
        ComplaintStatus.RESOLVED.value,
        ComplaintStatus.CLOSED.value,
        ComplaintStatus.REJECTED.value,
        ComplaintStatus.DUPLICATE.value,
    }:
        due_aware = (
            complaint.due_at
            if complaint.due_at.tzinfo is not None
            else complaint.due_at.replace(tzinfo=timezone.utc)
        )
        is_overdue = now_utc > due_aware

    effective_resolved_status = complaint.status in {
        ComplaintStatus.RESOLVED.value,
        ComplaintStatus.CLOSED.value,
    }
    if not effective_resolved_status and complaint.duplicate_of_id:
        canon_status = db.execute(
            select(Complaint.status).where(Complaint.id == complaint.duplicate_of_id)
        ).scalar_one_or_none()
        effective_resolved_status = canon_status in {
            ComplaintStatus.RESOLVED.value,
            ComplaintStatus.CLOSED.value,
        }

    current_cycle = complaint.reopened_count + 1
    has_cycle_feedback = any(
        f.resolution_cycle == current_cycle for f in complaint.feedback_entries
    )
    has_pending_reopen = any(
        r.status == ReopenRequestStatus.PENDING.value for r in complaint.reopen_requests
    )

    return ComplaintDetailRead(
        id=complaint.id,
        reference_code=complaint.reference_code,
        title=complaint.title,
        description=complaint.description,
        status=ComplaintStatus(complaint.status),
        priority=ComplaintPriority(complaint.priority),
        category_id=complaint.category_id,
        category_name=complaint.category.name if complaint.category else "Unknown",
        department_id=complaint.department_id,
        department_name=complaint.department.name if complaint.department else None,
        address_text=complaint.address_text,
        is_community_visible=complaint.is_community_visible,
        support_count=support_count,
        image_count=len(visible_images),
        latitude=latitude,
        longitude=longitude,
        duplicate_of_id=complaint.duplicate_of_id,
        due_at=complaint.due_at,
        is_overdue=is_overdue,
        reopened_count=complaint.reopened_count,
        rejected_reason=complaint.rejected_reason,
        duplicate_link_reason=complaint.duplicate_link_reason,
        approved_resolution_notes=(
            approved_submission.resolution_notes if approved_submission else None
        ),
        can_submit_feedback=effective_resolved_status and not has_cycle_feedback,
        can_request_reopen=(
            complaint.status == ComplaintStatus.RESOLVED.value
            and not has_pending_reopen
        ),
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
        images=visible_images,
        status_history=history,
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
        resolved_at=complaint.resolved_at,
    )


def _fetch_owned_complaint(
    db: Session, complaint_id: uuid.UUID, citizen_id: uuid.UUID
) -> Complaint:
    stmt = (
        select(Complaint)
        .options(
            selectinload(Complaint.category),
            selectinload(Complaint.department),
            selectinload(Complaint.images),
            selectinload(Complaint.status_history),
            selectinload(Complaint.feedback_entries),
            selectinload(Complaint.reopen_requests),
        )
        .where(Complaint.id == complaint_id, Complaint.citizen_id == citizen_id)
    )
    complaint = db.execute(stmt).scalar_one_or_none()
    if complaint is None:
        raise DomainError("Complaint not found.", status_code=404)
    return complaint


def create_complaint(
    db: Session,
    *,
    current_user: User,
    payload: ComplaintCreateRequest,
    api_prefix: str,
) -> tuple[ComplaintDetailRead, bool]:
    """Create a complaint atomically with initial StatusHistory and idempotency support.

    Returns (detail, created_new).
    """
    if payload.client_submission_key:
        existing_id = db.execute(
            select(Complaint.id).where(
                Complaint.citizen_id == current_user.id,
                Complaint.client_submission_key == payload.client_submission_key,
            )
        ).scalar_one_or_none()
        if existing_id is not None:
            owned = _fetch_owned_complaint(db, existing_id, current_user.id)
            return _to_complaint_detail(db, owned, api_prefix), False

    category = db.execute(
        select(Category).where(
            Category.id == payload.category_id,
            Category.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if category is None:
        raise DomainError("Selected complaint category is invalid or inactive.", status_code=400)

    now_utc = datetime.now(timezone.utc)
    reference_code = generate_reference_code(db, created_at=now_utc)
    due_at = now_utc + timedelta(hours=category.target_resolution_hours)
    prio_calc = calculate_priority_score(
        category_weight=category.default_severity_weight,
        confirmed_severity=None,
        support_count=0,
        created_at=now_utc,
        due_at=due_at,
        target_resolution_hours=category.target_resolution_hours,
        status=ComplaintStatus.REPORTED.value,
        reopened_count=0,
        now_utc=now_utc,
    )
    complaint = Complaint(
        reference_code=reference_code,
        citizen_id=current_user.id,
        category_id=category.id,
        department_id=category.default_department_id,
        title=payload.title,
        description=payload.description,
        status=ComplaintStatus.REPORTED.value,
        priority=ComplaintPriority.MEDIUM.value,
        suggested_priority=prio_calc.suggested_priority.value,
        priority_score=prio_calc.score,
        priority_breakdown=prio_calc.breakdown,
        due_at=due_at,
        address_text=payload.address_text,
        is_community_visible=payload.is_community_visible,
        client_submission_key=payload.client_submission_key,
        location=make_geography_point(payload.longitude, payload.latitude),
    )

    try:
        db.add(complaint)
        db.flush()

        history = StatusHistory(
            complaint_id=complaint.id,
            previous_status=None,
            new_status=ComplaintStatus.REPORTED.value,
            changed_by_id=current_user.id,
            remarks="Complaint submitted by citizen.",
        )
        db.add(history)
        create_notification_idempotent(
            db,
            recipient_id=current_user.id,
            complaint_id=complaint.id,
            notification_type="COMPLAINT_SUBMITTED",
            title=f"Complaint submitted: {reference_code}",
            message=f"Your complaint '{payload.title}' was received and queued for review.",
            dedupe_key=f"submitted:{complaint.id}",
        )
        notify_active_admins(
            db,
            notification_type="NEW_COMPLAINT_REVIEW",
            title=f"New complaint pending review: {reference_code}",
            message=f"{category.name}: {payload.title}",
            complaint_id=complaint.id,
            dedupe_key_prefix=f"new_comp:{complaint.id}",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if payload.client_submission_key:
            existing_id = db.execute(
                select(Complaint.id).where(
                    Complaint.citizen_id == current_user.id,
                    Complaint.client_submission_key == payload.client_submission_key,
                )
            ).scalar_one_or_none()
            if existing_id is not None:
                owned = _fetch_owned_complaint(db, existing_id, current_user.id)
                return _to_complaint_detail(db, owned, api_prefix), False
        raise DomainError("Could not persist complaint safely. Please retry.", status_code=409) from exc

    created = _fetch_owned_complaint(db, complaint.id, current_user.id)
    return _to_complaint_detail(db, created, api_prefix), True


def get_citizen_dashboard(db: Session, *, current_user: User) -> CitizenDashboardResponse:
    """Compute real database metrics and recent activity for the authenticated citizen."""
    status_counts_rows = db.execute(
        select(Complaint.status, func.count(Complaint.id))
        .where(Complaint.citizen_id == current_user.id)
        .group_by(Complaint.status)
    ).all()

    total = 0
    pending = 0
    in_progress = 0
    resolved = 0
    for status_val, count_val in status_counts_rows:
        cnt = int(count_val)
        total += cnt
        if status_val in PENDING_STATUSES:
            pending += cnt
        elif status_val in IN_PROGRESS_STATUSES:
            in_progress += cnt
        elif status_val in RESOLVED_STATUSES:
            resolved += cnt

    supported_count = int(
        db.execute(
            select(func.count(ComplaintSupport.id)).where(
                ComplaintSupport.user_id == current_user.id
            )
        ).scalar_one()
    )

    recent_complaints = list(
        db.execute(
            select(Complaint)
            .options(selectinload(Complaint.category), selectinload(Complaint.department))
            .where(Complaint.citizen_id == current_user.id)
            .order_by(desc(Complaint.created_at))
            .limit(5)
        ).scalars()
    )
    support_map, image_map = _load_complaint_counts(
        db, [c.id for c in recent_complaints]
    )
    recent_summaries = [
        _to_complaint_summary(
            c,
            support_count=support_map.get(c.id, 0),
            image_count=image_map.get(c.id, 0),
        )
        for c in recent_complaints
    ]

    history_rows = db.execute(
        select(StatusHistory, Complaint.reference_code, Complaint.title)
        .join(Complaint, StatusHistory.complaint_id == Complaint.id)
        .where(Complaint.citizen_id == current_user.id)
        .order_by(desc(StatusHistory.created_at))
        .limit(5)
    ).all()
    recent_updates = [
        RecentStatusUpdateRead(
            complaint_id=entry.complaint_id,
            reference_code=ref_code,
            complaint_title=title,
            previous_status=(
                ComplaintStatus(entry.previous_status)
                if entry.previous_status
                else None
            ),
            new_status=ComplaintStatus(entry.new_status),
            remarks=entry.remarks,
            created_at=entry.created_at,
        )
        for entry, ref_code, title in history_rows
    ]

    return CitizenDashboardResponse(
        total_complaints=total,
        pending_complaints=pending,
        in_progress_complaints=in_progress,
        resolved_complaints=resolved,
        supported_complaints_count=supported_count,
        recent_complaints=recent_summaries,
        recent_updates=recent_updates,
    )


def list_citizen_complaints(
    db: Session,
    *,
    current_user: User,
    search: str | None = None,
    category_id: uuid.UUID | None = None,
    status_filter: ComplaintStatus | None = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 10,
) -> ComplaintListResponse:
    """List complaints owned strictly by the authenticated citizen."""
    conditions = [Complaint.citizen_id == current_user.id]
    if category_id is not None:
        conditions.append(Complaint.category_id == category_id)
    if status_filter is not None:
        conditions.append(Complaint.status == status_filter.value)
    if search:
        cleaned_search = search.strip()
        if cleaned_search:
            pattern = f"%{_escape_like(cleaned_search)}%"
            conditions.append(
                or_(
                    Complaint.reference_code.ilike(pattern, escape="\\"),
                    Complaint.title.ilike(pattern, escape="\\"),
                )
            )

    total = int(
        db.execute(select(func.count(Complaint.id)).where(*conditions)).scalar_one()
    )

    order_clause = (
        asc(Complaint.created_at)
        if sort == "oldest"
        else desc(Complaint.updated_at)
        if sort == "updated"
        else desc(Complaint.created_at)
    )
    offset = (page - 1) * page_size
    rows = list(
        db.execute(
            select(Complaint)
            .options(selectinload(Complaint.category), selectinload(Complaint.department))
            .where(*conditions)
            .order_by(order_clause)
            .offset(offset)
            .limit(page_size)
        ).scalars()
    )
    support_map, image_map = _load_complaint_counts(db, [c.id for c in rows])
    items = [
        _to_complaint_summary(
            c,
            support_count=support_map.get(c.id, 0),
            image_count=image_map.get(c.id, 0),
        )
        for c in rows
    ]
    return ComplaintListResponse(items=items, total=total, page=page, page_size=page_size)


def get_owned_complaint_detail(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    current_user: User,
    api_prefix: str,
) -> ComplaintDetailRead:
    """Return full detail for a complaint owned by the current user."""
    complaint = _fetch_owned_complaint(db, complaint_id, current_user.id)
    return _to_complaint_detail(db, complaint, api_prefix)


def get_owned_complaint_image_record(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    image_id: uuid.UUID,
    current_user: User,
) -> ComplaintImage:
    """Authorize citizen ownership (including approved canonical resolution images for linked duplicates)."""
    own_complaint = db.execute(
        select(Complaint).where(
            Complaint.id == complaint_id,
            Complaint.citizen_id == current_user.id,
        )
    ).scalar_one_or_none()
    if own_complaint is None:
        raise DomainError("Complaint not found.", status_code=404)

    row = db.execute(
        select(ComplaintImage).where(
            ComplaintImage.id == image_id,
            ComplaintImage.complaint_id == own_complaint.id,
            ComplaintImage.is_citizen_visible.is_(True),
        )
    ).scalar_one_or_none()
    if row is None and own_complaint.duplicate_of_id is not None:
        row = db.execute(
            select(ComplaintImage).where(
                ComplaintImage.id == image_id,
                ComplaintImage.complaint_id == own_complaint.duplicate_of_id,
                ComplaintImage.purpose == ImagePurpose.RESOLUTION_EVIDENCE.value,
                ComplaintImage.is_citizen_visible.is_(True),
            )
        ).scalar_one_or_none()
    if row is None:
        raise DomainError("Complaint image not found.", status_code=404)
    return row


def find_duplicate_suggestions(
    db: Session,
    *,
    current_user: User,
    payload: DuplicateSuggestionsRequest,
    settings: Settings,
) -> DuplicateSuggestionsResponse:
    """Find privacy-safe duplicate candidates combining PostGIS ST_DWithin, category relevance, and multilingual TF-IDF."""
    radius_meters = settings.DUPLICATE_SEARCH_RADIUS_METERS
    lookback_days = settings.DUPLICATE_LOOKBACK_DAYS
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    target_point = make_geography_point(payload.longitude, payload.latitude)

    selected_dept_id = db.execute(
        select(Category.default_department_id).where(Category.id == payload.category_id)
    ).scalar_one_or_none()

    geom_col = cast(Complaint.location, Geometry(geometry_type="POINT", srid=4326))
    distance_expr = ST_Distance(Complaint.location, target_point)
    viewer_support = aliased(ComplaintSupport)

    stmt = (
        select(
            Complaint.id,
            Complaint.citizen_id,
            Complaint.category_id,
            Category.name,
            Category.default_department_id,
            Complaint.title,
            Complaint.description,
            Complaint.status,
            Complaint.created_at,
            distance_expr.label("distance_m"),
            ST_Y(geom_col).label("lat"),
            ST_X(geom_col).label("lon"),
            viewer_support.id.label("viewer_support_id"),
        )
        .join(Category, Complaint.category_id == Category.id)
        .outerjoin(
            viewer_support,
            (viewer_support.complaint_id == Complaint.id)
            & (viewer_support.user_id == current_user.id),
        )
        .where(
            Complaint.is_community_visible.is_(True),
            Complaint.status.in_(ACTIVE_COMMUNITY_STATUSES),
            Complaint.created_at >= cutoff,
            ST_DWithin(Complaint.location, target_point, float(radius_meters)),
        )
        .order_by(asc(distance_expr), desc(Complaint.created_at))
        .limit(20)
    )
    rows = db.execute(stmt).all()
    if not rows:
        return DuplicateSuggestionsResponse(
            radius_meters=radius_meters,
            lookback_days=lookback_days,
            suggestions=[],
        )

    support_counts, _ = _load_complaint_counts(db, [r.id for r in rows])
    draft_text = " ".join(part for part in (payload.title, payload.description) if part)
    candidate_corpus = [f"{r.title} {r.description} {r.name}" for r in rows]
    tfidf_results = compute_tfidf_cosine_similarities(draft_text, candidate_corpus)

    suggestions: list[DuplicateSuggestionRead] = []
    for row, (similarity, matched_terms) in zip(rows, tfidf_results, strict=True):
        is_same_category = row.category_id == payload.category_id
        is_same_department = (
            selected_dept_id is not None
            and row.default_department_id == selected_dept_id
        )
        # Only surface cross-category nearby issues when TF-IDF text similarity is meaningful.
        if not is_same_category and similarity < 0.25:
            continue

        distance_m = max(0, int(round(float(row.distance_m))))
        distance_range = format_distance_range_label(distance_m)
        geo_score = max(0.0, 1.0 - (distance_m / max(float(radius_meters), 1.0)))
        cat_score = 1.0 if is_same_category else (0.4 if is_same_department else 0.0)
        match_score = round(
            min(1.0, 0.45 * geo_score + 0.35 * similarity + 0.20 * cat_score),
            2,
        )

        match_reasons: list[str] = [distance_range]
        if is_same_category:
            match_reasons.append(f"Same category ({row.name})")
        elif is_same_department:
            match_reasons.append(f"Same department ({row.name})")
        else:
            match_reasons.append(f"Related issue ({row.name})")

        if similarity >= 0.15 and matched_terms:
            preview_terms = ", ".join(matched_terms[:3])
            match_reasons.append(
                f"TF-IDF text similarity {int(similarity * 100)}% ({preview_terms})"
            )
            reason = (
                f"{'Same' if is_same_category else 'Related'} category ({row.name}), "
                f"{distance_range.lower()}, with {int(similarity * 100)}% TF-IDF text match "
                f"({preview_terms})."
            )
        else:
            reason = f"Same category ({row.name}) reported {distance_range.lower()}."

        is_own = row.citizen_id == current_user.id
        viewer_has_supported = row.viewer_support_id is not None
        can_support = not is_own and row.status in ACTIVE_COMMUNITY_STATUSES
        suggestions.append(
            DuplicateSuggestionRead(
                complaint_id=row.id,
                category_id=row.category_id,
                category_name=row.name,
                status=ComplaintStatus(row.status),
                support_count=support_counts.get(row.id, 0),
                distance_meters=distance_m,
                distance_range_label=distance_range,
                approx_area_label=build_approx_area_label(
                    distance_m, float(row.lat), float(row.lon)
                ),
                reason=reason,
                similarity_score=similarity,
                match_score=match_score,
                category_match=is_same_category,
                match_reasons=match_reasons,
                is_own_complaint=is_own,
                viewer_has_supported=viewer_has_supported,
                can_support=can_support,
                created_at=row.created_at,
            )
        )

    suggestions.sort(
        key=lambda item: (-item.match_score, -item.similarity_score, item.distance_meters)
    )
    return DuplicateSuggestionsResponse(
        radius_meters=radius_meters,
        lookback_days=lookback_days,
        suggestions=suggestions[:5],
    )


def list_nearby_community_issues(
    db: Session,
    *,
    current_user: User,
    latitude: float,
    longitude: float,
    radius_meters: int,
    category_id: uuid.UUID | None = None,
    status_filter: ComplaintStatus | None = None,
) -> NearbyCommunityResponse:
    """List privacy-safe consented community complaints within a bounded radius."""
    target_point = make_geography_point(longitude, latitude)
    geom_col = cast(Complaint.location, Geometry(geometry_type="POINT", srid=4326))
    distance_expr = ST_Distance(Complaint.location, target_point)
    viewer_support = aliased(ComplaintSupport)

    conditions = [
        Complaint.is_community_visible.is_(True),
        ST_DWithin(Complaint.location, target_point, float(radius_meters)),
    ]
    if category_id is not None:
        conditions.append(Complaint.category_id == category_id)
    if status_filter is not None:
        conditions.append(Complaint.status == status_filter.value)

    stmt = (
        select(
            Complaint.id,
            Complaint.citizen_id,
            Complaint.category_id,
            Category.name,
            Complaint.status,
            Complaint.created_at,
            distance_expr.label("distance_m"),
            ST_Y(geom_col).label("lat"),
            ST_X(geom_col).label("lon"),
            viewer_support.id.label("viewer_support_id"),
        )
        .join(Category, Complaint.category_id == Category.id)
        .outerjoin(
            viewer_support,
            (viewer_support.complaint_id == Complaint.id)
            & (viewer_support.user_id == current_user.id),
        )
        .where(*conditions)
        .order_by(asc(distance_expr), desc(Complaint.created_at))
        .limit(50)
    )
    rows = db.execute(stmt).all()
    support_counts, _ = _load_complaint_counts(db, [r.id for r in rows])

    items: list[NearbyCommunityIssueRead] = []
    for row in rows:
        distance_m = max(0, int(round(float(row.distance_m))))
        lat_val = float(row.lat)
        lon_val = float(row.lon)
        is_own = row.citizen_id == current_user.id
        items.append(
            NearbyCommunityIssueRead(
                complaint_id=row.id,
                category_id=row.category_id,
                category_name=row.name,
                status=ComplaintStatus(row.status),
                support_count=support_counts.get(row.id, 0),
                distance_meters=distance_m,
                coarse_latitude=round(lat_val, 3),
                coarse_longitude=round(lon_val, 3),
                approx_area_label=build_approx_area_label(distance_m, lat_val, lon_val),
                is_own_complaint=is_own,
                viewer_has_supported=row.viewer_support_id is not None,
                can_support=not is_own and row.status in ACTIVE_COMMUNITY_STATUSES,
                created_at=row.created_at,
            )
        )

    return NearbyCommunityResponse(
        items=items,
        radius_meters=radius_meters,
        total=len(items),
    )


def add_complaint_support(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    current_user: User,
) -> SupportActionResponse:
    """Endorse an eligible community-visible unresolved complaint (1 per citizen)."""
    complaint = db.execute(
        select(Complaint).where(Complaint.id == complaint_id)
    ).scalar_one_or_none()
    if complaint is None or not complaint.is_community_visible:
        raise DomainError("Eligible community issue not found.", status_code=404)

    if complaint.citizen_id == current_user.id:
        raise DomainError(
            "You cannot endorse your own submitted complaint.",
            status_code=400,
        )

    if complaint.status not in ACTIVE_COMMUNITY_STATUSES:
        raise DomainError(
            "Support is only allowed on unresolved active community issues.",
            status_code=400,
        )

    existing = db.execute(
        select(ComplaintSupport.id).where(
            ComplaintSupport.complaint_id == complaint.id,
            ComplaintSupport.user_id == current_user.id,
        )
    ).scalar_one_or_none()

    if existing is None:
        support = ComplaintSupport(complaint_id=complaint.id, user_id=current_user.id)
        try:
            db.add(support)
            db.commit()
        except IntegrityError:
            db.rollback()

    support_count = int(
        db.execute(
            select(func.count(ComplaintSupport.id)).where(
                ComplaintSupport.complaint_id == complaint.id
            )
        ).scalar_one()
    )
    cat = db.get(Category, complaint.category_id)
    prio_calc = calculate_priority_score(
        category_weight=cat.default_severity_weight if cat else 20,
        confirmed_severity=complaint.confirmed_severity,
        support_count=support_count,
        created_at=complaint.created_at,
        due_at=complaint.due_at,
        target_resolution_hours=cat.target_resolution_hours if cat else 72,
        status=complaint.status,
        reopened_count=complaint.reopened_count,
    )
    complaint.priority_score = prio_calc.score
    complaint.suggested_priority = prio_calc.suggested_priority.value
    complaint.priority_breakdown = prio_calc.breakdown
    db.commit()
    return SupportActionResponse(
        complaint_id=complaint.id,
        support_count=support_count,
        viewer_has_supported=True,
    )


def remove_complaint_support(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    current_user: User,
) -> SupportActionResponse:
    """Withdraw the authenticated citizen's endorsement from a complaint."""
    complaint = db.execute(
        select(Complaint).where(Complaint.id == complaint_id)
    ).scalar_one_or_none()
    if complaint is None:
        raise DomainError("Complaint not found.", status_code=404)

    existing = db.execute(
        select(ComplaintSupport).where(
            ComplaintSupport.complaint_id == complaint.id,
            ComplaintSupport.user_id == current_user.id,
        )
    ).scalar_one_or_none()
    if existing is not None:
        db.delete(existing)
        db.commit()

    support_count = int(
        db.execute(
            select(func.count(ComplaintSupport.id)).where(
                ComplaintSupport.complaint_id == complaint.id
            )
        ).scalar_one()
    )
    cat = db.get(Category, complaint.category_id)
    prio_calc = calculate_priority_score(
        category_weight=cat.default_severity_weight if cat else 20,
        confirmed_severity=complaint.confirmed_severity,
        support_count=support_count,
        created_at=complaint.created_at,
        due_at=complaint.due_at,
        target_resolution_hours=cat.target_resolution_hours if cat else 72,
        status=complaint.status,
        reopened_count=complaint.reopened_count,
    )
    complaint.priority_score = prio_calc.score
    complaint.suggested_priority = prio_calc.suggested_priority.value
    complaint.priority_breakdown = prio_calc.breakdown
    db.commit()
    return SupportActionResponse(
        complaint_id=complaint.id,
        support_count=support_count,
        viewer_has_supported=False,
    )


def list_supported_issues(
    db: Session,
    *,
    current_user: User,
) -> list[SupportedIssueItemRead]:
    """List community-visible issues endorsed by the authenticated citizen."""
    geom_col = cast(Complaint.location, Geometry(geometry_type="POINT", srid=4326))
    rows = db.execute(
        select(
            ComplaintSupport.complaint_id,
            ComplaintSupport.created_at.label("supported_at"),
            Complaint.category_id,
            Category.name.label("category_name"),
            Complaint.status,
            Complaint.created_at.label("complaint_created_at"),
            ST_Y(geom_col).label("lat"),
            ST_X(geom_col).label("lon"),
        )
        .join(Complaint, ComplaintSupport.complaint_id == Complaint.id)
        .join(Category, Complaint.category_id == Category.id)
        .where(
            ComplaintSupport.user_id == current_user.id,
            Complaint.is_community_visible.is_(True),
        )
        .order_by(desc(ComplaintSupport.created_at))
        .limit(50)
    ).all()

    support_counts, _ = _load_complaint_counts(
        db, [row.complaint_id for row in rows]
    )
    return [
        SupportedIssueItemRead(
            complaint_id=row.complaint_id,
            category_id=row.category_id,
            category_name=row.category_name,
            status=ComplaintStatus(row.status),
            support_count=support_counts.get(row.complaint_id, 0),
            approx_area_label=f"Zone (~{round(float(row.lat), 3):.3f}, {round(float(row.lon), 3):.3f})",
            can_withdraw=True,
            supported_at=row.supported_at,
            complaint_created_at=row.complaint_created_at,
        )
        for row in rows
    ]


def submit_complaint_feedback(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    current_user: User,
    payload: FeedbackCreateRequest,
) -> FeedbackRead:
    """Allow owning citizen (including linked duplicate owner) to submit one feedback per resolution cycle."""
    complaint = db.execute(
        select(Complaint).where(
            Complaint.id == complaint_id,
            Complaint.citizen_id == current_user.id,
        )
    ).scalar_one_or_none()
    if complaint is None:
        raise DomainError("Complaint not found.", status_code=404)

    is_resolved = complaint.status in {
        ComplaintStatus.RESOLVED.value,
        ComplaintStatus.CLOSED.value,
    }
    if not is_resolved and complaint.duplicate_of_id is not None:
        canon_status = db.execute(
            select(Complaint.status).where(Complaint.id == complaint.duplicate_of_id)
        ).scalar_one_or_none()
        is_resolved = canon_status in {
            ComplaintStatus.RESOLVED.value,
            ComplaintStatus.CLOSED.value,
        }

    if not is_resolved:
        raise DomainError(
            "Feedback can only be submitted after the complaint has been verified resolved.",
            status_code=400,
        )

    cycle = complaint.reopened_count + 1
    existing = db.execute(
        select(ComplaintFeedback).where(
            ComplaintFeedback.complaint_id == complaint.id,
            ComplaintFeedback.citizen_id == current_user.id,
            ComplaintFeedback.resolution_cycle == cycle,
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise DomainError(
            "Feedback has already been submitted for this resolution cycle.",
            status_code=409,
        )

    feedback = ComplaintFeedback(
        complaint_id=complaint.id,
        citizen_id=current_user.id,
        resolution_cycle=cycle,
        rating=payload.rating,
        comment=payload.comment,
    )
    db.add(feedback)
    db.flush()
    record_audit_log(
        db,
        complaint_id=complaint.id,
        entity_type="complaint_feedback",
        entity_id=feedback.id,
        actor_id=current_user.id,
        action_type="FEEDBACK_SUBMITTED",
        details={"rating": payload.rating, "resolution_cycle": cycle},
    )
    db.commit()
    db.refresh(feedback)
    return FeedbackRead(
        id=feedback.id,
        complaint_id=feedback.complaint_id,
        citizen_id=feedback.citizen_id,
        resolution_cycle=feedback.resolution_cycle,
        rating=feedback.rating,
        comment=feedback.comment,
        created_at=feedback.created_at,
    )


def request_complaint_reopen(
    db: Session,
    *,
    complaint_id: uuid.UUID,
    current_user: User,
    payload: ReopenRequestCreate,
    settings: Settings,
) -> ReopenRequestRead:
    """Allow owning citizen to submit an audited reopening request within the configured window."""
    complaint = db.execute(
        select(Complaint).where(
            Complaint.id == complaint_id,
            Complaint.citizen_id == current_user.id,
        )
    ).scalar_one_or_none()
    if complaint is None:
        raise DomainError("Complaint not found.", status_code=404)

    if complaint.status != ComplaintStatus.RESOLVED.value:
        raise DomainError(
            "Only officially resolved complaints can be requested for reopening.",
            status_code=400,
        )

    now_utc = datetime.now(timezone.utc)
    if complaint.resolved_at is not None:
        resolved_aware = (
            complaint.resolved_at
            if complaint.resolved_at.tzinfo is not None
            else complaint.resolved_at.replace(tzinfo=timezone.utc)
        )
        if now_utc - resolved_aware > timedelta(days=settings.REOPEN_WINDOW_DAYS):
            raise DomainError(
                f"The {settings.REOPEN_WINDOW_DAYS}-day reopening window for this complaint has expired.",
                status_code=400,
            )

    existing_pending = db.execute(
        select(ReopenRequest.id).where(
            ReopenRequest.complaint_id == complaint.id,
            ReopenRequest.status == ReopenRequestStatus.PENDING.value,
        )
    ).scalar_one_or_none()
    if existing_pending is not None:
        raise DomainError(
            "A reopening request is already pending administrative review.",
            status_code=409,
        )

    reopen_req = ReopenRequest(
        complaint_id=complaint.id,
        requested_by_id=current_user.id,
        reason=payload.reason,
        status=ReopenRequestStatus.PENDING.value,
    )
    db.add(reopen_req)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(
            "A reopening request is already pending administrative review.",
            status_code=409,
        ) from exc

    record_audit_log(
        db,
        complaint_id=complaint.id,
        entity_type="reopen_request",
        entity_id=reopen_req.id,
        actor_id=current_user.id,
        action_type="REOPEN_REQUESTED",
        reason=payload.reason,
    )
    notify_active_admins(
        db,
        notification_type="REOPEN_REQUESTED",
        title=f"Reopen requested: {complaint.reference_code}",
        message=f"Citizen requested reopening of {complaint.reference_code}: {payload.reason}",
        complaint_id=complaint.id,
        dedupe_key_prefix=f"reopen_req:{reopen_req.id}",
    )
    db.commit()
    db.refresh(reopen_req)
    return ReopenRequestRead(
        id=reopen_req.id,
        complaint_id=reopen_req.complaint_id,
        requested_by_id=reopen_req.requested_by_id,
        reason=reopen_req.reason,
        status=ReopenRequestStatus(reopen_req.status),
        review_reason=reopen_req.review_reason,
        created_at=reopen_req.created_at,
        reviewed_at=reopen_req.reviewed_at,
    )
