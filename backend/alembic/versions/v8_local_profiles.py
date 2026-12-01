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
    op.execute(
        "INSERT INTO users (id, name, created_at, settings) "
        "VALUES (1, '本机用户', CURRENT_TIMESTAMP, '{}')"
    )

    # Existing reading states belong to the first profile.
    with op.batch_alter_table("local_reading_state") as batch:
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
