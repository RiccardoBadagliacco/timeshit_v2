from typing import Annotated

from pydantic import BaseModel, Field

from app.models.water import MAX_WATER_LOG_ML

DEFAULT_GLASS_ML = 250


class WaterAdd(BaseModel):
    """Body of POST /water. Identity and time are the server's, so unknown fields are dropped."""

    amount_ml: Annotated[int, Field(strict=True, ge=1, le=MAX_WATER_LOG_ML)] = DEFAULT_GLASS_ML


class WaterToday(BaseModel):
    consumed_ml: int
    goal_ml: int
    glasses: int
