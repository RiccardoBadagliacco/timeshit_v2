# Timeshit API

FastAPI + SQLAlchemy 2 + Alembic. Comandi di sviluppo (test, lint, migrazioni): vedi il [README](../README.md) nella root.

## Mappa (proxy dei tile)

`GET /maps/style.json`, `/maps/tiles/{z}/{x}/{y}.pbf` e `/maps/fonts/{fontstack}/{range}.pbf` servono la mappa della Mini App: l'API scarica da OpenFreeMap
(dati OSM, nessuna chiave), mette in cache e rigira, cosi' il telefono parla solo con la nostra origine e nessun terzo vede IP o zone guardate.
Solo membri (stessa sessione degli altri GET), limite per utente (`MAP_RATE_PER_MIN`), z 0-14, font da allowlist (`Noto Sans Regular|Bold|Italic`),
nessun header/cookie/query del client verso monte (solo `User-Agent: Timeshit-tileproxy/1.0`). Errori di monte: 502 generico `map_unavailable`.
Fuori dallo schema OpenAPI (si legge con `fetch`, non col client tipizzato). Lo stile (`app/services/map_style.py`) punta all'origine pubblica
`WEBAPP_ORIGIN` + `MAP_PUBLIC_PREFIX` (default `/api`, Caddy lo toglie prima dell'API); in dev senza `WEBAPP_ORIGIN` vale `http://localhost:3000`.

Cache su disco (`MAP_CACHE_DIR`, default `var/map-cache`, creata alla prima scrittura): chiave = path validato, scrittura atomica (file temporaneo + `rename`),
TTL `MAP_CACHE_TTL_S` (7 giorni; scaduta ma con monte in errore si serve la copia vecchia), tetto `MAP_CACHE_MAX_MB`: sopra il tetto si buttano gli scaduti e poi i meno usati
(per atime) fino all'80%. Il gzip di monte e' passato com'e' (`Content-Encoding: gzip` se il client lo accetta, altrimenti decompresso). L'URL dei tile contiene la data del build:
si legge dal TileJSON (`/planet`, in memoria 1 ora) e deve restare sull'host di OpenFreeMap. Niente sprite: lo stile non usa icone.

## Wall of WC (solo admin)

`GET /wall?season=YYYY` serve i premi della stagione (podi, MVP, totali), calcolati dal database a ogni richiesta: nel codice vivono solo le definizioni
(`app/awards/registry.py`) e l'elenco per stagione (`app/awards/seasons.py`, li' si aggiunge, toglie o rinomina un premio). Stesso login degli altri GET, ma solo
gli id Telegram in `ADMIN_TELEGRAM_IDS` (lista separata da virgole, default vuota, mai loggata) lo vedono: per chiunque altro e' un 404 identico a una rotta
inesistente. `GET /me` espone `is_admin`. Stagione senza set di premi o inesistente: 404.

## La Notte dei Premi (Oscar)

Tre pagine statiche (`/oscar/cam/`, `/oscar/regia/`, `/oscar/tv/`, senza CTA nell'app) parlano con un relay WebSocket in memoria (`app/oscar/`):
`cam` = telefono di un membro (solo video), `regia` e `tv` = admin (`ADMIN_TELEGRAM_IDS`). Il relay passa solo gli SDP/ICE tra una `cam` e una `tv` (WebRTC peer to peer).

- **Ticket**: `POST /oscar/ticket {"role": "cam"|"regia"|"tv"}` (stesso login e stesso rate limit delle altre scritture, CSRF col cookie) risponde
  `{ticket, expires_in_s: 30}`. `regia`/`tv` per un non admin e' il solito 404. Il ticket e' monouso, 30 s, legato a utente e ruolo, tenuto in memoria
  (solo l'hash), al massimo 5 per utente e 1000 in tutto (`429` oltre), mai nei log ne' in un URL.
- **Socket**: `/api/oscar/ws` (`/oscar/ws` sull'API). Il primo messaggio entro 5 s e' `{"type":"hello","ticket":...}`, altrimenti chiusura **4401** (stessa risposta per
  ticket scaduto, gia' usato o inventato). L'`Origin` deve essere `WEBAPP_ORIGIN` (in dev anche `http://localhost:3000`), altrimenti l'handshake e' rifiutato (403).
  Il ruolo viene dal ticket, mai da un messaggio. Chiusure: **4409** la stessa persona ha aperto una seconda `cam` (la piu' recente vince, il client non deve riconnettersi),
  **4429** troppe connessioni (30 cam, 3 tv, 5 regie), flood (200 messaggi di burst, 50/s) o client troppo lento, **1009** messaggio oltre 64 KiB
  (`--ws-max-size 65536` nel Dockerfile). Messaggi malformati o non permessi al ruolo vengono ignorati.
- **Premio in scena**: la regia manda `{"type":"present","season":2026,"award":"trono_oro"}` (i codici sono quelli di `GET /wall`); il server calcola
  solo quel premio con lo stesso codice del Wall (`awards.service.rank_award`, in un thread, con una sessione DB sua che chiude subito), mescola i candidati una volta
  e manda lo `State` a regia e tv. Fino a `reveal` la tv riceve `rank`, `display` e `winner` a `null`/`false`: sul suo canale non c'e' niente da spoilerare.
  Poi due comandi separati: `open` apre la busta (scena `envelope`, lettera coperta con il solo nome del premio) e `reveal` la gira (scena `winner`).
  Ex aequo: tutti i primi a pari merito vincono. Se arriva un altro comando mentre `present` calcola, vince il comando piu' recente.
- **Un solo processo**: stato e ticket sono in memoria, quindi `--workers 1` (gia' cosi'). Un riavvio riporta tutto a `idle`.
- **Codice**: `hub.py` e' la macchina a stati pura e sincrona (chi e' connesso, scena, cosa va a chi; ogni connessione ha una coda in uscita limitata e
  se la riempie viene scollegata) e si testa senza socket; `runtime.py` e' solo trasporto (handshake, un task di lettura e uno di scrittura per connessione);
  `tickets.py` il magazzino dei ticket; `show.py` legge il premio dal DB.

## Citta' e Paesi (offline)

Citta' e Paese di ogni log (Bollettino, trofei dei Paesi dal 2027) si risolvono sul nostro server da `geo_city`, la lista GeoNames
`cities1000` (CC BY 4.0, "(c) GeoNames"): nessun servizio esterno, le coordinate non escono mai. Il file e' `data/geo/cities1000.tsv.gz`
(fonte, data e licenza in `data/geo/README.md`); le migrazioni non caricano dati e nessun hook all'avvio lo fa, quindi dopo `alembic upgrade head`:

```bash
uv run --env-file ../.env python -m scripts.load_geo_cities     # upsert idempotente di geo_city (mai DELETE/TRUNCATE)
uv run --env-file ../.env python -m scripts.backfill_places     # city_id/country_code dei log gia' salvati (--dry-run, --batch-size)
```

`create_entry` risolve il luogo da solo (`services/places.resolve_place`: citta' piu' vicina entro 30 km, una query sull'indice `(lat, lng)`);
con `geo_city` vuota il log resta senza luogo e il backfill lo riempie dopo il caricamento. Il backfill tocca solo quelle 3 colonne (niente
stats, XP o trofei: il 2026 resta congelato) ed e' chiamato in coda a `scripts.port_legacy`. Rigenerare il file (solo uno sviluppatore): `uv run python -m scripts.build_geo_cities`.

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

`GROUP_ENTRY_FEED` (default `false`): con `true` il bot pubblica nel gruppo ogni nuova seduta; spento, il gruppo riceve
solo trofei e bollettini. I promemoria privati partono spenti: ognuno attiva i suoi in Tu → Promemoria.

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

## Deploy su Render

Un solo servizio web Docker (piano free, Francoforte): `render.yaml` (Blueprint) e `Dockerfile` stanno nella radice del repo. Il container fa
`alembic upgrade head` e poi un solo processo, `uvicorn app.server:create_server --factory` (`app/server.py`):

- `/api/*` arriva all'API con il prefisso tolto, come faceva Caddy: le rotte e `contracts/openapi.json` restano senza `/api`;
- tutto il resto e' l'export statico di Next (`STATIC_DIR`): `/x/` serve `x/index.html`, un percorso inesistente `404.html` con status 404, mai un elenco di cartelle.
  La Content-Security-Policy di ogni pagina e' quella che `npm run build` scrive in `csp.generated.json` (`STATIC_CSP_FILE`: senza o illeggibile l'app non parte);
  `/_next/static/*` e' `immutable`, il resto `no-cache` con ETag;
- con `RUN_BOT_IN_PROCESS=true` il lifespan fa quello che fa `python -m app.bot webhook`: valida la config, registra il webhook (`setWebhook`), avvia il
  dispatcher dell'outbox come task di fondo e lo scheduler (se `SCHEDULER_ENABLED`); allo spegnimento li ferma e chiude la sessione del bot.
  uvicorn possiede SIGINT/SIGTERM: il bot non installa gestori di segnale.

**Un solo worker.** Con piu' worker ognuno avvierebbe il proprio dispatcher e il proprio scheduler: sono sicuri in parallelo (`SKIP LOCKED`, lock advisory,
chiave primaria di `reminder_log`) ma sarebbe lavoro doppio. Il `Dockerfile` passa `--workers 1`; non alzarlo.

### Variabili d'ambiente

Quelle senza valore in `render.yaml` (`sync: false`) si compilano nel dashboard alla creazione del Blueprint. Mai valori reali nel repo.

| Variabile | Valore |
| --- | --- |
| `DATABASE_URL` | Supabase, **session pooler** porta **5432** (non il transaction pooler 6543), driver `postgresql+psycopg://USER:PASSWORD@HOST:5432/postgres` |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_GROUP_CHAT_ID`, `ADMIN_TELEGRAM_IDS` | come in `.env.example` |
| `WEBAPP_ORIGIN` | origine pubblica nuda, es. `https://timeshit.onrender.com` (niente path ne' `/` finale) |
| `TELEGRAM_WEBHOOK_SECRET` | 16-256 caratteri `A-Za-z0-9_-` |
| `TELEGRAM_WEBHOOK_URL` | `WEBAPP_ORIGIN` + `/api/telegram/webhook` |
| `NEXT_PUBLIC_BOT_USERNAME`, `NEXT_PUBLIC_BOT_ID` | pubblici (non segreti), letti dal build: username del bot senza `@` e il numero prima dei due punti nel token. Render li passa a `docker build` come build arg; cambiarli richiede un nuovo deploy |
| `ENV`, `RUN_BOT_IN_PROCESS`, `SCHEDULER_ENABLED`, `STATIC_DIR`, `STATIC_CSP_FILE`, `MAP_CACHE_DIR` | gia' valorizzate in `render.yaml` (la cache delle mappe sta in `/tmp`: si perde a ogni riavvio) |

`COOKIE_SECURE` resta `true` (default) e `DEV_AUTH_TELEGRAM_ID` non va impostata: l'API rifiuta di partire altrimenti. Il container si fida di `X-Forwarded-For`/`-Proto`
da qualunque peer (`--forwarded-allow-ips '*'`, solo il proxy di Render lo raggiunge); `FORWARDED_ALLOW_IPS` lo restringe senza ricostruire l'immagine.

### Dopo il primo deploy

- Il free tier si spegne dopo 15 minuti senza traffico e col servizio spento il bot non riceve gli update: un monitor UptimeRobot (HTTP, ogni 5 minuti) su
  `https://<servizio>.onrender.com/api/health`. L'endpoint non tocca il database.
- `geo_city` non si carica da sola (il file `data/geo/cities1000.tsv.gz` non entra nell'immagine): da un computer con `DATABASE_URL` di Supabase nel `.env`,
  `uv run --env-file ../.env python -m scripts.load_geo_cities` (vedi "Citta' e Paesi").
- Login dal browser: BotFather `/setdomain` col dominio pubblico del servizio.
