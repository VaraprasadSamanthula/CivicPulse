"""Complaint ORM model with PostGIS geography point storage."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from geoalchemy2 import Geography
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import CIVICPULSE_SCHEMA, Base
from app.models.enums import ComplaintPriority, ComplaintStatus

if TYPE_CHECKING:
    from app.models.assignment import Assignment
    from app.models.audit_log import AuditLog
    from app.models.category import Category
    from app.models.complaint_feedback import ComplaintFeedback
    from app.models.complaint_image import ComplaintImage
    from app.models.complaint_support import ComplaintSupport
    from app.models.department import Department
    from app.models.notification import Notification
    from app.models.reopen_request import ReopenRequest
    from app.models.resolution_submission import ResolutionSubmission
    from app.models.status_history import StatusHistory
    from app.models.user import User


class Complaint(Base):
    """Citizen-reported civic infrastructure issue with PostGIS geographic coordinates."""

    __tablename__ = "complaints"
    __table_args__ = (
        CheckConstraint(
            "status IN ('REPORTED', 'UNDER_REVIEW', 'ASSIGNED', 'IN_PROGRESS', "
            "'PENDING_VERIFICATION', 'RESOLVED', 'CLOSED', 'REOPENED', 'REJECTED', 'DUPLICATE')",
            name="valid_complaint_status",
        ),
        CheckConstraint(
            "priority IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="valid_complaint_priority",
        ),
        CheckConstraint(
            "confirmed_severity IS NULL OR confirmed_severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="valid_confirmed_severity",
        ),
        CheckConstraint(
            "suggested_priority IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="valid_suggested_priority",
        ),
        CheckConstraint(
            "priority_score >= 0 AND priority_score <= 100",
            name="valid_priority_score",
        ),
        CheckConstraint(
            "duplicate_of_id IS NULL OR duplicate_of_id <> id",
            name="no_self_duplicate",
        ),
        Index("ix_complaints_citizen_id", "citizen_id"),
        Index("ix_complaints_category_id", "category_id"),
        Index("ix_complaints_department_id", "department_id"),
        Index("ix_complaints_status", "status"),
        Index("ix_complaints_priority", "priority"),
        Index("ix_complaints_priority_score", "priority_score"),
        Index("ix_complaints_due_at", "due_at"),
        Index("ix_complaints_status_category", "status", "category_id"),
        Index(
            "ix_complaints_community_visible",
            "is_community_visible",
            "status",
            "category_id",
        ),
        Index("ix_complaints_created_at", "created_at"),
        Index("ix_complaints_duplicate_of_id", "duplicate_of_id"),
        Index("ix_complaints_location_gist", "location", postgresql_using="gist"),
        Index(
            "uq_complaints_citizen_submission_key",
            "citizen_id",
            "client_submission_key",
            unique=True,
            postgresql_where=text("client_submission_key IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    reference_code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    citizen_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.departments.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ComplaintStatus.REPORTED.value,
        server_default=text("'REPORTED'"),
    )
    priority: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=ComplaintPriority.MEDIUM.value,
        server_default=text("'MEDIUM'"),
    )
    confirmed_severity: Mapped[str | None] = mapped_column(String(16), nullable=True)
    suggested_priority: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=ComplaintPriority.MEDIUM.value,
        server_default=text("'MEDIUM'"),
    )
    priority_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=25,
        server_default=text("25"),
    )
    priority_breakdown: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    priority_overridden_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.users.id", ondelete="SET NULL"),
        nullable=True,
    )
    priority_override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    overdue_notified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    reopened_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    reopened_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    rejected_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    address_text: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_community_visible: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    client_submission_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Stored in WGS 84 geographic coordinates (longitude, latitude order) for accurate meter-based distance queries.
    location: Mapped[Any] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=False),
        nullable=False,
    )
    duplicate_of_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.complaints.id", ondelete="SET NULL"),
        nullable=True,
    )
    duplicate_linked_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.users.id", ondelete="SET NULL"),
        nullable=True,
    )
    duplicate_link_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    duplicate_linked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    citizen: Mapped["User"] = relationship(
        back_populates="reported_complaints",
        foreign_keys=[citizen_id],
    )
    category: Mapped["Category"] = relationship(back_populates="complaints")
    department: Mapped["Department | None"] = relationship(back_populates="complaints")
    duplicate_of: Mapped["Complaint | None"] = relationship(
        remote_side=[id],
        foreign_keys=[duplicate_of_id],
    )
    images: Mapped[list["ComplaintImage"]] = relationship(
        back_populates="complaint",
        order_by="ComplaintImage.created_at",
    )
    supports: Mapped[list["ComplaintSupport"]] = relationship(back_populates="complaint")
    assignments: Mapped[list["Assignment"]] = relationship(back_populates="complaint")
    status_history: Mapped[list["StatusHistory"]] = relationship(
        back_populates="complaint",
        order_by="StatusHistory.created_at",
    )
    notifications: Mapped[list["Notification"]] = relationship(back_populates="complaint")
    resolution_submissions: Mapped[list["ResolutionSubmission"]] = relationship(
        back_populates="complaint",
        order_by="ResolutionSubmission.submitted_at",
    )
    feedback_entries: Mapped[list["ComplaintFeedback"]] = relationship(
        back_populates="complaint",
        order_by="ComplaintFeedback.created_at",
    )
    reopen_requests: Mapped[list["ReopenRequest"]] = relationship(
        back_populates="complaint",
        order_by="ReopenRequest.created_at",
    )
    audit_logs: Mapped[list["AuditLog"]] = relationship(
        back_populates="complaint",
        order_by="AuditLog.created_at",
    )
