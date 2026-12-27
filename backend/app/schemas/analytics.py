"""Pydantic schemas for Phase 6 administrative and PostGIS spatial analytics."""

from datetime import date, datetime
from typing import Literal
import uuid

from pydantic import BaseModel, Field


class AnalyticsFilterSummary(BaseModel):
    """Applied filter metadata echoed cleanly on analytics responses."""

    date_from: date
    date_to: date
    category_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    granularity: Literal["day", "week", "month"] = "day"


class AnalyticsOverviewResponse(BaseModel):
    """Complaint overview counts with explicit rejection/duplicate exclusion."""

    filters: AnalyticsFilterSummary
    total_complaints: int
    period_complaints: int
    reported_count: int
    under_review_count: int
    assigned_count: int
    in_progress_count: int
    pending_verification_count: int
    active_count: int
    resolved_count: int
    closed_count: int
    reopened_count: int
    rejected_count: int
    duplicate_count: int
    overdue_active_count: int
    excluded_from_resolution_count: int
    resolution_rate_percent: float | None = None
    generated_at: datetime


class TrendPoint(BaseModel):
    """Single chronological bucket combining flow events and historical backlog."""

    period_start: date
    period_label: str
    reported_count: int
    resolved_count: int
    reopened_count: int
    backlog_count: int


class AnalyticsTrendsResponse(BaseModel):
    """Time-series analytics response with historical status-history backlog."""

    filters: AnalyticsFilterSummary
    series: list[TrendPoint] = Field(default_factory=list)
    generated_at: datetime


class DepartmentPerformanceItem(BaseModel):
    """Per-department operational workload, SLA, and satisfaction metrics."""

    department_id: uuid.UUID
    department_name: str
    is_active: bool
    assigned_complaints: int
    active_workload: int
    completed_complaints: int
    pending_verification: int
    overdue_complaints: int
    avg_resolution_hours: float | None = None
    sla_evaluable_count: int
    sla_compliance_percent: float | None = None
    avg_feedback_rating: float | None = None
    feedback_count: int
    low_sample_warning: bool


class DepartmentAnalyticsResponse(BaseModel):
    """Department comparison response."""

    filters: AnalyticsFilterSummary
    items: list[DepartmentPerformanceItem] = Field(default_factory=list)
    generated_at: datetime


class CategoryAnalyticsItem(BaseModel):
    """Per-category volume, active/resolved counts, and timing metrics."""

    category_id: uuid.UUID
    category_name: str
    category_name_te: str | None = None
    default_target_hours: int
    total_complaints: int
    active_complaints: int
    resolved_complaints: int
    overdue_complaints: int
    avg_resolution_hours: float | None = None
    distribution_percent: float


class CategoryAnalyticsResponse(BaseModel):
    """Category breakdown response."""

    filters: AnalyticsFilterSummary
    total_period_complaints: int
    items: list[CategoryAnalyticsItem] = Field(default_factory=list)
    generated_at: datetime


class SlaAnalyticsResponse(BaseModel):
    """Explicit SLA compliance report excluding missing due dates and rejected/duplicate items."""

    filters: AnalyticsFilterSummary
    eligible_complaints: int
    excluded_rejected_or_duplicate_count: int
    on_time_resolved_count: int
    late_resolved_count: int
    missing_due_date_count: int
    currently_overdue_active_count: int
    sla_evaluable_resolved_count: int
    sla_compliance_percent: float | None = None
    avg_resolution_hours: float | None = None
    reopened_after_resolution_count: int
    reassigned_count: int
    generated_at: datetime


class RatingBucket(BaseModel):
    """Count for a single 1–5 star rating."""

    rating: int
    count: int


class FeedbackTrendPoint(BaseModel):
    """Monthly citizen feedback summary."""

    period_label: str
    average_rating: float
    count: int


class FeedbackAnalyticsResponse(BaseModel):
    """Cycle-scoped citizen satisfaction analytics."""

    filters: AnalyticsFilterSummary
    total_ratings: int
    average_rating: float | None = None
    rating_distribution: list[RatingBucket] = Field(default_factory=list)
    monthly_trend: list[FeedbackTrendPoint] = Field(default_factory=list)
    generated_at: datetime


class WorkerWorkloadItem(BaseModel):
    """Administrator-only operational workload counters (no location tracking or public ranking)."""

    worker_id: uuid.UUID
    full_name: str
    department_name: str | None = None
    is_active: bool
    assigned_active_count: int
    in_progress_count: int
    pending_verification_count: int
    verified_completions_count: int
    returned_submissions_count: int


class WorkerAnalyticsResponse(BaseModel):
    """Operational field worker workload summary."""

    filters: AnalyticsFilterSummary
    items: list[WorkerWorkloadItem] = Field(default_factory=list)
    generated_at: datetime


class HotspotCategoryBreakdown(BaseModel):
    """Category share within the selected geographic bounding area."""

    category_id: uuid.UUID
    category_name: str
    complaint_count: int


class HotspotClusterItem(BaseModel):
    """Privacy-preserving aggregated complaint cluster (minimum k >= min_cluster_size)."""

    cluster_id: str
    centroid_latitude: float
    centroid_longitude: float
    grid_size_meters: int
    complaint_count: int
    active_count: int
    resolved_count: int
    overdue_count: int
    dominant_category_name: str | None = None


class HotspotAreaSummary(BaseModel):
    """Aggregated geographic trend summary for the queried region."""

    total_complaints: int
    active_complaints: int
    resolved_complaints: int
    overdue_complaints: int
    category_distribution: list[HotspotCategoryBreakdown] = Field(default_factory=list)


class HotspotAnalyticsResponse(BaseModel):
    """PostGIS grid-clustered hotspot response enforcing privacy threshold suppression."""

    filters: AnalyticsFilterSummary
    status_scope: Literal["all", "active", "resolved"]
    grid_size_meters: int
    min_cluster_size: int
    bbox_applied: bool
    suppressed_cluster_count: int
    privacy_suppressed: bool
    suppressed_notice: str | None = None
    clusters: list[HotspotClusterItem] = Field(default_factory=list)
    summary: HotspotAreaSummary | None = None
    generated_at: datetime
