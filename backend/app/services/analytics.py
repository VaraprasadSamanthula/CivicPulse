"""SQL-backed administrative analytics calculations honoring lifecycle and SLA rules."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
import uuid

from sqlalchemy import case, distinct, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.assignment import Assignment
from app.models.category import Category
from app.models.complaint import Complaint
from app.models.complaint_feedback import ComplaintFeedback
from app.models.department import Department
from app.models.enums import ComplaintStatus, ResolutionSubmissionStatus, UserRole
from app.models.resolution_submission import ResolutionSubmission
from app.models.status_history import StatusHistory
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsFilterSummary,
    AnalyticsOverviewResponse,
    AnalyticsTrendsResponse,
    CategoryAnalyticsItem,
    CategoryAnalyticsResponse,
    DepartmentAnalyticsResponse,
    DepartmentPerformanceItem,
    FeedbackAnalyticsResponse,
    FeedbackTrendPoint,
    RatingBucket,
    SlaAnalyticsResponse,
    TrendPoint,
    WorkerAnalyticsResponse,
    WorkerWorkloadItem,
)
from app.services.complaints import DomainError

ACTIVE_LIFECYCLE_STATUSES = {
    ComplaintStatus.REPORTED.value,
    ComplaintStatus.UNDER_REVIEW.value,
    ComplaintStatus.ASSIGNED.value,
    ComplaintStatus.IN_PROGRESS.value,
    ComplaintStatus.PENDING_VERIFICATION.value,
    ComplaintStatus.REOPENED.value,
}
RESOLVED_EQUIVALENT_STATUSES = {
    ComplaintStatus.RESOLVED.value,
    ComplaintStatus.CLOSED.value,
}
EXCLUDED_STATUSES = {
    ComplaintStatus.REJECTED.value,
    ComplaintStatus.DUPLICATE.value,
}


def resolve_analytics_filters(
    settings: Settings,
    *,
    date_from: date | None,
    date_to: date | None,
    category_id: uuid.UUID | None,
    department_id: uuid.UUID | None,
    granularity: str = "day",
) -> tuple[AnalyticsFilterSummary, datetime, datetime]:
    """Validate date ranges and return filter summary alongside UTC datetime bounds."""
    today_utc = datetime.now(timezone.utc).date()
    resolved_to = date_to or today_utc
    resolved_from = date_from or (resolved_to - timedelta(days=29))

    if resolved_from > resolved_to:
        raise DomainError("Start date cannot be after end date.", status_code=400)

    span_days = (resolved_to - resolved_from).days
    if span_days > settings.ANALYTICS_MAX_DAYS_SPAN:
        raise DomainError(
            f"Date range cannot exceed {settings.ANALYTICS_MAX_DAYS_SPAN} days.",
            status_code=400,
        )

    if granularity not in ("day", "week", "month"):
        raise DomainError("Granularity must be day, week, or month.", status_code=400)

    start_dt = datetime.combine(resolved_from, time.min, tzinfo=timezone.utc)
    end_dt_exclusive = datetime.combine(
        resolved_to + timedelta(days=1), time.min, tzinfo=timezone.utc
    )
    summary = AnalyticsFilterSummary(
        date_from=resolved_from,
        date_to=resolved_to,
        category_id=category_id,
        department_id=department_id,
        granularity=granularity,  # type: ignore[arg-type]
    )
    return summary, start_dt, end_dt_exclusive


def _complaint_scope_conditions(
    *,
    category_id: uuid.UUID | None,
    department_id: uuid.UUID | None,
) -> list[object]:
    conditions: list[object] = []
    if category_id is not None:
        conditions.append(Complaint.category_id == category_id)
    if department_id is not None:
        conditions.append(Complaint.department_id == department_id)
    return conditions


def _iter_buckets(
    start_date: date,
    end_date: date,
    granularity: str,
) -> list[tuple[date, datetime, str]]:
    """Build ordered calendar bucket boundaries from start_date through end_date."""
    buckets: list[tuple[date, datetime, str]] = []
    if granularity == "day":
        cursor = start_date
        while cursor <= end_date:
            bucket_end = datetime.combine(cursor + timedelta(days=1), time.min, tzinfo=timezone.utc)
            buckets.append((cursor, bucket_end, cursor.isoformat()))
            cursor += timedelta(days=1)
        return buckets

    if granularity == "week":
        cursor = start_date - timedelta(days=start_date.weekday())
        while cursor <= end_date:
            next_week = cursor + timedelta(days=7)
            capped_end_date = min(next_week, end_date + timedelta(days=1))
            bucket_end = datetime.combine(capped_end_date, time.min, tzinfo=timezone.utc)
            buckets.append((cursor, bucket_end, cursor.isoformat()))
            cursor = next_week
        return buckets

    # Monthly buckets
    cursor = start_date.replace(day=1)
    while cursor <= end_date:
        if cursor.month == 12:
            next_month = cursor.replace(year=cursor.year + 1, month=1, day=1)
        else:
            next_month = cursor.replace(month=cursor.month + 1, day=1)
        capped_end_date = min(next_month, end_date + timedelta(days=1))
        bucket_end = datetime.combine(capped_end_date, time.min, tzinfo=timezone.utc)
        buckets.append((cursor, bucket_end, cursor.strftime("%Y-%m")))
        cursor = next_month
    return buckets


def _bucket_start_for_dt(dt_val: datetime, granularity: str) -> date:
    d = dt_val.astimezone(timezone.utc).date()
    if granularity == "day":
        return d
    if granularity == "week":
        return d - timedelta(days=d.weekday())
    return d.replace(day=1)


def get_analytics_overview(
    db: Session,
    settings: Settings,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
) -> AnalyticsOverviewResponse:
    """Compute overview lifecycle counts cleanly in single SQL aggregations."""
    filters, start_dt, end_dt = resolve_analytics_filters(
        settings,
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        department_id=department_id,
    )
    now_utc = datetime.now(timezone.utc)
    scope_conds = _complaint_scope_conditions(category_id=category_id, department_id=department_id)
    period_conds = [
        *scope_conds,
        Complaint.created_at >= start_dt,
        Complaint.created_at < end_dt,
    ]

    total_all_time = int(
        db.execute(select(func.count(Complaint.id)).where(*scope_conds)).scalar_one()
    )

    row = db.execute(
        select(
            func.count(Complaint.id).label("period_total"),
            func.count(
                case((Complaint.status == ComplaintStatus.REPORTED.value, 1))
            ).label("reported_count"),
            func.count(
                case((Complaint.status == ComplaintStatus.UNDER_REVIEW.value, 1))
            ).label("under_review_count"),
            func.count(
                case((Complaint.status == ComplaintStatus.ASSIGNED.value, 1))
            ).label("assigned_count"),
            func.count(
                case((Complaint.status == ComplaintStatus.IN_PROGRESS.value, 1))
            ).label("in_progress_count"),
            func.count(
                case((Complaint.status == ComplaintStatus.PENDING_VERIFICATION.value, 1))
            ).label("pending_verification_count"),
            func.count(
                case((Complaint.status.in_(ACTIVE_LIFECYCLE_STATUSES), 1))
            ).label("active_count"),
            func.count(
                case((Complaint.status == ComplaintStatus.RESOLVED.value, 1))
            ).label("resolved_count"),
            func.count(
                case((Complaint.status == ComplaintStatus.CLOSED.value, 1))
            ).label("closed_count"),
            func.count(
                case((Complaint.status == ComplaintStatus.REOPENED.value, 1))
            ).label("reopened_count"),
            func.count(
                case((Complaint.status == ComplaintStatus.REJECTED.value, 1))
            ).label("rejected_count"),
            func.count(
                case((Complaint.status == ComplaintStatus.DUPLICATE.value, 1))
            ).label("duplicate_count"),
            func.count(
                case(
                    (
                        Complaint.status.in_(ACTIVE_LIFECYCLE_STATUSES)
                        & Complaint.due_at.is_not(None)
                        & (Complaint.due_at < now_utc),
                        1,
                    )
                )
            ).label("overdue_active_count"),
        ).where(*period_conds)
    ).one()

    period_total = int(row.period_total or 0)
    resolved_count = int(row.resolved_count or 0)
    closed_count = int(row.closed_count or 0)
    rejected_count = int(row.rejected_count or 0)
    duplicate_count = int(row.duplicate_count or 0)
    excluded_count = rejected_count + duplicate_count
    eligible_count = period_total - excluded_count
    resolution_rate = (
        round(((resolved_count + closed_count) / eligible_count) * 100.0, 1)
        if eligible_count > 0
        else None
    )

    return AnalyticsOverviewResponse(
        filters=filters,
        total_complaints=total_all_time,
        period_complaints=period_total,
        reported_count=int(row.reported_count or 0),
        under_review_count=int(row.under_review_count or 0),
        assigned_count=int(row.assigned_count or 0),
        in_progress_count=int(row.in_progress_count or 0),
        pending_verification_count=int(row.pending_verification_count or 0),
        active_count=int(row.active_count or 0),
        resolved_count=resolved_count,
        closed_count=closed_count,
        reopened_count=int(row.reopened_count or 0),
        rejected_count=rejected_count,
        duplicate_count=duplicate_count,
        overdue_active_count=int(row.overdue_active_count or 0),
        excluded_from_resolution_count=excluded_count,
        resolution_rate_percent=resolution_rate,
        generated_at=now_utc,
    )


def get_analytics_trends(
    db: Session,
    settings: Settings,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    granularity: str = "day",
) -> AnalyticsTrendsResponse:
    """Compute reported/resolved/reopened counts and historical StatusHistory backlog."""
    filters, start_dt, end_dt = resolve_analytics_filters(
        settings,
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        department_id=department_id,
        granularity=granularity,
    )
    scope_conds = _complaint_scope_conditions(category_id=category_id, department_id=department_id)

    # Fetch scoped complaints created up to period end (single batched query)
    complaints = list(
        db.execute(
            select(
                Complaint.id,
                Complaint.status,
                Complaint.created_at,
                Complaint.resolved_at,
            ).where(*scope_conds, Complaint.created_at < end_dt)
        ).all()
    )

    complaint_ids = [row.id for row in complaints]
    reported_buckets: dict[date, int] = defaultdict(int)
    resolved_buckets: dict[date, int] = defaultdict(int)
    reopened_buckets: dict[date, int] = defaultdict(int)

    for row in complaints:
        if start_dt <= row.created_at < end_dt:
            reported_buckets[_bucket_start_for_dt(row.created_at, granularity)] += 1
        if (
            row.resolved_at is not None
            and row.status not in EXCLUDED_STATUSES
            and start_dt <= row.resolved_at < end_dt
        ):
            resolved_buckets[_bucket_start_for_dt(row.resolved_at, granularity)] += 1

    history_by_complaint: dict[uuid.UUID, list[tuple[datetime, str]]] = defaultdict(list)
    if complaint_ids:
        hist_rows = db.execute(
            select(
                StatusHistory.complaint_id,
                StatusHistory.new_status,
                StatusHistory.created_at,
            )
            .where(
                StatusHistory.complaint_id.in_(complaint_ids),
                StatusHistory.created_at < end_dt,
            )
            .order_by(StatusHistory.created_at.asc())
        ).all()
        for h_row in hist_rows:
            history_by_complaint[h_row.complaint_id].append((h_row.created_at, h_row.new_status))
            if (
                h_row.new_status == ComplaintStatus.REOPENED.value
                and start_dt <= h_row.created_at < end_dt
            ):
                reopened_buckets[_bucket_start_for_dt(h_row.created_at, granularity)] += 1

    buckets = _iter_buckets(filters.date_from, filters.date_to, granularity)
    series: list[TrendPoint] = []
    for bucket_start, bucket_end, label in buckets:
        backlog = 0
        for row in complaints:
            if row.created_at >= bucket_end:
                continue
            events = history_by_complaint.get(row.id)
            if events:
                latest_status: str | None = None
                for evt_dt, evt_status in events:
                    if evt_dt < bucket_end:
                        latest_status = evt_status
                    else:
                        break
                if latest_status is None:
                    # Fallback to initial REPORTED if history timestamps skew after complaint created_at
                    latest_status = ComplaintStatus.REPORTED.value
            else:
                # Only if legacy test inserted without history row, assume REPORTED before resolved_at
                latest_status = (
                    ComplaintStatus.RESOLVED.value
                    if row.resolved_at is not None and row.resolved_at < bucket_end
                    else ComplaintStatus.REPORTED.value
                )
            if latest_status in ACTIVE_LIFECYCLE_STATUSES:
                backlog += 1

        series.append(
            TrendPoint(
                period_start=bucket_start,
                period_label=label,
                reported_count=reported_buckets[bucket_start],
                resolved_count=resolved_buckets[bucket_start],
                reopened_count=reopened_buckets[bucket_start],
                backlog_count=backlog,
            )
        )

    return AnalyticsTrendsResponse(
        filters=filters,
        series=series,
        generated_at=datetime.now(timezone.utc),
    )


def get_department_analytics(
    db: Session,
    settings: Settings,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
) -> DepartmentAnalyticsResponse:
    """Compute per-department workload, SLA compliance, and feedback metrics without N+1 queries."""
    filters, start_dt, end_dt = resolve_analytics_filters(
        settings,
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        department_id=department_id,
    )
    now_utc = datetime.now(timezone.utc)

    dept_stmt = select(Department).order_by(Department.name.asc())
    if department_id is not None:
        dept_stmt = dept_stmt.where(Department.id == department_id)
    departments = list(db.execute(dept_stmt).scalars())

    period_conds = [
        Complaint.created_at >= start_dt,
        Complaint.created_at < end_dt,
    ]
    if category_id is not None:
        period_conds.append(Complaint.category_id == category_id)
    if department_id is not None:
        period_conds.append(Complaint.department_id == department_id)

    comp_stats = {
        row.department_id: row
        for row in db.execute(
            select(
                Complaint.department_id,
                func.count(
                    case((Complaint.status.in_(ACTIVE_LIFECYCLE_STATUSES), 1))
                ).label("active_workload"),
                func.count(
                    case((Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES), 1))
                ).label("completed_complaints"),
                func.count(
                    case((Complaint.status == ComplaintStatus.PENDING_VERIFICATION.value, 1))
                ).label("pending_verification"),
                func.count(
                    case(
                        (
                            Complaint.status.in_(ACTIVE_LIFECYCLE_STATUSES)
                            & Complaint.due_at.is_not(None)
                            & (Complaint.due_at < now_utc),
                            1,
                        )
                    )
                ).label("overdue_complaints"),
                func.avg(
                    case(
                        (
                            Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES)
                            & Complaint.resolved_at.is_not(None),
                            func.extract("epoch", Complaint.resolved_at - Complaint.created_at) / 3600.0,
                        )
                    )
                ).label("avg_resolution_hours"),
                func.count(
                    case(
                        (
                            Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES)
                            & Complaint.due_at.is_not(None)
                            & Complaint.resolved_at.is_not(None),
                            1,
                        )
                    )
                ).label("sla_evaluable_count"),
                func.count(
                    case(
                        (
                            Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES)
                            & Complaint.due_at.is_not(None)
                            & Complaint.resolved_at.is_not(None)
                            & (Complaint.resolved_at <= Complaint.due_at),
                            1,
                        )
                    )
                ).label("sla_on_time_count"),
            )
            .where(*period_conds, Complaint.department_id.is_not(None))
            .group_by(Complaint.department_id)
        ).all()
    }

    assigned_stmt = (
        select(
            Assignment.department_id,
            func.count(distinct(Assignment.complaint_id)).label("assigned_count"),
        )
        .join(Complaint, Assignment.complaint_id == Complaint.id)
        .where(*period_conds)
        .group_by(Assignment.department_id)
    )
    assigned_counts = {
        row.department_id: int(row.assigned_count or 0)
        for row in db.execute(assigned_stmt).all()
    }

    fb_stmt = (
        select(
            Complaint.department_id,
            func.count(ComplaintFeedback.id).label("fb_count"),
            func.avg(ComplaintFeedback.rating).label("fb_avg"),
        )
        .join(Complaint, ComplaintFeedback.complaint_id == Complaint.id)
        .where(*period_conds, Complaint.department_id.is_not(None))
        .group_by(Complaint.department_id)
    )
    fb_stats = {row.department_id: row for row in db.execute(fb_stmt).all()}

    items: list[DepartmentPerformanceItem] = []
    for dept in departments:
        cs = comp_stats.get(dept.id)
        fb = fb_stats.get(dept.id)
        completed = int(cs.completed_complaints or 0) if cs else 0
        sla_eval = int(cs.sla_evaluable_count or 0) if cs else 0
        sla_on_time = int(cs.sla_on_time_count or 0) if cs else 0
        fb_count = int(fb.fb_count or 0) if fb else 0
        items.append(
            DepartmentPerformanceItem(
                department_id=dept.id,
                department_name=dept.name,
                is_active=dept.is_active,
                assigned_complaints=assigned_counts.get(dept.id, 0),
                active_workload=int(cs.active_workload or 0) if cs else 0,
                completed_complaints=completed,
                pending_verification=int(cs.pending_verification or 0) if cs else 0,
                overdue_complaints=int(cs.overdue_complaints or 0) if cs else 0,
                avg_resolution_hours=(
                    round(float(cs.avg_resolution_hours), 1)
                    if cs and cs.avg_resolution_hours is not None
                    else None
                ),
                sla_evaluable_count=sla_eval,
                sla_compliance_percent=(
                    round((sla_on_time / sla_eval) * 100.0, 1) if sla_eval > 0 else None
                ),
                avg_feedback_rating=(
                    round(float(fb.fb_avg), 2) if fb and fb.fb_avg is not None else None
                ),
                feedback_count=fb_count,
                low_sample_warning=(completed < 3 and fb_count < 3),
            )
        )

    return DepartmentAnalyticsResponse(
        filters=filters,
        items=items,
        generated_at=now_utc,
    )


def get_category_analytics(
    db: Session,
    settings: Settings,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
) -> CategoryAnalyticsResponse:
    """Compute category complaint distribution, active/resolved counts, and average timings."""
    filters, start_dt, end_dt = resolve_analytics_filters(
        settings,
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        department_id=department_id,
    )
    now_utc = datetime.now(timezone.utc)

    cat_stmt = select(Category).order_by(Category.name.asc())
    if category_id is not None:
        cat_stmt = cat_stmt.where(Category.id == category_id)
    categories = list(db.execute(cat_stmt).scalars())

    period_conds = [
        Complaint.created_at >= start_dt,
        Complaint.created_at < end_dt,
    ]
    if category_id is not None:
        period_conds.append(Complaint.category_id == category_id)
    if department_id is not None:
        period_conds.append(Complaint.department_id == department_id)

    stats = {
        row.category_id: row
        for row in db.execute(
            select(
                Complaint.category_id,
                func.count(Complaint.id).label("total_complaints"),
                func.count(
                    case((Complaint.status.in_(ACTIVE_LIFECYCLE_STATUSES), 1))
                ).label("active_complaints"),
                func.count(
                    case((Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES), 1))
                ).label("resolved_complaints"),
                func.count(
                    case(
                        (
                            Complaint.status.in_(ACTIVE_LIFECYCLE_STATUSES)
                            & Complaint.due_at.is_not(None)
                            & (Complaint.due_at < now_utc),
                            1,
                        )
                    )
                ).label("overdue_complaints"),
                func.avg(
                    case(
                        (
                            Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES)
                            & Complaint.resolved_at.is_not(None),
                            func.extract("epoch", Complaint.resolved_at - Complaint.created_at) / 3600.0,
                        )
                    )
                ).label("avg_resolution_hours"),
            )
            .where(*period_conds)
            .group_by(Complaint.category_id)
        ).all()
    }

    total_period = sum(int(row.total_complaints or 0) for row in stats.values())
    items: list[CategoryAnalyticsItem] = []
    for cat in categories:
        st = stats.get(cat.id)
        cat_total = int(st.total_complaints or 0) if st else 0
        items.append(
            CategoryAnalyticsItem(
                category_id=cat.id,
                category_name=cat.name,
                category_name_te=cat.name_te,
                default_target_hours=cat.target_resolution_hours,
                total_complaints=cat_total,
                active_complaints=int(st.active_complaints or 0) if st else 0,
                resolved_complaints=int(st.resolved_complaints or 0) if st else 0,
                overdue_complaints=int(st.overdue_complaints or 0) if st else 0,
                avg_resolution_hours=(
                    round(float(st.avg_resolution_hours), 1)
                    if st and st.avg_resolution_hours is not None
                    else None
                ),
                distribution_percent=(
                    round((cat_total / total_period) * 100.0, 1) if total_period > 0 else 0.0
                ),
            )
        )

    return CategoryAnalyticsResponse(
        filters=filters,
        total_period_complaints=total_period,
        items=items,
        generated_at=now_utc,
    )


def get_sla_analytics(
    db: Session,
    settings: Settings,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
) -> SlaAnalyticsResponse:
    """Compute SLA compliance strictly excluding missing due_at, rejected, and duplicate records."""
    filters, start_dt, end_dt = resolve_analytics_filters(
        settings,
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        department_id=department_id,
    )
    now_utc = datetime.now(timezone.utc)
    period_conds = [
        *_complaint_scope_conditions(category_id=category_id, department_id=department_id),
        Complaint.created_at >= start_dt,
        Complaint.created_at < end_dt,
    ]

    row = db.execute(
        select(
            func.count(
                case((Complaint.status.not_in(EXCLUDED_STATUSES), 1))
            ).label("eligible_complaints"),
            func.count(
                case((Complaint.status.in_(EXCLUDED_STATUSES), 1))
            ).label("excluded_count"),
            func.count(
                case(
                    (
                        Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES)
                        & Complaint.due_at.is_not(None)
                        & Complaint.resolved_at.is_not(None)
                        & (Complaint.resolved_at <= Complaint.due_at),
                        1,
                    )
                )
            ).label("on_time_count"),
            func.count(
                case(
                    (
                        Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES)
                        & Complaint.due_at.is_not(None)
                        & Complaint.resolved_at.is_not(None)
                        & (Complaint.resolved_at > Complaint.due_at),
                        1,
                    )
                )
            ).label("late_count"),
            func.count(
                case(
                    (
                        Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES)
                        & Complaint.due_at.is_(None),
                        1,
                    )
                )
            ).label("missing_due_count"),
            func.count(
                case(
                    (
                        Complaint.status.in_(ACTIVE_LIFECYCLE_STATUSES)
                        & Complaint.due_at.is_not(None)
                        & (Complaint.due_at < now_utc),
                        1,
                    )
                )
            ).label("currently_overdue_active_count"),
            func.avg(
                case(
                    (
                        Complaint.status.in_(RESOLVED_EQUIVALENT_STATUSES)
                        & Complaint.resolved_at.is_not(None),
                        func.extract("epoch", Complaint.resolved_at - Complaint.created_at) / 3600.0,
                    )
                )
            ).label("avg_resolution_hours"),
            func.count(
                case(
                    (
                        Complaint.status.not_in(EXCLUDED_STATUSES)
                        & ((Complaint.reopened_count > 0) | (Complaint.status == ComplaintStatus.REOPENED.value)),
                        1,
                    )
                )
            ).label("reopened_after_resolution_count"),
        ).where(*period_conds)
    ).one()

    reassigned_subq = (
        select(Assignment.complaint_id)
        .join(Complaint, Assignment.complaint_id == Complaint.id)
        .where(*period_conds, Complaint.status.not_in(EXCLUDED_STATUSES))
        .group_by(Assignment.complaint_id)
        .having(func.count(Assignment.id) > 1)
        .subquery()
    )
    reassigned_count = int(
        db.execute(select(func.count()).select_from(reassigned_subq)).scalar_one()
    )

    on_time = int(row.on_time_count or 0)
    late = int(row.late_count or 0)
    evaluable = on_time + late
    compliance = round((on_time / evaluable) * 100.0, 1) if evaluable > 0 else None

    return SlaAnalyticsResponse(
        filters=filters,
        eligible_complaints=int(row.eligible_complaints or 0),
        excluded_rejected_or_duplicate_count=int(row.excluded_count or 0),
        on_time_resolved_count=on_time,
        late_resolved_count=late,
        missing_due_date_count=int(row.missing_due_count or 0),
        currently_overdue_active_count=int(row.currently_overdue_active_count or 0),
        sla_evaluable_resolved_count=evaluable,
        sla_compliance_percent=compliance,
        avg_resolution_hours=(
            round(float(row.avg_resolution_hours), 1)
            if row.avg_resolution_hours is not None
            else None
        ),
        reopened_after_resolution_count=int(row.reopened_after_resolution_count or 0),
        reassigned_count=reassigned_count,
        generated_at=now_utc,
    )


def get_feedback_analytics(
    db: Session,
    settings: Settings,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
) -> FeedbackAnalyticsResponse:
    """Aggregate cycle-scoped citizen satisfaction ratings from 1 to 5 stars."""
    filters, start_dt, end_dt = resolve_analytics_filters(
        settings,
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        department_id=department_id,
    )
    scope_conds = _complaint_scope_conditions(category_id=category_id, department_id=department_id)
    fb_rows = db.execute(
        select(
            ComplaintFeedback.rating,
            ComplaintFeedback.created_at,
        )
        .join(Complaint, ComplaintFeedback.complaint_id == Complaint.id)
        .where(
            *scope_conds,
            ComplaintFeedback.created_at >= start_dt,
            ComplaintFeedback.created_at < end_dt,
        )
    ).all()

    total_ratings = len(fb_rows)
    counts_by_star = {star: 0 for star in range(1, 6)}
    monthly_totals: dict[str, list[int]] = defaultdict(list)

    rating_sum = 0
    for row in fb_rows:
        counts_by_star[row.rating] = counts_by_star.get(row.rating, 0) + 1
        rating_sum += row.rating
        monthly_totals[row.created_at.astimezone(timezone.utc).strftime("%Y-%m")].append(
            row.rating
        )

    monthly_trend = [
        FeedbackTrendPoint(
            period_label=month_key,
            average_rating=round(sum(vals) / len(vals), 2),
            count=len(vals),
        )
        for month_key, vals in sorted(monthly_totals.items())
    ]

    return FeedbackAnalyticsResponse(
        filters=filters,
        total_ratings=total_ratings,
        average_rating=round(rating_sum / total_ratings, 2) if total_ratings > 0 else None,
        rating_distribution=[
            RatingBucket(rating=star, count=counts_by_star[star]) for star in range(1, 6)
        ],
        monthly_trend=monthly_trend,
        generated_at=datetime.now(timezone.utc),
    )


def get_worker_analytics(
    db: Session,
    settings: Settings,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
) -> WorkerAnalyticsResponse:
    """Compute administrator-only field worker operational counts without location tracking."""
    filters, start_dt, end_dt = resolve_analytics_filters(
        settings,
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        department_id=department_id,
    )

    worker_stmt = (
        select(User, Department.name.label("dept_name"))
        .outerjoin(Department, User.department_id == Department.id)
        .where(User.role == UserRole.FIELD_WORKER.value)
        .order_by(User.full_name.asc())
    )
    if department_id is not None:
        worker_stmt = worker_stmt.where(User.department_id == department_id)
    workers = db.execute(worker_stmt).all()

    active_assign_conds = [
        Assignment.is_active.is_(True),
        Assignment.field_worker_id.is_not(None),
    ]
    if category_id is not None:
        active_assign_conds.append(Complaint.category_id == category_id)
    if department_id is not None:
        active_assign_conds.append(Assignment.department_id == department_id)

    active_stats = {
        row.field_worker_id: row
        for row in db.execute(
            select(
                Assignment.field_worker_id,
                func.count(
                    case((Complaint.status == ComplaintStatus.ASSIGNED.value, 1))
                ).label("assigned_active"),
                func.count(
                    case((Complaint.status == ComplaintStatus.IN_PROGRESS.value, 1))
                ).label("in_progress"),
                func.count(
                    case((Complaint.status == ComplaintStatus.PENDING_VERIFICATION.value, 1))
                ).label("pending_verification"),
            )
            .join(Complaint, Assignment.complaint_id == Complaint.id)
            .where(*active_assign_conds)
            .group_by(Assignment.field_worker_id)
        ).all()
    }

    sub_conds = [
        ResolutionSubmission.submitted_at >= start_dt,
        ResolutionSubmission.submitted_at < end_dt,
    ]
    if category_id is not None:
        sub_conds.append(Complaint.category_id == category_id)
    if department_id is not None:
        sub_conds.append(Complaint.department_id == department_id)

    sub_stats = {
        row.submitted_by_id: row
        for row in db.execute(
            select(
                ResolutionSubmission.submitted_by_id,
                func.count(
                    case(
                        (
                            ResolutionSubmission.status
                            == ResolutionSubmissionStatus.APPROVED.value,
                            1,
                        )
                    )
                ).label("approved_count"),
                func.count(
                    case(
                        (
                            ResolutionSubmission.status
                            == ResolutionSubmissionStatus.REJECTED.value,
                            1,
                        )
                    )
                ).label("returned_count"),
            )
            .join(Complaint, ResolutionSubmission.complaint_id == Complaint.id)
            .where(*sub_conds)
            .group_by(ResolutionSubmission.submitted_by_id)
        ).all()
    }

    items: list[WorkerWorkloadItem] = []
    for worker_obj, dept_name in workers:
        act = active_stats.get(worker_obj.id)
        sub = sub_stats.get(worker_obj.id)
        items.append(
            WorkerWorkloadItem(
                worker_id=worker_obj.id,
                full_name=worker_obj.full_name,
                department_name=dept_name,
                is_active=worker_obj.is_active,
                assigned_active_count=(
                    (int(act.assigned_active or 0) + int(act.in_progress or 0) + int(act.pending_verification or 0))
                    if act
                    else 0
                ),
                in_progress_count=int(act.in_progress or 0) if act else 0,
                pending_verification_count=int(act.pending_verification or 0) if act else 0,
                verified_completions_count=int(sub.approved_count or 0) if sub else 0,
                returned_submissions_count=int(sub.returned_count or 0) if sub else 0,
            )
        )

    return WorkerAnalyticsResponse(
        filters=filters,
        items=items,
        generated_at=datetime.now(timezone.utc),
    )
