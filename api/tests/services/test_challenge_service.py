import datetime as dt

import pytest
from freezegun import freeze_time
from sqlalchemy import func, select

from app.models import ChallengeMember, ChallengeWeek, Outbox, ReminderLog
from app.services import challenge as svc
from tests.services.challenge_support import (
    SUMMER_MONDAY,
    UTC,
    WINTER_MONDAY,
    at,
    log,
    make_member,
    roster_of,
    season_of,
    seed_habit,
    week_row,
)

DAY = dt.timedelta(days=1)
MESSAGES = (svc.CHALLENGE_STARTED, svc.CHALLENGE_CLOSED)


def rollover_at(session, when: dt.datetime) -> None:
    with freeze_time(when):
        svc.rollover(session, dt.datetime.now(UTC))


def messages(session) -> list[Outbox]:
    return list(
        session.scalars(select(Outbox).where(Outbox.kind.in_(MESSAGES)).order_by(Outbox.id))
    )


def four_players(session, monday: dt.date, base: int = 100):
    """Two early birds (team a) and two night owls (team b), told apart by 28 days of habit."""
    users = [make_member(session, base + i) for i in range(4)]
    for user, hour in zip(users, (6, 7, 22, 23), strict=True):
        seed_habit(session, user, monday, hour)
    return users


def scores(out) -> tuple[int, int]:
    return out.teams[0].score, out.teams[1].score


def sizes(out) -> tuple[int, int]:
    return out.teams[0].size, out.teams[1].size


def test_weeks_run_monday_to_sunday_clipped_to_the_season(svc_session):
    s27, s26 = season_of(svc_session, 2027), season_of(svc_session, 2026)
    assert svc.season_days(s27) == (dt.date(2027, 1, 1), dt.date(2027, 12, 31))
    assert svc.week_around(dt.date(2027, 1, 1), s27) == (dt.date(2027, 1, 1), dt.date(2027, 1, 3))
    assert svc.week_around(dt.date(2027, 1, 3), s27) == (dt.date(2027, 1, 1), dt.date(2027, 1, 3))
    assert svc.week_around(dt.date(2027, 1, 4), s27) == (dt.date(2027, 1, 4), dt.date(2027, 1, 10))
    assert svc.week_around(dt.date(2027, 1, 10), s27) == (dt.date(2027, 1, 4), dt.date(2027, 1, 10))
    assert svc.week_around(dt.date(2027, 12, 31), s27) == (
        dt.date(2027, 12, 27),
        dt.date(2027, 12, 31),
    )
    assert svc.week_around(dt.date(2026, 1, 1), s26) == (dt.date(2026, 1, 1), dt.date(2026, 1, 4))
    assert svc.week_around(dt.date(2026, 12, 31), s26) == (
        dt.date(2026, 12, 28),
        dt.date(2026, 12, 31),
    )


def test_week_one_clips_and_looks_back_into_the_previous_season(svc_session):
    s = svc_session
    early, late = make_member(s, 1), make_member(s, 2)
    for i in range(3):
        log(s, early, at(dt.date(2026, 12, 20 + i), 7))
        log(s, late, at(dt.date(2026, 12, 20 + i), 22))

    out = svc.current(s, early.id, season_of(s, 2027), at(dt.date(2027, 1, 2)))

    assert (out.week_start, out.week_end) == (dt.date(2027, 1, 1), dt.date(2027, 1, 3))
    assert roster_of(s, 2027, dt.date(2027, 1, 1)) == {early.id: "a", late.id: "b"}
    assert (out.kind, out.status, out.winner) == ("fasce", "active", None)
    assert out.title == "Sfida della settimana"
    assert out.rule == "Vince chi registra più log fuori dalla propria fascia oraria."
    assert [t.name for t in out.teams] == ["Squadra Mattinieri", "Squadra Nottambuli"]


def test_only_the_28_days_before_the_week_make_a_player(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    inside, edge, outside, early = (make_member(s, i) for i in range(4))
    log(s, inside, at(monday - 27 * DAY, 9))
    log(s, edge, at(monday - 28 * DAY, 9))
    log(s, outside, at(monday - 29 * DAY, 9))
    log(s, early, at(monday - 1 * DAY, 9))

    svc.current(s, inside.id, season_of(s, 2027), at(monday + DAY))

    assert set(roster_of(s, 2027, monday)) == {inside.id, edge.id, early.id}


def test_split_is_by_median_of_the_first_log_of_each_day(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    steady, scattered = make_member(s, 1), make_member(s, 2)
    seed_habit(s, steady, monday, 10)
    # First logs 08:00, 09:00 and 20:00: median 09:00, though a mean or the 23:00 extras say later.
    for i, hour in enumerate((8, 9, 20)):
        day = monday - (20 - i) * DAY
        log(s, scattered, at(day, hour))
        log(s, scattered, at(day, 23))

    svc.current(s, steady.id, season_of(s, 2027), at(monday + DAY))

    assert roster_of(s, 2027, monday) == {scattered.id: "a", steady.id: "b"}


def test_ties_on_the_median_are_broken_by_user_id(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    early, first_tie, second_tie = (make_member(s, i) for i in range(3))
    assert first_tie.id < second_tie.id
    for user in (second_tie, first_tie):
        seed_habit(s, user, monday, 10)
    seed_habit(s, early, monday, 6)

    svc.current(s, early.id, season_of(s, 2027), at(monday + DAY))

    assert roster_of(s, 2027, monday) == {early.id: "a", first_tie.id: "a", second_tie.id: "b"}


def test_assignment_is_deterministic_across_reads(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    users = four_players(s, monday)
    season = season_of(s, 2027)

    first = svc.current(s, users[0].id, season, at(monday + DAY))
    roster = roster_of(s, 2027, monday)
    again = svc.current(s, users[0].id, season, at(monday + 3 * DAY))

    assert roster == {u.id: t for u, t in zip(users, "aabb", strict=True)}
    assert again == first
    assert roster_of(s, 2027, monday) == roster
    assert s.scalar(select(func.count()).select_from(ChallengeWeek)) == 1


def test_players_without_history_alternate(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    users = [make_member(s, i) for i in range(4)]
    for user in users:
        log(s, user, at(monday + DAY, 9))

    svc.current(s, users[0].id, season_of(s, 2027), at(monday + 2 * DAY))

    assert roster_of(s, 2027, monday) == {u.id: t for u, t in zip(users, "abab", strict=True)}


def test_a_newcomer_joins_the_smaller_team(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    season = season_of(s, 2027)
    early_1, early_2, owl = (make_member(s, i) for i in range(3))
    for user, hour in ((early_1, 6), (early_2, 8), (owl, 22)):
        seed_habit(s, user, monday, hour)
    out = svc.current(s, early_1.id, season, at(monday, 0, 5))
    assert sizes(out) == (2, 1)

    first_new = make_member(s, 10)
    log(s, first_new, at(monday + 2 * DAY, 8))
    out = svc.current(s, first_new.id, season, at(monday + 2 * DAY, 9))
    assert sizes(out) == (2, 2)
    assert [t.mine for t in out.teams] == [False, True]

    second_new = make_member(s, 11)
    log(s, second_new, at(monday + 2 * DAY, 10))
    out = svc.current(s, second_new.id, season, at(monday + 2 * DAY, 11))
    assert sizes(out) == (3, 2)
    assert [t.mine for t in out.teams] == [True, False]

    before = roster_of(s, 2027, monday)
    svc.current(s, early_1.id, season, at(monday + 3 * DAY))
    assert roster_of(s, 2027, monday) == before


def test_people_who_left_the_group_do_not_play_the_running_season(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    users = four_players(s, monday)
    ghost = make_member(s, 50, is_member=False)
    log(s, ghost, at(monday + DAY, 9))
    season = season_of(s, 2027)

    assert sizes(svc.current(s, users[0].id, season, at(monday + 2 * DAY))) == (2, 2)
    users[3].is_member = False
    s.flush()
    assert sizes(svc.current(s, users[0].id, season, at(monday + 2 * DAY))) == (2, 1)
    assert ghost.id not in roster_of(s, 2027, monday)


@pytest.mark.parametrize("monday", [WINTER_MONDAY, SUMMER_MONDAY])
@pytest.mark.parametrize(
    ("hour", "minute", "expected"),
    [
        (0, 0, (1, 0)),
        (4, 59, (1, 0)),
        (5, 0, (0, 1)),
        (12, 59, (0, 1)),
        (13, 0, (1, 0)),
        (23, 59, (1, 0)),
    ],
)
def test_each_team_scores_outside_its_own_band(svc_session, monday, hour, minute, expected):
    s = svc_session
    early, owl = make_member(s, 1), make_member(s, 2)
    seed_habit(s, early, monday, 7)
    seed_habit(s, owl, monday, 22)
    for user in (early, owl):
        log(s, user, at(monday + DAY, hour, minute))

    out = svc.current(s, early.id, season_of(s, 2027), at(monday + 2 * DAY))

    assert scores(out) == expected
    assert sizes(out) == (1, 1)


def test_the_week_is_counted_by_the_local_date_in_rome(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    early, owl = make_member(s, 1), make_member(s, 2)
    seed_habit(s, early, monday, 7)
    seed_habit(s, owl, monday, 22)
    # 23:59 Sunday and 00:00 Monday in Rome fall on the other side of UTC midnight.
    for when in (
        at(monday - DAY, 23, 59),
        at(monday, 0, 0),
        at(monday + 6 * DAY, 23, 59),
        at(monday + 7 * DAY, 0, 0),
    ):
        log(s, early, when)

    out = svc.current(s, early.id, season_of(s, 2027), at(monday + 6 * DAY, 23, 59))

    assert scores(out) == (2, 0)


def test_deleted_entries_do_not_score(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    early, owl = make_member(s, 1), make_member(s, 2)
    seed_habit(s, early, monday, 7)
    seed_habit(s, owl, monday, 22)
    gone = log(s, early, at(monday + DAY, 15))
    log(s, early, at(monday + DAY, 16))
    gone.deleted_at, gone.deleted_by = at(monday + DAY, 17), "user"
    s.flush()

    assert scores(svc.current(s, early.id, season_of(s, 2027), at(monday + 2 * DAY))) == (1, 0)


@pytest.mark.parametrize(
    ("raw", "team_sizes", "expected"),
    [
        ((3, 2), (2, 1), (3, 4)),
        ((3, 3), (3, 2), (3, 5)),
        ((2, 1), (2, 3), (3, 1)),
        ((7, 4), (3, 3), (7, 4)),
        ((0, 0), (3, 2), (0, 0)),
        ((5, 5), (2, 0), (5, 5)),
        ((4, 3), (5, 2), (4, 8)),
    ],
)
def test_the_smaller_team_is_scaled_by_big_over_small_rounded_half_up(raw, team_sizes, expected):
    assert svc.normalised_scores(*raw, *team_sizes) == expected


def test_uneven_teams_are_normalised_and_expose_their_size(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    users = [make_member(s, i) for i in range(5)]
    for user, hour in zip(users, (6, 7, 8, 21, 22), strict=True):
        seed_habit(s, user, monday, hour)
    for user in users[:3]:
        log(s, user, at(monday + DAY, 15))
    for user in users[3:]:
        log(s, user, at(monday + DAY, 7))
        log(s, user, at(monday + DAY, 8))

    out = svc.current(s, users[0].id, season_of(s, 2027), at(monday + 2 * DAY))

    assert sizes(out) == (3, 2)
    assert scores(out) == (3, 6)


def test_a_week_with_a_single_player_is_no_challenge(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    loner = make_member(s, 1)
    seed_habit(s, loner, monday, 7)

    assert svc.current(s, loner.id, season_of(s, 2027), at(monday + DAY)) is None


def test_a_future_season_has_no_challenge_and_stays_untouched(svc_session):
    s = svc_session
    users = four_players(s, dt.date(2026, 12, 14))
    season, now = season_of(s, 2027), at(dt.date(2026, 12, 15))

    assert svc.current(s, users[0].id, season, now) is None
    assert svc.weeks(s, users[0].id, season, now) == []
    assert s.scalar(select(func.count()).select_from(ChallengeWeek)) == 0


def test_an_archived_season_without_weeks_is_empty_and_never_gets_rows(svc_session):
    s = svc_session
    users = four_players(s, dt.date(2026, 12, 14))
    season, now = season_of(s, 2026), at(dt.date(2027, 3, 10))

    assert svc.current(s, users[0].id, season, now) is None
    assert svc.weeks(s, users[0].id, season, now) == []
    assert s.scalar(select(func.count()).select_from(ChallengeWeek)) == 0


def test_an_archived_season_shows_its_last_week_read_only_with_former_members(svc_session):
    s = svc_session
    monday = dt.date(2026, 12, 28)
    users = four_players(s, monday)
    for user in users:
        log(s, user, at(dt.date(2026, 12, 29), 15))
    svc.current(s, users[0].id, season_of(s, 2026), at(dt.date(2026, 12, 29), 20))
    users[3].is_member = False
    s.flush()
    members_before = s.scalar(select(func.count()).select_from(ChallengeMember))
    season, now = season_of(s, 2026), at(dt.date(2027, 3, 10))

    out = svc.current(s, users[0].id, season, now)

    assert (out.week_start, out.week_end) == (monday, dt.date(2026, 12, 31))
    assert out.status == "closed"
    assert sizes(out) == (2, 2)
    assert scores(out) == (2, 0)
    assert out.winner == "a"
    assert s.scalar(select(func.count()).select_from(ChallengeWeek)) == 1
    assert s.scalar(select(func.count()).select_from(ChallengeMember)) == members_before
    assert svc.weeks(s, users[0].id, season, now) == []


@pytest.mark.parametrize(
    ("a_logs", "b_logs", "winner"), [(3, 1, "a"), (1, 3, "b"), (2, 2, "draw"), (0, 0, "draw")]
)
def test_rollover_freezes_the_week_and_queues_two_group_messages(
    svc_session, a_logs, b_logs, winner
):
    s, monday = svc_session, WINTER_MONDAY
    early_1, early_2, owl_1, owl_2 = four_players(s, monday)
    season = season_of(s, 2027)
    svc.current(s, early_1.id, season, at(monday + DAY))
    for i in range(a_logs):
        log(s, early_1, at(monday + 2 * DAY, 15, i))
    for i in range(b_logs):
        log(s, owl_1, at(monday + 2 * DAY, 8, i))
    next_monday = monday + 7 * DAY

    rollover_at(s, at(next_monday, 0, 5))

    week = week_row(s, 2027, monday)
    assert (week.status, week.winner) == ("closed", winner)
    assert (week.score_a, week.score_b) == (a_logs, b_logs)
    assert week.closed_at == at(next_monday, 0, 5)
    points = {
        user_id: n
        for user_id, n in s.execute(
            select(ChallengeMember.user_id, ChallengeMember.points).where(
                ChallengeMember.week_id == week.id
            )
        )
    }
    assert points == {early_1.id: a_logs, early_2.id: 0, owl_1.id: b_logs, owl_2.id: 0}

    following = week_row(s, 2027, next_monday)
    assert (following.status, following.score_a, following.winner) == ("active", None, None)
    assert (following.week_end, len(roster_of(s, 2027, next_monday))) == (
        next_monday + 6 * DAY,
        4,
    )

    sent = {m.kind: m for m in messages(s)}
    assert len(sent) == 2
    names = {"team_a": "Squadra Mattinieri", "team_b": "Squadra Nottambuli"}
    assert sent["challenge_closed"].payload == {
        "season_year": 2027,
        "week_start": "2027-02-01",
        "week_end": "2027-02-07",
        **names,
        "score_a": a_logs,
        "score_b": b_logs,
        "winner": winner,
    }
    assert sent["challenge_started"].payload == {
        "season_year": 2027,
        "week_start": "2027-02-08",
        "week_end": "2027-02-14",
        **names,
        "score_a": None,
        "score_b": None,
        "winner": None,
    }
    nine = at(next_monday, 9)
    assert {m.next_attempt_at for m in sent.values()} == {nine}
    assert nine.astimezone(UTC).hour == 8
    assert all(m.sent_at is None for m in sent.values())


def test_rollover_counts_a_newcomer_nobody_has_read_yet(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    users = four_players(s, monday)
    svc.current(s, users[0].id, season_of(s, 2027), at(monday + DAY))
    newcomer = make_member(s, 77)
    for i in range(2):
        log(s, newcomer, at(monday + 4 * DAY, 15, i))

    rollover_at(s, at(monday + 7 * DAY, 0, 5))

    assert roster_of(s, 2027, monday)[newcomer.id] == "a"
    out = svc.weeks(s, newcomer.id, season_of(s, 2027), at(monday + 7 * DAY, 1))[0]
    assert sizes(out) == (3, 2)
    assert scores(out) == (2, 0)
    assert (out.winner, [t.mine for t in out.teams]) == ("a", [True, False])


def test_rollover_twice_changes_nothing(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    users = four_players(s, monday)
    svc.current(s, users[0].id, season_of(s, 2027), at(monday + DAY))
    log(s, users[0], at(monday + 2 * DAY, 15))
    next_monday = monday + 7 * DAY

    rollover_at(s, at(next_monday, 0, 5))
    closed_at = week_row(s, 2027, monday).closed_at
    for when in (at(next_monday, 0, 5), at(next_monday, 0, 6), at(next_monday + 3 * DAY, 12)):
        rollover_at(s, when)

    assert len(messages(s)) == 2
    assert s.scalar(select(func.count()).select_from(ChallengeWeek)) == 2
    assert week_row(s, 2027, monday).closed_at == closed_at
    assert week_row(s, 2027, next_monday).status == "active"


def test_rollover_still_announces_a_week_a_reader_created_first(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    users = four_players(s, monday)
    season = season_of(s, 2027)
    svc.current(s, users[0].id, season, at(monday + DAY))
    next_monday = monday + 7 * DAY
    svc.current(s, users[0].id, season, at(next_monday, 0, 1))

    rollover_at(s, at(next_monday, 0, 5))
    rollover_at(s, at(next_monday, 0, 6))

    assert sorted(m.kind for m in messages(s)) == ["challenge_closed", "challenge_started"]


def test_the_first_rollover_of_a_fresh_install_only_opens_the_week(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    four_players(s, monday)

    rollover_at(s, at(monday, 0, 5))
    rollover_at(s, at(monday, 0, 5))

    assert [m.kind for m in messages(s)] == ["challenge_started"]
    assert week_row(s, 2027, monday).status == "active"


def test_rollover_across_the_season_boundary_closes_the_old_year_and_opens_the_new(svc_session):
    s = svc_session
    users = four_players(s, dt.date(2026, 12, 28))
    svc.current(s, users[0].id, season_of(s, 2026), at(dt.date(2026, 12, 29)))
    log(s, users[0], at(dt.date(2026, 12, 30), 15))
    log(s, users[2], at(dt.date(2026, 12, 30), 9))
    log(s, users[2], at(dt.date(2026, 12, 31), 9))

    rollover_at(s, at(dt.date(2027, 1, 1), 0, 5))

    old = week_row(s, 2026, dt.date(2026, 12, 28))
    assert (old.status, old.score_a, old.score_b, old.winner) == ("closed", 1, 2, "b")
    new = week_row(s, 2027, dt.date(2027, 1, 1))
    assert (new.status, new.week_end) == ("active", dt.date(2027, 1, 3))
    assert len(roster_of(s, 2027, dt.date(2027, 1, 1))) == 4

    sent = {m.kind: m for m in messages(s)}
    assert sent["challenge_closed"].payload["season_year"] == 2026
    assert sent["challenge_closed"].payload["week_end"] == "2026-12-31"
    assert sent["challenge_started"].payload["season_year"] == 2027
    assert sent["challenge_started"].payload["week_start"] == "2027-01-01"
    assert {m.next_attempt_at for m in sent.values()} == {at(dt.date(2027, 1, 1), 9)}


def test_the_frozen_week_drops_those_who_left_and_keeps_the_normalised_score(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    early_1, early_2, owl_1, owl_2 = four_players(s, monday)
    season = season_of(s, 2027)
    svc.current(s, early_1.id, season, at(monday + DAY))
    for i in range(2):
        log(s, owl_1, at(monday + 2 * DAY, 8, i))
    owl_2.is_member = False
    s.flush()

    rollover_at(s, at(monday + 7 * DAY, 0, 5))

    assert set(roster_of(s, 2027, monday)) == {early_1.id, early_2.id, owl_1.id}
    out = svc.weeks(s, owl_1.id, season, at(monday + 7 * DAY, 1))
    assert len(out) == 1
    assert sizes(out[0]) == (2, 1)
    assert scores(out[0]) == (0, 4)
    assert (out[0].status, out[0].winner) == ("closed", "b")
    assert [t.mine for t in out[0].teams] == [False, True]


def test_a_week_nobody_could_play_leaves_no_trace(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    loner = make_member(s, 1)
    seed_habit(s, loner, monday, 7)
    svc.current(s, loner.id, season_of(s, 2027), at(monday + DAY))
    assert week_row(s, 2027, monday) is not None

    rollover_at(s, at(monday + 7 * DAY, 0, 5))

    assert week_row(s, 2027, monday) is None
    assert messages(s) == []


def test_weeks_lists_only_closed_weeks_newest_first(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    users = four_players(s, monday)
    season = season_of(s, 2027)
    svc.current(s, users[0].id, season, at(monday + DAY))
    log(s, users[0], at(monday + DAY, 15))
    rollover_at(s, at(monday + 7 * DAY, 0, 5))
    log(s, users[2], at(monday + 8 * DAY, 8))
    log(s, users[2], at(monday + 8 * DAY, 9))
    rollover_at(s, at(monday + 14 * DAY, 0, 5))

    out = svc.weeks(s, users[0].id, season, at(monday + 15 * DAY))

    assert [w.week_start for w in out] == [monday + 7 * DAY, monday]
    assert [(w.status, w.winner, scores(w)) for w in out] == [
        ("closed", "b", (0, 2)),
        ("closed", "a", (1, 0)),
    ]
    assert all(t.mine == (t.key == "a") for w in out for t in w.teams)
    stranger = make_member(s, 999)
    assert not any(
        t.mine for w in svc.weeks(s, stranger.id, season, at(monday + 15 * DAY)) for t in w.teams
    )


def test_rollover_leaves_the_reminder_log_to_the_scheduler_job(svc_session):
    s = svc_session
    user = make_member(s, 1)
    now = at(WINTER_MONDAY, 0, 5)
    s.add(ReminderLog(user_id=user.id, kind="golden_hour", slot="old", created_at=now - 61 * DAY))
    s.flush()

    rollover_at(s, now)

    assert set(s.scalars(select(ReminderLog.slot))) == {"old"}


NEW_YEARS_EVE_WEEK = dt.date(2026, 12, 28)
NEW_YEAR = dt.date(2027, 1, 1)


@pytest.mark.parametrize(
    ("day", "now", "expected"),
    [
        (NEW_YEAR, at(NEW_YEAR, 0, 5), at(NEW_YEAR, 9)),
        (NEW_YEAR, at(NEW_YEAR, 9), at(NEW_YEAR, 9)),
        (NEW_YEAR, at(NEW_YEAR, 9, 1), at(NEW_YEAR + DAY, 9)),
        (NEW_YEAR, at(NEW_YEAR + 3 * DAY, 14), at(NEW_YEAR + 4 * DAY, 9)),
        (NEW_YEAR, at(NEW_YEAR - 3 * DAY, 14), at(NEW_YEAR, 9)),
        (NEW_YEAR, at(NEW_YEAR + 3 * DAY, 0, 5), at(NEW_YEAR + 3 * DAY, 9)),
        # The clocks go forward at 02:00 on 28 March 2027: 09:00 that day is UTC+2.
        (dt.date(2027, 3, 27), at(dt.date(2027, 3, 28), 0, 30), at(dt.date(2027, 3, 28), 9)),
    ],
)
def test_an_announcement_is_at_nine_or_the_next_nine_never_before_now(day, now, expected):
    sent_at = svc._announce_at(day, now)
    assert sent_at == expected
    assert sent_at >= now


def test_the_clipped_last_week_closed_by_a_late_rollover_is_announced_at_the_next_nine(
    svc_session,
):
    s = svc_session
    users = four_players(s, NEW_YEARS_EVE_WEEK)
    svc.current(s, users[0].id, season_of(s, 2026), at(dt.date(2026, 12, 29)))
    late = at(dt.date(2027, 1, 4), 0, 5)

    rollover_at(s, late)

    sent = {m.kind: m for m in messages(s)}
    assert sent["challenge_closed"].payload["week_end"] == "2026-12-31"
    assert sent["challenge_started"].payload["week_start"] == "2027-01-04"
    assert {m.next_attempt_at for m in sent.values()} == {at(dt.date(2027, 1, 4), 9)}


def test_a_week_opened_late_is_announced_at_the_next_nine(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    four_players(s, monday)

    rollover_at(s, at(monday + 2 * DAY, 14))

    [started] = messages(s)
    assert started.kind == "challenge_started"
    assert started.payload["week_start"] == monday.isoformat()
    assert started.next_attempt_at == at(monday + 3 * DAY, 9)


def test_week_one_of_a_season_starting_on_a_friday_is_opened_and_announced_that_morning(
    svc_session,
):
    s = svc_session
    four_players(s, NEW_YEARS_EVE_WEEK)

    rollover_at(s, at(NEW_YEAR, 0, 5))

    week = week_row(s, 2027, NEW_YEAR)
    assert (week.status, week.week_end) == ("active", dt.date(2027, 1, 3))
    assert len(roster_of(s, 2027, NEW_YEAR)) == 4
    [started] = messages(s)
    assert started.kind == "challenge_started"
    assert started.payload["week_start"] == "2027-01-01"
    assert started.next_attempt_at == at(NEW_YEAR, 9)


def test_a_missed_monday_run_is_made_up_for_by_the_next_day(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    users = four_players(s, monday)
    svc.current(s, users[0].id, season_of(s, 2027), at(monday + DAY))
    log(s, users[0], at(monday + 2 * DAY, 15))
    next_monday = monday + 7 * DAY

    rollover_at(s, at(next_monday + DAY, 0, 5))

    old = week_row(s, 2027, monday)
    assert (old.status, old.score_a, old.score_b, old.winner) == ("closed", 1, 0, "a")
    assert week_row(s, 2027, next_monday).status == "active"
    sent = {m.kind: m for m in messages(s)}
    assert set(sent) == set(MESSAGES)
    assert {m.next_attempt_at for m in sent.values()} == {at(next_monday + DAY, 9)}


def test_weeks_nobody_ran_for_get_no_row_only_the_current_one_is_created(svc_session):
    s, monday = svc_session, WINTER_MONDAY + 21 * DAY
    four_players(s, monday)

    rollover_at(s, at(monday + 2 * DAY, 0, 5))

    assert s.scalar(select(func.count()).select_from(ChallengeWeek)) == 1
    assert week_row(s, 2027, monday).status == "active"
    assert [m.kind for m in messages(s)] == ["challenge_started"]


def test_running_the_rollover_every_day_announces_each_week_exactly_once(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    four_players(s, monday)

    for offset in range(10):
        rollover_at(s, at(monday + offset * DAY, 0, 5))

    assert sorted((m.kind, m.payload["week_start"]) for m in messages(s)) == [
        ("challenge_closed", "2027-02-01"),
        ("challenge_started", "2027-02-01"),
        ("challenge_started", "2027-02-08"),
    ]
    weeks = s.scalars(select(ChallengeWeek).order_by(ChallengeWeek.week_start))
    assert [w.status for w in weeks] == ["closed", "active"]


def test_current_without_write_access_shows_what_is_stored_and_writes_nothing(svc_session):
    s, monday = svc_session, WINTER_MONDAY
    users = four_players(s, monday)
    season = season_of(s, 2027)
    assert svc.current(s, users[0].id, season, at(monday - 7 * DAY), writable=False) is None
    assert s.scalar(select(func.count()).select_from(ChallengeWeek)) == 0

    svc.current(s, users[0].id, season, at(monday + DAY))
    newcomer = make_member(s, 77)
    log(s, newcomer, at(monday + 2 * DAY, 9))

    out = svc.current(s, newcomer.id, season, at(monday + 3 * DAY), writable=False)

    assert sizes(out) == (2, 2)
    assert not any(t.mine for t in out.teams)
    assert newcomer.id not in roster_of(s, 2027, monday)
