# One image, one process: the static site, /api, the Telegram webhook, the outbox dispatcher and
# the scheduler (app.server with RUN_BOT_IN_PROCESS). Build context is the repo root.

FROM node:22-alpine AS web
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /src/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
# NEXT_PUBLIC_* are inlined into the bundle: public values only (bot username and numeric id).
ARG NEXT_PUBLIC_BOT_USERNAME
ARG NEXT_PUBLIC_BOT_ID
ENV NEXT_PUBLIC_BOT_USERNAME=$NEXT_PUBLIC_BOT_USERNAME \
    NEXT_PUBLIC_BOT_ID=$NEXT_PUBLIC_BOT_ID
COPY web/ ./
COPY contracts/ /src/contracts/
# Writes out/ and csp.generated.json (the per-page Content-Security-Policy the API serves).
RUN npm run build

FROM python:3.12-slim AS api
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1
WORKDIR /app/api
COPY api/pyproject.toml api/uv.lock ./
RUN uv sync --frozen --no-dev
COPY api/ ./
COPY --from=web /src/web/out /app/web/out
COPY --from=web /src/web/csp.generated.json /app/web/csp.generated.json
RUN useradd --system --no-create-home --uid 10001 app
USER app
ENV PATH="/app/api/.venv/bin:$PATH" \
    STATIC_DIR=/app/web/out \
    STATIC_CSP_FILE=/app/web/csp.generated.json \
    MAP_CACHE_DIR=/tmp/map-cache
EXPOSE 10000
# Exactly one worker: the bot's outbox dispatcher, the scheduler and the Oscar night's in-memory
# state (tickets, connections) live in it. Render sets PORT. FORWARDED_ALLOW_IPS defaults to every
# peer, which is only right behind Render's proxy. --ws-max-size caps a WebSocket message at 64 KiB.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.server:create_server --factory --host 0.0.0.0 --port \"${PORT:-10000}\" --workers 1 --ws-max-size 65536 --proxy-headers --forwarded-allow-ips \"${FORWARDED_ALLOW_IPS:-*}\""]
