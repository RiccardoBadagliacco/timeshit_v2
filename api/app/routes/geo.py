from fastapi import APIRouter

from app.auth.deps import CurrentUser
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, resolve_season_or_404
from app.schemas.geo import GeoCellOut, GeoOut, GeoPointOut, GeoScope
from app.services import geo as svc

router = APIRouter(prefix="/geo", tags=["geo"])


@router.get("", response_model=GeoOut)
def get_geo(
    user: CurrentUser,
    session: DbSession,
    now: Now,
    season: SeasonParam = None,
    scope: GeoScope = "mine",
) -> GeoOut:
    """The caller's own entries at their exact position; with scope=all also the group's cells.

    Other players are never exact: a ~500 m grid, home-like places left out, thin cells dropped.
    """
    row = resolve_season_or_404(session, season, now)
    mine = svc.own_points(session, user.id, row.id)
    cells = (
        svc.group_cells(session, user.id, row.id, members_only=row.ends_at > now)
        if scope == "all"
        else []
    )
    return GeoOut(
        season=row.year,
        scope=scope,
        cell_size_m=svc.CELL_SIZE_M,
        mine=[
            GeoPointOut(
                id=p.public_id,
                lat=p.lat,
                lng=p.lng,
                location=p.location,
                local_date=p.local_date,
            )
            for p in mine
        ],
        cells=[GeoCellOut(lat=c.lat, lng=c.lng, count=c.count) for c in cells],
    )
