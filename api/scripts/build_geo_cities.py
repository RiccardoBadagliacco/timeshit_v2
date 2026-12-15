"""Build `api/data/geo/cities1000.tsv.gz` from the GeoNames dumps (CC BY 4.0, (c) GeoNames).

    uv run python -m scripts.build_geo_cities [--out PATH] [--workdir DIR]

A developer tool, run once per dataset refresh: it is the only code that talks to GeoNames, and only
at build time. At runtime the app reads the committed file through `scripts.load_geo_cities`, so
user coordinates never leave the server.

`cities1000.zip` gives id, name, country, position and population. The Italian name comes from
`alternateNamesV2.zip` (about 800 MB unzipped), streamed line by line and filtered on the city ids.
GeoNames publishes alternate names per country, not per language, so the full file is the smallest
source that has every Italian exonym ("Londra", "Monaco di Baviera").

Neighbourhoods and defunct places are dropped (`EXCLUDED_FEATURE_CODES`): cities1000 has PPLX rows
such as "Lancaster Gate" (a district of London) that would otherwise win the nearest-place lookup
over the real town.
"""

from __future__ import annotations

import argparse
import gzip
import io
import sys
import tempfile
import zipfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import httpx

BASE_URL = "https://download.geonames.org/export/dump"
CITIES_ZIP = "cities1000.zip"
ALTERNATE_ZIP = "alternateNamesV2.zip"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "geo" / "cities1000.tsv.gz"
HEADER = ("geoname_id", "name", "name_it", "country_code", "lat", "lng", "population")
COORD_DECIMALS = 5
ITALIAN = "it"
# PPLX section of a populated place (a neighbourhood), PPLH historical, PPLQ abandoned,
# PPLW destroyed, PPLCH historical capital. The real towns (PPL, PPLA*, PPLC, PPLG, PPLL, PPLF,
# PPLR, PPLS) stay.
EXCLUDED_FEATURE_CODES = frozenset({"PPLX", "PPLH", "PPLQ", "PPLW", "PPLCH"})


@dataclass(frozen=True, slots=True)
class City:
    geoname_id: int
    name: str
    country_code: str
    lat: float
    lng: float
    population: int


def download(client: httpx.Client, url: str, dest: Path) -> str:
    """Stream `url` into `dest`; returns the server's Last-Modified (for the README)."""
    with client.stream("GET", url) as response:
        response.raise_for_status()
        with dest.open("wb") as fh:
            for chunk in response.iter_bytes(1 << 20):
                fh.write(chunk)
        return response.headers.get("last-modified", "unknown")


def _lines(zip_path: Path, member: str) -> Iterator[str]:
    with zipfile.ZipFile(zip_path) as zf, zf.open(member) as raw:
        yield from io.TextIOWrapper(raw, encoding="utf-8", newline="\n")


def read_cities(zip_path: Path) -> dict[int, City]:
    """geonames `geoname` table: id, name, ..., lat, lng, class, code, country, ..., population.

    Rows whose feature code (column 8) is in `EXCLUDED_FEATURE_CODES` are skipped.
    """
    cities: dict[int, City] = {}
    for line in _lines(zip_path, "cities1000.txt"):
        f = line.rstrip("\n").split("\t")
        if len(f) < 15 or len(f[8]) != 2 or f[7] in EXCLUDED_FEATURE_CODES:
            continue
        geoname_id = int(f[0])
        cities[geoname_id] = City(
            geoname_id=geoname_id,
            name=f[1].strip(),
            country_code=f[8].upper(),
            lat=float(f[4]),
            lng=float(f[5]),
            population=int(f[14] or 0),
        )
    return cities


def italian_names(lines: Iterable[str], wanted: set[int]) -> dict[int, str]:
    """Best Italian name per id from alternateNamesV2 rows.

    Columns: alternateNameId, geonameid, isolanguage, name, isPreferredName, isShortName,
    isColloquial, isHistoric, from, to. Colloquial and historic names are dropped; a preferred
    name beats a non-preferred one, a full name beats a short one, then the first row wins.
    """
    best: dict[int, tuple[tuple[bool, bool], str]] = {}
    for line in lines:
        f = line.rstrip("\n").split("\t")
        if len(f) < 8 or f[2] != ITALIAN:
            continue
        if f[6] == "1" or f[7] == "1":
            continue
        name = f[3].strip()
        if not name or not f[1].isdigit():
            continue
        geoname_id = int(f[1])
        if geoname_id not in wanted:
            continue
        rank = (f[4] == "1", f[5] != "1")
        if geoname_id not in best or rank > best[geoname_id][0]:
            best[geoname_id] = (rank, name)
    return {geoname_id: name for geoname_id, (_, name) in best.items()}


def rows(cities: dict[int, City], names_it: dict[int, str]) -> Iterator[tuple[str, ...]]:
    for geoname_id in sorted(cities):
        c = cities[geoname_id]
        name_it = names_it.get(geoname_id, "")
        yield (
            str(c.geoname_id),
            c.name,
            "" if name_it == c.name else name_it,
            c.country_code,
            f"{c.lat:.{COORD_DECIMALS}f}",
            f"{c.lng:.{COORD_DECIMALS}f}",
            str(c.population),
        )


def write_tsv(out: Path, table: Iterable[tuple[str, ...]]) -> int:
    """Gzipped with a zeroed mtime, so the same input always gives the same bytes."""
    out.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with out.open("wb") as fh:
        with gzip.GzipFile(filename="", mode="wb", fileobj=fh, mtime=0, compresslevel=9) as gz:
            text = io.TextIOWrapper(gz, encoding="utf-8", newline="\n")
            text.write("\t".join(HEADER) + "\n")
            for row in table:
                text.write("\t".join(row) + "\n")
                count += 1
            text.flush()
            text.detach()
    return count


def build(workdir: Path, out: Path, client: httpx.Client) -> int:
    for name in (CITIES_ZIP, ALTERNATE_ZIP):
        dest = workdir / name
        if dest.exists():
            print(f"{name}: reusing {dest}")
            continue
        print(f"{name}: downloading", flush=True)
        print(f"{name}: Last-Modified {download(client, f'{BASE_URL}/{name}', dest)}")
    cities = read_cities(workdir / CITIES_ZIP)
    names_it = italian_names(_lines(workdir / ALTERNATE_ZIP, "alternateNamesV2.txt"), set(cities))
    count = write_tsv(out, rows(cities, names_it))
    print(f"{count} cities, {len(names_it)} with an Italian name -> {out}")
    return count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the GeoNames cities1000 TSV for Timeshit.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--workdir",
        type=Path,
        help="keep the downloads here and reuse them on the next run (default: a temp dir)",
    )
    args = parser.parse_args(argv)
    timeout = httpx.Timeout(30.0, read=300.0)
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            if args.workdir is not None:
                args.workdir.mkdir(parents=True, exist_ok=True)
                build(args.workdir, args.out, client)
            else:
                with tempfile.TemporaryDirectory(prefix="geonames-") as tmp:
                    build(Path(tmp), args.out, client)
    except httpx.HTTPError as exc:
        print(f"download failed: {exc.__class__.__name__}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
