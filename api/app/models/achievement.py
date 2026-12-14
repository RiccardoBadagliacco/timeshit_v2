from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Integer,
    Text,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AchievementDef(Base):
    __tablename__ = "achievement_def"

    season_id: Mapped[int] = mapped_column(
        ForeignKey("season.id", ondelete="RESTRICT"), primary_key=True
    )
    code: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    emoji: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    hidden: Mapped[bool] = mapped_column(Boolean, server_default=false())
    condition: Mapped[dict[str, Any]] = mapped_column(JSONB)
    sort: Mapped[int] = mapped_column(Integer, server_default="0")


class UserAchievement(Base):
    __tablename__ = "user_achievement"
    __table_args__ = (
        UniqueConstraint("user_id", "season_id", "code"),
        ForeignKeyConstraint(
            ["season_id", "code"],
            ["achievement_def.season_id", "achievement_def.code"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("source IN ('legacy', 'engine')", name="source"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    season_id: Mapped[int] = mapped_column(ForeignKey("season.id", ondelete="RESTRICT"))
    code: Mapped[str] = mapped_column(Text)
    unlocked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    source: Mapped[str] = mapped_column(Text)
