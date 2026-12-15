"""bot_message (announcement ids) and the outbox dispatch state (lease/backoff, failed)

Revision ID: 0006b
Revises: 0005
Create Date: 2026-12-15 11:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006b"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bot_message",
        sa.Column("outbox_kind", sa.Text(), nullable=False),
        sa.Column("entry_id", sa.BigInteger(), nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("message_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["entry_id"],
            ["poop_entry.id"],
            name=op.f("fk_bot_message_entry_id_poop_entry"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("outbox_kind", "entry_id", name=op.f("pk_bot_message")),
    )
    op.add_column("outbox", sa.Column("next_attempt_at", sa.DateTime(timezone=True)))
    op.add_column("outbox", sa.Column("failed_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("outbox", "failed_at")
    op.drop_column("outbox", "next_attempt_at")
    op.drop_table("bot_message")
