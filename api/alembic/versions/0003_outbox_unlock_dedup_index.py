"""outbox: partial GIN index for the achievement_unlocked dedup probe

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-14 20:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEX_NAME = "ix_outbox_unlock_dedup"
WHERE = sa.text("kind = 'achievement_unlocked'")


def upgrade() -> None:
    op.create_index(
        INDEX_NAME,
        "outbox",
        ["payload"],
        postgresql_using="gin",
        postgresql_ops={"payload": "jsonb_path_ops"},
        postgresql_where=WHERE,
    )


def downgrade() -> None:
    op.drop_index(
        INDEX_NAME,
        table_name="outbox",
        postgresql_using="gin",
        postgresql_ops={"payload": "jsonb_path_ops"},
        postgresql_where=WHERE,
    )
