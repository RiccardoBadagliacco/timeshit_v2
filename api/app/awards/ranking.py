"""Podiums and the MVP, as pure functions over already computed metric values."""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from app.awards.metrics import MetricValue
from app.awards.registry import Direction

PODIUM_PLACES = 3


@dataclass(frozen=True, slots=True)
class Place:
    """Everyone who shares `rank`, by user id: ties are not broken."""

    rank: int
    entries: tuple[tuple[int, MetricValue], ...]


@dataclass(frozen=True, slots=True)
class Mvp:
    user_id: int
    golds: int
    podiums: int


def rank_podium(
    values: Mapping[int, MetricValue],
    *,
    direction: Direction,
    logs: Mapping[int, int],
    min_logs: int,
) -> list[Place]:
    """Dense ranking, so a tie for first is followed by rank 2, and only the first three groups.

    `logs` holds the live entries of every player of the season: whoever is not in it, or has
    fewer than `min_logs` there, is out. A 0 in a "most" award is not a placement.
    """
    eligible = {
        user_id: v
        for user_id, v in values.items()
        if logs.get(user_id, 0) >= max(min_logs, 1) and (direction == "asc" or v.value > 0)
    }
    ordered = sorted({v.value for v in eligible.values()}, reverse=direction == "desc")
    return [
        Place(rank, tuple((u, v) for u, v in sorted(eligible.items()) if v.value == value))
        for rank, value in enumerate(ordered[:PODIUM_PLACES], start=1)
    ]


def pick_mvp(podiums: Iterable[list[Place]], logs: Mapping[int, int]) -> Mvp | None:
    """Most firsts, then most podium places, then most logs; a last tie goes to the lowest id."""
    golds: Counter[int] = Counter()
    placed: Counter[int] = Counter()
    for podium in podiums:
        for place in podium:
            for user_id, _ in place.entries:
                placed[user_id] += 1
                if place.rank == 1:
                    golds[user_id] += 1
    if not placed:
        return None
    best = min(placed, key=lambda u: (-golds[u], -placed[u], -logs.get(u, 0), u))
    return Mvp(best, golds[best], placed[best])
