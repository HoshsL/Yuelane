"""Create analysis cache and independence assessment tables.

Revision ID: v4
Revises: v3
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "v4"
down_revision: str | None = "v3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "analysis_cache",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("feature", sa.String(length=32), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_analysis_cache_content_hash"),
        "analysis_cache",
        ["content_hash"],
        unique=False,
    )
    op.create_index(
        op.f("ix_analysis_cache_feature"),
        "analysis_cache",
        ["feature"],
        unique=False,
    )

    op.create_table(
        "independence_assessment",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("learner_key", sa.String(length=64), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("unaided_accuracy", sa.Float(), nullable=False),
        sa.Column("vocabulary_coverage", sa.Float(), nullable=False),
        sa.Column("reading_speed_wpm", sa.Float(), nullable=False),
        sa.Column("transfer_accuracy", sa.Float(), nullable=False),
        sa.Column("assistance_dependency", sa.Float(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("band", sa.String(length=32), nullable=False),
        sa.Column("dimensions_json", sa.JSON(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_independence_assessment_captured_at"),
        "independence_assessment",
        ["captured_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_independence_assessment_learner_key"),
        "independence_assessment",
        ["learner_key"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_independence_assessment_learner_key"),
        table_name="independence_assessment",
    )
    op.drop_index(
        op.f("ix_independence_assessment_captured_at"),
        table_name="independence_assessment",
    )
    op.drop_table("independence_assessment")
    op.drop_index(op.f("ix_analysis_cache_feature"), table_name="analysis_cache")
    op.drop_index(op.f("ix_analysis_cache_content_hash"), table_name="analysis_cache")
    op.drop_table("analysis_cache")
