from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import PoopEntry


def resolve_place(session: Session, entry: PoopEntry) -> None:
    """Fill city_id, country_code and geo_resolved_at from the entry's lat/lng. No-op for now.

    create_entry calls it on the new, not yet added entry, so the values go out with its INSERT.
    """
