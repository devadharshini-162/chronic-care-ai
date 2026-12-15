"""Add rule_id, interaction_class, supporting_evidence, doctor_explanation, decision_trace.

Revision ID: 0009_co_app_audit_fields
Revises: 0008_co_applicability_elig
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_co_app_audit_fields"
down_revision: Union[str, Sequence[str], None] = "0008_co_applicability_elig"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("co_applicability_evaluations", sa.Column("rule_id", sa.String(length=64), nullable=True))
    op.add_column("co_applicability_evaluations", sa.Column("interaction_class", sa.String(length=64), nullable=True))
    op.add_column(
        "co_applicability_evaluations",
        sa.Column("supporting_evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
    )
    op.add_column(
        "co_applicability_evaluations",
        sa.Column("doctor_explanation", sa.String(length=1024), nullable=False, server_default=""),
    )
    op.add_column(
        "co_applicability_evaluations",
        sa.Column("decision_trace", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    op.drop_column("co_applicability_evaluations", "decision_trace")
    op.drop_column("co_applicability_evaluations", "doctor_explanation")
    op.drop_column("co_applicability_evaluations", "supporting_evidence")
    op.drop_column("co_applicability_evaluations", "interaction_class")
    op.drop_column("co_applicability_evaluations", "rule_id")
