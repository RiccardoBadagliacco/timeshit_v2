from __future__ import annotations

from sqlalchemy.exc import SQLAlchemyError


def describe_db_error(exc: SQLAlchemyError) -> str:
    """Class and schema object only: the driver message carries DETAIL with row values."""
    diag = getattr(getattr(exc, "orig", None), "diag", None)
    parts = [type(exc).__name__]
    for label, attr in (("table", "table_name"), ("constraint", "constraint_name")):
        name = getattr(diag, attr, None)
        if name:
            parts.append(f"{label}={name}")
    return " ".join(parts)
