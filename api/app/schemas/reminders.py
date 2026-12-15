from typing import Literal

from pydantic import BaseModel, StrictBool

from app.schemas.bulletin import PeakWindowOut

DmStatus = Literal["ok", "blocked"]


class RemindersIn(BaseModel):
    """Body of PUT /reminders: the four switches, all required (it replaces the preferences)."""

    golden_hour: StrictBool
    water: StrictBool
    overtake: StrictBool
    sunday_bulletin: StrictBool


class RemindersOut(RemindersIn):
    """`blocked` means Telegram refused a DM: the user has to send /start to the bot again."""

    dm_status: DmStatus
    peak_window: PeakWindowOut | None
    active_season_live: bool
