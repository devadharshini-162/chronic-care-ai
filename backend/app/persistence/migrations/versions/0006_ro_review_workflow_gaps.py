"""Add NEEDS_CLARIFICATION, actor_role, previous_version_id, and changed_fields.

Revision ID: 0006_ro_review_workflow_gaps
Revises: 0005_recommendation_objects
Create Date: 2026-12-15
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_ro_review_workflow_gaps"
down_revision: Union[str, Sequence[str], None] = "0005_recommendation_objects"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_recommendation_objects_review_status",
        "recommendation_objects",
        type_="check",
    )
    op.create_check_constraint(
        "ck_recommendation_objects_review_status",
        "recommendation_objects",
        "review_status IN ('DRAFT', 'REVIEWED', 'NEEDS_CLARIFICATION', 'APPROVED', 'AMBIGUOUS', 'REJECTED')",
    )
    op.add_column(
        "recommendation_objects",
        sa.Column("previous_version_id", sa.String(length=64), nullable=True),
    )
    op.create_foreign_key(
        "fk_ro_previous_version_id",
        "recommendation_objects",
        "recommendation_objects",
        ["previous_version_id"],
        ["ro_version_id"],
    )
    op.add_column(
        "recommendation_audit_events",
        sa.Column(
            "actor_role",
            sa.String(length=64),
            nullable=False,
            server_default="reviewer",
        ),
    )
    op.add_column(
        "recommendation_audit_events",
        sa.Column("previous_version_id", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "recommendation_audit_events",
        sa.Column(
            "changed_fields",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
    )


def downgrade() -> None:
    op.drop_column("recommendation_audit_events", "changed_fields")
    op.drop_column("recommendation_audit_events", "previous_version_id")
    op.drop_column("recommendation_audit_events", "actor_role")
    op.drop_constraint(
        "fk_ro_previous_version_id",
        "recommendation_objects",
        type_="foreignkey",
    )
    op.drop_column("recommendation_objects", "previous_version_id")
    op.drop_constraint(
        "ck_recommendation_objects_review_status",
        "recommendation_objects",
        type_="check",
    )
    op.create_check_constraint(
        "ck_recommendation_objects_review_status",
        "recommendation_objects",
        "review_status IN ('DRAFT', 'REVIEWED', 'APPROVED', 'AMBIGUOUS', 'REJECTED')",
    )
