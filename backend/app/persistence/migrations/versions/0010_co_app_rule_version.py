"""Add rule_version to co_applicability_evaluations.

Revision ID: 0010_co_app_rule_version
Revises: 0009_co_app_audit_fields
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010_co_app_rule_version"
down_revision: Union[str, Sequence[str], None] = "0009_co_app_audit_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "co_applicability_evaluations",
        sa.Column("rule_version", sa.String(length=32), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("co_applicability_evaluations", "rule_version")
