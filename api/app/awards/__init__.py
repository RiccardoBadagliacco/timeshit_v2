"""The "Wall of WC" awards: definitions in `registry`, per-season sets in `seasons`.

Figures are always computed from the database when asked; to change what a season awards,
read the docstring of `seasons`.
"""

from app.awards.seasons import DEFAULT_AWARDS, SEASON_AWARDS, SeasonAwards, awards_for
from app.awards.service import build_wall

__all__ = ["DEFAULT_AWARDS", "SEASON_AWARDS", "SeasonAwards", "awards_for", "build_wall"]
