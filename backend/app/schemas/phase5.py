"""Pydantic schemas for Phase 5 admin governance, worker operations, resolution, and notifications."""

from datetime import datetime
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH
from app.models.enums import (
    ComplaintPriority,
    ComplaintStatus,
    ReopenRequestStatus,
    ResolutionSubmissionStatus,
)
from app.schemas.complaints import (
    ComplaintImageRead,
    ComplaintSummaryRead,
    FeedbackRead,
    ReopenRequestRead,
    StatusHistoryRead,
)


class NotificationRead(BaseModel):
    """In-app notification item."""

    id: uuid.UUID
    complaint_id: uuid.UUID | None = None
    notification_type: str
    title: str
    message: str
    is_read: bool
    created_at: datetime
    read_at: datetime | None = None


class NotificationListResponse(BaseModel):
    """Paginated notification list paired with live unread count."""

    items: list[NotificationRead]
    unread_count: int
    total: int


class NotificationMarkAllResponse(BaseModel):
    """Response after marking all unread notifications as read."""

    updated_count: int
    unread_count: int


class AuditLogRead(BaseModel):
    """Internal administrative and operational audit trail entry."""

    id: uuid.UUID
    complaint_id: uuid.UUID | None = None
    entity_type: str
    entity_id: uuid.UUID | None = None
    actor_id: uuid.UUID
    actor_name: str
    actor_role: str
    action_type: str
    reason: str | None = None
    details: dict[str, Any] | None = None
    created_at: datetime


class AssignmentSummaryRead(BaseModel):
    """Active or historical assignment record."""

    id: uuid.UUID
    complaint_id: uuid.UUID
    department_id: uuid.UUID
    department_name: str
    field_worker_id: uuid.UUID | None = None
    field_worker_name: str | None = None
    field_worker_email: str | None = None
    assigned_by_id: uuid.UUID
    assigned_by_name: str
    assigned_at: datetime
    completed_at: datetime | None = None
    due_at: datetime | None = None
    is_active: bool
    notes: str | None = None
    reassignment_reason: str | None = None


class ResolutionSubmissionRead(BaseModel):
    """Field-worker resolution submission and verification record."""

    id: uuid.UUID
    complaint_id: uuid.UUID
    assignment_id: uuid.UUID
    submitted_by_id: uuid.UUID
    submitted_by_name: str
    attempt_number: int
    resolution_notes: str
    photo_exception_reason: str | None = None
    status: ResolutionSubmissionStatus
    reviewed_by_id: uuid.UUID | None = None
    reviewed_by_name: str | None = None
    review_notes: str | None = None
    submitted_at: datetime
    reviewed_at: datetime | None = None
    images: list[ComplaintImageRead] = Field(default_factory=list)


class DepartmentWorkloadItem(BaseModel):
    """Open complaint and worker workload summary per department."""

    department_id: uuid.UUID
    department_name: str
    is_active: bool
    open_complaints: int
    overdue_complaints: int
    active_workers: int


class AdminDashboardResponse(BaseModel):
    """Real database-driven metrics and triage queues for the administrator dashboard."""

    total_complaints: int
    reported_complaints: int
    awaiting_triage_complaints: int
    assigned_complaints: int
    in_progress_complaints: int
    pending_verification_complaints: int
    resolved_complaints: int
    reopened_complaints: int
    overdue_complaints: int
    high_priority_complaints: int
    active_field_workers: int
    department_workload: list[DepartmentWorkloadItem]
    recent_complaints: list[ComplaintSummaryRead]
    priority_queue: list[ComplaintSummaryRead]
    verification_queue: list[ComplaintSummaryRead]


class AdminComplaintListResponse(BaseModel):
    """Paginated administrator complaint queue response."""

    items: list[ComplaintSummaryRead]
    total: int
    page: int
    page_size: int


class AdminComplaintDetailRead(ComplaintSummaryRead):
    """Full administrator view including internal notes, priority breakdown, assignments, resolution attempts, and audit log."""

    description: str
    citizen_id: uuid.UUID
    citizen_name: str
    citizen_email: str
    latitude: float
    longitude: float
    confirmed_severity: ComplaintPriority | None = None
    suggested_priority: ComplaintPriority
    priority_score: int
    priority_breakdown: dict[str, Any] | None = None
    priority_override_reason: str | None = None
    priority_updated_at: datetime | None = None
    due_at: datetime | None = None
    is_overdue: bool
    reopened_count: int
    reopened_at: datetime | None = None
    rejected_reason: str | None = None
    internal_notes: str | None = None
    duplicate_of_id: uuid.UUID | None = None
    duplicate_link_reason: str | None = None
    duplicate_linked_at: datetime | None = None
    requires_resolution_photo: bool
    images: list[ComplaintImageRead] = Field(default_factory=list)
    status_history: list[StatusHistoryRead] = Field(default_factory=list)
    assignments: list[AssignmentSummaryRead] = Field(default_factory=list)
    resolution_submissions: list[ResolutionSubmissionRead] = Field(default_factory=list)
    feedback_entries: list[FeedbackRead] = Field(default_factory=list)
    reopen_requests: list[ReopenRequestRead] = Field(default_factory=list)
    audit_logs: list[AuditLogRead] = Field(default_factory=list)


class AdminTriageRequest(BaseModel):
    """Review/approve, transfer department, update internal notes, or reject a complaint."""

    model_config = ConfigDict(extra="forbid")

    action: str = Field(..., pattern="^(start_review|transfer_department|reject|update_notes)$")
    department_id: uuid.UUID | None = None
    confirmed_severity: ComplaintPriority | None = None
    reason: str | None = Field(default=None, max_length=1000)
    internal_notes: str | None = Field(default=None, max_length=4000)


class AdminPriorityUpdateRequest(BaseModel):
    """Confirm severity or override official priority with a mandatory reason."""

    model_config = ConfigDict(extra="forbid")

    confirmed_severity: ComplaintPriority | None = None
    override_priority: ComplaintPriority | None = None
    reason: str = Field(..., min_length=5, max_length=1000)
    recalculate_only: bool = False


class AdminDuplicateLinkRequest(BaseModel):
    """Link a complaint to a canonical complaint with a mandatory reason."""

    model_config = ConfigDict(extra="forbid")

    canonical_complaint_id: uuid.UUID
    reason: str = Field(..., min_length=5, max_length=1000)


class AdminDuplicateUnlinkRequest(BaseModel):
    """Reverse a duplicate link with a mandatory audited reason."""

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=5, max_length=1000)


class AdminDueDateUpdateRequest(BaseModel):
    """Update operational target due date with an audited reason."""

    model_config = ConfigDict(extra="forbid")

    due_at: datetime
    reason: str = Field(..., min_length=5, max_length=1000)


class AdminAssignRequest(BaseModel):
    """Assign or reassign a complaint to an active department field worker."""

    model_config = ConfigDict(extra="forbid")

    department_id: uuid.UUID
    field_worker_id: uuid.UUID
    notes: str | None = Field(default=None, max_length=2000)
    due_at: datetime | None = None
    reassignment_reason: str | None = Field(default=None, max_length=1000)


class AdminVerificationDecisionRequest(BaseModel):
    """Approve resolution or return incomplete work for correction."""

    model_config = ConfigDict(extra="forbid")

    decision: str = Field(..., pattern="^(approve|return_for_correction)$")
    reason: str = Field(..., min_length=5, max_length=2000)
    reassign_worker_id: uuid.UUID | None = None


class AdminReopenDecisionRequest(BaseModel):
    """Approve or reject a citizen's reopening request."""

    model_config = ConfigDict(extra="forbid")

    decision: str = Field(..., pattern="^(approve|reject)$")
    reason: str = Field(..., min_length=5, max_length=2000)


class DepartmentManageItem(BaseModel):
    """Department row with worker and workload stats."""

    id: uuid.UUID
    name: str
    description: str
    is_active: bool
    active_workers_count: int
    open_complaints_count: int
    created_at: datetime
    updated_at: datetime


class DepartmentCreateRequest(BaseModel):
    """Create a municipal department."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(..., min_length=5, max_length=1000)


class DepartmentUpdateRequest(BaseModel):
    """Update or activate/deactivate a municipal department."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, min_length=5, max_length=1000)
    is_active: bool | None = None


class CategoryManageItem(BaseModel):
    """Category configuration row."""

    id: uuid.UUID
    name: str
    name_te: str | None = None
    description: str
    default_department_id: uuid.UUID | None = None
    default_department_name: str | None = None
    default_severity_weight: int
    target_resolution_hours: int
    requires_resolution_photo: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CategoryCreateRequest(BaseModel):
    """Create a complaint category with severity weight and resolution target."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=120)
    name_te: str | None = Field(default=None, max_length=160)
    description: str = Field(..., min_length=5, max_length=1000)
    default_department_id: uuid.UUID
    default_severity_weight: int = Field(default=20, ge=0, le=30)
    target_resolution_hours: int = Field(default=72, ge=1, le=720)
    requires_resolution_photo: bool = True


class CategoryUpdateRequest(BaseModel):
    """Update category properties or soft-deactivate it."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=120)
    name_te: str | None = Field(default=None, max_length=160)
    description: str | None = Field(default=None, min_length=5, max_length=1000)
    default_department_id: uuid.UUID | None = None
    default_severity_weight: int | None = Field(default=None, ge=0, le=30)
    target_resolution_hours: int | None = Field(default=None, ge=1, le=720)
    requires_resolution_photo: bool | None = None
    is_active: bool | None = None


class FieldWorkerManageItem(BaseModel):
    """Field worker account & workload summary."""

    id: uuid.UUID
    full_name: str
    email: str
    department_id: uuid.UUID | None = None
    department_name: str | None = None
    is_active: bool
    must_change_password: bool
    active_task_count: int
    completed_task_count: int
    created_at: datetime


class FieldWorkerProvisionRequest(BaseModel):
    """Admin-authorized field worker provisioning payload requiring an explicit initial password."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr = Field(..., max_length=255)
    department_id: uuid.UUID
    initial_password: str = Field(
        ..., min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH
    )

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return cleaned


class FieldWorkerUpdateRequest(BaseModel):
    """Update worker department or active/inactive status."""

    model_config = ConfigDict(extra="forbid")

    department_id: uuid.UUID | None = None
    is_active: bool | None = None


class WorkerDashboardResponse(BaseModel):
    """Field worker portal operational metrics and upcoming tasks."""

    department_name: str | None = None
    assigned_complaints: int
    pending_tasks: int
    in_progress_tasks: int
    awaiting_verification_tasks: int
    completed_tasks: int
    overdue_tasks: int
    active_tasks: list["WorkerTaskSummaryRead"]


class WorkerTaskSummaryRead(BaseModel):
    """Authorized summary of a task assigned to the authenticated field worker."""

    assignment_id: uuid.UUID
    complaint_id: uuid.UUID
    reference_code: str
    title: str
    category_name: str
    category_name_te: str | None = None
    department_name: str
    status: ComplaintStatus
    priority: ComplaintPriority
    address_text: str | None = None
    due_at: datetime | None = None
    is_overdue: bool
    assigned_at: datetime
    completed_at: datetime | None = None
    is_active: bool
    notes: str | None = None


class WorkerTaskDetailRead(WorkerTaskSummaryRead):
    """Full authorized field-worker view of an assigned complaint."""

    description: str
    latitude: float
    longitude: float
    requires_resolution_photo: bool
    reported_images: list[ComplaintImageRead] = Field(default_factory=list)
    resolution_images: list[ComplaintImageRead] = Field(default_factory=list)
    resolution_submissions: list[ResolutionSubmissionRead] = Field(default_factory=list)
    status_history: list[StatusHistoryRead] = Field(default_factory=list)


class WorkerStartRequest(BaseModel):
    """Optional work-start notes when moving from ASSIGNED to IN_PROGRESS."""

    model_config = ConfigDict(extra="forbid")

    remarks: str | None = Field(default=None, max_length=1000)


class WorkerSubmitResolutionRequest(BaseModel):
    """Field-worker resolution submission payload for admin verification."""

    model_config = ConfigDict(extra="forbid")

    resolution_notes: str = Field(..., min_length=10, max_length=3000)
    image_ids: list[uuid.UUID] = Field(default_factory=list)
    photo_exception_reason: str | None = Field(default=None, max_length=1000)
