"""Display formats of the Wall of WC: Italian decimal comma, integers without separators."""

from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal

Format = Callable[[float], str]


def _half_up(value: float, digits: int) -> Decimal:
    return Decimal(repr(value)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)


def _comma(value: float, digits: int) -> str:
    return f"{_half_up(value, digits):f}".replace(".", ",")


def fmt_int(value: float) -> str:
    return _comma(value, 0)


def fmt_kg(value: float) -> str:
    return f"{_comma(value, 1)} kg"


def fmt_pct(value: float) -> str:
    return f"{_comma(value, 0)}%"


def fmt_hours(value: float) -> str:
    return f"±{_comma(value, 1)}h"
