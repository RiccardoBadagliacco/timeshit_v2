from datetime import datetime

from pydantic import BaseModel


class ProfileOut(BaseModel):
    username: str | None
    first_name: str | None
    photo_url: str | None


class MeOut(BaseModel):
    user: ProfileOut
    season: int
    level: int
    xp: int
    xp_in_level: int
    xp_for_next: int
    total: int
    today: int
    weight_g: int
    streak_cur: int
    streak_max: int
    last_at: datetime | None
    is_writable: bool
    rank_title: str
    achievements_unlocked: int
    achievements_total: int
    is_admin: bool
