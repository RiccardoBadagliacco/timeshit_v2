from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

MAX_WATER_LOG_ML = 1500


class WaterLog(Base):
    __tablename__ = "water_log"
    __table_args__ = (
        CheckConstraint(
            f"amount_ml > 0 AND amount_ml <= {MAX_WATER_LOG_ML}", name="amount_ml_range"
        ),
        Index("ix_water_log_user_local_date", "user_id", "local_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    season_id: Mapped[int] = mapped_column(ForeignKey("season.id", ondelete="RESTRICT"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    local_date: Mapped[date] = mapped_column(
        Date, Computed("(occurred_at AT TIME ZONE 'Europe/Rome')::date", persisted=True)
    )
    amount_ml: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
