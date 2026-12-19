from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TicketIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["cam", "regia", "tv"] = Field(
        description="cam: any member; regia and tv: admins only."
    )


class TicketOut(BaseModel):
    ticket: str = Field(
        description="Single use, never put it in a URL: send it as the first WebSocket message."
    )
    expires_in_s: int
