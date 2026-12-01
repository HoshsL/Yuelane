"""Give every article a UUID identity for the differentiation modules.

Revision ID: v5
Revises: 1038b41b5b21
Create Date: 2026-12-01
"""

from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision: str = "v5"
down_revision: str | None = "1038b41b5b21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("articles") as batch:
        batch.add_column(sa.Column("uid", sa.Uuid(), nullable=True))

    bind = op.get_bind()
    article_ids = [row[0] for row in bind.execute(sa.text("SELECT id FROM articles"))]
    for article_id in article_ids:
        bind.execute(
            sa.text("UPDATE articles SET uid = :uid WHERE id = :id"),
            {"uid": uuid4().hex, "id": article_id},
        )

    with op.batch_alter_table("articles") as batch:
        batch.alter_column("uid", existing_type=sa.Uuid(), nullable=False)
        batch.create_unique_constraint("uq_articles_uid", ["uid"])


def downgrade() -> None:
    with op.batch_alter_table("articles") as batch:
        batch.drop_constraint("uq_articles_uid", type_="unique")
        batch.drop_column("uid")
