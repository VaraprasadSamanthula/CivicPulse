"""Status history ORM model for complaint lifecycle audit trails."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import CIVICPULSE_SCHEMA, Base

if TYPE_CHECKING:
    from app.models.complaint import Complaint
    from app.models.user import User


class StatusHistory(Base):
    """Immutable chronological audit log of complaint status transitions."""

    __tablename__ = "status_history"
    __table_args__ = (
        CheckConstraint(
            "previous_status IS NULL OR previous_status IN "
            "('REPORTED', 'UNDER_REVIEW', 'ASSIGNED', 'IN_PROGRESS', 'PENDING_VERIFICATION', "
            "'RESOLVED', 'CLOSED', 'REOPENED', 'REJECTED', 'DUPLICATE')",
            name="valid_previous_status",
        ),
        CheckConstraint(
            "new_status IN ('REPORTED', 'UNDER_REVIEW', 'ASSIGNED', 'IN_PROGRESS', "
            "'PENDING_VERIFICATION', 'RESOLVED', 'CLOSED', 'REOPENED', 'REJECTED', 'DUPLICATE')",
            name="valid_new_status",
        ),
        Index("ix_status_history_complaint_id", "complaint_id"),
        Index("ix_status_history_changed_by_id", "changed_by_id"),
        Index("ix_status_history_complaint_created", "complaint_id", "created_at"),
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
    previous_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    changed_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    complaint: Mapped["Complaint"] = relationship(back_populates="status_history")
    changed_by: Mapped["User"] = relationship(back_populates="status_changes")
