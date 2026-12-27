"""Category ORM model."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import CIVICPULSE_SCHEMA, Base

if TYPE_CHECKING:
    from app.models.complaint import Complaint
    from app.models.department import Department


class Category(Base):
    """Civic issue category with an optional default municipal department."""

    __tablename__ = "categories"
    __table_args__ = (
        Index("ix_categories_default_department_id", "default_department_id"),
        Index("ix_categories_is_active", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    name_te: Mapped[str | None] = mapped_column(String(160), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    default_department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.departments.id", ondelete="SET NULL"),
        nullable=True,
    )
    default_severity_weight: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=20,
        server_default=text("20"),
    )
    target_resolution_hours: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=72,
        server_default=text("72"),
    )
    requires_resolution_photo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    is_active: Mapped[bool] = mapped_column(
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
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    default_department: Mapped["Department | None"] = relationship(
        back_populates="default_categories"
    )
    complaints: Mapped[list["Complaint"]] = relationship(back_populates="category")
