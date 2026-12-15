"""Create applicability_evaluations table.

Revision ID: 0007_applicability_runs
Revises: 0006_ro_review_workflow_gaps
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_applicability_runs"
down_revision: Union[str, Sequence[str], None] = "0006_ro_review_workflow_gaps"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "applicability_evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assessment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ro_id", sa.String(length=64), nullable=False),
        sa.Column("ro_version_id", sa.String(length=64), nullable=False),
        sa.Column("guideline_id", sa.String(length=16), nullable=False),
        sa.Column("assessed_as_of", sa.DateTime(timezone=True), nullable=False),
        sa.Column("max_age_days", sa.Integer(), nullable=False),
        sa.Column("interpreter_version", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=32), nullable=False),
        sa.Column("primary_unknown_reason", sa.String(length=64), nullable=True),
        sa.Column("unknown_reasons", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("missing_facts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("facts_used", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("trace", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("snapshot_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "label IN ('APPLICABLE', 'NOT_APPLICABLE', 'UNKNOWN')",
            name="ck_applicability_evaluations_label",
        ),
        sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ro_version_id"], ["recommendation_objects.ro_version_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_app_eval_patient_id", "applicability_evaluations", ["patient_id"])
    op.create_index("ix_app_eval_assessment_id", "applicability_evaluations", ["assessment_id"])
    op.create_index("ix_app_eval_ro_id", "applicability_evaluations", ["ro_id"])
    op.create_index("ix_app_eval_ro_version_id", "applicability_evaluations", ["ro_version_id"])
    op.create_index(
        "ix_app_eval_patient_assessment",
        "applicability_evaluations",
        ["patient_id", "assessment_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_app_eval_patient_assessment", table_name="applicability_evaluations")
    op.drop_index("ix_app_eval_ro_version_id", table_name="applicability_evaluations")
    op.drop_index("ix_app_eval_ro_id", table_name="applicability_evaluations")
    op.drop_index("ix_app_eval_assessment_id", table_name="applicability_evaluations")
    op.drop_index("ix_app_eval_patient_id", table_name="applicability_evaluations")
    op.drop_table("applicability_evaluations")
