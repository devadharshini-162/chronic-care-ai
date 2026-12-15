"""Create recommendation_objects and recommendation_audit_events tables.

Revision ID: 0005_recommendation_objects
Revises: 0004_guideline_audit_fields
Create Date: 2026-12-15
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_recommendation_objects"
down_revision: Union[str, Sequence[str], None] = "0004_guideline_audit_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "recommendation_objects",
        sa.Column("ro_version_id", sa.String(length=64), nullable=False),
        sa.Column("ro_id", sa.String(length=64), nullable=False),
        sa.Column("schema_version", sa.String(length=32), nullable=False),
        sa.Column("guideline_id", sa.String(length=16), nullable=False),
        sa.Column("guideline_version_year", sa.Integer(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("is_executable", sa.Boolean(), nullable=False),
        sa.Column("is_ambiguous", sa.Boolean(), nullable=False),
        sa.Column("extraction_source", sa.String(length=128), nullable=False),
        sa.Column("reviewer_id", sa.String(length=128), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "review_status IN ('DRAFT', 'REVIEWED', 'APPROVED', 'AMBIGUOUS', 'REJECTED')",
            name="ck_recommendation_objects_review_status",
        ),
        sa.ForeignKeyConstraint(["guideline_id"], ["guideline_sources.guideline_id"]),
        sa.PrimaryKeyConstraint("ro_version_id"),
    )
    op.create_index("ix_ro_ro_id", "recommendation_objects", ["ro_id"])
    op.create_index("ix_ro_ro_id_status", "recommendation_objects", ["ro_id", "review_status"])

    op.create_table(
        "recommendation_audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ro_id", sa.String(length=64), nullable=False),
        sa.Column("ro_version_id", sa.String(length=64), nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=False),
        sa.Column("actor_id", sa.String(length=128), nullable=False),
        sa.Column("notes", sa.String(length=512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["ro_version_id"],
            ["recommendation_objects.ro_version_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ro_audit_ro_id", "recommendation_audit_events", ["ro_id"])
    op.create_index(
        "ix_ro_audit_ro_version_id",
        "recommendation_audit_events",
        ["ro_version_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_ro_audit_ro_version_id", table_name="recommendation_audit_events")
    op.drop_index("ix_ro_audit_ro_id", table_name="recommendation_audit_events")
    op.drop_table("recommendation_audit_events")
    op.drop_index("ix_ro_ro_id_status", table_name="recommendation_objects")
    op.drop_index("ix_ro_ro_id", table_name="recommendation_objects")
    op.drop_table("recommendation_objects")
