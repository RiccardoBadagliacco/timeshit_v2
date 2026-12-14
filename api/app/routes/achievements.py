from fastapi import APIRouter

from app.auth.deps import CurrentUser
from app.gamification import SeasonConfig
from app.gamification.config import AchievementDef
from app.gamification.trophies import (
    SECRET_CATEGORY,
    SECRET_DESCRIPTION,
    SECRET_EMOJI,
    SECRET_TITLE,
    Progress,
    category_of,
    trophy_progress,
)
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, load_config_or_404, resolve_season_or_404
from app.schemas.achievements import (
    AchievementOut,
    AchievementsOut,
    AchievementSummary,
    CounterOut,
    TargetOut,
)
from app.services import achievements as svc

router = APIRouter(tags=["achievements"])


def counter_out(p: Progress) -> CounterOut:
    return CounterOut(current=p.current, target=p.target, label=p.label)


def target_out(t: svc.TargetInfo) -> TargetOut:
    return TargetOut(
        code=t.code,
        title=t.title,
        emoji=t.emoji,
        description=t.description,
        category=t.category,
        progress=counter_out(t.progress),
    )


def _secret_slots(cfg: SeasonConfig) -> dict[str, int]:
    # Slots follow the season order of all hidden trophies, so a masked code never changes
    # when a different one is unlocked.
    hidden = sorted((a for a in cfg.achievements if a.hidden), key=lambda a: a.sort)
    return {a.code: n for n, a in enumerate(hidden, 1)}


def _masked(slot: int) -> AchievementOut:
    return AchievementOut(
        code=f"secret_{slot}",
        category=SECRET_CATEGORY,
        title=SECRET_TITLE,
        emoji=SECRET_EMOJI,
        description=SECRET_DESCRIPTION,
        hidden=True,
        supported=True,
        unlocked=False,
        unlocked_at=None,
        source=None,
        progress=None,
        unlocked_by_pct=None,
    )


def _item(
    ach: AchievementDef,
    unlock: svc.UnlockRow | None,
    prog: dict[str, Progress],
    rarity: dict[str, float] | None,
    slots: dict[str, int],
) -> AchievementOut:
    if ach.hidden and unlock is None:
        return _masked(slots[ach.code])
    counter = prog.get(ach.code)
    return AchievementOut(
        code=ach.code,
        category=category_of(ach),
        title=ach.title,
        emoji=ach.emoji,
        description=ach.description,
        hidden=ach.hidden,
        supported=ach.supported,
        unlocked=unlock is not None,
        unlocked_at=unlock.unlocked_at if unlock else None,
        source=unlock.source if unlock else None,
        progress=counter_out(counter) if counter else None,
        unlocked_by_pct=None if rarity is None else rarity.get(ach.code, 0.0),
    )


@router.get("/achievements", response_model=AchievementsOut)
def get_achievements(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> AchievementsOut:
    row = resolve_season_or_404(session, season, now)
    cfg = load_config_or_404(row.year)

    unlocks = svc.unlocks_of(session, user.id, row.id)
    unlocked = {a.code for a in cfg.achievements} & unlocks.keys()
    prog = trophy_progress(cfg, svc.entry_facts(session, user.id, row.id), unlocked)
    rarity = svc.rarity_of(session, row.id)
    slots = _secret_slots(cfg)

    items = [
        _item(a, unlocks.get(a.code), prog, rarity, slots)
        for a in sorted(cfg.achievements, key=lambda a: a.sort)
    ]
    return AchievementsOut(
        season=row.year,
        summary=AchievementSummary(unlocked=len(unlocked), total=len(cfg.achievements)),
        achievements=items,
        targets=[target_out(t) for t in svc.build_targets(cfg, prog, unlocked)],
    )
