"""Phase 5 schema extensions: lifecycle states, priority scoring, resolution verification, feedback, reopening, notifications, and audit logs.

Revision ID: 20261227_0003
Revises: 20261227_0002
Create Date: 2026-12-27 16:35:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261227_0003"
down_revision: Union[str, Sequence[str], None] = "20261227_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "civicpulse"

ALL_STATUS_SQL = (
    "('REPORTED', 'UNDER_REVIEW', 'ASSIGNED', 'IN_PROGRESS', "
    "'PENDING_VERIFICATION', 'RESOLVED', 'CLOSED', 'REOPENED', 'REJECTED', 'DUPLICATE')"
)
OLD_STATUS_SQL = (
    "('REPORTED', 'UNDER_REVIEW', 'ASSIGNED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')"
)


def upgrade() -> None:
    """Apply Phase 5 schema extensions cleanly without altering existing records."""
    # 1. Categories governance & priority metadata
    op.add_column("categories", sa.Column("name_te", sa.String(length=160), nullable=True), schema=SCHEMA)
    op.add_column(
        "categories",
        sa.Column("default_severity_weight", sa.Integer(), nullable=False, server_default=sa.text("20")),
        schema=SCHEMA,
    )
    op.add_column(
        "categories",
        sa.Column("target_resolution_hours", sa.Integer(), nullable=False, server_default=sa.text("72")),
        schema=SCHEMA,
    )
    op.add_column(
        "categories",
        sa.Column("requires_resolution_photo", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        schema=SCHEMA,
    )
    op.add_column(
        "categories",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        schema=SCHEMA,
    )

    # Backfill localized Telugu display labels & target defaults for seeded categories
    category_defaults = [
        ("Potholes and Road Damage", "గుంతలు మరియు రహదారి నష్టం", 25, 72, True),
        ("Garbage and Waste Management", "చెత్త మరియు వ్యర్థాల నిర్వహణ", 22, 48, True),
        ("Drainage and Sewage", "మురుగునీటి మరియు డ్రైనేజీ సమస్యలు", 28, 48, True),
        ("Streetlight Problems", "వీధి దీపాల సమస్యలు", 24, 72, True),
        ("Water Supply Issues", "త్రాగునీటి సరఫరా సమస్యలు", 30, 48, True),
        ("Public Infrastructure Damage", "ప్రజా మౌలిక సదుపాయాల నష్టం", 20, 96, True),
        ("Others", "ఇతర పౌర సమస్యలు", 15, 120, False),
    ]
    for cname, cte, weight, hours, req_photo in category_defaults:
        op.execute(
            sa.text(
                f"UPDATE {SCHEMA}.categories "
                "SET name_te = :name_te, default_severity_weight = :weight, "
                "target_resolution_hours = :hours, requires_resolution_photo = :req_photo "
                "WHERE name = :cname"
            ).bindparams(
                name_te=cte,
                weight=weight,
                hours=hours,
                req_photo=req_photo,
                cname=cname,
            )
        )

    # 2. Users security flag for admin-provisioned workers
    op.add_column(
        "users",
        sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        schema=SCHEMA,
    )

    # 3. Assignments due_at & reassignment_reason
    op.add_column("assignments", sa.Column("due_at", sa.DateTime(timezone=True), nullable=True), schema=SCHEMA)
    op.add_column("assignments", sa.Column("reassignment_reason", sa.Text(), nullable=True), schema=SCHEMA)

    # 4. Notifications dedupe_key + partial unique index
    op.add_column("notifications", sa.Column("dedupe_key", sa.String(length=160), nullable=True), schema=SCHEMA)
    op.create_index(
        "uq_notifications_recipient_dedupe_key",
        "notifications",
        ["recipient_id", "dedupe_key"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("dedupe_key IS NOT NULL"),
    )

    # 5. Complaints lifecycle status constraint update & governance columns
    op.drop_constraint("valid_complaint_status", "complaints", schema=SCHEMA, type_="check")
    op.create_check_constraint(
        "valid_complaint_status",
        "complaints",
        f"status IN {ALL_STATUS_SQL}",
        schema=SCHEMA,
    )

    op.add_column("complaints", sa.Column("confirmed_severity", sa.String(length=16), nullable=True), schema=SCHEMA)
    op.add_column(
        "complaints",
        sa.Column("suggested_priority", sa.String(length=16), nullable=False, server_default=sa.text("'MEDIUM'")),
        schema=SCHEMA,
    )
    op.add_column(
        "complaints",
        sa.Column("priority_score", sa.Integer(), nullable=False, server_default=sa.text("25")),
        schema=SCHEMA,
    )
    op.add_column("complaints", sa.Column("priority_breakdown", postgresql.JSONB(), nullable=True), schema=SCHEMA)
    op.add_column("complaints", sa.Column("priority_overridden_by_id", postgresql.UUID(as_uuid=True), nullable=True), schema=SCHEMA)
    op.add_column("complaints", sa.Column("priority_override_reason", sa.Text(), nullable=True), schema=SCHEMA)
    op.add_column("complaints", sa.Column("priority_updated_at", sa.DateTime(timezone=True), nullable=True), schema=SCHEMA)
    op.add_column("complaints", sa.Column("due_at", sa.DateTime(timezone=True), nullable=True), schema=SCHEMA)
    op.add_column("complaints", sa.Column("overdue_notified_at", sa.DateTime(timezone=True), nullable=True), schema=SCHEMA)
    op.add_column(
        "complaints",
        sa.Column("reopened_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        schema=SCHEMA,
    )
    op.add_column("complaints", sa.Column("reopened_at", sa.DateTime(timezone=True), nullable=True), schema=SCHEMA)
    op.add_column("complaints", sa.Column("rejected_reason", sa.Text(), nullable=True), schema=SCHEMA)
    op.add_column("complaints", sa.Column("internal_notes", sa.Text(), nullable=True), schema=SCHEMA)
    op.add_column("complaints", sa.Column("duplicate_linked_by_id", postgresql.UUID(as_uuid=True), nullable=True), schema=SCHEMA)
    op.add_column("complaints", sa.Column("duplicate_link_reason", sa.Text(), nullable=True), schema=SCHEMA)
    op.add_column("complaints", sa.Column("duplicate_linked_at", sa.DateTime(timezone=True), nullable=True), schema=SCHEMA)

    op.create_foreign_key(
        "fk_complaints_priority_overridden_by_id_users",
        "complaints",
        "users",
        ["priority_overridden_by_id"],
        ["id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_complaints_duplicate_linked_by_id_users",
        "complaints",
        "users",
        ["duplicate_linked_by_id"],
        ["id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "valid_confirmed_severity",
        "complaints",
        "confirmed_severity IS NULL OR confirmed_severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "valid_suggested_priority",
        "complaints",
        "suggested_priority IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "valid_priority_score",
        "complaints",
        "priority_score >= 0 AND priority_score <= 100",
        schema=SCHEMA,
    )
    op.create_index("ix_complaints_priority_score", "complaints", ["priority_score"], schema=SCHEMA)
    op.create_index("ix_complaints_due_at", "complaints", ["due_at"], schema=SCHEMA)

    # 6. Status history constraint update
    op.drop_constraint("valid_previous_status", "status_history", schema=SCHEMA, type_="check")
    op.drop_constraint("valid_new_status", "status_history", schema=SCHEMA, type_="check")
    op.create_check_constraint(
        "valid_previous_status",
        "status_history",
        f"previous_status IS NULL OR previous_status IN {ALL_STATUS_SQL}",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "valid_new_status",
        "status_history",
        f"new_status IN {ALL_STATUS_SQL}",
        schema=SCHEMA,
    )

    # 7. Resolution submissions table
    op.create_table(
        "resolution_submissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), sa.ForeignKey(f"{SCHEMA}.complaints.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("assignment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey(f"{SCHEMA}.assignments.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("submitted_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey(f"{SCHEMA}.users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("resolution_notes", sa.Text(), nullable=False),
        sa.Column("photo_exception_reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default=sa.text("'PENDING_VERIFICATION'")),
        sa.Column("reviewed_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey(f"{SCHEMA}.users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('PENDING_VERIFICATION', 'APPROVED', 'REJECTED')", name="valid_resolution_submission_status"),
        schema=SCHEMA,
    )
    op.create_index("ix_resolution_submissions_complaint_id", "resolution_submissions", ["complaint_id"], schema=SCHEMA)
    op.create_index("ix_resolution_submissions_submitted_by_id", "resolution_submissions", ["submitted_by_id"], schema=SCHEMA)
    op.create_index("ix_resolution_submissions_complaint_status", "resolution_submissions", ["complaint_id", "status"], schema=SCHEMA)

    # 8. Complaint images linkage to resolution attempts + citizen visibility gating
    op.add_column("complaint_images", sa.Column("resolution_submission_id", postgresql.UUID(as_uuid=True), nullable=True), schema=SCHEMA)
    op.add_column(
        "complaint_images",
        sa.Column("is_citizen_visible", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        schema=SCHEMA,
    )
    op.create_foreign_key(
        "fk_complaint_images_resolution_submission_id",
        "complaint_images",
        "resolution_submissions",
        ["resolution_submission_id"],
        ["id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="SET NULL",
    )
    op.create_index("ix_complaint_images_resolution_submission_id", "complaint_images", ["resolution_submission_id"], schema=SCHEMA)

    # 9. Complaint feedback table
    op.create_table(
        "complaint_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), sa.ForeignKey(f"{SCHEMA}.complaints.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("citizen_id", postgresql.UUID(as_uuid=True), sa.ForeignKey(f"{SCHEMA}.users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("resolution_cycle", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="valid_feedback_rating"),
        sa.UniqueConstraint("complaint_id", "citizen_id", "resolution_cycle", name="uq_complaint_feedback_cycle"),
        schema=SCHEMA,
    )
    op.create_index("ix_complaint_feedback_complaint_id", "complaint_feedback", ["complaint_id"], schema=SCHEMA)
    op.create_index("ix_complaint_feedback_citizen_id", "complaint_feedback", ["citizen_id"], schema=SCHEMA)

    # 10. Reopen requests table
    op.create_table(
        "reopen_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), sa.ForeignKey(f"{SCHEMA}.complaints.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("requested_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey(f"{SCHEMA}.users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default=sa.text("'PENDING'")),
        sa.Column("reviewed_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey(f"{SCHEMA}.users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("review_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('PENDING', 'APPROVED', 'REJECTED')", name="valid_reopen_request_status"),
        schema=SCHEMA,
    )
    op.create_index("ix_reopen_requests_complaint_id", "reopen_requests", ["complaint_id"], schema=SCHEMA)
    op.create_index("ix_reopen_requests_status", "reopen_requests", ["status"], schema=SCHEMA)
    op.create_index(
        "uq_reopen_requests_one_pending",
        "reopen_requests",
        ["complaint_id"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("status = 'PENDING'"),
    )

    # 11. Append-only operational audit logs table
    op.create_table(
        "complaint_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), sa.ForeignKey(f"{SCHEMA}.complaints.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey(f"{SCHEMA}.users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("action_type", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("details", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        schema=SCHEMA,
    )
    op.create_index("ix_complaint_audit_logs_complaint_id", "complaint_audit_logs", ["complaint_id"], schema=SCHEMA)
    op.create_index("ix_complaint_audit_logs_actor_id", "complaint_audit_logs", ["actor_id"], schema=SCHEMA)
    op.create_index("ix_complaint_audit_logs_entity", "complaint_audit_logs", ["entity_type", "entity_id"], schema=SCHEMA)
    op.create_index("ix_complaint_audit_logs_created_at", "complaint_audit_logs", ["created_at"], schema=SCHEMA)


def downgrade() -> None:
    """Revert Phase 5 schema extensions cleanly."""
    op.drop_table("complaint_audit_logs", schema=SCHEMA)
    op.drop_table("reopen_requests", schema=SCHEMA)
    op.drop_table("complaint_feedback", schema=SCHEMA)
    op.drop_index("ix_complaint_images_resolution_submission_id", table_name="complaint_images", schema=SCHEMA)
    op.drop_constraint("fk_complaint_images_resolution_submission_id", "complaint_images", schema=SCHEMA, type_="foreignkey")
    op.drop_column("complaint_images", "is_citizen_visible", schema=SCHEMA)
    op.drop_column("complaint_images", "resolution_submission_id", schema=SCHEMA)
    op.drop_table("resolution_submissions", schema=SCHEMA)

    op.drop_constraint("valid_new_status", "status_history", schema=SCHEMA, type_="check")
    op.drop_constraint("valid_previous_status", "status_history", schema=SCHEMA, type_="check")
    op.create_check_constraint("valid_previous_status", "status_history", f"previous_status IS NULL OR previous_status IN {OLD_STATUS_SQL}", schema=SCHEMA)
    op.create_check_constraint("valid_new_status", "status_history", f"new_status IN {OLD_STATUS_SQL}", schema=SCHEMA)

    op.drop_index("ix_complaints_due_at", table_name="complaints", schema=SCHEMA)
    op.drop_index("ix_complaints_priority_score", table_name="complaints", schema=SCHEMA)
    op.drop_constraint("valid_priority_score", "complaints", schema=SCHEMA, type_="check")
    op.drop_constraint("valid_suggested_priority", "complaints", schema=SCHEMA, type_="check")
    op.drop_constraint("valid_confirmed_severity", "complaints", schema=SCHEMA, type_="check")
    op.drop_constraint("fk_complaints_duplicate_linked_by_id_users", "complaints", schema=SCHEMA, type_="foreignkey")
    op.drop_constraint("fk_complaints_priority_overridden_by_id_users", "complaints", schema=SCHEMA, type_="foreignkey")
    for col in [
        "duplicate_linked_at", "duplicate_link_reason", "duplicate_linked_by_id",
        "internal_notes", "rejected_reason", "reopened_at", "reopened_count",
        "overdue_notified_at", "due_at", "priority_updated_at",
        "priority_override_reason", "priority_overridden_by_id",
        "priority_breakdown", "priority_score", "suggested_priority", "confirmed_severity",
    ]:
        op.drop_column("complaints", col, schema=SCHEMA)

    op.drop_constraint("valid_complaint_status", "complaints", schema=SCHEMA, type_="check")
    op.create_check_constraint("valid_complaint_status", "complaints", f"status IN {OLD_STATUS_SQL}", schema=SCHEMA)

    op.drop_index("uq_notifications_recipient_dedupe_key", table_name="notifications", schema=SCHEMA)
    op.drop_column("notifications", "dedupe_key", schema=SCHEMA)
    op.drop_column("assignments", "reassignment_reason", schema=SCHEMA)
    op.drop_column("assignments", "due_at", schema=SCHEMA)
    op.drop_column("users", "must_change_password", schema=SCHEMA)
    for col in ["updated_at", "requires_resolution_photo", "target_resolution_hours", "default_severity_weight", "name_te"]:
        op.drop_column("categories", col, schema=SCHEMA)
