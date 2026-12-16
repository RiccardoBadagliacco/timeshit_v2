"""Which awards each season of the Wall of WC shows, and how they are grouped.

Adding, removing or renaming an award for a season is a change in this file only:

- show an award in a season: put its code (a key of `registry.AWARDS`) in one of the category lists;
- drop it: take the code out of the list;
- rename it for one season only: list `variant("code", title="...")` instead of the bare code,
  so the other seasons keep the old name; to rename it everywhere, edit its `AwardDef`;
- a brand-new award is one new `AwardDef` in `registry.py` (with its `icon` key) plus its code here;
  a category carries an `icon` key too, drawn by the client like the awards' ones.

A season without an entry in `SEASON_AWARDS` uses `DEFAULT_AWARDS`; set that to None and such a
season has no Wall (404). Seasons are frozen once over: give the next year its own entry instead of
editing the set that was published for the previous one.
"""

from dataclasses import dataclass, replace

from app.awards.registry import AWARDS, AwardDef

AwardRef = str | AwardDef


def variant(code: str, **changes: object) -> AwardDef:
    return replace(AWARDS[code], **changes)


@dataclass(frozen=True, slots=True)
class CategoryDef:
    code: str
    title: str
    icon: str
    awards: tuple[AwardRef, ...]


@dataclass(frozen=True, slots=True)
class SeasonAwards:
    """`min_logs_rates` is the floor of live entries for the awards flagged `rate_floor`."""

    categories: tuple[CategoryDef, ...]
    min_logs_rates: int


SEASON_2026 = SeasonAwards(
    categories=(
        CategoryDef("volume", "VOLUME", "volume", ("trono_oro", "kg_totali", "trono_tappo")),
        CategoryDef(
            "costanza", "COSTANZA", "costanza", ("streak", "orologio_svizzero", "collezionista")
        ),
        CategoryDef(
            "consistenza",
            "CONSISTENZA",
            "consistenza",
            ("standard_oro", "re_palline", "roccia_pura", "idraulico"),
        ),
        CategoryDef("taglia", "TAGLIA", "taglia", ("peso_massimo", "boss_xl", "minimalista")),
        CategoryDef("viaggi", "VIAGGI", "viaggi", ("passaporto", "globetrotter")),
    ),
    min_logs_rates=50,
)

SEASON_AWARDS: dict[int, SeasonAwards] = {2026: SEASON_2026}
DEFAULT_AWARDS: SeasonAwards | None = SEASON_2026


def awards_for(year: int) -> SeasonAwards | None:
    return SEASON_AWARDS.get(year, DEFAULT_AWARDS)


def resolve(ref: AwardRef) -> AwardDef:
    return AWARDS[ref] if isinstance(ref, str) else ref
