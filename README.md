# PoopLog v3

Rewrite: FastAPI api, Next.js web, aiogram bot. Piano in ../.orchestra/PLAN.md

## Dev

```bash
cp .env.example .env          # poi imposta POSTGRES_PASSWORD e allinea DATABASE_URL
docker compose up -d db       # Postgres 16 su 127.0.0.1:5432

cd api
uv sync                       # installa dipendenze (Python 3.12)
uv run --env-file ../.env uvicorn app.main:app --reload   # .env sta nella root v3 (ENV=dev esplicito)
uv run alembic upgrade head   # applica migrazioni
uv run pytest -q              # test (avvia un container Postgres via testcontainers, serve Docker)
uv run ruff check .           # lint
```

## Layout

- `api/` FastAPI + SQLAlchemy 2 + Alembic (uv)
- `web/` Next.js (placeholder)
- `bot/` puntatore: il bot aiogram sta in `api/app/bot/`

## Contratto API
- `cd api && uv run python -m scripts.export_openapi` rigenera `contracts/openapi.json`
- `npx --yes openapi-typescript@7.13.0 contracts/openapi.json -o contracts/schema.d.ts` rigenera i tipi TS
- La CI (`.github/workflows/ci.yml`) fallisce se uno dei due non è aggiornato.
