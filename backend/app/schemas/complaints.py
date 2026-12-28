"""Pydantic request and response schemas for Phase 4 citizen complaints and community features."""

import math
import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import (
    ComplaintPriority,
    ComplaintStatus,
    ImagePurpose,
    ReopenRequestStatus,
)

_SUBMISSION_KEY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def _validate_finite_float(value: float, field_name: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{field_name} must be a finite number.")
    return value


class CategoryRead(BaseModel):
    """Active civic issue category with its auto-routed default department and priority config."""

    id: uuid.UUID
    name: str
    name_te: str | None = None
    description: str
    default_department_id: uuid.UUID | None = None
    default_department_name: str | None = None
    target_resolution_hours: int = 72
    requires_resolution_photo: bool = True


class ComplaintCreateRequest(BaseModel):
    """Strict schema for citizen complaint submission."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=5, max_length=200)
    description: str = Field(..., min_length=15, max_length=4000)
    category_id: uuid.UUID
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    address_text: str | None = Field(default=None, max_length=500)
    is_community_visible: bool = Field(default=False)
    client_submission_key: str | None = Field(default=None, min_length=8, max_length=64)

    @field_validator("title", "description")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned

    @field_validator("title")
    @classmethod
    def validate_title_length(cls, value: str) -> str:
        if len(value) < 5:
            raise ValueError("Title must be at least 5 characters.")
        return value

    @field_validator("description")
    @classmethod
    def validate_description_length(cls, value: str) -> str:
        if len(value) < 15:
            raise ValueError("Description must be at least 15 characters.")
        return value

    @field_validator("address_text")
    @classmethod
    def strip_optional_address(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        return cleaned or None

    @field_validator("client_submission_key")
    @classmethod
    def validate_submission_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not _SUBMISSION_KEY_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "client_submission_key must be 8-64 alphanumeric, hyphen, or underscore characters."
            )
        return cleaned

    @field_validator("latitude")
    @classmethod
    def validate_latitude(cls, value: float) -> float:
        return _validate_finite_float(value, "latitude")

    @field_validator("longitude")
    @classmethod
    def validate_longitude(cls, value: float) -> float:
        return _validate_finite_float(value, "longitude")


class DuplicateSuggestionsRequest(BaseModel):
    """Input for bounded geospatial duplicate complaint checks prior to submission."""

    model_config = ConfigDict(extra="forbid")

    category_id: uuid.UUID
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=4000)

    @field_validator("latitude")
    @classmethod
    def validate_latitude(cls, value: float) -> float:
        return _validate_finite_float(value, "latitude")

    @field_validator("longitude")
    @classmethod
    def validate_longitude(cls, value: float) -> float:
        return _validate_finite_float(value, "longitude")


class ComplaintImageRead(BaseModel):
    """Authenticated complaint image metadata without raw bucket secrets."""

    id: uuid.UUID
    complaint_id: uuid.UUID
    content_type: str
    file_size_bytes: int
    width: int | None = None
    height: int | None = None
    purpose: ImagePurpose
    image_url: str
    created_at: datetime


class StatusHistoryRead(BaseModel):
    """Chronological complaint status update audit entry."""

    id: uuid.UUID
    previous_status: ComplaintStatus | None = None
    new_status: ComplaintStatus
    remarks: str | None = None
    created_at: datetime


class ComplaintSummaryRead(BaseModel):
    """Owner-visible complaint summary item."""

    id: uuid.UUID
    reference_code: str
    title: str
    status: ComplaintStatus
    priority: ComplaintPriority
    category_id: uuid.UUID
    category_name: str
    department_id: uuid.UUID | None = None
    department_name: str | None = None
    address_text: str | None = None
    is_community_visible: bool
    support_count: int
    image_count: int
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None


class FeedbackCreateRequest(BaseModel):
    """Citizen satisfaction rating and comment for a resolved complaint cycle."""

    model_config = ConfigDict(extra="forbid")

    rating: int = Field(..., ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        return cleaned or None


class FeedbackRead(BaseModel):
    """Persisted citizen feedback record."""

    id: uuid.UUID
    complaint_id: uuid.UUID
    citizen_id: uuid.UUID
    resolution_cycle: int
    rating: int
    comment: str | None = None
    created_at: datetime


class ReopenRequestCreate(BaseModel):
    """Citizen request to reopen an officially resolved complaint."""

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=10, max_length=2000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 10:
            raise ValueError("Reopen reason must be at least 10 characters.")
        return cleaned


class ReopenRequestRead(BaseModel):
    """Reopen request status and administrative decision."""

    id: uuid.UUID
    complaint_id: uuid.UUID
    requested_by_id: uuid.UUID
    reason: str
    status: ReopenRequestStatus
    review_reason: str | None = None
    created_at: datetime
    reviewed_at: datetime | None = None


class ComplaintDetailRead(ComplaintSummaryRead):
    """Full owner-visible complaint detail including coordinates, evidence, and audit timeline."""

    description: str
    latitude: float
    longitude: float
    duplicate_of_id: uuid.UUID | None = None
    due_at: datetime | None = None
    is_overdue: bool = False
    reopened_count: int = 0
    rejected_reason: str | None = None
    duplicate_link_reason: str | None = None
    approved_resolution_notes: str | None = None
    can_submit_feedback: bool = False
    can_request_reopen: bool = False
    feedback_entries: list[FeedbackRead] = Field(default_factory=list)
    reopen_requests: list[ReopenRequestRead] = Field(default_factory=list)
    images: list[ComplaintImageRead] = Field(default_factory=list)
    status_history: list[StatusHistoryRead] = Field(default_factory=list)


class ComplaintListResponse(BaseModel):
    """Paginated complaint listing response."""

    items: list[ComplaintSummaryRead]
    total: int
    page: int
    page_size: int


class RecentStatusUpdateRead(BaseModel):
    """Recent status transition summary for citizen dashboard."""

    complaint_id: uuid.UUID
    reference_code: str
    complaint_title: str
    previous_status: ComplaintStatus | None = None
    new_status: ComplaintStatus
    remarks: str | None = None
    created_at: datetime


class CitizenDashboardResponse(BaseModel):
    """Real database-driven metrics and recent activity for the citizen portal."""

    total_complaints: int
    pending_complaints: int
    in_progress_complaints: int
    resolved_complaints: int
    supported_complaints_count: int
    recent_complaints: list[ComplaintSummaryRead]
    recent_updates: list[RecentStatusUpdateRead]


class DuplicateSuggestionRead(BaseModel):
    """Privacy-safe potential duplicate match projection."""

    complaint_id: uuid.UUID
    category_id: uuid.UUID
    category_name: str
    status: ComplaintStatus
    support_count: int
    distance_meters: int
    distance_range_label: str
    approx_area_label: str
    reason: str
    similarity_score: float
    match_score: float = 0.0
    category_match: bool = True
    match_reasons: list[str] = Field(default_factory=list)
    is_own_complaint: bool
    viewer_has_supported: bool
    can_support: bool
    created_at: datetime


class CategorySuggestionRequest(BaseModel):
    """Advisory category suggestion request payload."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=4000)


class CategorySuggestionItemRead(BaseModel):
    """Ranked category candidate with confidence band and bilingual explanation."""

    category_id: uuid.UUID
    category_name: str
    category_name_te: str | None = None
    department_id: uuid.UUID | None = None
    department_name: str | None = None
    confidence: float = Field(..., ge=0.0, le=1.0)
    confidence_band: str
    matched_signals: list[str] = Field(default_factory=list)
    explanation: str
    explanation_te: str


class CategorySuggestionResponse(BaseModel):
    """Response containing advisory category suggestions (never auto-applies)."""

    suggestions: list[CategorySuggestionItemRead] = Field(default_factory=list)
    top_category_id: uuid.UUID | None = None
    is_uncertain: bool
    status_message: str
    status_message_te: str
    model_version: str


class DuplicateSuggestionsResponse(BaseModel):
    """Response from geospatial duplicate discovery."""

    radius_meters: int
    lookback_days: int
    suggestions: list[DuplicateSuggestionRead]


class NearbyCommunityIssueRead(BaseModel):
    """Privacy-safe consented community issue projection with coarsened location."""

    complaint_id: uuid.UUID
    category_id: uuid.UUID
    category_name: str
    status: ComplaintStatus
    support_count: int
    distance_meters: int
    coarse_latitude: float
    coarse_longitude: float
    approx_area_label: str
    is_own_complaint: bool
    viewer_has_supported: bool
    can_support: bool
    created_at: datetime


class NearbyCommunityResponse(BaseModel):
    """Paginated or bounded list of nearby community-visible complaints."""

    items: list[NearbyCommunityIssueRead]
    radius_meters: int
    total: int


class SupportActionResponse(BaseModel):
    """Response after supporting or withdrawing support for a complaint."""

    complaint_id: uuid.UUID
    support_count: int
    viewer_has_supported: bool


class SupportedIssueItemRead(BaseModel):
    """Summary of a community issue currently supported by the authenticated citizen."""

    complaint_id: uuid.UUID
    category_id: uuid.UUID
    category_name: str
    status: ComplaintStatus
    support_count: int
    approx_area_label: str
    can_withdraw: bool
    supported_at: datetime
    complaint_created_at: datetime
