import pytest

from app.gamification.engine import compute_xp
from app.gamification.legacy import (
    LEGACY_CONSISTENCY,
    LEGACY_LOCATION,
    LEGACY_SIZE,
    map_legacy_entry,
    sanitize_legacy_coords,
)


@pytest.mark.parametrize(
    ("legacy", "expected"),
    [
        ("soft", ("normale", None)),
        ("normal", ("normale", None)),
        ("morbida", ("morbida", None)),
        ("hard", ("dura", None)),
        ("liq", ("liquida", None)),
        ("pellets", ("dura", "palline")),
    ],
)
def test_consistency_mapping(legacy, expected):
    cons, _, shape, _ = map_legacy_entry(legacy, None, None)
    assert (cons, shape) == expected


@pytest.mark.parametrize(
    ("legacy", "expected"),
    [("S", "piccola"), ("M", "media"), ("L", "grande"), ("XL", "boss")],
)
def test_size_mapping(legacy, expected):
    assert map_legacy_entry(None, legacy, None)[1] == expected


@pytest.mark.parametrize(
    ("legacy", "expected"),
    [
        ("home", "casa"),
        ("work", "lavoro"),
        ("wild", "natura"),
        ("public", "pubblico"),
        ("travel", "viaggio"),
        ("friend", "ospite"),
    ],
)
def test_location_mapping(legacy, expected):
    assert map_legacy_entry(None, None, legacy)[3] == expected


def test_full_entry():
    assert map_legacy_entry("pellets", "XL", "wild") == ("dura", "boss", "palline", "natura")


def test_none_passthrough():
    assert map_legacy_entry(None, "", None) == (None, None, None, None)


@pytest.mark.parametrize(
    "args", [("weird", "M", "home"), ("hard", "XXL", "home"), ("hard", "M", "moon")]
)
def test_unknown_raises(args):
    with pytest.raises(ValueError):
        map_legacy_entry(*args)


def test_mapped_codes_exist_in_config(cfg26):
    for cons, shape in LEGACY_CONSISTENCY.values():
        assert cons in cfg26.consistency
        assert shape is None or shape in cfg26.shape
    assert set(LEGACY_SIZE.values()) == set(cfg26.size)
    assert set(LEGACY_LOCATION.values()) == set(cfg26.location)


def _legacy_xp(cons, size, loc):
    table = {
        "consistency": {"hard": 15, "normal": 20, "liq": 10, "pellets": 12, "morbida": 18},
        "size": {"S": 10, "M": 20, "L": 30, "XL": 50},
        "location": {"home": 5, "work": 15, "wild": 25, "public": 20, "travel": 30, "friend": 15},
    }
    return (
        10
        + table["consistency"].get(cons or "", 0)
        + table["size"].get(size or "", 0)
        + table["location"].get(loc or "", 0)
    )


@pytest.mark.parametrize("cons", ["hard", "normal", "liq", "morbida"])
@pytest.mark.parametrize("size", ["S", "M", "L", "XL"])
@pytest.mark.parametrize("loc", ["home", "work", "wild", "public", "travel", "friend"])
def test_xp_identical_to_legacy(cfg26, cons, size, loc):
    c, s, shape, lo = map_legacy_entry(cons, size, loc)
    assert compute_xp(cfg26, c, s, lo, shape) == _legacy_xp(cons, size, loc)


def test_pellets_xp_differs_only_by_documented_delta(cfg26):
    c, s, shape, lo = map_legacy_entry("pellets", "M", "home")
    delta = cfg26.consistency["dura"].xp - cfg26.legacy.pellets_consistency_xp
    assert compute_xp(cfg26, c, s, lo, shape) == _legacy_xp("pellets", "M", "home") + delta


def test_home_coords_never_imported():
    assert sanitize_legacy_coords("casa", 45.46, 9.19, 12) == (None, None, None)
    assert sanitize_legacy_coords("casa", None, None, None) == (None, None, None)
    assert sanitize_legacy_coords("home", 45.46, 9.19, 12) == (None, None, None)


@pytest.mark.parametrize("location", ["lavoro", "natura", "pubblico", "viaggio", "ospite", None])
def test_non_home_coords_kept(location):
    assert sanitize_legacy_coords(location, 45.46, 9.19, 12) == (45.46, 9.19, 12)


def test_sanitize_applies_to_mapped_home():
    location = map_legacy_entry(None, None, "home")[3]
    assert sanitize_legacy_coords(location, 45.46, 9.19, 12) == (None, None, None)
