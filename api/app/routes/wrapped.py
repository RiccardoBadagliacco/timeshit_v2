from collections.abc import Mapping

from fastapi import APIRouter
from sqlalchemy import select

from app.auth.deps import CurrentUser
from app.gamification import SeasonConfig, level_from_xp, rank_title
from app.models import UserSeasonStats
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, load_config_or_404, resolve_season_or_404
from app.schemas.me import ProfileOut
from app.schemas.wrapped import (
    BeatsOut,
    BreakdownOut,
    BusiestDayOut,
    BusiestHourOut,
    BusiestMonthOut,
    CountOut,
    FavouritesOut,
    GroupOut,
    TopTrophyOut,
    WrappedOut,
)
from app.services import achievements as achievements_svc
from app.services import arena as arena_svc
from app.services import wrapped as svc
from app.services.arena import kg_of

router = APIRouter(tags=["wrapped"])

DIMENSIONS = ("consistency", "size", "shape", "location")


def _breakdown(cfg: SeasonConfig, counts: Mapping[str, Mapping[str, int]]) -> BreakdownOut:
    def of(dimension: str) -> list[CountOut]:
        categories = getattr(cfg, dimension)
        ranked = sorted(counts.get(dimension, {}).items(), key=lambda kv: (-kv[1], kv[0]))
        return [
            CountOut(
                code=code,
                label=categories[code].label if code in categories else code,
                emoji=categories[code].emoji if code in categories else None,
                count=n,
            )
            for code, n in ranked
            if n > 0
        ]

    return BreakdownOut(**{d: of(d) for d in DIMENSIONS})


def _favourites(breakdown: BreakdownOut) -> FavouritesOut:
    return FavouritesOut(**{d: next(iter(getattr(breakdown, d)), None) for d in DIMENSIONS})


@router.get("/wrapped", response_model=WrappedOut)
def get_wrapped(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> WrappedOut:
    row = resolve_season_or_404(session, season, now)
    cfg = load_config_or_404(row.year)

    table = arena_svc.standings(session, row.id, members_only=row.ends_at > now)
    me = arena_svc.standing_of(table, user.id)
    stats = session.execute(
        select(
            UserSeasonStats.total,
            UserSeasonStats.weight_g,
            UserSeasonStats.xp,
            UserSeasonStats.streak_max,
            UserSeasonStats.counts,
        ).where(UserSeasonStats.user_id == user.id, UserSeasonStats.season_id == row.id)
    ).one_or_none()
    rhythm = svc.rhythm_of(session, row.id, user.id) if stats and stats.total else None

    unlocks = achievements_svc.unlocks_of(session, user.id, row.id)
    held = {a.code for a in cfg.achievements} & unlocks.keys()
    rarity = (
        achievements_svc.rarity_of(session, row.id, members_only=row.ends_at > now)
        if held
        else None
    )
    best = svc.top_trophy(cfg, held, rarity)

    xp = stats.xp if stats else 0
    level = level_from_xp(xp, cfg.level_curve)[0]
    total_g = sum(s.weight_g for s in table)
    total_entries = sum(s.entries for s in table)
    players = len(table)
    podium_gap = arena_svc.podium_gap_g(table, me)
    beats = svc.beats_pct(table, me) if me else None
    breakdown = _breakdown(cfg, stats.counts if stats else {})

    return WrappedOut(
        season=row.year,
        partial=row.ends_at > now,
        user=ProfileOut(
            username=user.username, first_name=user.first_name, photo_url=user.photo_url
        ),
        total=stats.total if stats else 0,
        kg=kg_of(stats.weight_g) if stats else 0.0,
        bucket_share_pct=round(100 * me.weight_g / total_g, svc.PCT_DECIMALS)
        if me and total_g > 0
        else None,
        xp=xp,
        level=level,
        rank_title=rank_title(level, cfg.level_curve),
        trophies_unlocked=len(held),
        trophies_total=len(cfg.achievements),
        top_trophy=TopTrophyOut(
            code=best.code,
            title=best.title,
            emoji=best.emoji,
            description=best.description,
            unlocked_at=unlocks[best.code].unlocked_at,
            unlocked_by_pct=None if rarity is None else rarity.get(best.code, 0.0),
        )
        if best
        else None,
        streak_max=stats.streak_max if stats else 0,
        active_days=rhythm.active_days if rhythm else 0,
        busiest_day=BusiestDayOut(date=rhythm.busiest_day[0], count=rhythm.busiest_day[1])
        if rhythm and rhythm.busiest_day
        else None,
        busiest_month=BusiestMonthOut(month=rhythm.busiest_month[0], count=rhythm.busiest_month[1])
        if rhythm and rhythm.busiest_month
        else None,
        busiest_hour=BusiestHourOut(hour=rhythm.busiest_hour[0], count=rhythm.busiest_hour[1])
        if rhythm and rhythm.busiest_hour
        else None,
        favourites=_favourites(breakdown),
        breakdown=breakdown,
        rank=me.rank if me else None,
        players=players,
        podium_gap_kg=None if podium_gap is None else kg_of(podium_gap),
        beats_pct=BeatsOut(**beats) if beats else None,
        group=GroupOut(
            players=players,
            total_kg=kg_of(total_g),
            total_entries=total_entries,
            avg_kg=kg_of(round(total_g / players)) if players else 0.0,
            avg_entries=round(total_entries / players, 1) if players else 0.0,
        ),
    )
