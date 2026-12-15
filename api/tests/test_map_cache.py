import os
import time

import pytest

from app.services.map_cache import DiskCache
from app.services.map_proxy import accepts_gzip, glyph_range_ok, tile_in_pyramid

NOW = time.time()


def cache_at(tmp_path, *, ttl_s=100, max_bytes=1000, now=NOW) -> DiskCache:
    return DiskCache(tmp_path, ttl_s=ttl_s, max_bytes=max_bytes, clock=lambda: now)


def age(tmp_path, key: str, mtime: float, atime: float | None = None) -> None:
    os.utime(tmp_path / key, (mtime if atime is None else atime, mtime))


def test_a_written_entry_is_read_back_fresh(tmp_path):
    cache = cache_at(tmp_path)
    cache.write("tiles/3/4/2.pbf", b"abc")
    age(tmp_path, "tiles/3/4/2.pbf", NOW - 10)

    hit = cache.read("tiles/3/4/2.pbf")
    assert hit is not None
    assert (hit.body, hit.fresh) == (b"abc", True)
    assert cache.read("tiles/3/4/3.pbf") is None


def test_an_entry_older_than_the_ttl_is_stale_but_still_readable(tmp_path):
    cache = cache_at(tmp_path)
    cache.write("tiles/3/4/2.pbf", b"abc")
    age(tmp_path, "tiles/3/4/2.pbf", NOW - 101)

    hit = cache.read("tiles/3/4/2.pbf")
    assert hit is not None
    assert hit.fresh is False


def test_a_hit_refreshes_the_access_time_but_not_the_ttl_clock(tmp_path):
    cache = cache_at(tmp_path)
    cache.write("a.pbf", b"x")
    age(tmp_path, "a.pbf", NOW - 50, atime=NOW - 7200)

    cache.read("a.pbf")

    stat = (tmp_path / "a.pbf").stat()
    assert stat.st_atime == pytest.approx(NOW, abs=1)
    assert stat.st_mtime == pytest.approx(NOW - 50, abs=1)


def test_writes_leave_no_temporary_files(tmp_path):
    cache = cache_at(tmp_path)
    for index in range(5):
        cache.write(f"tiles/3/{index}/2.pbf", b"abc")
    cache.write("tiles/3/0/2.pbf", b"replaced")

    names = [name for _, _, files in os.walk(tmp_path) for name in files]
    assert len(names) == 5
    assert not [name for name in names if name.endswith(".tmp")]
    assert cache.read("tiles/3/0/2.pbf").body == b"replaced"


@pytest.mark.parametrize("key", ["../escape", "tiles/../../escape", "/abs", "", "a\0b"])
def test_a_key_can_not_leave_the_cache_directory(tmp_path, key):
    cache = cache_at(tmp_path)
    with pytest.raises(ValueError):
        cache.write(key, b"x")
    with pytest.raises(ValueError):
        cache.read(key)


def test_over_the_cap_the_least_recently_used_go_first(tmp_path):
    cache = cache_at(tmp_path, max_bytes=1000)
    for index in range(4):
        cache.write(f"k{index}.pbf", b"x" * 200)
        age(tmp_path, f"k{index}.pbf", NOW - 10, atime=NOW - 100 + index)
    age(tmp_path, "k0.pbf", NOW - 10, atime=NOW - 5)

    cache.write("k4.pbf", b"x" * 200)
    assert cache.read("k4.pbf") is not None
    cache.write("k5.pbf", b"x" * 200)

    left = {name for name in os.listdir(tmp_path)}
    assert "k0.pbf" in left
    assert "k1.pbf" not in left
    assert sum((tmp_path / name).stat().st_size for name in left) <= 1000


def test_under_the_cap_an_expired_entry_stays_as_the_outage_fallback(tmp_path):
    cache = cache_at(tmp_path)
    cache.write("old.pbf", b"x")
    cache.write("new.pbf", b"x")
    age(tmp_path, "old.pbf", NOW - 10_000)
    orphan = tmp_path / ".deadbeef.tmp"
    orphan.write_bytes(b"half")
    os.utime(orphan, (NOW - 7200, NOW - 7200))

    cache.prune()

    assert sorted(os.listdir(tmp_path)) == ["new.pbf", "old.pbf"]
    hit = cache.read("old.pbf")
    assert hit is not None
    assert hit.fresh is False


def test_over_the_cap_expired_entries_go_before_live_ones(tmp_path):
    for index in range(5):
        (tmp_path / f"k{index}.pbf").write_bytes(b"x" * 200)
        age(tmp_path, f"k{index}.pbf", NOW - 10, atime=NOW - 1000 + index)
    age(tmp_path, "k3.pbf", NOW - 500, atime=NOW - 1)
    age(tmp_path, "k4.pbf", NOW - 900, atime=NOW - 1)
    cache = cache_at(tmp_path, max_bytes=900)

    cache.prune()
    assert sorted(os.listdir(tmp_path)) == ["k0.pbf", "k1.pbf", "k2.pbf"]

    cache.write("k5.pbf", b"x" * 200)
    cache.write("k6.pbf", b"x" * 200)
    cache.write("k7.pbf", b"x" * 200)
    assert sum(p.stat().st_size for p in tmp_path.iterdir()) <= 900
    assert "k0.pbf" not in os.listdir(tmp_path)


def test_an_unwritable_cache_degrades_to_no_cache(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_bytes(b"x")
    cache = cache_at(blocker / "nested")

    cache.write("tiles/3/4/2.pbf", b"abc")

    assert cache.read("tiles/3/4/2.pbf") is None


@pytest.mark.parametrize(
    ("z", "x", "y", "ok"),
    [
        (0, 0, 0, True),
        (0, 1, 0, False),
        (14, 16383, 16383, True),
        (14, 16384, 0, False),
        (15, 0, 0, False),
        (3, 0, -1, False),
    ],
)
def test_tile_pyramid(z, x, y, ok):
    assert tile_in_pyramid(z, x, y) is ok


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        ("0-255", True),
        ("256-511", True),
        ("65280-65535", True),
        ("1-256", False),
        ("0-256", False),
        ("65536-65791", False),
        ("a-b", False),
        ("-0-255", False),
        ("0-", False),
        ("\u0660-\u0662\u0665\u0665", False),
        ("\uff10-\uff12\uff15\uff15", False),
        ("0-255\n", False),
    ],
)
def test_glyph_ranges(value, ok):
    assert glyph_range_ok(value) is ok


@pytest.mark.parametrize(
    ("header", "ok"),
    [
        (None, False),
        ("", False),
        ("identity", False),
        ("gzip", True),
        ("gzip, deflate, br", True),
        ("deflate, GZip", True),
        ("*", True),
        ("gzip;q=0", False),
        ("gzip;q=0.0, deflate", False),
        ("gzip;q=0.5", True),
        ("gzip;q=oops", False),
    ],
)
def test_gzip_negotiation(header, ok):
    assert accepts_gzip(header) is ok
