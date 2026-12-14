"""water_log: per-user water intake, one row per drink

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-14 21:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MAX_WATER_LOG_ML = 1500


def upgrade() -> None:
    op.create_table(
        "water_log",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("season_id", sa.Integer(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "local_date",
            sa.Date(),
            sa.Computed("(occurred_at AT TIME ZONE 'Europe/Rome')::date", persisted=True),
            nullable=False,
        ),
        sa.Column("amount_ml", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"amount_ml > 0 AND amount_ml <= {MAX_WATER_LOG_ML}",
            name=op.f("ck_water_log_amount_ml_range"),
        ),
        sa.ForeignKeyConstraint(
            ["season_id"],
            ["season.id"],
            name=op.f("fk_water_log_season_id_season"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_water_log_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_water_log")),
    )
    op.create_index("ix_water_log_user_local_date", "water_log", ["user_id", "local_date"])


def downgrade() -> None:
    op.drop_index("ix_water_log_user_local_date", table_name="water_log")
    op.drop_table("water_log")
