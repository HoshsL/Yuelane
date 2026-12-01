"""Create the local article library and install the first editorial edition."""

import json
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "v1"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    articles = op.create_table(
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
    paragraphs = op.create_table(
        "article_paragraphs",
        sa.Column("article_id", sa.Integer(), sa.ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("position", sa.Integer(), primary_key=True),
        sa.Column("text", sa.Text(), nullable=False),
    )
    reading = op.create_table(
        "local_reading_state",
        sa.Column("article_id", sa.Integer(), sa.ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("paragraph_index", sa.Integer(), nullable=False),
        sa.Column("paragraph_offset", sa.Float(), nullable=False),
        sa.Column("fraction", sa.Float(), nullable=False),
        sa.Column("bookmarked", sa.Boolean(), nullable=False),
    )
    path = Path(__file__).parent.parent / "fixtures" / "edition_v1.json"
    edition = json.loads(path.read_text(encoding="utf-8"))
    for rank, entry in enumerate(edition, start=1):
        body = entry.pop("paragraphs")
        op.bulk_insert(articles, [{"edition_rank": rank, "source": "阅澜读本", **entry}])
        for index, text in enumerate(body):
            op.execute(paragraphs.insert().from_select(
                ["article_id", "position", "text"],
                sa.select(articles.c.id, sa.literal(index), sa.literal(text)).where(articles.c.edition_rank == rank),
            ))
        op.execute(reading.insert().from_select(
            ["article_id", "paragraph_index", "paragraph_offset", "fraction", "bookmarked"],
            sa.select(articles.c.id, sa.literal(0), sa.literal(0.0), sa.literal(0.0), sa.literal(False))
            .where(articles.c.edition_rank == rank),
        ))


def downgrade() -> None:
    op.drop_table("local_reading_state")
    op.drop_table("article_paragraphs")
    op.drop_table("articles")
