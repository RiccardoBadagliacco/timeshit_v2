"""Group announcements. Every user-provided string goes through esc(); nothing else is rendered."""

import html
import unicodedata
from collections.abc import Mapping
from typing import Any

from app.gamification.config import Category, SeasonConfig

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
