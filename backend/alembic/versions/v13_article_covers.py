"""Store the cover image URL discovered in a publication feed."""

import sqlalchemy as sa
from alembic import op

revision = "v13"
down_revision = "v12"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("articles", sa.Column("cover_url", sa.String(length=2048), nullable=True))


def downgrade() -> None:
    op.drop_column("articles", "cover_url")
