import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel

GeoScope = Literal["mine", "all"]


class GeoPointOut(BaseModel):
    """One of the caller's own entries, at its exact position. Only its owner ever sees this."""

    id: uuid.UUID
    lat: float
    lng: float
    location: str
    local_date: date


class GeoCellOut(BaseModel):
    """Other players on the grid: the cell centre and how many entries fall in it, nothing else."""

    lat: float
    lng: float
    count: int


class GeoOut(BaseModel):
    season: int
    scope: GeoScope
    cell_size_m: int
    mine: list[GeoPointOut]
    cells: list[GeoCellOut]
