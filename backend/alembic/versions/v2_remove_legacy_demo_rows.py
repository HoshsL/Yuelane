"""Remove the preview articles installed by the earlier v1 script."""

import sqlalchemy as sa
from alembic import op

revision = "v2"
down_revision = "v1"
branch_labels = None
depends_on = None

LEGACY_TITLES = (
    "What the Tide Leaves Behind",
    "A Room for Other Lives",
    "The Slow Work of Street Trees",
    "An Honest Error Message",
)


def upgrade() -> None:
    articles = sa.table(
        "articles",
        sa.column("id", sa.Integer()),
        sa.column("edition_rank", sa.Integer()),
        sa.column("source", sa.String()),
        sa.column("title", sa.String()),
    )
    # Imported articles have no edition rank, even when a title matches.
    demo = sa.and_(
        articles.c.source == "阅澜读本",
        sa.or_(*(
            sa.and_(articles.c.id == rank, articles.c.edition_rank == rank, articles.c.title == title)
            for rank, title in enumerate(LEGACY_TITLES, start=1)
        )),
    )
    demo_ids = sa.select(articles.c.id).where(demo)

    for name in ("local_reading_state", "article_paragraphs"):
        table = sa.table(name, sa.column("article_id", sa.Integer()))
        op.execute(table.delete().where(table.c.article_id.in_(demo_ids)))
    op.execute(articles.delete().where(demo))


def downgrade() -> None:
    # The removed preview data has no application schema or user-imported content.
    pass
