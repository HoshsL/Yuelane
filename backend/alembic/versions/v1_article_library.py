"""Create the local article library schema."""

import sqlalchemy as sa
from alembic import op

revision = "v1"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "articles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("source", sa.String(120)),
        sa.Column("author", sa.String(120)),
        sa.Column("topic", sa.String(24), nullable=False),
        sa.Column("intro", sa.String(320)),
        sa.Column("cover_key", sa.String(40)),
        sa.Column("edition_rank", sa.Integer(), unique=True),
        sa.Column("reading_minutes", sa.Integer(), nullable=False),
    )
    op.create_table(
        "article_paragraphs",
        sa.Column("article_id", sa.Integer(), sa.ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("position", sa.Integer(), primary_key=True),
        sa.Column("text", sa.Text(), nullable=False),
    )
    op.create_table(
        "local_reading_state",
        sa.Column("article_id", sa.Integer(), sa.ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("paragraph_index", sa.Integer(), nullable=False),
        sa.Column("paragraph_offset", sa.Float(), nullable=False),
        sa.Column("fraction", sa.Float(), nullable=False),
        sa.Column("bookmarked", sa.Boolean(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("local_reading_state")
    op.drop_table("article_paragraphs")
    op.drop_table("articles")
