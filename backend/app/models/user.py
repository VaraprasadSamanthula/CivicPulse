"""User ORM model."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.db.base import CIVICPULSE_SCHEMA, Base
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.assignment import Assignment
    from app.models.complaint import Complaint
    from app.models.complaint_image import ComplaintImage
    from app.models.complaint_support import ComplaintSupport
    from app.models.department import Department
    from app.models.notification import Notification
    from app.models.session import Session
    from app.models.status_history import StatusHistory


class User(Base):
    """Platform user account (citizen, administrator, or municipal field worker)."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('citizen', 'admin', 'field_worker')",
            name="valid_user_role",
        ),
        CheckConstraint("email = lower(email)", name="normalized_lowercase_email"),
        Index("ix_users_role", "role"),
        Index("ix_users_department_id", "department_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=UserRole.CITIZEN.value,
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CIVICPULSE_SCHEMA}.departments.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    must_change_password: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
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

    department: Mapped["Department | None"] = relationship(back_populates="users")
    sessions: Mapped[list["Session"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    reported_complaints: Mapped[list["Complaint"]] = relationship(
        back_populates="citizen",
        foreign_keys="Complaint.citizen_id",
    )
    uploaded_images: Mapped[list["ComplaintImage"]] = relationship(
        back_populates="uploaded_by"
    )
    complaint_supports: Mapped[list["ComplaintSupport"]] = relationship(
        back_populates="user"
    )
    field_assignments: Mapped[list["Assignment"]] = relationship(
        back_populates="field_worker",
        foreign_keys="Assignment.field_worker_id",
    )
    assigned_tasks: Mapped[list["Assignment"]] = relationship(
        back_populates="assigned_by",
        foreign_keys="Assignment.assigned_by_id",
    )
    status_changes: Mapped[list["StatusHistory"]] = relationship(
        back_populates="changed_by"
    )
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="recipient",
        cascade="all, delete-orphan",
    )

    @validates("email")
    def normalize_email(self, _key: str, value: str) -> str:
        """Normalize user email addresses to stripped lowercase before persistence."""
        return value.strip().lower()
