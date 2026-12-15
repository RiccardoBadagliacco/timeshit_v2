"""reminder_pref (per-user switches, DM state) and reminder_log (one row per reminder queued)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-15 13:10:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = ("golden_hour", "water", "overtake", "overtake_close", "sunday_bulletin")


def upgrade() -> None:
    op.create_table(
        "reminder_pref",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("golden_hour", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("water", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("overtake", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("sunday_bulletin", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("dm_blocked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_reminder_pref_user_id_app_user"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_reminder_pref")),
    )
    op.create_table(
        "reminder_log",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("slot", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "kind IN (" + ", ".join(f"'{k}'" for k in KINDS) + ")",
            name=op.f("ck_reminder_log_kind_values"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_reminder_log_user_id_app_user"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "kind", "slot", name=op.f("pk_reminder_log")),
    )


def downgrade() -> None:
    op.drop_table("reminder_log")
    op.drop_table("reminder_pref")
