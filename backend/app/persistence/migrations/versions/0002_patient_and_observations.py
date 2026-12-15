"""Create patients, assessments, and patient_observations tables.

Revision ID: 0002_patient_and_observations
Revises: 0001_initial_project_metadata
Create Date: 2026-12-15
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_patient_and_observations"
down_revision: Union[str, Sequence[str], None] = "0001_initial_project_metadata"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "patients",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("pseudonym_id", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("pseudonym_id"),
    )
    op.create_index("ix_patients_pseudonym_id", "patients", ["pseudonym_id"], unique=True)

    op.create_table(
        "assessments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assessed_as_of", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_assessments_patient_assessed_at",
        "assessments",
        ["patient_id", "assessed_as_of"],
    )

    op.create_table(
        "patient_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(length=128), nullable=False),
        sa.Column("provenance", sa.String(length=128), nullable=False),
        sa.Column("validity_status", sa.String(length=32), nullable=False),
        sa.CheckConstraint(
            "validity_status IN ('VALID', 'INVALID', 'STALE', 'CONFLICTING')",
            name="ck_patient_observations_validity_status",
        ),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_observations_patient_observed_at",
        "patient_observations",
        ["patient_id", "observed_at"],
    )
    op.create_index(
        "ix_observations_patient_code_observed_at",
        "patient_observations",
        ["patient_id", "code", "observed_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_observations_patient_code_observed_at", table_name="patient_observations")
    op.drop_index("ix_observations_patient_observed_at", table_name="patient_observations")
    op.drop_table("patient_observations")
    op.drop_index("ix_assessments_patient_assessed_at", table_name="assessments")
    op.drop_table("assessments")
    op.drop_index("ix_patients_pseudonym_id", table_name="patients")
    op.drop_table("patients")
