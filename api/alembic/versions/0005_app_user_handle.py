"""app_user.handle: opaque public identifier for players without a (stable) username

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-15 09:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # A volatile default is evaluated per row, so existing users each get their own value.
    op.add_column(
        "app_user",
        sa.Column("handle", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
    )
    op.create_unique_constraint(op.f("uq_app_user_handle"), "app_user", ["handle"])


def downgrade() -> None:
    op.drop_constraint(op.f("uq_app_user_handle"), "app_user", type_="unique")
    op.drop_column("app_user", "handle")
