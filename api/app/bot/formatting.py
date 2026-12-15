"""Group announcements. Every user-provided string goes through esc(); nothing else is rendered."""

import datetime as dt
import html
import unicodedata
from collections.abc import Mapping
from typing import Any

from app.gamification.config import Category, SeasonConfig
from app.services.reminder_rules import WATER_HOURS

NAME_MAX = 64
NOTE_MAX = 280
LABEL_MAX = 32

# Bidi controls and zero-width characters reorder or hide text in other people's clients.
# U+200D (ZWJ) stays: composed emoji need it and it cannot reorder text.
_INVISIBLE = frozenset(
    chr(c)
    for c in (
        0x200B,
        0x200C,
        0x200E,
        0x200F,
        *range(0x202A, 0x202F),
        *range(0x2066, 0x206A),
        0xFEFF,
    )
)

SECRET_TROPHY = "un trofeo segreto 🤫"
UNKNOWN_NAME = "Qualcuno"


def clean(value: object, limit: int) -> str:
    text = value if isinstance(value, str) else str(value)
    kept = [
        " " if unicodedata.category(ch) in ("Cc", "Zl", "Zp") else ch
        for ch in text
        if ch not in _INVISIBLE
    ]
    flat = " ".join("".join(kept).split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def esc(value: object, limit: int = NOTE_MAX) -> str:
    # Quotes only matter inside attributes, and Telegram's HTML subset has no entity for '.
    return html.escape(clean(value, limit), quote=False)


def display_name(first_name: str | None, username: str | None) -> str:
    if first_name and clean(first_name, NAME_MAX):
        return first_name
    if username and clean(username, NAME_MAX):
        return f"@{username}"
    return UNKNOWN_NAME


def _label(table: Mapping[str, Category] | None, code: object) -> str:
    category = table.get(code) if table is not None and isinstance(code, str) else None
    if category is None:
        return esc(code, LABEL_MAX)
    return f"{esc(category.emoji, LABEL_MAX)} {esc(category.label, LABEL_MAX)}"


def entry_created_text(
    payload: Mapping[str, Any], *, name: str, note: str | None, cfg: SeasonConfig | None
) -> str:
    """Whitelist of fields: the payload may carry anything, only these are ever read."""
    parts = " · ".join(
        (
            _label(cfg.consistency if cfg else None, payload.get("consistency")),
            _label(cfg.size if cfg else None, payload.get("size")),
            _label(cfg.location if cfg else None, payload.get("location")),
        )
    )
    text = f"💩 <b>{esc(name, NAME_MAX)}</b> ha appena flushato: {parts}"
    if note and clean(note, NOTE_MAX):
        text += f' — "{esc(note)}"'
    xp = payload.get("xp")
    if isinstance(xp, int) and not isinstance(xp, bool) and xp > 0:
        text += f" (+{xp} XP)"
    return text


def achievement_text(*, name: str, title: object, emoji: object, secret: bool) -> str:
    who = f"<b>{esc(name, NAME_MAX)}</b>"
    if secret:
        return f"🏆 {who} ha sbloccato {SECRET_TROPHY}"
    return f"🏆 {who} ha sbloccato {esc(emoji, LABEL_MAX)} {esc(title, NOTE_MAX)}"


GOLDEN_HOUR_TEXT = (
    "Sono le 10 e oggi ancora niente. L'ora d'oro è passata: quando arriva, mettila a verbale."
)

_MONTHS = ("gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic")


def _decimal(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".").replace(".", ",")


def kg(grams: int) -> str:
    return _decimal(grams / 1000)


def _team(name: object) -> str:
    label = clean(name, NAME_MAX)
    return esc(label if label.lower().startswith("squadra ") else f"Squadra {label}", NAME_MAX + 8)


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


WATER_LINES = {
    9: ("Si parte: un bicchiere prima di tutto.", "Il primo sorso della giornata, campione."),
    11: (
        "Un bicchiere adesso, il trono ringrazia.",
        "Idratazione = produzione. Fai il pieno, campione.",
    ),
    13: ("Pranzo? Prima un bicchiere.", "La digestione inizia dal rubinetto."),
    15: ("Calo del pomeriggio: acqua, non caffè.", "Un bicchiere e torni in forma."),
    17: ("Ultimo sprint: un bicchiere.", "Il secchio comune conta su di te."),
    19: (
        "Aperitivo? Intanto un bicchiere d'acqua.",
        "Prima l'acqua, poi tutto il resto.",
    ),
    21: ("L'ultimo della giornata.", "Domani il trono ti aspetta. Buonanotte, campione."),
}
WATER_FALLBACK_HOUR = 11
WATER_DAY_LITRES = 2


def water_text(hour: int) -> str:
    """The nudge of the slot at `hour` (Rome), with the day's step toward 2 L.

    The step comes from the slot alone, not from anything the user drank. An hour with no slot
    reads like the 11:00 one and shows no step.
    """
    line, tail = WATER_LINES.get(hour) or WATER_LINES[WATER_FALLBACK_HOUR]
    header = f"💧 <b>ORA DELL'ACQUA</b> · {hour:02d}:00"
    quote = f"<blockquote><i>{line}</i></blockquote>"
    if hour not in WATER_HOURS:
        return f"{header}\n\n{quote}\n{tail}"
    total = len(WATER_HOURS)
    step = WATER_HOURS.index(hour) + 1
    litres = f"{WATER_DAY_LITRES * step / total:.1f}".replace(".", ",")
    bar = "▰" * step + "▱" * (total - step)
    progress = f"<code>{bar}</code>  <b>{step}/{total}</b> · {litres} L su {WATER_DAY_LITRES} L"
    return f"{header}\n\n{quote}\n{progress}\n{tail}"


def overtake_text(*, name: str, rank: int, gap_g: int) -> str:
    return f"<b>{esc(name, NAME_MAX)}</b> ti ha appena superato: ora sei {rank}° a {kg(gap_g)} kg."


def overtake_close_text(*, name: str, gap_g: int) -> str:
    return f"<b>{esc(name, NAME_MAX)}</b> è a {kg(gap_g)} kg da te. Occhio al sorpasso."


def week_range(start: dt.date, end: dt.date) -> str:
    if (start.year, start.month) == (end.year, end.month):
        return f"{start.day}–{end.day} {_MONTHS[end.month - 1]}"
    return f"{start.day} {_MONTHS[start.month - 1]} – {end.day} {_MONTHS[end.month - 1]}"


def sunday_bulletin_text(
    *,
    week_from: dt.date,
    week_to: dt.date,
    entries: int,
    active_days: int,
    score: int | None,
    peak_hour: int | None,
    challenge: Mapping[str, Any] | None,
) -> str:
    text = (
        f"Bollettino della settimana {week_range(week_from, week_to)}: "
        f"{_count(entries, 'seduta', 'sedute')} in {_count(active_days, 'giorno', 'giorni')} su 7, "
        + (f"regolarità {score}/100" if score is not None else "regolarità: ancora presto")
    )
    if peak_hour is not None:
        text += f", picco alle {peak_hour}:00"
    text += "."
    if challenge is not None:
        lead, trail = challenge.get("lead"), challenge.get("trail")
        if isinstance(lead, int) and isinstance(trail, int):
            team = challenge.get("team")
            who = _team(team) if isinstance(team, str) and clean(team, NAME_MAX) else "pari"
            text += f" Sfida: {who} {lead}–{trail}."
    return text


def challenge_started_text(*, team_a: object, team_b: object) -> str:
    return (
        f"Nuova sfida: {_team(team_a)} contro {_team(team_b)}. "
        "Vince chi registra più log fuori dalla propria fascia oraria. Finisce domenica."
    )


def challenge_closed_text(
    *, winner: object, team_a: object, team_b: object, score_a: object, score_b: object
) -> str | None:
    """None when the payload cannot be told apart from garbage: nothing is announced."""
    if not (
        isinstance(score_a, int)
        and isinstance(score_b, int)
        and not isinstance(score_a, bool)
        and not isinstance(score_b, bool)
    ):
        return None
    if winner == "draw":
        return f"Sfida chiusa: pareggio {score_a} a {score_b}."
    if winner == "a":
        return f"Sfida chiusa: vince {_team(team_a)} {score_a} a {score_b}."
    if winner == "b":
        return f"Sfida chiusa: vince {_team(team_b)} {score_b} a {score_a}."
    return None
