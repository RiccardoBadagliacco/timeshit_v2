from sqlalchemy import CHAR, Double, Index, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class GeoCity(Base):
    """A GeoNames cities1000 place (CC BY 4.0), loaded offline and only ever read at runtime."""

    __tablename__ = "geo_city"
    __table_args__ = (Index("ix_geo_city_lat_lng", "lat", "lng"),)

    geoname_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(Text)
    name_it: Mapped[str | None] = mapped_column(Text)
    country_code: Mapped[str] = mapped_column(CHAR(2))
    lat: Mapped[float] = mapped_column(Double)
    lng: Mapped[float] = mapped_column(Double)
    population: Mapped[int] = mapped_column(Integer)
