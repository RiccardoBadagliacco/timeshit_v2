from fastapi import APIRouter

from app.auth.deps import CurrentUser
from app.gamification.config import Category, SizeCategory
from app.routes.deps_time import Now
from app.routes.params import SeasonParam
from app.routes.seasons import DbSession, load_config_or_404, resolve_season_or_404
from app.schemas.config import (
    BucketOut,
    CategoryOut,
    ConfigOut,
    LevelCurveOut,
    MilestoneOut,
    SizeOut,
)

router = APIRouter(tags=["config"])


def _categories(items: dict[str, Category]) -> list[CategoryOut]:
    return [
        CategoryOut(code=code, label=c.label, emoji=c.emoji, xp=c.xp) for code, c in items.items()
    ]


def _sizes(items: dict[str, SizeCategory]) -> list[SizeOut]:
    return [
        SizeOut(code=code, label=c.label, emoji=c.emoji, xp=c.xp, weight_g=c.weight_g)
        for code, c in items.items()
    ]


# Authenticated like every endpoint, but the payload is season-level and carries no user data.
@router.get("/config", response_model=ConfigOut)
def get_config(
    user: CurrentUser, session: DbSession, now: Now, season: SeasonParam = None
) -> ConfigOut:
    row = resolve_season_or_404(session, season, now)
    cfg = load_config_or_404(row.year)
    return ConfigOut(
        season=row.year,
        timezone=cfg.timezone,
        base_xp=cfg.base_xp,
        default_weight_g=cfg.default_weight_g,
        water_goal_ml=cfg.water_goal_ml,
        consistency=_categories(cfg.consistency),
        size=_sizes(cfg.size),
        shape=_categories(cfg.shape),
        location=_categories(cfg.location),
        bucket=BucketOut(
            target_kg=cfg.bucket.target_kg,
            milestones=[
                MilestoneOut(kg=m.kg, label=m.label, emoji=m.emoji) for m in cfg.bucket.milestones
            ],
        ),
        level_curve=LevelCurveOut(
            kind=cfg.level_curve.kind, xp_per_level=cfg.level_curve.xp_per_level
        ),
    )
