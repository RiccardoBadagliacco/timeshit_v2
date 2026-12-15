from datetime import date, datetime

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ChallengeWeek(Base):
    """One team challenge week, clipped to its season. Scores stay null until the week is closed."""

    __tablename__ = "challenge_week"
    __table_args__ = (
        UniqueConstraint("season_id", "week_start"),
        CheckConstraint("week_end >= week_start", name="week_end_after_start"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("season.id", ondelete="RESTRICT"))
    week_start: Mapped[date] = mapped_column(Date)
    week_end: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(Text)
    team_a: Mapped[str] = mapped_column(Text)
    team_b: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    score_a: Mapped[int | None] = mapped_column(Integer)
    score_b: Mapped[int | None] = mapped_column(Integer)
    winner: Mapped[str | None] = mapped_column(Text)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ChallengeMember(Base):
    __tablename__ = "challenge_member"
    __table_args__ = (CheckConstraint("team IN ('a', 'b')", name="team_values"),)

    week_id: Mapped[int] = mapped_column(
        ForeignKey("challenge_week.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="RESTRICT"), primary_key=True
    )
    team: Mapped[str] = mapped_column(CHAR(1))
    points: Mapped[int] = mapped_column(Integer, server_default="0")
