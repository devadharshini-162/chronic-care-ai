"""Create guideline_sources table for frozen 5-document corpus.

Revision ID: 0003_guideline_sources
Revises: 0002_patient_and_observations
Create Date: 2026-12-15
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_guideline_sources"
down_revision: Union[str, Sequence[str], None] = "0002_patient_and_observations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "guideline_sources",
        sa.Column("guideline_id", sa.String(length=16), nullable=False),
        sa.Column("official_title", sa.String(length=256), nullable=False),
        sa.Column("issuing_body", sa.String(length=128), nullable=False),
        sa.Column("version_year", sa.Integer(), nullable=False),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("source_url", sa.String(length=512), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("file_path", sa.String(length=512), nullable=True),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=True),
        sa.Column("archive_status", sa.String(length=32), nullable=False),
        sa.Column("section_page_map", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "guideline_id IN ('G01', 'G02', 'G03', 'G04', 'G05')",
            name="ck_guideline_sources_frozen_id",
        ),
        sa.CheckConstraint(
            "archive_status IN ('ARCHIVED', 'PENDING_ARCHIVE')",
            name="ck_guideline_sources_archive_status",
        ),
        sa.PrimaryKeyConstraint("guideline_id"),
    )


def downgrade() -> None:
    op.drop_table("guideline_sources")
