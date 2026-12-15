from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class EntryReaction(Base):
    __tablename__ = "entry_reaction"
    __table_args__ = (CheckConstraint("char_length(emoji) BETWEEN 1 AND 32", name="emoji_length"),)

    entry_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("poop_entry.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="RESTRICT"), primary_key=True
    )
    emoji: Mapped[str] = mapped_column(Text, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
