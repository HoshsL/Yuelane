"""review cards and reading sessions

Revision ID: v6
Revises: v5
Create Date: 2026-12-02 00:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "v6"
down_revision: Union[str, Sequence[str], None] = "v5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "review_cards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("word_sense_id", sa.Integer(), nullable=False),
        sa.Column("article_id", sa.Uuid(), nullable=True),
        sa.Column("article_ref", sa.Integer(), nullable=True),
        sa.Column("source_title", sa.String(length=180), nullable=True),
        sa.Column("context", sa.Text(), nullable=True),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("stability", sa.Float(), nullable=False),
        sa.Column("difficulty", sa.Float(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_review_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_count", sa.Integer(), nullable=False),
        sa.Column("lapse_count", sa.Integer(), nullable=False),
        sa.Column("scheduled_days", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["word_sense_id"], ["word_senses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "word_sense_id", name="uq_review_card_sense"),
    )
    op.create_index(op.f("ix_review_cards_user_id"), "review_cards", ["user_id"], unique=False)
    op.create_index(
        op.f("ix_review_cards_word_sense_id"), "review_cards", ["word_sense_id"], unique=False
    )
    op.create_index(op.f("ix_review_cards_article_id"), "review_cards", ["article_id"], unique=False)
    op.create_index(op.f("ix_review_cards_due_at"), "review_cards", ["due_at"], unique=False)

    op.create_table(
        "review_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("card_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("word_sense_id", sa.Integer(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("state_before", sa.String(length=16), nullable=False),
        sa.Column("state_after", sa.String(length=16), nullable=False),
        sa.Column("elapsed_days", sa.Float(), nullable=False),
        sa.Column("scheduled_days", sa.Float(), nullable=False),
        sa.Column("stability_after", sa.Float(), nullable=False),
        sa.Column("difficulty_after", sa.Float(), nullable=False),
        sa.Column("retrievability", sa.Float(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["card_id"], ["review_cards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_review_logs_card_id"), "review_logs", ["card_id"], unique=False)
    op.create_index(op.f("ix_review_logs_user_id"), "review_logs", ["user_id"], unique=False)
    op.create_index(
        op.f("ix_review_logs_word_sense_id"), "review_logs", ["word_sense_id"], unique=False
    )
    op.create_index(
        op.f("ix_review_logs_reviewed_at"), "review_logs", ["reviewed_at"], unique=False
    )

    op.create_table(
        "reading_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("article_ref", sa.Integer(), nullable=False),
        sa.Column("article_id", sa.Uuid(), nullable=True),
        sa.Column("day", sa.String(length=10), nullable=False),
        sa.Column("seconds", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "article_ref", "day", name="uq_reading_session_day"),
    )
    op.create_index(
        op.f("ix_reading_sessions_user_id"), "reading_sessions", ["user_id"], unique=False
    )
    op.create_index(
        op.f("ix_reading_sessions_article_ref"), "reading_sessions", ["article_ref"], unique=False
    )
    op.create_index(op.f("ix_reading_sessions_day"), "reading_sessions", ["day"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_reading_sessions_day"), table_name="reading_sessions")
    op.drop_index(op.f("ix_reading_sessions_article_ref"), table_name="reading_sessions")
    op.drop_index(op.f("ix_reading_sessions_user_id"), table_name="reading_sessions")
    op.drop_table("reading_sessions")

    op.drop_index(op.f("ix_review_logs_reviewed_at"), table_name="review_logs")
    op.drop_index(op.f("ix_review_logs_word_sense_id"), table_name="review_logs")
    op.drop_index(op.f("ix_review_logs_user_id"), table_name="review_logs")
    op.drop_index(op.f("ix_review_logs_card_id"), table_name="review_logs")
    op.drop_table("review_logs")

    op.drop_index(op.f("ix_review_cards_due_at"), table_name="review_cards")
    op.drop_index(op.f("ix_review_cards_article_id"), table_name="review_cards")
    op.drop_index(op.f("ix_review_cards_word_sense_id"), table_name="review_cards")
    op.drop_index(op.f("ix_review_cards_user_id"), table_name="review_cards")
    op.drop_table("review_cards")
