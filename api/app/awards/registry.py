"""Every award the Wall of WC knows how to compute, keyed by code.

An award is a definition (what it is called, which icon draws it, which metric ranks it, in which
direction and how its value is shown) and nothing else: no results live in code. Which awards a
season shows is decided in `seasons.py`. To introduce a new award, add one `AwardDef` here, pick its
`icon` key and list its code there. Icons are drawn by the client, one SVG per key (see
`web/src/features/wall/lib/wallIcons.ts`): a key the client does not know falls back on a generic
trophy, so a new award never breaks the Wall, and drawing its own icon is a client-only follow-up.
"""

from dataclasses import dataclass
from typing import Literal

from app.awards import metrics as m
from app.awards.formats import Format, fmt_hours, fmt_int, fmt_kg, fmt_pct
from app.models import PoopEntry

Direction = Literal["desc", "asc"]


@dataclass(frozen=True, slots=True)
class AwardDef:
    """`min_logs` is a fixed floor of live entries in the season; `rate_floor` additionally
    applies the season's `min_logs_rates`, for awards where a handful of logs would win by luck."""

    code: str
    title: str
    icon: str
    subtitle: str
    category: str
    metric: m.Metric
    direction: Direction
    fmt: Format
    min_logs: int = 0
    rate_floor: bool = False


_DEFS = (
    AwardDef(
        "trono_oro", "Trono d'Oro", "crown", "log totali", "volume", m.logs_by_user, "desc", fmt_int
    ),
    AwardDef("kg_totali", "Kg Totali", "scale", "stima", "volume", m.total_kg, "desc", fmt_kg),
    AwardDef(
        "trono_tappo",
        "Trono del Tappo",
        "cork",
        "stima",
        "volume",
        m.total_kg,
        "asc",
        fmt_kg,
        rate_floor=True,
    ),
    AwardDef(
        "streak", "Streak", "flame", "giorni consecutivi", "costanza", m.streak_max, "desc", fmt_int
    ),
    AwardDef(
        "orologio_svizzero",
        "Orologio Svizzero",
        "watch",
        "orario più regolare",
        "costanza",
        m.time_spread_hours,
        "asc",
        fmt_hours,
        rate_floor=True,
    ),
    AwardDef(
        "collezionista",
        "Collezionista",
        "collection",
        "achievement",
        "costanza",
        m.achievements_unlocked,
        "desc",
        fmt_int,
    ),
    AwardDef(
        "standard_oro",
        "Standard d'Oro",
        "sparkle",
        "% normal",
        "consistenza",
        m.percent_where(PoopEntry.consistency == "normale"),
        "desc",
        fmt_pct,
        rate_floor=True,
    ),
    AwardDef(
        "re_palline",
        "Re delle Palline",
        "pellets",
        "palline",
        "consistenza",
        m.count_where(PoopEntry.shape == "palline"),
        "desc",
        fmt_int,
    ),
    AwardDef(
        "roccia_pura",
        "Roccia Pura",
        "rock",
        "hard",
        "consistenza",
        # Pellets have their own award (Re delle Palline), so they don't count as rock too.
        m.count_where(PoopEntry.consistency == "dura", PoopEntry.shape.is_distinct_from("palline")),
        "desc",
        fmt_int,
    ),
    AwardDef(
        "idraulico",
        "Idraulico d'Emergenza",
        "plunger",
        "liquida",
        "consistenza",
        m.count_where(PoopEntry.consistency == "liquida"),
        "desc",
        fmt_int,
    ),
    AwardDef(
        "peso_massimo",
        "Peso Massimo",
        "heavy",
        "% L+XL",
        "taglia",
        m.percent_where(PoopEntry.size.in_(("grande", "boss"))),
        "desc",
        fmt_pct,
        rate_floor=True,
    ),
    AwardDef(
        "boss_xl",
        "Boss XL",
        "bomb",
        "taglia XL",
        "taglia",
        m.count_where(PoopEntry.size == "boss"),
        "desc",
        fmt_int,
    ),
    AwardDef(
        "minimalista",
        "Minimalista",
        "pinch",
        "% S",
        "taglia",
        m.percent_where(PoopEntry.size == "piccola"),
        "desc",
        fmt_pct,
        rate_floor=True,
    ),
    AwardDef(
        "passaporto",
        "Passaporto d'Oro",
        "passport",
        "stati",
        "viaggi",
        m.countries,
        "desc",
        fmt_int,
    ),
    AwardDef("globetrotter", "Globetrotter", "globe", "città", "viaggi", m.cities, "desc", fmt_int),
)

AWARDS: dict[str, AwardDef] = {award.code: award for award in _DEFS}
