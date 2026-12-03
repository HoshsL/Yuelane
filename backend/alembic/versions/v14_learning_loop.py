"""Annotations, saved sentences and learning-loop controls.

Revision ID: v14
Revises: v13
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "v14"
down_revision: Union[str, Sequence[str], None] = "v13"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("articles", sa.Column("archived", sa.Boolean(), nullable=False, server_default="0"))
    op.add_column("articles", sa.Column("deleted_at", sa.DateTime(), nullable=True))
    op.add_column("review_cards", sa.Column("suspended", sa.Boolean(), nullable=False, server_default="0"))
    op.add_column("review_cards", sa.Column("note", sa.Text(), nullable=True))
    op.execute("UPDATE articles SET archived = 0 WHERE archived IS NULL")
    op.execute("UPDATE review_cards SET suspended = 0 WHERE suspended IS NULL")
    op.create_table(
        "annotations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False, index=True),
        sa.Column("article_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("article_ref", sa.Integer(), nullable=False, index=True),
        sa.Column("paragraph_index", sa.Integer(), nullable=False),
        sa.Column("sentence_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="highlight"),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "user_id", "sentence_id", "start_offset", "end_offset", "kind",
            name="uq_annotation_location",
        ),
    )
    op.create_table(
        "favorite_sentences",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False, index=True),
        sa.Column("article_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("article_ref", sa.Integer(), nullable=False, index=True),
        sa.Column("paragraph_index", sa.Integer(), nullable=False),
        sa.Column("sentence_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("translation", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "sentence_id", name="uq_favorite_sentence"),
    )


def downgrade() -> None:
    op.drop_table("favorite_sentences")
    op.drop_table("annotations")
    op.drop_column("review_cards", "note")
    op.drop_column("review_cards", "suspended")
    op.drop_column("articles", "deleted_at")
    op.drop_column("articles", "archived")
