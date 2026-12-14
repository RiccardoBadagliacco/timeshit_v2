from datetime import datetime

from pydantic import BaseModel


class SeasonOut(BaseModel):
    year: int
    starts_at: datetime
    ends_at: datetime
    is_current: bool
    is_writable: bool
    has_data_for_me: bool
