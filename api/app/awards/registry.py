"""Every award the Wall of WC knows how to compute, keyed by code.

An award is a definition (what it is called, which metric ranks it, in which direction and how
its value is shown) and nothing else: no results live in code. Which awards a season shows is
decided in `seasons.py`. To introduce a new award, add one `AwardDef` here and list its code there.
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
    emoji: str
    subtitle: str
    category: str
    metric: m.Metric
    direction: Direction
    fmt: Format
    min_logs: int = 0
    rate_floor: bool = False


_DEFS = (
    AwardDef(
        "trono_oro", "Trono d'Oro", "👑", "log totali", "volume", m.logs_by_user, "desc", fmt_int
    ),
    AwardDef("kg_totali", "Kg Totali", "⚖️", "stima", "volume", m.total_kg, "desc", fmt_kg),
    AwardDef(
        "trono_tappo",
        "Trono del Tappo",
        "⚖️",
        "stima",
        "volume",
        m.total_kg,
        "asc",
        fmt_kg,
        rate_floor=True,
    ),
    AwardDef(
        "streak", "Streak", "🔥", "giorni consecutivi", "costanza", m.streak_max, "desc", fmt_int
    ),
    AwardDef(
        "orologio_svizzero",
        "Orologio Svizzero",
        "⌚️",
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
        "🏆",
        "achievement",
        "costanza",
        m.achievements_unlocked,
        "desc",
        fmt_int,
    ),
    AwardDef(
        "standard_oro",
        "Standard d'Oro",
        "✨",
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
        "⚫️",
        "palline",
        "consistenza",
        m.count_where(PoopEntry.shape == "palline"),
        "desc",
        fmt_int,
    ),
    AwardDef(
        "roccia_pura",
        "Roccia Pura",
        "🪨",
        "hard",
        "consistenza",
        # Pellets have their own award (Re delle Palline), so they don't count as rock too.
        m.count_where(
            PoopEntry.consistency == "dura", PoopEntry.shape.is_distinct_from("palline")
        ),
        "desc",
        fmt_int,
    ),
    AwardDef(
        "idraulico",
        "Idraulico d'Emergenza",
        "🚿",
        "liquida",
        "consistenza",
        m.count_where(PoopEntry.consistency == "liquida"),
        "desc",
        fmt_int,
    ),
    AwardDef(
        "peso_massimo",
        "Peso Massimo",
        "🐘",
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
        "💣",
        "taglia XL",
        "taglia",
        m.count_where(PoopEntry.size == "boss"),
        "desc",
        fmt_int,
    ),
    AwardDef(
        "minimalista",
        "Minimalista",
        "🤏",
        "% S",
        "taglia",
        m.percent_where(PoopEntry.size == "piccola"),
        "desc",
        fmt_pct,
        rate_floor=True,
    ),
    AwardDef(
        "passaporto", "Passaporto d'Oro", "🛂", "stati", "viaggi", m.countries, "desc", fmt_int
    ),
    AwardDef("globetrotter", "Globetrotter", "🌍", "città", "viaggi", m.cities, "desc", fmt_int),
)

AWARDS: dict[str, AwardDef] = {award.code: award for award in _DEFS}
