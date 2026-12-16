"""Drop the weekly team challenge: its tables and the group announcements still waiting

Unsent challenge_started / challenge_closed outbox rows go too, so the dispatcher never meets a
kind it no longer knows. Sent ones stay. downgrade() recreates the empty tables: the dropped weeks
and rosters are not restored.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-16 10:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012"
down_revision: str | Sequence[str] | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM outbox WHERE sent_at IS NULL "
        "AND kind IN ('challenge_started', 'challenge_closed')"
    )
    op.drop_table("challenge_member")
    op.drop_table("challenge_week")


def downgrade() -> None:
    op.create_table(
        "challenge_week",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("season_id", sa.Integer(), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("week_end", sa.Date(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("team_a", sa.Text(), nullable=False),
        sa.Column("team_b", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("score_a", sa.Integer(), nullable=True),
        sa.Column("score_b", sa.Integer(), nullable=True),
        sa.Column("winner", sa.Text(), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "week_end >= week_start", name=op.f("ck_challenge_week_week_end_after_start")
        ),
        sa.ForeignKeyConstraint(
            ["season_id"],
            ["season.id"],
            name=op.f("fk_challenge_week_season_id_season"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_challenge_week")),
        sa.UniqueConstraint(
            "season_id", "week_start", name=op.f("uq_challenge_week_season_id_week_start")
        ),
    )
    op.create_table(
        "challenge_member",
        sa.Column("week_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("team", sa.CHAR(1), nullable=False),
        sa.Column("points", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint("team IN ('a', 'b')", name=op.f("ck_challenge_member_team_values")),
        sa.ForeignKeyConstraint(
            ["week_id"],
            ["challenge_week.id"],
            name=op.f("fk_challenge_member_week_id_challenge_week"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_challenge_member_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("week_id", "user_id", name=op.f("pk_challenge_member")),
    )
