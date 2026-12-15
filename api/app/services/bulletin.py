from __future__ import annotations

import datetime as dt

from sqlalchemy.orm import Session

from app.models import Season
from app.schemas.bulletin import BulletinOut


def bulletin(session: Session, user_id: int, season: Season, now: dt.datetime) -> BulletinOut:
    """The caller's stats over `season` (live entries, Europe/Rome). Read-only."""
    raise NotImplementedError
