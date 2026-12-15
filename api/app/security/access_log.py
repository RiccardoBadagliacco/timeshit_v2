import logging

_TILE_PREFIXES = ("/maps/tiles/", "/api/maps/tiles/")


class RedactTileCoordinates(logging.Filter):
    """uvicorn's access log would otherwise record z/x/y, i.e. the area a member was looking at."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) >= 3 and isinstance(args[2], str):
            path = args[2]
            for prefix in _TILE_PREFIXES:
                if path.startswith(prefix):
                    record.args = (*args[:2], prefix + "…", *args[3:])
                    break
        return True


def install() -> None:
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, RedactTileCoordinates) for f in access.filters):
        access.addFilter(RedactTileCoordinates())
