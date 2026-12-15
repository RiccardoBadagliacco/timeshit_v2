"""poop_entry.public_id, feed index and entry_reaction

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-15 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FEED_INDEX = "ix_poop_entry_season_occurred"


def upgrade() -> None:
    # A volatile default is evaluated per row, so existing entries each get their own value.
    op.add_column(
        "poop_entry",
        sa.Column(
            "public_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
    )
    op.create_unique_constraint(op.f("uq_poop_entry_public_id"), "poop_entry", ["public_id"])
    op.create_index(
        FEED_INDEX,
        "poop_entry",
        ["season_id", sa.text("occurred_at DESC"), sa.text("id DESC")],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "entry_reaction",
        sa.Column("entry_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("emoji", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "char_length(emoji) BETWEEN 1 AND 32", name=op.f("ck_entry_reaction_emoji_length")
        ),
        sa.ForeignKeyConstraint(
            ["entry_id"],
            ["poop_entry.id"],
            name=op.f("fk_entry_reaction_entry_id_poop_entry"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_entry_reaction_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("entry_id", "user_id", "emoji", name=op.f("pk_entry_reaction")),
    )


def downgrade() -> None:
    op.drop_table("entry_reaction")
    op.drop_index(
        FEED_INDEX, table_name="poop_entry", postgresql_where=sa.text("deleted_at IS NULL")
    )
    op.drop_constraint(op.f("uq_poop_entry_public_id"), "poop_entry", type_="unique")
    op.drop_column("poop_entry", "public_id")
