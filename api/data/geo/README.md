# GeoNames cities1000

`cities1000.tsv.gz` is the offline city list behind the city and country of each logged session (Bollettino, Dove).
At runtime nothing is sent to any geocoding service: coordinates are matched against `geo_city` on our own server.

- **Source:** GeoNames, <https://download.geonames.org/export/dump/> (`cities1000.zip`, `alternateNamesV2.zip`)
- **Downloaded:** 2026-12-15 (`cities1000.zip` last modified 2026-12-15 02:47 GMT, `alternateNamesV2.zip` 2026-12-15 02:52 GMT)
- **Licence:** Creative Commons Attribution 4.0, <https://creativecommons.org/licenses/by/4.0/>. Credit: "(c) GeoNames" (shown in the Bollettino, Dove section)
- **Content:** 162498 places, 3.2 MB gzipped, sha256 `43961b24044219e6e2386b4ac9ccf9b9e2e08e28ec9870cf68f823149acc23a3`

Columns, tab separated, with a header line:

| column | notes |
| --- | --- |
| `geoname_id` | GeoNames id, primary key of `geo_city` |
| `name` | GeoNames `name` field |
| `name_it` | preferred Italian alternate name (language `it`, historic and colloquial names dropped); empty when there is none or it equals `name` |
| `country_code` | ISO 3166 alpha-2 |
| `lat`, `lng` | 5 decimals |
| `population` | 0 for seats of administrative divisions that GeoNames has no figure for |

The file keeps the rows of `cities1000.zip` except neighbourhoods and dead places (feature codes `PPLX` section of a populated
place, `PPLH` historical, `PPLQ` abandoned, `PPLW` destroyed, `PPLCH` historical capital): a point in London must read London,
not Lancaster Gate. It still has places under 1000 inhabitants (administrative seats), by design of that dataset.

The lookup (`app/services/places.py`) gives each place an urban radius of `0.004 * sqrt(population)` km, at most 20 km
(London ~12, Milano ~4.7, a 5000 people town ~0.3): a point inside that radius counts as distance 0, ties go to the most
populous place. So a point anywhere in central London reads London, while a point in a real town next to Milano reads that
town.

## Regenerate

Only a developer does this, when a newer dataset is wanted. It downloads about 215 MB and needs a few seconds of CPU.

```bash
cd api
uv run python -m scripts.build_geo_cities                    # downloads to a temp dir
uv run python -m scripts.build_geo_cities --workdir ~/geo    # keeps the zips for the next run
```

The output is deterministic for a given input (rows sorted by id, zeroed gzip mtime). Update the date and the sha256 above, then
load it into the database (an idempotent upsert, safe to repeat):

```bash
uv run --env-file ../.env python -m scripts.load_geo_cities
uv run --env-file ../.env python -m scripts.backfill_places      # entries logged before the load
```

The load also prunes the places the new file no longer lists, clearing the place of the entries that pointed at them so the
backfill resolves them again. After a change to the lookup rules, re-resolve every entry (places only, no stats or XP):

```bash
uv run --env-file ../.env python -m scripts.backfill_places --reresolve
```
