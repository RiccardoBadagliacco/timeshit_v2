# Gamification

Motore puro (nessun I/O): `config.py` valida la config, `engine.py` calcola stats/achievement,
`legacy.py` mappa i codici del vecchio schema.

## Config

Fonte di verità: `seasons/<anno>.json`. Lo snapshot in `season.config` (DB) lo scrive il
porting 1.4; il motore legge sempre il JSON validato, mai il DB.

## Differenze volute rispetto al legacy

- `pellets` -> consistenza `dura` + forma `palline`: `hard_rock` conta anche le palline;
  `combo_types` (`unique_consistency_in_day`) conta pellets+hard come 1 solo tipo.
- `unique_locations`: coordinate distinte arrotondate a 3 decimali, escluse le entry con
  location `casa`. In import le coordinate di casa vanno azzerate con `sanitize_legacy_coords`.
- `combo_types`: il giorno è il giorno di calendario Europe/Rome, non una finestra di 24 ore.
- Tie-break: entry con lo stesso `occurred_at` sono ordinate per `id` (`EntryFact.id`).

## Contratto del chiamante

- Il motore NON filtra per stagione né per `deleted_at`: passa solo le entry della stagione
  (e non cancellate).
- `streak_cur` per stagioni archiviate: `today=min(oggi, ultimo giorno stagione)`.
- `SeasonStats.to_counts()` produce il JSON per `user_season_stats.counts`.
