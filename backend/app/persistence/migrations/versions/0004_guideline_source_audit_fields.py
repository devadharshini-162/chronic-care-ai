"""Add page_count, licensing, parallel_publications, and correction_notices to guideline_sources.

Revision ID: 0004_guideline_audit_fields
Revises: 0003_guideline_sources
Create Date: 2026-12-15
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_guideline_audit_fields"
down_revision: Union[str, Sequence[str], None] = "0003_guideline_sources"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("guideline_sources", sa.Column("page_count", sa.Integer(), nullable=True))
    op.add_column(
        "guideline_sources",
        sa.Column("licensing_notes", sa.String(length=512), nullable=False, server_default=""),
    )
    op.add_column(
        "guideline_sources",
        sa.Column("permitted_use", sa.String(length=64), nullable=False, server_default="RESEARCH_ONLY"),
    )
    op.add_column(
        "guideline_sources",
        sa.Column(
            "parallel_publications",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
    )
    op.add_column(
        "guideline_sources",
        sa.Column(
            "correction_notices",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
    )


def downgrade() -> None:
    op.drop_column("guideline_sources", "correction_notices")
    op.drop_column("guideline_sources", "parallel_publications")
    op.drop_column("guideline_sources", "permitted_use")
    op.drop_column("guideline_sources", "licensing_notes")
    op.drop_column("guideline_sources", "page_count")
