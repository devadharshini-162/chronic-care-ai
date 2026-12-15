"""Make guideline_chunks.section nullable when unavailable.

Revision ID: 0012_nullable_chunk_section
Revises: 0011_guideline_chunks
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0012_nullable_chunk_section"
down_revision: Union[str, Sequence[str], None] = "0011_guideline_chunks"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("guideline_chunks", "section", existing_type=sa.String(length=256), nullable=True)


def downgrade() -> None:
    op.alter_column("guideline_chunks", "section", existing_type=sa.String(length=256), nullable=False)
