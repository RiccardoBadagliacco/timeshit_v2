from fastapi import APIRouter

from app.auth.deps import CurrentUser
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, resolve_season_or_404
from app.schemas.feed import FeedAuthorOut
from app.schemas.geo import GeoOut, GeoPointOut, GeoScope
from app.services import geo as svc

router = APIRouter(prefix="/geo", tags=["geo"])


def _point(p: svc.GeoPoint) -> GeoPointOut:
    a = p.author
    return GeoPointOut(
        id=p.public_id,
        author=FeedAuthorOut(
            handle=a.handle,
            username=a.username,
            first_name=a.first_name,
            photo_url=a.photo_url,
            is_me=a.is_me,
        ),
        lat=p.lat,
        lng=p.lng,
        occurred_at=p.occurred_at,
        local_date=p.local_date,
        consistency=p.consistency,
        size=p.size,
        location=p.location,
        xp=p.xp,
        note=p.note,
        tags=p.tags,
    )


@router.get("", response_model=GeoOut)
def get_geo(
    user: CurrentUser,
    session: DbSession,
    now: Now,
    season: SeasonParam = None,
    scope: GeoScope = "mine",
) -> GeoOut:
    """Sessions at their exact position: the caller's own and, with scope=all, the group's.

    The group's leave out home-like places and private notes; the caller's own are complete.
    """
    row = resolve_season_or_404(session, season, now)
    points = svc.list_points(
        session, user.id, row.id, group=scope == "all", members_only=row.ends_at > now
    )
    return GeoOut(season=row.year, scope=scope, points=[_point(p) for p in points])
