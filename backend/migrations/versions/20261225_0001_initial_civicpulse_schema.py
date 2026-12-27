"""Initial CivicPulse database schema, PostGIS setup, constraints, and indexes.

Revision ID: 20261225_0001
Revises:
Create Date: 2026-12-25 11:30:00
"""

from typing import Sequence, Union

import geoalchemy2
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261225_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "civicpulse"


def upgrade() -> None:
    """Create civicpulse schema, ensure PostGIS availability, and create core tables."""
    op.execute(sa.text("CREATE SCHEMA IF NOT EXISTS civicpulse"))
    op.execute(sa.text("CREATE SCHEMA IF NOT EXISTS extensions"))
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis') THEN
                    CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA extensions;
                END IF;
            END
            $$;
            """
        )
    )

    op.create_table(
        "departments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_departments"),
        sa.UniqueConstraint("name", name="uq_departments_name"),
        schema=SCHEMA,
    )

    op.create_table(
        "categories",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("default_department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["default_department_id"],
            [f"{SCHEMA}.departments.id"],
            name="fk_categories_default_department_id_departments",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_categories"),
        sa.UniqueConstraint("name", name="uq_categories_name"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_categories_default_department_id",
        "categories",
        ["default_department_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_categories_is_active",
        "categories",
        ["is_active"],
        unique=False,
        schema=SCHEMA,
    )

    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('citizen', 'admin', 'field_worker')",
            name="valid_user_role",
        ),
        sa.CheckConstraint(
            "email = lower(email)",
            name="normalized_lowercase_email",
        ),
        sa.ForeignKeyConstraint(
            ["department_id"],
            [f"{SCHEMA}.departments.id"],
            name="fk_users_department_id_departments",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        schema=SCHEMA,
    )
    op.create_index("ix_users_role", "users", ["role"], unique=False, schema=SCHEMA)
    op.create_index(
        "ix_users_department_id",
        "users",
        ["department_id"],
        unique=False,
        schema=SCHEMA,
    )

    op.create_table(
        "sessions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            [f"{SCHEMA}.users.id"],
            name="fk_sessions_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sessions"),
        sa.UniqueConstraint("token_hash", name="uq_sessions_token_hash"),
        schema=SCHEMA,
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"], unique=False, schema=SCHEMA)
    op.create_index(
        "ix_sessions_expires_at",
        "sessions",
        ["expires_at"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_sessions_user_expires",
        "sessions",
        ["user_id", "expires_at"],
        unique=False,
        schema=SCHEMA,
    )

    op.create_table(
        "complaints",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("reference_code", sa.String(length=32), nullable=False),
        sa.Column("citizen_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default=sa.text("'REPORTED'"),
            nullable=False,
        ),
        sa.Column(
            "priority",
            sa.String(length=16),
            server_default=sa.text("'MEDIUM'"),
            nullable=False,
        ),
        sa.Column("address_text", sa.String(length=500), nullable=True),
        sa.Column(
            "location",
            geoalchemy2.types.Geography(
                geometry_type="POINT",
                srid=4326,
                spatial_index=False,
                from_text="ST_GeogFromText",
                name="geography",
            ),
            nullable=False,
        ),
        sa.Column("duplicate_of_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('REPORTED', 'UNDER_REVIEW', 'ASSIGNED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')",
            name="valid_complaint_status",
        ),
        sa.CheckConstraint(
            "priority IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="valid_complaint_priority",
        ),
        sa.CheckConstraint(
            "duplicate_of_id IS NULL OR duplicate_of_id <> id",
            name="no_self_duplicate",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            [f"{SCHEMA}.categories.id"],
            name="fk_complaints_category_id_categories",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["citizen_id"],
            [f"{SCHEMA}.users.id"],
            name="fk_complaints_citizen_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["duplicate_of_id"],
            [f"{SCHEMA}.complaints.id"],
            name="fk_complaints_duplicate_of_id_complaints",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_complaints"),
        sa.UniqueConstraint("reference_code", name="uq_complaints_reference_code"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaints_citizen_id",
        "complaints",
        ["citizen_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaints_category_id",
        "complaints",
        ["category_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index("ix_complaints_status", "complaints", ["status"], unique=False, schema=SCHEMA)
    op.create_index(
        "ix_complaints_priority",
        "complaints",
        ["priority"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaints_status_category",
        "complaints",
        ["status", "category_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaints_created_at",
        "complaints",
        ["created_at"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaints_duplicate_of_id",
        "complaints",
        ["duplicate_of_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaints_location_gist",
        "complaints",
        ["location"],
        unique=False,
        postgresql_using="gist",
        schema=SCHEMA,
    )

    op.create_table(
        "complaint_images",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("uploaded_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("storage_path", sa.String(length=512), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "purpose IN ('REPORTED_EVIDENCE', 'RESOLUTION_EVIDENCE')",
            name="valid_image_purpose",
        ),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            [f"{SCHEMA}.complaints.id"],
            name="fk_complaint_images_complaint_id_complaints",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_id"],
            [f"{SCHEMA}.users.id"],
            name="fk_complaint_images_uploaded_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_complaint_images"),
        sa.UniqueConstraint("storage_path", name="uq_complaint_images_storage_path"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaint_images_complaint_id",
        "complaint_images",
        ["complaint_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaint_images_uploaded_by_id",
        "complaint_images",
        ["uploaded_by_id"],
        unique=False,
        schema=SCHEMA,
    )

    op.create_table(
        "assignments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("field_worker_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("assigned_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["assigned_by_id"],
            [f"{SCHEMA}.users.id"],
            name="fk_assignments_assigned_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            [f"{SCHEMA}.complaints.id"],
            name="fk_assignments_complaint_id_complaints",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["department_id"],
            [f"{SCHEMA}.departments.id"],
            name="fk_assignments_department_id_departments",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["field_worker_id"],
            [f"{SCHEMA}.users.id"],
            name="fk_assignments_field_worker_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_assignments"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_assignments_complaint_id",
        "assignments",
        ["complaint_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_assignments_department_id",
        "assignments",
        ["department_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_assignments_field_worker_id",
        "assignments",
        ["field_worker_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_assignments_assigned_by_id",
        "assignments",
        ["assigned_by_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "uq_assignments_one_active_per_complaint",
        "assignments",
        ["complaint_id"],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
        schema=SCHEMA,
    )

    op.create_table(
        "status_history",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=True),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("changed_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "previous_status IS NULL OR previous_status IN "
            "('REPORTED', 'UNDER_REVIEW', 'ASSIGNED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')",
            name="valid_previous_status",
        ),
        sa.CheckConstraint(
            "new_status IN ('REPORTED', 'UNDER_REVIEW', 'ASSIGNED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')",
            name="valid_new_status",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_id"],
            [f"{SCHEMA}.users.id"],
            name="fk_status_history_changed_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            [f"{SCHEMA}.complaints.id"],
            name="fk_status_history_complaint_id_complaints",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_status_history"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_status_history_complaint_id",
        "status_history",
        ["complaint_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_status_history_changed_by_id",
        "status_history",
        ["changed_by_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_status_history_complaint_created",
        "status_history",
        ["complaint_id", "created_at"],
        unique=False,
        schema=SCHEMA,
    )

    op.create_table(
        "notifications",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("recipient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notification_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "is_read",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            [f"{SCHEMA}.complaints.id"],
            name="fk_notifications_complaint_id_complaints",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["recipient_id"],
            [f"{SCHEMA}.users.id"],
            name="fk_notifications_recipient_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_notifications"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_notifications_recipient_id",
        "notifications",
        ["recipient_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_notifications_complaint_id",
        "notifications",
        ["complaint_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_notifications_recipient_unread",
        "notifications",
        ["recipient_id", "is_read", "created_at"],
        unique=False,
        schema=SCHEMA,
    )


def downgrade() -> None:
    """Drop CivicPulse application tables without altering PostGIS or shared schemas."""
    op.drop_table("notifications", schema=SCHEMA)
    op.drop_table("status_history", schema=SCHEMA)
    op.drop_table("assignments", schema=SCHEMA)
    op.drop_table("complaint_images", schema=SCHEMA)
    op.drop_table("complaints", schema=SCHEMA)
    op.drop_table("sessions", schema=SCHEMA)
    op.drop_table("users", schema=SCHEMA)
    op.drop_table("categories", schema=SCHEMA)
    op.drop_table("departments", schema=SCHEMA)
