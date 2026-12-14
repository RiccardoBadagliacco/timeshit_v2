from __future__ import annotations

from app.gamification.config import HOME_LOCATION

LEGACY_CONSISTENCY: dict[str, tuple[str, str | None]] = {
    "hard": ("dura", None),
    "normal": ("normale", None),
    "soft": ("normale", None),
    "morbida": ("morbida", None),
    "liq": ("liquida", None),
    "pellets": ("dura", "palline"),
}

LEGACY_SIZE: dict[str, str] = {
    "S": "piccola",
    "M": "media",
    "L": "grande",
    "XL": "boss",
}

LEGACY_LOCATION: dict[str, str] = {
    "home": "casa",
    "work": "lavoro",
    "wild": "natura",
    "public": "pubblico",
    "travel": "viaggio",
    "friend": "ospite",
}


def _lookup(table: dict, value: str | None, kind: str):
    if value is None or value == "":
        return None
    try:
        return table[value]
    except KeyError:
        raise ValueError(f"unknown legacy {kind}: {value!r}") from None


def map_legacy_entry(
    consistency: str | None, size: str | None, location: str | None
) -> tuple[str | None, str | None, str | None, str | None]:
    """Legacy codes -> (consistency, size, shape, location). Unknown codes raise ValueError."""
    cons = _lookup(LEGACY_CONSISTENCY, consistency, "consistency")
    new_cons, shape = cons if cons else (None, None)
    return (
        new_cons,
        _lookup(LEGACY_SIZE, size, "size"),
        shape,
        _lookup(LEGACY_LOCATION, location, "location"),
    )


def sanitize_legacy_coords(
    location: str | None, lat: float | None, lng: float | None, accuracy: int | None
) -> tuple[float | None, float | None, int | None]:
    """Home coordinates are never imported; legacy `home` is accepted too, as a privacy guard."""
    if location in (HOME_LOCATION, "home"):
        return None, None, None
    return lat, lng, accuracy
