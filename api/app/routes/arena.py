import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.deps import CurrentUser
from app.gamification import SeasonConfig, level_from_xp
from app.models import AppUser
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, load_config_or_404, resolve_season_or_404
from app.schemas.arena import (
    ArenaBucketOut,
    ArenaMilestoneOut,
    ArenaOut,
    DuelOut,
    DuelScoreOut,
    DuelSideOut,
    DuelWinsOut,
    LeaderboardRowOut,
    PlayerOut,
    RivalOut,
    Winner,
)
from app.services import arena as svc
from app.services.arena import GRAMS_PER_KG, Standing, kg_of, ratio

router = APIRouter(prefix="/arena", tags=["arena"])


def opponent_not_found() -> HTTPException:
    # One answer for unknown, former member, no data this season and "yourself": no oracle.
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="opponent_not_found")


def _opponent_handle(opponent: Annotated[str, Query(min_length=1, max_length=64)]) -> uuid.UUID:
    # Only the opaque handle names an opponent: anything else, usernames included, ends here
    # with the generic 404 before the database is touched.
    try:
        return uuid.UUID(opponent)
    except ValueError:
        raise opponent_not_found() from None


OpponentParam = Annotated[uuid.UUID, Depends(_opponent_handle)]


def _player(s: Standing) -> PlayerOut:
    return PlayerOut(
        handle=s.handle, username=s.username, first_name=s.first_name, photo_url=s.photo_url
    )


def _bucket(cfg: SeasonConfig, table: list[Standing]) -> ArenaBucketOut:
    total_g = sum(s.weight_g for s in table)
    target_g = round(cfg.bucket.target_kg * GRAMS_PER_KG)
    ladder = [
        ArenaMilestoneOut(
            kg=m.kg,
            label=m.label,
            emoji=m.emoji,
            reached=total_g >= round(m.kg * GRAMS_PER_KG),
            remaining_kg=kg_of(max(round(m.kg * GRAMS_PER_KG) - total_g, 0)),
        )
        for m in sorted(cfg.bucket.milestones, key=lambda m: m.kg)
    ]
    reached = [m for m in ladder if m.reached]
    return ArenaBucketOut(
        total_kg=kg_of(total_g),
        target_kg=cfg.bucket.target_kg,
        progress=min(ratio(total_g, target_g), 1.0),
        entries=sum(s.entries for s in table),
        players=len(table),
        milestones=ladder,
        milestones_reached=len(reached),
        milestones_total=len(ladder),
        last_milestone=reached[-1] if reached else None,
        next_milestone=next((m for m in ladder if not m.reached), None),
    )


def _row(cfg: SeasonConfig, s: Standing, total_g: int, me_id: int) -> LeaderboardRowOut:
    return LeaderboardRowOut(
        rank=s.rank,
        user=_player(s),
        kg=kg_of(s.weight_g),
        entries=s.entries,
        xp=s.xp,
        level=level_from_xp(s.xp, cfg.level_curve)[0],
        share_pct=round(100 * s.weight_g / total_g, 1) if total_g > 0 else None,
        is_me=s.user_id == me_id,
    )


def _rival(r: svc.Rivalry | None) -> RivalOut | None:
    if r is None:
        return None
    return RivalOut(
        user=_player(r.other),
        rank=r.other.rank,
        kg=kg_of(r.other.weight_g),
        gap_kg=kg_of(r.gap_g),
        direction=r.direction,
        goal=r.goal,
        progress=r.progress,
    )


@router.get("", response_model=ArenaOut)
def get_arena(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> ArenaOut:
    row = resolve_season_or_404(session, season, now)
    cfg = load_config_or_404(row.year)
    table = svc.standings(session, row.id, members_only=row.ends_at > now)
    me = svc.standing_of(table, user.id)
    rival, chaser = svc.rivals(table, me)
    podium_gap = svc.podium_gap_g(table, me)
    total_g = sum(s.weight_g for s in table)
    return ArenaOut(
        season=row.year,
        bucket=_bucket(cfg, table),
        leaderboard=[_row(cfg, s, total_g, user.id) for s in table],
        rank=me.rank if me else None,
        players=len(table),
        podium_gap_kg=None if podium_gap is None else kg_of(podium_gap),
        rival=_rival(rival),
        chaser=_rival(chaser),
    )


def _side(cfg: SeasonConfig, s: Standing | None, user: AppUser) -> DuelSideOut:
    xp = s.xp if s else 0
    return DuelSideOut(
        user=_player(s)
        if s
        else PlayerOut(
            handle=user.handle,
            username=user.username,
            first_name=user.first_name,
            photo_url=user.photo_url,
        ),
        rank=s.rank if s else None,
        kg=kg_of(s.weight_g) if s else 0.0,
        entries=s.entries if s else 0,
        xp=xp,
        level=level_from_xp(xp, cfg.level_curve)[0],
        streak_max=s.streak_max if s else 0,
    )


def _tally(s: Standing | None) -> tuple[int, int, int, int]:
    """(grams, entries, xp, streak_max): the four categories of a duel, in that order."""
    return (s.weight_g, s.entries, s.xp, s.streak_max) if s else (0, 0, 0, 0)


def _winner(mine: int, theirs: int) -> Winner:
    return "me" if mine > theirs else "opponent" if mine < theirs else "tie"


@router.get("/duel", response_model=DuelOut)
def get_duel(
    user: CurrentUser,
    session: DbSession,
    now: Now,
    opponent: OpponentParam,
    season: SeasonParam = None,
) -> DuelOut:
    row = resolve_season_or_404(session, season, now)
    cfg = load_config_or_404(row.year)
    table = svc.standings(session, row.id, members_only=row.ends_at > now)
    other = svc.find_opponent(table, opponent, user.id)
    if other is None:
        raise opponent_not_found()
    me = svc.standing_of(table, user.id)
    mine, theirs = _tally(me), _tally(other)
    wins = DuelWinsOut(
        kg=_winner(mine[0], theirs[0]),
        entries=_winner(mine[1], theirs[1]),
        xp=_winner(mine[2], theirs[2]),
        streak_max=_winner(mine[3], theirs[3]),
    )
    results = list(wins.model_dump().values())
    return DuelOut(
        season=row.year,
        me=_side(cfg, me, user),
        opponent=_side(cfg, other, user),
        wins=wins,
        score=DuelScoreOut(me=results.count("me"), opponent=results.count("opponent")),
        gap_kg=kg_of(abs(mine[0] - theirs[0])),
        progress=ratio(min(mine[0], theirs[0]), max(mine[0], theirs[0])),
    )
