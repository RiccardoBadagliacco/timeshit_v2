# Porting legacy -> v3

Da `api/`, con `SOURCE_DATABASE_URL` (legacy) e `DATABASE_URL` (v3) in `../.env`:

```bash
uv run alembic upgrade head                                          # il porting rifiuta un target non migrato
uv run --env-file ../.env python -m scripts.port_legacy --dry-run    # esegue tutto, poi rollback
uv run --env-file ../.env python -m scripts.port_legacy
uv run --env-file ../.env python -m scripts.reconcile --year 2026    # exit 0 ok, 1 mismatch, 2 errore DB
```

Idempotente: la seconda esecuzione deve dare `total changes: 0`.

## Regole

- Sorgente letta in una transazione `REPEATABLE READ READ ONLY`: snapshot unico col bot vivo.
- Unlock legacy mai revocati; legacy prevale sull'engine (`source='legacy'`). Gli unlock `engine`
  sono ricalcolati dalle entry e spariscono con esse.
- Coordinate delle entry `home` scartate (mai scritte in v3); coordinate incomplete azzerate.
- Utenti: `is_member=true` solo all'insert; in update legacy compila solo username, first_name,
  photo_url ancora NULL, senza sovrascrivere modifiche v3.
- `poop_entry.deleted_by`: `porting` (entry sparita dal legacy, ripristinabile) o `user`
  (cancellata in v3: il porting non la ripristina ne' la aggiorna; reconcile la segnala).
- Lock condiviso con l'app (`app/db_locks.py`): il porting prende `lock_exclusive_for_porting` a
  inizio transazione, ogni scrittura dell'app prende `lock_shared_for_app_write`.
- Errori DB: le CLI stampano solo tipo, tabella e vincolo (mai valori, parametri, traceback).
- Output e CSV contengono solo aggregati e id numerici.
- `SOURCE_DATABASE_URL` deve usare un ruolo DB read-only (solo `SELECT` su `user`, `poopentry`,
  `userachievement`, `userstats`): il porting non scrive mai sul legacy.
