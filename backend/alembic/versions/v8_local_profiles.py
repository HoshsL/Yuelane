"""local profiles

Revision ID: v8
Revises: v7
Create Date: 2026-12-02 01:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "v8"
down_revision: Union[str, Sequence[str], None] = "v7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("onboarded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("settings", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    # A fresh install starts with no profiles at all: the welcome flow creates
    # the first one. An upgrade with existing progress must attach it to a
    # profile, so only then is the default profile provisioned.
    op.execute(
        "INSERT INTO users (id, name, created_at, settings) "
        "SELECT 1, '本机用户', CURRENT_TIMESTAMP, '{}' "
        "WHERE EXISTS (SELECT 1 FROM local_reading_state)"
    )

    existing_pk = sa.inspect(op.get_bind()).get_pk_constraint("local_reading_state")["name"]
    with op.batch_alter_table(
        "local_reading_state", naming_convention={"pk": "pk_%(table_name)s"},
    ) as batch:
        batch.drop_constraint(existing_pk or "pk_local_reading_state", type_="primary")
        batch.add_column(sa.Column("user_id", sa.Integer(), nullable=False, server_default="1"))
        batch.create_primary_key("pk_local_reading_state", ["user_id", "article_id"])
        batch.create_foreign_key(
            "fk_local_reading_state_user", "users", ["user_id"], ["id"], ondelete="CASCADE"
        )


def downgrade() -> None:
    with op.batch_alter_table("local_reading_state") as batch:
        batch.drop_constraint("fk_local_reading_state_user", type_="foreignkey")
        batch.drop_constraint("pk_local_reading_state", type_="primary")
        batch.create_primary_key("pk_local_reading_state", ["article_id"])
        batch.drop_column("user_id")
    op.drop_table("users")
