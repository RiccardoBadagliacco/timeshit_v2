TELEGRAM_ID = 4242

# (username, first_name, grams, entries): the roster of the Arena mockup, with invented names.
# The caller is #4 (51.02 kg), 3.70 kg behind #3 and 5.35 kg ahead of #5.
ROSTER = [
    ("alfa", "Alfa", 92020, 476),
    ("bravo", "Bravo", 56580, 290),
    (None, "Martina", 54720, 241),
    ("mario", "Mario", 51020, 267),
    ("delta", "Delta", 45670, 256),
    ("echo", "Echo", 42910, 217),
    ("foxtrot", "Foxtrot", 37390, 190),
    (None, "Gaia", 36310, 207),
    ("hotel", "Hotel", 4110, 23),
    ("india", "India", 3750, 20),
    ("juliet", "Juliet", 3670, 20),
    ("kilo", "Kilo", 1800, 10),
]
ROSTER_TOTAL_G = sum(g for _, _, g, _ in ROSTER)
ROSTER_ENTRIES = sum(n for *_, n in ROSTER)
FORBIDDEN_KEYS = {
    "id",
    "user_id",
    "telegram_id",
    "legacy_id",
    "lat",
    "lng",
    "accuracy",
    "note",
    "note_private",
    "tags",
}


def seed_roster(make_user, add_stats, year=2026, roster=ROSTER):
    users = []
    for n, (username, first_name, grams, entries) in enumerate(roster):
        tg = TELEGRAM_ID if username == "mario" else 7_000_001 + n
        user = make_user(tg, username=username, first_name=first_name)
        add_stats(user, year, total=entries, weight_g=grams, xp=entries * 10, streak_max=n + 1)
        users.append(user)
    return users


def keys_of(value):
    if isinstance(value, dict):
        for key, inner in value.items():
            yield key
            yield from keys_of(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from keys_of(inner)


def values_of(value):
    if isinstance(value, dict):
        for inner in value.values():
            yield from values_of(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from values_of(inner)
    else:
        yield value


def assert_no_internals(body, *, telegram_ids=()):
    assert FORBIDDEN_KEYS.isdisjoint(keys_of(body))
    # Whole-value match: a short id like 4242 can appear by chance inside a random UUID handle.
    leaked = {tg for tg in telegram_ids for v in values_of(body) if v == tg or v == str(tg)}
    assert not leaked
