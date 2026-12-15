from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Text, false, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

GOLDEN_HOUR = "golden_hour"
WATER = "water"
OVERTAKE = "overtake"
OVERTAKE_CLOSE = "overtake_close"
SUNDAY_BULLETIN = "sunday_bulletin"
REMINDER_KINDS = (GOLDEN_HOUR, WATER, OVERTAKE, OVERTAKE_CLOSE, SUNDAY_BULLETIN)


class ReminderPref(Base):
    """A missing row means the defaults apply: every switch on except the Sunday bulletin."""

    __tablename__ = "reminder_pref"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    golden_hour: Mapped[bool] = mapped_column(Boolean, server_default=true())
    water: Mapped[bool] = mapped_column(Boolean, server_default=true())
    overtake: Mapped[bool] = mapped_column(Boolean, server_default=true())
    sunday_bulletin: Mapped[bool] = mapped_column(Boolean, server_default=false())
    # Set when Telegram refuses a DM (blocked or never started); /start clears it.
    dm_blocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ReminderLog(Base):
    """One row per reminder ever queued: the PK is what makes a scheduler tick idempotent."""

    __tablename__ = "reminder_log"
    __table_args__ = (
        CheckConstraint(
            "kind IN (" + ", ".join(f"'{k}'" for k in REMINDER_KINDS) + ")", name="kind_values"
        ),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    kind: Mapped[str] = mapped_column(Text, primary_key=True)
    slot: Mapped[str] = mapped_column(Text, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
