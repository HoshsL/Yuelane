"""paragraph events keyed by position

Revision ID: v7
Revises: v6
Create Date: 2026-12-02 00:58:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "v7"
down_revision: Union[str, Sequence[str], None] = "v6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Paragraphs have no table of their own, so a UUID had to be derived before
    # anything could be reported. The reader addresses paragraphs by position;
    # storing the position removes the derivation and the lookup behind it.
    with op.batch_alter_table("paragraph_events") as batch:
        batch.add_column(sa.Column("paragraph_index", sa.Integer(), nullable=False, server_default="0"))
        batch.create_index("ix_paragraph_events_paragraph_index", ["paragraph_index"], unique=False)
        batch.drop_index("ix_paragraph_events_paragraph_id")
        batch.drop_column("paragraph_id")


def downgrade() -> None:
    with op.batch_alter_table("paragraph_events") as batch:
        batch.add_column(sa.Column("paragraph_id", sa.Uuid(), nullable=False, server_default="00000000-0000-0000-0000-000000000000"))
        batch.create_index("ix_paragraph_events_paragraph_id", ["paragraph_id"], unique=False)
        batch.drop_index("ix_paragraph_events_paragraph_index")
        batch.drop_column("paragraph_index")
