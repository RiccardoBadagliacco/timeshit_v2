from typing import Any

from app.models import ReminderPref


def opted_in(user_id: int, **fields: Any) -> ReminderPref:
    """Reminders are off by default: a user who turned on the usual ones, with `fields` on top."""
    switches: dict[str, Any] = {"golden_hour": True, "water": True, "overtake": True}
    return ReminderPref(user_id=user_id, **(switches | fields))
