# Timeshit API

FastAPI + SQLAlchemy 2 + Alembic. Comandi di sviluppo (test, lint, migrazioni): vedi il [README](../README.md) nella root.

## Bot Telegram

Il bot (`app/bot/`) fa due cose:

- **Chat privata**: `/start` e `/app` aprono la Mini App, `/login` manda il link per entrare dal browser
  (single-use, scade in 5 minuti, al massimo 3 ogni 10 minuti), qualsiasi altra cosa riceve un aiuto.
  Chi non e' nel gruppo non riceve token ne' bottoni. Nei gruppi il bot non risponde mai.
- **Gruppo**: pubblica gli eventi dell'outbox (`entry_created`, `achievement_unlocked`) e cancella l'annuncio
  quando l'entry viene eliminata (`entry_deleted`). Un messaggio che non parte viene ritentato con backoff,
  dopo `BOT_OUTBOX_MAX_ATTEMPTS` tentativi la riga resta in `outbox` con `failed_at` valorizzato (mai cancellata).

### Prova in locale (polling, bot `@timeshit_dev_bot`)

1. Il token del bot di sviluppo va solo in `.env` (mai nel repo): `TELEGRAM_BOT_TOKEN=...`.
2. Crea un gruppo di test, aggiungi `@timeshit_dev_bot` **come amministratore** (`getChatMember` funziona per gli
   altri utenti solo cosi') e metti il suo id (negativo) in `TELEGRAM_GROUP_CHAT_ID`.
3. `WEBAPP_ORIGIN` deve essere un URL https raggiungibile da Telegram (es. un tunnel verso `localhost:3000`):
   Telegram rifiuta `http://localhost` nei bottoni della Mini App e dei link.
4. Con Postgres acceso e migrazioni applicate:

```bash
cd api
uv run --env-file ../.env python -m app.bot            # ENV=dev: polling + dispatcher dell'outbox
uv run --env-file ../.env uvicorn app.main:app --reload   # l'API, in un altro terminale
```

Variabili lette dal bot: `ENV`, `DATABASE_URL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_GROUP_CHAT_ID`, `WEBAPP_ORIGIN`,
`TELEGRAM_WEBHOOK_SECRET`, `TELEGRAM_WEBHOOK_URL`, `BOT_OUTBOX_MAX_ATTEMPTS`, `BOT_OUTBOX_BATCH_SIZE`,
`BOT_OUTBOX_POLL_INTERVAL_S` (default in `.env.example`).

### Modalita'

| Comando | Cosa fa |
| --- | --- |
| `python -m app.bot` | `polling` se `ENV=dev`, altrimenti `webhook` |
| `python -m app.bot polling` | long polling (cancella un webhook rimasto) + dispatcher |
| `python -m app.bot webhook` | registra il webhook (`setWebhook`) + dispatcher; gli update arrivano all'API |
| `python -m app.bot dispatch` | solo il dispatcher dell'outbox |

In produzione l'API monta `POST /telegram/webhook` solo se `TELEGRAM_WEBHOOK_SECRET` e' impostato; Telegram lo
rimanda nell'header `X-Telegram-Bot-Api-Secret-Token`. Il dispatcher e' sicuro con piu' processi in parallelo
(`FOR UPDATE SKIP LOCKED`).

Per rimettere in coda una riga fallita: `UPDATE outbox SET failed_at = NULL, attempts = 0 WHERE id = ...;`
