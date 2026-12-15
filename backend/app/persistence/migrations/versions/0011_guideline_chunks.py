"""Create guideline_chunks table.

Revision ID: 0011_guideline_chunks
Revises: 0010_co_app_rule_version
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011_guideline_chunks"
down_revision: Union[str, Sequence[str], None] = "0010_co_app_rule_version"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "guideline_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chunk_id", sa.String(length=64), nullable=False),
        sa.Column("guideline_id", sa.String(length=16), nullable=False),
        sa.Column("version_year", sa.Integer(), nullable=False),
        sa.Column("pdf_page", sa.Integer(), nullable=False),
        sa.Column("section", sa.String(length=256), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("normalized_text", sa.Text(), nullable=False),
        sa.Column("span_checksum", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["guideline_id"], ["guideline_sources.guideline_id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chunk_id"),
    )
    op.create_index("ix_chunks_chunk_id", "guideline_chunks", ["chunk_id"], unique=True)
    op.create_index("ix_chunks_guideline_id", "guideline_chunks", ["guideline_id"])
    op.create_index(
        "ix_chunks_guideline_version_page",
        "guideline_chunks",
        ["guideline_id", "version_year", "pdf_page"],
    )


def downgrade() -> None:
    op.drop_index("ix_chunks_guideline_version_page", table_name="guideline_chunks")
    op.drop_index("ix_chunks_guideline_id", table_name="guideline_chunks")
    op.drop_index("ix_chunks_chunk_id", table_name="guideline_chunks")
    op.drop_table("guideline_chunks")
