"""Add pgvector embedding column and FTS GIN index to guideline_chunks.

Revision ID: 0013_chunk_embeddings
Revises: 0012_nullable_chunk_section
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision: str = "0013_chunk_embeddings"
down_revision: Union[str, Sequence[str], None] = "0012_nullable_chunk_section"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("guideline_chunks", sa.Column("embedding", Vector(384), nullable=True))
    op.execute(
        "CREATE INDEX ix_chunks_fts ON guideline_chunks USING GIN (to_tsvector('english', normalized_text));"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_chunks_fts;")
    op.drop_column("guideline_chunks", "embedding")
