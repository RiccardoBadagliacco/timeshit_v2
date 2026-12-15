import gzip
import zipfile
from pathlib import Path

import httpx

from scripts import build_geo_cities as build
from scripts.load_geo_cities import read_rows


def city_line(gid, name, country, lat, lng, population, feature="PPL"):
    fields = [str(gid), name, name, "", str(lat), str(lng), "P", feature, country]
    fields += ["", "", "", "", "", str(population), "", "", "Europe/Rome", "2024-01-01"]
    return "\t".join(fields)


def alt_line(alt_id, gid, lang, name, preferred="", short="", colloquial="", historic=""):
    return "\t".join(
        [str(alt_id), str(gid), lang, name, preferred, short, colloquial, historic, "", ""]
    )


def make_zip(path: Path, member: str, lines: list[str]) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(member, "\n".join(lines) + "\n")


def test_italian_name_prefers_preferred_then_full_and_skips_historic_and_colloquial():
    lines = [
        alt_line(1, 10, "it", "Mediolanum", historic="1"),
        alt_line(2, 10, "it", "Mila", colloquial="1"),
        alt_line(3, 10, "it", "Milano (breve)", short="1"),
        alt_line(4, 10, "it", "Milano"),
        alt_line(5, 10, "it", "Milano capitale", preferred="1"),
        alt_line(6, 10, "fr", "Milan", preferred="1"),
        alt_line(7, 11, "it", "Londra"),
        alt_line(8, 11, "it", "Londra Alt"),
        alt_line(9, 99, "it", "Not wanted"),
        alt_line(10, 12, "it", "Solo Breve", short="1"),
        alt_line(11, 13, "it", "Solo Storico", historic="1"),
        "garbage",
    ]
    got = build.italian_names(lines, {10, 11, 12, 13})
    assert got == {10: "Milano capitale", 11: "Londra", 12: "Solo Breve"}


def test_build_writes_a_deterministic_sorted_file_the_loader_can_read(tmp_path):
    make_zip(
        tmp_path / build.CITIES_ZIP,
        "cities1000.txt",
        [
            city_line(20, "Milan", "IT", 45.464271234, 9.189509, 1371498),
            city_line(10, "Como", "IT", 45.80819, 9.0832, 84808),
            city_line(30, "Nowhere", "", 1.0, 2.0, 5),
            city_line(40, "London", "GB", 51.50853, -0.12574, 8961989),
        ],
    )
    make_zip(
        tmp_path / build.ALTERNATE_ZIP,
        "alternateNamesV2.txt",
        [
            alt_line(1, 20, "it", "Milano", preferred="1"),
            alt_line(2, 10, "it", "Como"),
            alt_line(3, 40, "it", "Londra"),
        ],
    )
    out_a, out_b = tmp_path / "a" / "c.tsv.gz", tmp_path / "b" / "c.tsv.gz"
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))

    assert build.build(tmp_path, out_a, client) == 3
    build.build(tmp_path, out_b, client)

    assert out_a.read_bytes() == out_b.read_bytes()
    assert list(read_rows(out_a)) == [
        (10, "Como", None, "IT", 45.80819, 9.0832, 84808),
        (20, "Milan", "Milano", "IT", 45.46427, 9.18951, 1371498),
        (40, "London", "Londra", "GB", 51.50853, -0.12574, 8961989),
    ]
    with gzip.open(out_a, "rt", encoding="utf-8") as fh:
        assert fh.readline().rstrip("\n").split("\t") == list(build.HEADER)


def test_download_streams_to_disk_and_reports_last_modified(tmp_path):
    payload = b"x" * 3_000_000
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, content=payload, headers={"last-modified": "Tue, 15 Dec 2026"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    dest = tmp_path / "f.zip"

    assert build.download(client, f"{build.BASE_URL}/f.zip", dest) == "Tue, 15 Dec 2026"
    assert dest.read_bytes() == payload
    assert seen == ["https://download.geonames.org/export/dump/f.zip"]


def test_main_exits_2_without_leaking_when_the_download_fails(tmp_path, monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("secret detail")

    monkeypatch.setattr(build, "download", fail)

    assert build.main(["--workdir", str(tmp_path), "--out", str(tmp_path / "o.tsv.gz")]) == 2
    err = capsys.readouterr().err
    assert "download failed: ConnectError" in err and "secret detail" not in err



def test_neighbourhoods_and_abandoned_places_are_left_out(tmp_path):
    kept = {"PPL": 1, "PPLA": 2, "PPLC": 3, "PPLA2": 4}
    dropped = {"PPLX": 11, "PPLH": 12, "PPLQ": 13, "PPLW": 14, "PPLCH": 15}
    lines = [
        city_line(gid, code, "GB", 51.5, -0.1, 1000, feature=code)
        for code, gid in {**kept, **dropped}.items()
    ]
    make_zip(tmp_path / build.CITIES_ZIP, "cities1000.txt", lines)
    make_zip(tmp_path / build.ALTERNATE_ZIP, "alternateNamesV2.txt", [])
    out = tmp_path / "c.tsv.gz"
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))

    assert build.build(tmp_path, out, client) == len(kept)
    assert sorted(row[0] for row in read_rows(out)) == sorted(kept.values())
