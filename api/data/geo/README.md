# GeoNames cities1000

`cities1000.tsv.gz` is the offline city list behind the city and country of each logged session (Bollettino, Dove).
At runtime nothing is sent to any geocoding service: coordinates are matched against `geo_city` on our own server.

- **Source:** GeoNames, <https://download.geonames.org/export/dump/> (`cities1000.zip`, `alternateNamesV2.zip`)
- **Downloaded:** 2026-12-15 (`cities1000.zip` last modified 2026-12-15 02:47 GMT, `alternateNamesV2.zip` 2026-12-15 02:52 GMT)
- **Licence:** Creative Commons Attribution 4.0, <https://creativecommons.org/licenses/by/4.0/>. Credit: "(c) GeoNames" (shown in the Bollettino, Dove section)
- **Content:** 172415 places, 3.4 MB gzipped, sha256 `e9dc0ed72df040eec5c2b6e0893b3bc276d627c82be1ad7337051f08c2659471`

Columns, tab separated, with a header line:

| column | notes |
| --- | --- |
| `geoname_id` | GeoNames id, primary key of `geo_city` |
| `name` | GeoNames `name` field |
| `name_it` | preferred Italian alternate name (language `it`, historic and colloquial names dropped); empty when there is none or it equals `name` |
| `country_code` | ISO 3166 alpha-2 |
| `lat`, `lng` | 5 decimals |
| `population` | 0 for seats of administrative divisions that GeoNames has no figure for |

The file keeps every row of `cities1000.zip`: it has places under 1000 inhabitants (administrative seats), by design of that dataset.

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
