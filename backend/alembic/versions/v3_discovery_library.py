"""Separate online and imported articles and persist reading recency and groups."""

import sqlalchemy as sa
from alembic import op

revision = "v3"
down_revision = "v2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "article_groups",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(48), nullable=False, unique=True),
    )
    with op.batch_alter_table("articles") as table:
        table.add_column(sa.Column("origin", sa.String(16), nullable=False, server_default="imported"))
        table.add_column(sa.Column("difficulty", sa.String(16)))
        table.add_column(sa.Column("original_url", sa.String(2048)))
        table.add_column(sa.Column("group_id", sa.Integer()))
        table.create_unique_constraint("uq_articles_original_url", ["original_url"])
        table.create_foreign_key("fk_articles_group", "article_groups", ["group_id"], ["id"])
    op.add_column("local_reading_state", sa.Column("last_read_at", sa.DateTime()))


def downgrade() -> None:
    op.drop_column("local_reading_state", "last_read_at")
    with op.batch_alter_table("articles") as table:
        table.drop_constraint("fk_articles_group", type_="foreignkey")
        table.drop_constraint("uq_articles_original_url", type_="unique")
        table.drop_column("group_id")
        table.drop_column("original_url")
        table.drop_column("difficulty")
        table.drop_column("origin")
    op.drop_table("article_groups")
