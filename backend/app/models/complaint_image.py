"""Complaint image metadata ORM model."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import CIVICPULSE_SCHEMA, Base
from app.models.enums import ImagePurpose

if TYPE_CHECKING:
    from app.models.complaint import Complaint
    from app.models.resolution_submission import ResolutionSubmission
    from app.models.user import User


class ComplaintImage(Base):
    """Metadata and storage object reference for a complaint photograph."""

    __tablename__ = "complaint_images"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('REPORTED_EVIDENCE', 'RESOLUTION_EVIDENCE')",
            name="valid_image_purpose",
        ),
        Index("ix_complaint_images_complaint_id", "complaint_id"),
        Index("ix_complaint_images_uploaded_by_id", "uploaded_by_id"),
        Index("ix_complaint_images_resolution_submission_id", "resolution_submission_id"),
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
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    purpose: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ImagePurpose.REPORTED_EVIDENCE.value,
    )
    resolution_submission_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.resolution_submissions.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_citizen_visible: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    complaint: Mapped["Complaint"] = relationship(back_populates="images")
    uploaded_by: Mapped["User"] = relationship(back_populates="uploaded_images")
    resolution_submission: Mapped["ResolutionSubmission | None"] = relationship(
        back_populates="images"
    )
