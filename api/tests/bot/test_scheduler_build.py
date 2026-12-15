import asyncio
import datetime as dt
from unittest.mock import MagicMock

from freezegun import freeze_time

from app.bot import scheduler
from app.services.reminder_rules import ROME

IDS = {"golden_hour", "water", "sunday_bulletin", "challenge_rollover"}


def fires_from(job_id: str, start: dt.datetime, count: int) -> list[dt.datetime]:
    job = next(j for j in scheduler.build_scheduler(MagicMock()).get_jobs() if j.id == job_id)
    out, at = [], start
    for _ in range(count):
        at = job.trigger.get_next_fire_time(None, at)
        out.append(at)
        at = at + dt.timedelta(seconds=1)
    return out


def rome(*args: int) -> dt.datetime:
    return dt.datetime(*args, tzinfo=ROME)


def test_the_four_jobs_are_registered_in_rome_time_with_coalescing_and_a_grace_period():
    built = scheduler.build_scheduler(MagicMock())

    assert {j.id for j in built.get_jobs()} == IDS
    assert str(built.timezone) == "Europe/Rome"
    assert built._job_defaults["coalesce"] is True
    assert built._job_defaults["misfire_grace_time"] == 900
    assert built._job_defaults["max_instances"] == 1
    assert not built.running


def test_golden_hour_fires_every_day_at_ten():
    assert fires_from("golden_hour", rome(2027, 3, 10, 0, 0), 3) == [
        rome(2027, 3, 10, 10, 0),
        rome(2027, 3, 11, 10, 0),
        rome(2027, 3, 12, 10, 0),
    ]


def test_water_fires_at_the_seven_slots_only():
    got = fires_from("water", rome(2027, 3, 10, 0, 0), 8)
    assert [(d.day, d.hour, d.minute) for d in got] == [
        (10, 9, 0),
        (10, 11, 0),
        (10, 13, 0),
        (10, 15, 0),
        (10, 17, 0),
        (10, 19, 0),
        (10, 21, 0),
        (11, 9, 0),
    ]


def test_the_sunday_bulletin_fires_on_sunday_at_nine_pm():
    got = fires_from("sunday_bulletin", rome(2027, 3, 8, 0, 0), 2)
    assert got == [rome(2027, 3, 14, 21, 0), rome(2027, 3, 21, 21, 0)]
    assert got[0].weekday() == 6


def test_the_rollover_fires_every_day_five_past_midnight():
    got = fires_from("challenge_rollover", rome(2027, 12, 30, 0, 0), 4)
    assert got == [
        rome(2027, 12, 30, 0, 5),
        rome(2027, 12, 31, 0, 5),
        rome(2028, 1, 1, 0, 5),
        rome(2028, 1, 2, 0, 5),
    ]


@freeze_time("2027-03-10 12:00:00")
def test_only_the_rollover_also_runs_once_when_the_scheduler_starts():
    built = scheduler.build_scheduler(MagicMock())
    first_runs = {j.id: getattr(j, "next_run_time", None) for j in built.get_jobs()}
    assert first_runs.pop("challenge_rollover") == dt.datetime(2027, 3, 10, 12, 0, tzinfo=dt.UTC)
    assert set(first_runs.values()) == {None}


def test_the_times_stay_on_the_rome_wall_clock_across_the_change_to_summer_time():
    before, after = fires_from("golden_hour", rome(2027, 3, 27, 0, 0), 2)
    assert (before.hour, before.utcoffset()) == (10, dt.timedelta(hours=1))
    assert (after.hour, after.utcoffset()) == (10, dt.timedelta(hours=2))


def test_a_job_runs_its_function_in_a_thread_with_the_sessions_and_survives_its_failure(
    monkeypatch, loud_logs
):
    seen = []
    sessions = object()

    def fine(passed):
        seen.append(passed)

    def broken(passed):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(
        scheduler,
        "JOBS",
        (
            scheduler.JobSpec("golden_hour", fine, {"hour": 10}),
            scheduler.JobSpec("water", broken, {"hour": 9}),
        ),
    )
    built = scheduler.build_scheduler(sessions)
    by_id = {j.id: j for j in built.get_jobs()}

    asyncio.run(by_id["golden_hour"].func())
    asyncio.run(by_id["water"].func())

    assert seen == [sessions]
    assert "water failed: RuntimeError" in loud_logs.text
    assert "secret detail" not in loud_logs.text
