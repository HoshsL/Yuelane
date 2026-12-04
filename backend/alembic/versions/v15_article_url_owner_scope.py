"""Scope imported article URL uniqueness by owner."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "v15"
down_revision: str | Sequence[str] | None = "v14"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SHARED_WHERE = "original_url IS NOT NULL AND owner_id IS NULL AND deleted_at IS NULL"
_OWNER_WHERE = "original_url IS NOT NULL AND owner_id IS NOT NULL AND deleted_at IS NULL"


def upgrade() -> None:
    with op.batch_alter_table("articles") as batch:
        batch.drop_constraint("uq_articles_original_url", type_="unique")
    op.create_index(
        "uq_articles_original_url_shared",
        "articles",
        ["original_url"],
        unique=True,
        sqlite_where=sa.text(_SHARED_WHERE),
        postgresql_where=sa.text(_SHARED_WHERE),
    )
    op.create_index(
        "uq_articles_original_url_owner",
        "articles",
        ["owner_id", "original_url"],
        unique=True,
        sqlite_where=sa.text(_OWNER_WHERE),
        postgresql_where=sa.text(_OWNER_WHERE),
    )


def downgrade() -> None:
    duplicate = op.get_bind().scalar(sa.text(
        "SELECT 1 FROM articles WHERE original_url IS NOT NULL "
        "GROUP BY original_url HAVING COUNT(*) > 1 LIMIT 1"
    ))
    if duplicate:
        raise RuntimeError(
            "Multiple owners have active articles with the same URL; "
            "remove duplicates before downgrading this revision."
        )
    op.drop_index("uq_articles_original_url_owner", table_name="articles")
    op.drop_index("uq_articles_original_url_shared", table_name="articles")
    with op.batch_alter_table("articles") as batch:
        batch.create_unique_constraint("uq_articles_original_url", ["original_url"])
