"""Advance the PostgreSQL user sequence past explicitly migrated profile IDs."""

from alembic import op
import sqlalchemy as sa

revision = "v12"
down_revision = "v11"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_context().dialect.name != "postgresql":
        return
    # Legacy profiles inserted user 1 explicitly. PostgreSQL does not advance
    # a sequence for such inserts. Keep any already allocated higher IDs.
    op.execute(sa.text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
    op.execute(sa.text("""
        SELECT setval(sequence_name, GREATEST(highest_id, nextval(sequence_name)), true)
        FROM (
            SELECT pg_get_serial_sequence('users', 'id')::regclass AS sequence_name,
                   MAX(id) AS highest_id
            FROM users
        ) AS profile_ids
        WHERE highest_id IS NOT NULL AND sequence_name IS NOT NULL
    """))


def downgrade() -> None:
    # Allocated PostgreSQL IDs remain reserved.
    pass
