"""geo_city (GeoNames cities1000) and the place resolved on each entry

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-15 13:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "geo_city",
        sa.Column("geoname_id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("name_it", sa.Text(), nullable=True),
        sa.Column("country_code", sa.CHAR(2), nullable=False),
        sa.Column("lat", sa.Double(), nullable=False),
        sa.Column("lng", sa.Double(), nullable=False),
        sa.Column("population", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("geoname_id", name=op.f("pk_geo_city")),
    )
    op.create_index("ix_geo_city_lat_lng", "geo_city", ["lat", "lng"])
    op.add_column("poop_entry", sa.Column("city_id", sa.Integer(), nullable=True))
    op.add_column("poop_entry", sa.Column("country_code", sa.CHAR(2), nullable=True))
    op.add_column(
        "poop_entry", sa.Column("geo_resolved_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_foreign_key(
        op.f("fk_poop_entry_city_id_geo_city"),
        "poop_entry",
        "geo_city",
        ["city_id"],
        ["geoname_id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_poop_entry_city_id",
        "poop_entry",
        ["city_id"],
        postgresql_where=sa.text("city_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_poop_entry_city_id", table_name="poop_entry")
    op.drop_constraint(op.f("fk_poop_entry_city_id_geo_city"), "poop_entry", type_="foreignkey")
    op.drop_column("poop_entry", "geo_resolved_at")
    op.drop_column("poop_entry", "country_code")
    op.drop_column("poop_entry", "city_id")
    op.drop_index("ix_geo_city_lat_lng", table_name="geo_city")
    op.drop_table("geo_city")
