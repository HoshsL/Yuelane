"""Add hosted accounts, sessions and owner-scoped article organization."""

import sqlalchemy as sa
from alembic import op

revision = "v11"
down_revision = "v10"
branch_labels = None
depends_on = None

_NAMING = {"uq": "uq_%(table_name)s_%(column_0_name)s"}


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("handle", sa.String(48), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(160), nullable=False),
        sa.Column("admin", sa.Boolean(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
    )
    op.create_table(
        "login_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("accounts.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_login_sessions_user_id", "login_sessions", ["user_id"])
    op.create_index("ix_login_sessions_expires_at", "login_sessions", ["expires_at"])
    op.add_column("articles", sa.Column("owner_id", sa.Integer()))
    op.create_index("ix_articles_owner_id", "articles", ["owner_id"])
    previous = next(
        item for item in sa.inspect(op.get_bind()).get_unique_constraints("article_groups")
        if item["column_names"] == ["name"]
    )
    with op.batch_alter_table("article_groups", naming_convention=_NAMING) as batch:
        batch.drop_constraint(previous["name"] or "uq_article_groups_name", type_="unique")
        batch.add_column(sa.Column("owner_id", sa.Integer(), nullable=False, server_default="0"))
        batch.create_unique_constraint("uq_article_groups_owner_name", ["owner_id", "name"])


def downgrade() -> None:
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT COUNT(*) FROM accounts")):
        raise RuntimeError("Remove hosted accounts and their private content before downgrading this revision.")
    with op.batch_alter_table("article_groups") as batch:
        batch.drop_constraint("uq_article_groups_owner_name", type_="unique")
        batch.drop_column("owner_id")
        batch.create_unique_constraint("uq_article_groups_name", ["name"])
    op.drop_index("ix_articles_owner_id", table_name="articles")
    op.drop_column("articles", "owner_id")
    op.drop_table("login_sessions")
    op.drop_table("accounts")
