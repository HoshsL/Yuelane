"""Persist independent reading and vocabulary practice."""

import sqlalchemy as sa
from alembic import op

revision = "v10"
down_revision = "v9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "practice_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("source_key", sa.String(64), nullable=False),
        sa.Column("word_sense_id", sa.Integer(), sa.ForeignKey("word_senses.id", ondelete="SET NULL")),
        sa.Column("sentence_ref", sa.Integer(), sa.ForeignKey("echo_sentences.id", ondelete="SET NULL")),
        sa.Column("article_id", sa.Uuid()),
        sa.Column("interval_days", sa.Integer()),
        sa.Column("questions", sa.JSON(), nullable=False),
        sa.Column("reading", sa.JSON()),
        sa.Column("selections", sa.JSON()),
        sa.Column("correct_count", sa.Integer()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("user_id", "source_key", name="uq_practice_source"),
    )
    op.create_index("ix_practice_sessions_user_id", "practice_sessions", ["user_id"])


def downgrade() -> None:
    op.drop_table("practice_sessions")
