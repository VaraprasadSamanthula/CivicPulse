"""Complaint support (endorsement) ORM model."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import CIVICPULSE_SCHEMA, Base

if TYPE_CHECKING:
    from app.models.complaint import Complaint
    from app.models.user import User


class ComplaintSupport(Base):
    """Authenticated citizen endorsement of a community-visible civic complaint."""

    __tablename__ = "complaint_supports"
    __table_args__ = (
        UniqueConstraint(
            "complaint_id",
            "user_id",
            name="uq_complaint_supports_complaint_user",
        ),
        Index("ix_complaint_supports_complaint_id", "complaint_id"),
        Index("ix_complaint_supports_user_id", "user_id"),
        Index("ix_complaint_supports_user_created", "user_id", "created_at"),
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
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    complaint: Mapped["Complaint"] = relationship(back_populates="supports")
    user: Mapped["User"] = relationship(back_populates="complaint_supports")
