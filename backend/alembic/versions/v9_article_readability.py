"""Store objective readability separately from editorial difficulty labels."""

import sqlalchemy as sa
from alembic import op

from app.algorithms.readability import difficulty_band, difficulty_score

revision = "v9"
down_revision = "v8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("articles", sa.Column("difficulty_score", sa.Integer(), nullable=True))
    if op.get_context().as_sql:
        return
    connection = op.get_bind()
    articles = sa.table(
        "articles", sa.column("id"), sa.column("difficulty"), sa.column("difficulty_score"),
    )
    paragraphs = sa.table(
        "article_paragraphs", sa.column("article_id"), sa.column("position"), sa.column("text"),
    )
    last = 0
    while batch := connection.execute(
        sa.select(articles.c.id, articles.c.difficulty)
        .where(articles.c.id > last).order_by(articles.c.id).limit(100)
    ).all():
        content: dict[int, list[str]] = {}
        for article_id, paragraph in connection.execute(
            sa.select(paragraphs.c.article_id, paragraphs.c.text)
            .where(paragraphs.c.article_id.in_([row.id for row in batch]))
            .order_by(paragraphs.c.article_id, paragraphs.c.position)
        ):
            content.setdefault(article_id, []).append(paragraph)
        for article_id, label in batch:
            score = difficulty_score(content.get(article_id, ()))
            if score is not None:
                connection.execute(
                    articles.update().where(articles.c.id == article_id).values(
                        difficulty_score=score, difficulty=label or difficulty_band(score),
                    )
                )
        last = batch[-1].id


def downgrade() -> None:
    op.drop_column("articles", "difficulty_score")
