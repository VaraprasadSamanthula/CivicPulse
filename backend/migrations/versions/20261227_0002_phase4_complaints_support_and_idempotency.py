"""Phase 4 schema additions: complaint consent/idempotency/department, image metadata, supports, and reference sequence.

Revision ID: 20261227_0002
Revises: 20261225_0001
Create Date: 2026-12-27 15:10:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261227_0002"
down_revision: Union[str, Sequence[str], None] = "20261225_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "civicpulse"


def upgrade() -> None:
    """Add Phase 4 columns, sequence, indexes, and complaint_supports table."""
    op.execute(
        sa.text(
            f"CREATE SEQUENCE IF NOT EXISTS {SCHEMA}.complaint_ref_seq START WITH 1 INCREMENT BY 1"
        )
    )

    op.add_column(
        "complaints",
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "complaints",
        sa.Column(
            "is_community_visible",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        schema=SCHEMA,
    )
    op.add_column(
        "complaints",
        sa.Column("client_submission_key", sa.String(length=64), nullable=True),
        schema=SCHEMA,
    )
    op.create_foreign_key(
        "fk_complaints_department_id_departments",
        "complaints",
        "departments",
        ["department_id"],
        ["id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_complaints_department_id",
        "complaints",
        ["department_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaints_community_visible",
        "complaints",
        ["is_community_visible", "status", "category_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "uq_complaints_citizen_submission_key",
        "complaints",
        ["citizen_id", "client_submission_key"],
        unique=True,
        postgresql_where=sa.text("client_submission_key IS NOT NULL"),
        schema=SCHEMA,
    )

    op.add_column(
        "complaint_images",
        sa.Column(
            "file_size_bytes",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        schema=SCHEMA,
    )
    op.add_column(
        "complaint_images",
        sa.Column("width", sa.Integer(), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "complaint_images",
        sa.Column("height", sa.Integer(), nullable=True),
        schema=SCHEMA,
    )

    op.create_table(
        "complaint_supports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            [f"{SCHEMA}.complaints.id"],
            name="fk_complaint_supports_complaint_id_complaints",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            [f"{SCHEMA}.users.id"],
            name="fk_complaint_supports_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_complaint_supports"),
        sa.UniqueConstraint(
            "complaint_id",
            "user_id",
            name="uq_complaint_supports_complaint_user",
        ),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaint_supports_complaint_id",
        "complaint_supports",
        ["complaint_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaint_supports_user_id",
        "complaint_supports",
        ["user_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        "ix_complaint_supports_user_created",
        "complaint_supports",
        ["user_id", "created_at"],
        unique=False,
        schema=SCHEMA,
    )


def downgrade() -> None:
    """Revert Phase 4 schema additions."""
    op.drop_table("complaint_supports", schema=SCHEMA)

    op.drop_column("complaint_images", "height", schema=SCHEMA)
    op.drop_column("complaint_images", "width", schema=SCHEMA)
    op.drop_column("complaint_images", "file_size_bytes", schema=SCHEMA)

    op.drop_index(
        "uq_complaints_citizen_submission_key",
        table_name="complaints",
        schema=SCHEMA,
    )
    op.drop_index(
        "ix_complaints_community_visible",
        table_name="complaints",
        schema=SCHEMA,
    )
    op.drop_index(
        "ix_complaints_department_id",
        table_name="complaints",
        schema=SCHEMA,
    )
    op.drop_constraint(
        "fk_complaints_department_id_departments",
        "complaints",
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_column("complaints", "client_submission_key", schema=SCHEMA)
    op.drop_column("complaints", "is_community_visible", schema=SCHEMA)
    op.drop_column("complaints", "department_id", schema=SCHEMA)
    op.execute(sa.text(f"DROP SEQUENCE IF EXISTS {SCHEMA}.complaint_ref_seq"))
