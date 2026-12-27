"""Resolution submission ORM model for field-worker evidence and admin verification."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import CIVICPULSE_SCHEMA, Base
from app.models.enums import ResolutionSubmissionStatus

if TYPE_CHECKING:
    from app.models.assignment import Assignment
    from app.models.complaint import Complaint
    from app.models.complaint_image import ComplaintImage
    from app.models.user import User


class ResolutionSubmission(Base):
    """Traceable field-worker resolution submission awaiting or reviewed by an administrator."""

    __tablename__ = "resolution_submissions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING_VERIFICATION', 'APPROVED', 'REJECTED')",
            name="valid_resolution_submission_status",
        ),
        Index("ix_resolution_submissions_complaint_id", "complaint_id"),
        Index("ix_resolution_submissions_submitted_by_id", "submitted_by_id"),
        Index("ix_resolution_submissions_complaint_status", "complaint_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    complaint_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.complaints.id", ondelete="RESTRICT"),
        nullable=False,
    )
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.assignments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    submitted_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    resolution_notes: Mapped[str] = mapped_column(Text, nullable=False)
    photo_exception_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ResolutionSubmissionStatus.PENDING_VERIFICATION.value,
        server_default=text("'PENDING_VERIFICATION'"),
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    complaint: Mapped["Complaint"] = relationship(back_populates="resolution_submissions")
    assignment: Mapped["Assignment"] = relationship()
    submitted_by: Mapped["User"] = relationship(foreign_keys=[submitted_by_id])
    reviewed_by: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by_id])
    images: Mapped[list["ComplaintImage"]] = relationship(
        back_populates="resolution_submission"
    )
