import datetime as dt
from zoneinfo import ZoneInfo

from app.gamification.config import SeasonConfig
from app.gamification.engine import EntryFact, make_entry

ROME = ZoneInfo("Europe/Rome")
UTC = dt.UTC


def rome(*args: int) -> dt.datetime:
    return dt.datetime(*args, tzinfo=ROME)


def entry(cfg: SeasonConfig, when: dt.datetime, **kw) -> EntryFact:
    kw.setdefault("consistency", "normale")
    kw.setdefault("size", "media")
    kw.setdefault("location", "casa")
    return make_entry(cfg, when, **kw)
