from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

TABLES = (
    "app_user",
    "season",
    "achievement_def",
    "poop_entry",
    "user_achievement",
    "user_season_stats",
)


@dataclass(slots=True)
class Changes:
    inserted: int = 0
    updated: int = 0
    deleted: int = 0
    restored: int = 0

    @property
    def total(self) -> int:
        return self.inserted + self.updated + self.deleted + self.restored


@dataclass(slots=True)
class PortReport:
    """Aggregates only: safe to print, never carries personal data."""

    tables: dict[str, Changes] = field(default_factory=lambda: {t: Changes() for t in TABLES})
    skipped: Counter[str] = field(default_factory=Counter)
    home_coords_dropped: int = 0
    entries: dict[int, int] = field(default_factory=dict)
    unlocks: dict[int, dict[str, int]] = field(default_factory=dict)

    @property
    def total_changes(self) -> int:
        return sum(c.total for c in self.tables.values())

    def lines(self) -> list[str]:
        out = ["table               inserted  updated  deleted  restored"]
        for name, c in self.tables.items():
            out.append(f"{name:<18} {c.inserted:>9} {c.updated:>8} {c.deleted:>8} {c.restored:>9}")
        out.append(f"total changes: {self.total_changes}")
        skipped = ", ".join(f"{k}={v}" for k, v in sorted(self.skipped.items())) or "none"
        out.append(f"skipped: {skipped}")
        out.append(f"home coordinates dropped: {self.home_coords_dropped}")
        for year in sorted(self.entries.keys() | self.unlocks.keys()):
            u = self.unlocks.get(year, {})
            out.append(
                f"season {year}: legacy entries={self.entries.get(year, 0)} "
                f"unlocks legacy={u.get('legacy', 0)} engine={u.get('engine', 0)}"
            )
        return out
