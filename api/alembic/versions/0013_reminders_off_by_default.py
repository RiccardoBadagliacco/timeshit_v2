"""Reminders start off: nobody gets a reminder DM until they turn it on

The column defaults become false, and the rows already there are switched off too: they were
written by the bot when a DM was refused, with the old all-on defaults, before the app opened to
the group, so none of them is a choice to keep. dm_blocked_at is left as it is. downgrade() puts
the old defaults back but cannot restore the switches.

Revision ID: 0013
Revises: 0012
Create Date: 2027-01-02 15:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0013"
down_revision: str | Sequence[str] | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SWITCHES = ("golden_hour", "water", "overtake")


def upgrade() -> None:
    for column in SWITCHES:
        op.alter_column("reminder_pref", column, server_default=sa.false())
    op.execute(
        "UPDATE reminder_pref SET golden_hour = false, water = false, overtake = false, "
        "sunday_bulletin = false"
    )


def downgrade() -> None:
    for column in SWITCHES:
        op.alter_column("reminder_pref", column, server_default=sa.true())
