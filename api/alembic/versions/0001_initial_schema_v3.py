"""initial schema v3

Revision ID: 0001
Revises:
Create Date: 2026-12-14 16:35:04.718419

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "app_user",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.Text(), nullable=True),
        sa.Column("first_name", sa.Text(), nullable=True),
        sa.Column("photo_url", sa.Text(), nullable=True),
        sa.Column("legacy_id", sa.Integer(), nullable=True),
        sa.Column("is_member", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_app_user")),
        sa.UniqueConstraint("legacy_id", name=op.f("uq_app_user_legacy_id")),
        sa.UniqueConstraint("telegram_id", name=op.f("uq_app_user_telegram_id")),
    )
    op.create_table(
        "outbox",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_outbox")),
    )
    op.create_index(
        "ix_outbox_pending",
        "outbox",
        ["id"],
        unique=False,
        postgresql_where=sa.text("sent_at IS NULL"),
    )
    op.create_table(
        "season",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column(
            "config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("status IN ('active', 'archived')", name=op.f("ck_season_status")),
        sa.CheckConstraint("ends_at > starts_at", name=op.f("ck_season_ends_after_starts")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_season")),
        sa.UniqueConstraint("year", name=op.f("uq_season_year")),
    )
    op.create_index(
        "uq_season_single_active",
        "season",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_table(
        "achievement_def",
        sa.Column("season_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("emoji", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("hidden", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("condition", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("sort", sa.Integer(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["season_id"],
            ["season.id"],
            name=op.f("fk_achievement_def_season_id_season"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("season_id", "code", name=op.f("pk_achievement_def")),
    )
    op.create_table(
        "poop_entry",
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
        sa.Column("consistency", sa.Text(), nullable=False),
        sa.Column("size", sa.Text(), nullable=False),
        sa.Column("shape", sa.Text(), nullable=True),
        sa.Column("location", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("note_private", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "tags",
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text("'{}'::text[]"),
            nullable=False,
        ),
        sa.Column("duration_s", sa.Integer(), nullable=True),
        sa.Column("lat", sa.Double(), nullable=True),
        sa.Column("lng", sa.Double(), nullable=True),
        sa.Column("accuracy", sa.Integer(), nullable=True),
        sa.Column("xp_awarded", sa.Integer(), nullable=False),
        sa.Column("weight_g", sa.Integer(), nullable=False),
        sa.Column("legacy_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "(lat IS NULL AND lng IS NULL) OR "
            "(lat IS NOT NULL AND lng IS NOT NULL "
            "AND lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180)",
            name=op.f("ck_poop_entry_lat_lng"),
        ),
        sa.CheckConstraint(
            "deleted_by IN ('porting', 'user')", name=op.f("ck_poop_entry_deleted_by_values")
        ),
        sa.CheckConstraint(
            "(deleted_at IS NULL) = (deleted_by IS NULL)", name=op.f("ck_poop_entry_deleted_pair")
        ),
        sa.CheckConstraint("duration_s >= 0", name=op.f("ck_poop_entry_duration_non_negative")),
        sa.CheckConstraint("xp_awarded >= 0", name=op.f("ck_poop_entry_xp_awarded_non_negative")),
        sa.CheckConstraint("weight_g >= 0", name=op.f("ck_poop_entry_weight_g_non_negative")),
        sa.ForeignKeyConstraint(
            ["season_id"],
            ["season.id"],
            name=op.f("fk_poop_entry_season_id_season"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_poop_entry_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_poop_entry")),
        sa.UniqueConstraint("legacy_id", name=op.f("uq_poop_entry_legacy_id")),
    )
    op.create_index(
        "ix_poop_entry_season_local_date",
        "poop_entry",
        ["season_id", "local_date"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_poop_entry_season_user_occurred",
        "poop_entry",
        ["season_id", "user_id", "occurred_at"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_poop_entry_user",
        "poop_entry",
        ["user_id"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "user_season_stats",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("season_id", sa.Integer(), nullable=False),
        sa.Column("total", sa.Integer(), server_default="0", nullable=False),
        sa.Column("xp", sa.Integer(), server_default="0", nullable=False),
        sa.Column("weight_g", sa.Integer(), server_default="0", nullable=False),
        sa.Column("streak_cur", sa.Integer(), server_default="0", nullable=False),
        sa.Column("streak_max", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "counts",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("last_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("total >= 0", name=op.f("ck_user_season_stats_total_non_negative")),
        sa.CheckConstraint("xp >= 0", name=op.f("ck_user_season_stats_xp_non_negative")),
        sa.CheckConstraint(
            "weight_g >= 0", name=op.f("ck_user_season_stats_weight_g_non_negative")
        ),
        sa.CheckConstraint(
            "streak_cur >= 0", name=op.f("ck_user_season_stats_streak_cur_non_negative")
        ),
        sa.CheckConstraint(
            "streak_max >= 0", name=op.f("ck_user_season_stats_streak_max_non_negative")
        ),
        sa.ForeignKeyConstraint(
            ["season_id"],
            ["season.id"],
            name=op.f("fk_user_season_stats_season_id_season"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_user_season_stats_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("user_id", "season_id", name=op.f("pk_user_season_stats")),
    )
    op.create_table(
        "user_achievement",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("season_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column(
            "unlocked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("source", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "source IN ('legacy', 'engine')", name=op.f("ck_user_achievement_source")
        ),
        sa.ForeignKeyConstraint(
            ["season_id", "code"],
            ["achievement_def.season_id", "achievement_def.code"],
            name=op.f("fk_user_achievement_season_id_code_achievement_def"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_user_achievement_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_achievement")),
        sa.UniqueConstraint(
            "user_id", "season_id", "code", name=op.f("uq_user_achievement_user_id_season_id_code")
        ),
    )

    op.execute(
        """
        INSERT INTO season (year, starts_at, ends_at, status)
        SELECT y,
               make_timestamptz(y, 1, 1, 0, 0, 0, 'Europe/Rome'),
               make_timestamptz(y + 1, 1, 1, 0, 0, 0, 'Europe/Rome'),
               s
        FROM (VALUES (2026, 'archived'), (2027, 'active')) AS v(y, s)
        """
    )


def downgrade() -> None:
    op.drop_table("user_achievement")
    op.drop_table("user_season_stats")
    op.drop_index("ix_poop_entry_user", table_name="poop_entry")
    op.drop_index("ix_poop_entry_season_user_occurred", table_name="poop_entry")
    op.drop_index("ix_poop_entry_season_local_date", table_name="poop_entry")
    op.drop_table("poop_entry")
    op.drop_table("achievement_def")
    op.drop_index(
        "uq_season_single_active",
        table_name="season",
        postgresql_where=sa.text("status = 'active'"),
    )
    op.drop_table("season")
    op.drop_index(
        "ix_outbox_pending", table_name="outbox", postgresql_where=sa.text("sent_at IS NULL")
    )
    op.drop_table("outbox")
    op.drop_table("app_user")
