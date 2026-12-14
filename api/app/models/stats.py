from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class UserSeasonStats(Base):
    __tablename__ = "user_season_stats"
    __table_args__ = (
        CheckConstraint("total >= 0", name="total_non_negative"),
        CheckConstraint("xp >= 0", name="xp_non_negative"),
        CheckConstraint("weight_g >= 0", name="weight_g_non_negative"),
        CheckConstraint("streak_cur >= 0", name="streak_cur_non_negative"),
        CheckConstraint("streak_max >= 0", name="streak_max_non_negative"),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="RESTRICT"), primary_key=True
    )
    season_id: Mapped[int] = mapped_column(
        ForeignKey("season.id", ondelete="RESTRICT"), primary_key=True
    )
    total: Mapped[int] = mapped_column(Integer, server_default="0")
    xp: Mapped[int] = mapped_column(Integer, server_default="0")
    weight_g: Mapped[int] = mapped_column(Integer, server_default="0")
    streak_cur: Mapped[int] = mapped_column(Integer, server_default="0")
    streak_max: Mapped[int] = mapped_column(Integer, server_default="0")
    counts: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    last_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
