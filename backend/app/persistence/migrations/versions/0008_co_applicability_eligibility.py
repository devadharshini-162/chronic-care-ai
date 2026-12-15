"""Create co_applicability_evaluations table.

Revision ID: 0008_co_applicability_elig
Revises: 0007_applicability_runs
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_co_applicability_elig"
down_revision: Union[str, Sequence[str], None] = "0007_applicability_runs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "co_applicability_evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assessment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assessed_as_of", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ro_a_version_id", sa.String(length=64), nullable=False),
        sa.Column("ro_b_version_id", sa.String(length=64), nullable=False),
        sa.Column("eval_a_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("eval_b_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("eligible", sa.Boolean(), nullable=False),
        sa.Column("label", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=512), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "label IN ('COMPATIBLE', 'CONFLICT', 'UNKNOWN', 'NOT_EVALUATED')",
            name="ck_co_app_label",
        ),
        sa.CheckConstraint(
            "eligible OR label = 'NOT_EVALUATED'",
            name="ck_co_app_ineligible_not_evaluated",
        ),
        sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["eval_a_id"], ["applicability_evaluations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["eval_b_id"], ["applicability_evaluations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ro_a_version_id"], ["recommendation_objects.ro_version_id"]),
        sa.ForeignKeyConstraint(["ro_b_version_id"], ["recommendation_objects.ro_version_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_co_app_patient_id", "co_applicability_evaluations", ["patient_id"])
    op.create_index("ix_co_app_assessment_id", "co_applicability_evaluations", ["assessment_id"])


def downgrade() -> None:
    op.drop_index("ix_co_app_assessment_id", table_name="co_applicability_evaluations")
    op.drop_index("ix_co_app_patient_id", table_name="co_applicability_evaluations")
    op.drop_table("co_applicability_evaluations")
