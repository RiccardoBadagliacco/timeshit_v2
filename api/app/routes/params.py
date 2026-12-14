from typing import Annotated

from fastapi import Query

# One definition for every endpoint that takes ?season=, so the accepted range cannot drift.
SeasonParam = Annotated[int | None, Query(ge=2000, le=2100)]
