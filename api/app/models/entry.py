import uuid
from datetime import date, datetime

from sqlalchemy import (
    CHAR,
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Text,
    Uuid,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

DELETED_BY_PORTING = "porting"
DELETED_BY_USER = "user"


class PoopEntry(Base):
    __tablename__ = "poop_entry"
    __table_args__ = (
        CheckConstraint("duration_s >= 0", name="duration_non_negative"),
        CheckConstraint("xp_awarded >= 0", name="xp_awarded_non_negative"),
        CheckConstraint("weight_g >= 0", name="weight_g_non_negative"),
        CheckConstraint(
            "(lat IS NULL AND lng IS NULL) OR "
            "(lat IS NOT NULL AND lng IS NOT NULL "
            "AND lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180)",
            name="lat_lng",
        ),
        CheckConstraint(
            f"deleted_by IN ('{DELETED_BY_PORTING}', '{DELETED_BY_USER}')",
            name="deleted_by_values",
        ),
        CheckConstraint("(deleted_at IS NULL) = (deleted_by IS NULL)", name="deleted_pair"),
        Index(
            "ix_poop_entry_season_user_occurred",
            "season_id",
            "user_id",
            "occurred_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_poop_entry_season_local_date",
            "season_id",
            "local_date",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_poop_entry_user", "user_id", postgresql_where=text("deleted_at IS NULL")),
        Index("ix_poop_entry_city_id", "city_id", postgresql_where=text("city_id IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    # Public, opaque identifier: the only one of an entry that may leave the API.
    public_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, server_default=func.gen_random_uuid(), unique=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    season_id: Mapped[int] = mapped_column(ForeignKey("season.id", ondelete="RESTRICT"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    local_date: Mapped[date] = mapped_column(
        Date, Computed("(occurred_at AT TIME ZONE 'Europe/Rome')::date", persisted=True)
    )
    consistency: Mapped[str] = mapped_column(Text)
    size: Mapped[str] = mapped_column(Text)
    shape: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    note_private: Mapped[bool] = mapped_column(Boolean, server_default=false())
    tags: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'::text[]"))
    duration_s: Mapped[int | None] = mapped_column(Integer)
    lat: Mapped[float | None] = mapped_column(Double)
    lng: Mapped[float | None] = mapped_column(Double)
    accuracy: Mapped[int | None] = mapped_column(Integer)
    city_id: Mapped[int | None] = mapped_column(
        ForeignKey("geo_city.geoname_id", ondelete="SET NULL")
    )
    country_code: Mapped[str | None] = mapped_column(CHAR(2))
    geo_resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    xp_awarded: Mapped[int] = mapped_column(Integer)
    weight_g: Mapped[int] = mapped_column(Integer)
    legacy_id: Mapped[int | None] = mapped_column(Integer, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_by: Mapped[str | None] = mapped_column(Text)


# Serves the group feed: newest first within a season, in the order the keyset cursor walks.
Index(
    "ix_poop_entry_season_occurred",
    PoopEntry.season_id,
    PoopEntry.occurred_at.desc(),
    PoopEntry.id.desc(),
    postgresql_where=text("deleted_at IS NULL"),
)
