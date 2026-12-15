import logging

from app.security.access_log import RedactTileCoordinates, install


def access_record(path: str) -> logging.LogRecord:
    return logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        1,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:5000", "GET", path, "1.1", 200),
        None,
    )


def test_tile_coordinates_never_reach_the_access_log():
    for path in ("/maps/tiles/14/8712/5861.pbf", "/api/maps/tiles/14/8712/5861.pbf"):
        record = access_record(path)
        assert RedactTileCoordinates().filter(record)
        message = record.getMessage()
        assert "8712" not in message and "5861" not in message
        assert "/maps/tiles/" in message


def test_other_paths_are_logged_unchanged():
    record = access_record("/health")
    RedactTileCoordinates().filter(record)
    assert "/health" in record.getMessage()


def test_install_is_idempotent():
    install()
    install()
    filters = [
        f
        for f in logging.getLogger("uvicorn.access").filters
        if isinstance(f, RedactTileCoordinates)
    ]
    assert len(filters) == 1
