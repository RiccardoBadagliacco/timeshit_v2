from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.awards.metrics import MetricValue, logs_by_user
from app.awards.ranking import Place, pick_mvp, rank_podium
from app.awards.registry import AwardDef
from app.awards.seasons import SeasonAwards, resolve
from app.models import AppUser, PoopEntry, Season
from app.schemas.arena import PlayerOut
from app.schemas.wall import (
    WallAwardOut,
    WallCategoryOut,
    WallEntryOut,
    WallMvpOut,
    WallOut,
    WallPlaceOut,
    WallTotalsOut,
)
from app.services.arena import kg_of


def _totals(session: Session, season: Season, players: int) -> WallTotalsOut:
    logs, grams = session.execute(
        select(func.count(), func.coalesce(func.sum(PoopEntry.weight_g), 0)).where(
            PoopEntry.season_id == season.id, PoopEntry.deleted_at.is_(None)
        )
    ).one()
    return WallTotalsOut(logs=logs, kg=kg_of(int(grams)), players=players)


def _as_of(session: Session, season: Season):
    return session.scalar(
        select(func.max(PoopEntry.local_date)).where(
            PoopEntry.season_id == season.id, PoopEntry.deleted_at.is_(None)
        )
    )


def _players_by_id(session: Session, user_ids: set[int]) -> dict[int, PlayerOut]:
    users = session.scalars(select(AppUser).where(AppUser.id.in_(user_ids)))
    return {
        u.id: PlayerOut(
            handle=u.handle, username=u.username, first_name=u.first_name, photo_url=u.photo_url
        )
        for u in users
    }


def _floor(award: AwardDef, awards: SeasonAwards) -> int:
    return max(award.min_logs, awards.min_logs_rates if award.rate_floor else 0)


def build_wall(
    session: Session, season: Season, awards: SeasonAwards, seasons: list[int]
) -> WallOut:
    logs = {u: int(v.value) for u, v in logs_by_user(session, season).items()}
    ranked: list[tuple[AwardDef, list[Place]]] = []
    for category in awards.categories:
        for ref in category.awards:
            award = resolve(ref)
            values = award.metric(session, season)
            podium = rank_podium(
                values, direction=award.direction, logs=logs, min_logs=_floor(award, awards)
            )
            ranked.append((award, podium))

    mvp = pick_mvp((podium for _, podium in ranked), logs)
    on_wall = {u for _, podium in ranked for place in podium for u, _ in place.entries}
    players = _players_by_id(session, on_wall | ({mvp.user_id} if mvp else set()))

    def present(award: AwardDef, podium: list[Place]) -> WallAwardOut:
        return WallAwardOut(
            code=award.code,
            title=award.title,
            emoji=award.emoji,
            subtitle=award.subtitle,
            podium=[
                WallPlaceOut(
                    rank=place.rank,
                    entries=[_entry(award, players[u], v) for u, v in place.entries],
                )
                for place in podium
            ],
        )

    by_code = {award.code: present(award, podium) for award, podium in ranked}
    return WallOut(
        season=season.year,
        seasons=seasons,
        as_of=_as_of(session, season),
        totals=_totals(session, season, len(logs)),
        categories=[
            WallCategoryOut(
                code=c.code,
                title=c.title,
                emoji=c.emoji,
                awards=[by_code[resolve(ref).code] for ref in c.awards],
            )
            for c in awards.categories
        ],
        mvp=WallMvpOut(user=players[mvp.user_id], golds=mvp.golds, podiums=mvp.podiums)
        if mvp
        else None,
    )


def _entry(award: AwardDef, user: PlayerOut, v: MetricValue) -> WallEntryOut:
    return WallEntryOut(user=user, value=v.value, display=award.fmt(v.value), detail=list(v.detail))
