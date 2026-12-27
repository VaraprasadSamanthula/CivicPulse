"""Citizen complaint reopening request ORM model."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import CIVICPULSE_SCHEMA, Base
from app.models.enums import ReopenRequestStatus

if TYPE_CHECKING:
    from app.models.complaint import Complaint
    from app.models.user import User


class ReopenRequest(Base):
    """Audited citizen request to reopen an officially resolved complaint."""

    __tablename__ = "reopen_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="valid_reopen_request_status",
        ),
        Index("ix_reopen_requests_complaint_id", "complaint_id"),
        Index("ix_reopen_requests_status", "status"),
        Index(
            "uq_reopen_requests_one_pending",
            "complaint_id",
            unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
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
    requested_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ReopenRequestStatus.PENDING.value,
        server_default=text("'PENDING'"),
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    complaint: Mapped["Complaint"] = relationship(back_populates="reopen_requests")
    requested_by: Mapped["User"] = relationship(foreign_keys=[requested_by_id])
    reviewed_by: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by_id])
