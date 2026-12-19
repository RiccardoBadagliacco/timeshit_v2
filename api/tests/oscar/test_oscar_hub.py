"""The ceremony's state machine, with no sockets: who is connected and what goes to whom."""

import json
import random

import pytest

from app.oscar.hub import (
    MAX_CAMS,
    MAX_REGIAS,
    MAX_TVS,
    Hub,
    Limits,
    Nominee,
    Peer,
    Show,
)

SPOILERS = ("rank", "display", "winner")


def nominee(user_id: int, name: str, rank: int, display: str | None = None) -> Nominee:
    return Nominee(
        user_id=user_id,
        name=name,
        photo_url=None,
        display=display or str(100 - rank),
        rank=rank,
        winner=rank == 1,
    )


def podium(*rows: Nominee, code: str = "trono_oro", title: str = "Trono d'Oro") -> Show:
    return Show(
        season=2026, code=code, title=title, icon="crown", subtitle="log totali", nominees=rows
    )


GOLD = podium(nominee(1, "Ann", 1), nominee(2, "Bea", 2), nominee(3, "Cleo", 3))
TIE = podium(nominee(1, "Ann", 1), nominee(2, "Bea", 1), nominee(3, "Cleo", 2))


def read(peer: Peer) -> list[dict]:
    return [json.loads(m) for m in peer.drain()]


def kinds(peer: Peer) -> list[str]:
    return [m["type"] for m in read(peer)]


class Room:
    """A hub plus helpers: ids are the users' ids, so cam 1 is Ann's phone."""

    def __init__(self) -> None:
        self.hub = Hub(rng=random.Random(7))
        self.cams: dict[int, Peer] = {}

    def join(self, role: str, user_id: int = 100, name: str = "x") -> Peer:
        peer = self.hub.join(role=role, user_id=user_id, name=name)
        assert peer is not None
        if role == "cam":
            self.cams[user_id] = peer
        return peer

    def cam(self, user_id: int, name: str | None = None) -> Peer:
        return self.join("cam", user_id, name or f"u{user_id}")

    def present(self, regia: Peer, show: Show = GOLD) -> None:
        request = self.hub.handle(regia, {"type": "present", "season": 2026, "award": show.code})
        assert request is not None
        self.hub.complete_present(request, show)

    def send(self, peer: Peer, **message: object) -> None:
        assert self.hub.handle(peer, message) is None


@pytest.fixture
def room() -> Room:
    return Room()


def test_welcome_and_theme_go_to_everyone_who_joins(room):
    for role in ("cam", "regia", "tv"):
        first = read(room.join(role))[:2]
        assert first[0]["type"] == "welcome" and first[0]["role"] == role
        assert first[0]["id"]
        assert first[1] == {"type": "theme", "theme": "oscar"}


def test_connection_ids_are_distinct(room):
    ids = {room.join("regia").id for _ in range(MAX_REGIAS)}
    assert len(ids) == MAX_REGIAS


def test_regia_and_tv_get_cams_and_state_on_join_and_cams_never_do(room):
    cam = room.cam(1, "Ann")
    assert set(kinds(cam)) == {"welcome", "theme"}
    regia = read(room.join("regia"))
    tv = read(room.join("tv"))
    for joined in (regia, tv):
        assert {"type": "cams", "cams": [{"id": cam.id, "user_id": 1, "name": "Ann"}]} in joined
        state = next(m for m in joined if m["type"] == "state")["state"]
        assert state == {"seq": 0, "scene": "idle", "cam": None, "show": None}


def test_only_the_regia_hears_about_tvs(room):
    regia = room.join("regia")
    read(regia)
    tv = room.join("tv")
    assert {"type": "tvs", "count": 1} in read(regia)
    assert "tvs" not in kinds(tv)
    room.hub.leave(tv)
    assert read(regia) == [{"type": "tvs", "count": 0}]
    assert "tvs" in kinds(room.join("regia"))


def test_a_cam_joining_or_leaving_updates_regia_and_tv_only(room):
    regia, tv, other = room.join("regia"), room.join("tv"), room.cam(9)
    for p in (regia, tv, other):
        read(p)
    cam = room.cam(1, "Ann")
    for watcher in (regia, tv):
        assert [m for m in read(watcher) if m["type"] == "cams"][-1]["cams"] == [
            {"id": other.id, "user_id": 9, "name": "u9"},
            {"id": cam.id, "user_id": 1, "name": "Ann"},
        ]
    assert "cams" not in kinds(other)
    room.hub.leave(cam)
    assert [m for m in read(regia) if m["type"] == "cams"][-1]["cams"] == [
        {"id": other.id, "user_id": 9, "name": "u9"}
    ]


def test_a_cam_is_told_to_call_every_tv_and_every_tv_is_called_by_every_cam(room):
    tv1 = room.join("tv")
    cam = room.cam(1)
    assert {"type": "start", "peer": tv1.id} in read(cam)
    tv2 = room.join("tv")
    assert read(cam) == [{"type": "start", "peer": tv2.id}]
    regia = room.join("regia")
    assert "start" not in kinds(regia)
    assert room.hub.peers[cam.id] is cam


def test_regia_is_never_a_relay_target_nor_called(room):
    regia, cam = room.join("regia"), room.cam(1)
    read(regia), read(cam)
    room.send(cam, type="offer", to=regia.id, data={"sdp": "x"})
    room.send(regia, type="answer", to=cam.id, data={"sdp": "x"})
    assert read(regia) == [] and read(cam) == []


def test_bye_goes_to_the_other_side_when_a_peer_leaves(room):
    tv, cam, regia = room.join("tv"), room.cam(1), room.join("regia")
    for p in (tv, cam, regia):
        read(p)
    room.hub.leave(cam)
    assert {"type": "bye", "peer": cam.id} in read(tv)
    assert "bye" not in kinds(regia)
    cam2 = room.cam(2)
    read(cam2), read(tv)
    room.hub.leave(tv)
    assert read(cam2) == [{"type": "bye", "peer": tv.id}]


def test_leaving_twice_is_harmless(room):
    cam, regia = room.cam(1), room.join("regia")
    read(regia)
    room.hub.leave(cam)
    room.hub.leave(cam)
    assert [m["type"] for m in read(regia)] == ["cams"]
    assert cam.id not in room.hub.peers


@pytest.mark.parametrize("role, limit", [("cam", MAX_CAMS), ("tv", MAX_TVS), ("regia", MAX_REGIAS)])
def test_roles_are_capped(room, role, limit):
    assert (MAX_CAMS, MAX_TVS, MAX_REGIAS) == (30, 3, 5)
    for n in range(limit):
        assert room.hub.join(role=role, user_id=n, name="x") is not None
    assert room.hub.join(role=role, user_id=limit, name="x") is None
    assert len([p for p in room.hub.peers.values() if p.role == role]) == limit


def test_the_cam_cap_does_not_count_the_cam_a_user_is_replacing(room):
    for n in range(MAX_CAMS):
        room.cam(n)
    assert room.hub.join(role="cam", user_id=999, name="x") is None
    fresh = room.hub.join(role="cam", user_id=0, name="x")
    assert fresh is not None
    assert len([p for p in room.hub.peers.values() if p.role == "cam"]) == MAX_CAMS


def test_a_failed_join_leaves_everything_as_it_was(room):
    for n in range(MAX_CAMS):
        room.cam(n)
    before = dict(room.hub.peers)
    assert room.hub.join(role="cam", user_id=999, name="x") is None
    assert room.hub.peers == before


def test_a_second_cam_of_the_same_user_replaces_the_first_with_4409(room):
    tv = room.join("tv")
    first = room.cam(1, "Ann")
    read(tv)
    second = room.cam(1, "Ann")
    assert first.close_code == 4409 and first.gone
    assert second.close_code is None
    assert first.id not in room.hub.peers
    messages = read(tv)
    assert {"type": "bye", "peer": first.id} in messages
    assert [m for m in messages if m["type"] == "cams"][-1]["cams"] == [
        {"id": second.id, "user_id": 1, "name": "Ann"}
    ]
    assert first.drain() == []


def test_one_user_may_be_cam_and_regia_at_once(room):
    cam = room.cam(1)
    regia = room.join("regia", user_id=1)
    assert cam.close_code is None and regia.close_code is None


def test_regia_and_tv_are_not_replaced_by_same_user_connections(room):
    a, b = room.join("tv", user_id=1), room.join("tv", user_id=1)
    assert a.close_code is None and b.close_code is None


def test_relay_goes_only_between_a_cam_and_a_tv(room):
    cam, tv, cam2, tv2 = room.cam(1), room.join("tv"), room.cam(2), room.join("tv")
    for p in (cam, tv, cam2, tv2):
        read(p)
    room.send(cam, type="offer", to=tv.id, data={"sdp": "o"})
    assert read(tv) == [{"type": "offer", "from": cam.id, "data": {"sdp": "o"}}]
    room.send(tv, type="answer", to=cam.id, data={"sdp": "a"})
    assert read(cam) == [{"type": "answer", "from": tv.id, "data": {"sdp": "a"}}]
    room.send(cam, type="ice", to=tv.id, data={"candidate": "c"})
    assert kinds(tv) == ["ice"]
    room.send(cam, type="offer", to=cam2.id, data={})
    room.send(tv, type="answer", to=tv2.id, data={})
    assert read(cam2) == [] and read(tv2) == []


@pytest.mark.parametrize(
    "extra",
    [
        {"to": "nobody", "data": {}},
        {"to": 5, "data": {}},
        {"to": ["x"], "data": {}},
        {"to": None, "data": {}},
        {"data": {}},
        {"to": "TV", "data": "text"},
        {"to": "TV", "data": [1]},
        {"to": "TV", "data": None},
        {"to": "TV"},
    ],
)
def test_malformed_relays_are_ignored(room, extra):
    cam, tv = room.cam(1), room.join("tv")
    read(cam), read(tv)
    message = {k: (tv.id if v == "TV" else v) for k, v in extra.items()}
    room.send(cam, type="offer", **message)
    assert read(tv) == []


def test_a_peer_cannot_forge_who_a_relay_is_from(room):
    cam, tv = room.cam(1), room.join("tv")
    read(tv)
    room.send(cam, type="offer", to=tv.id, data={}, **{"from": "someone-else"})
    assert read(tv)[0]["from"] == cam.id


@pytest.mark.parametrize("command", ["present", "reveal", "clear", "live", "theme"])
@pytest.mark.parametrize("role", ["cam", "tv"])
def test_commands_from_a_cam_or_a_tv_are_ignored(room, role, command):
    peer = room.join(role, 5)
    regia, cam = room.join("regia"), room.cam(1)
    for p in (peer, regia, cam):
        read(p)
    message = {
        "type": command,
        "season": 2026,
        "award": "trono_oro",
        "cam": cam.id,
        "theme": "arcade",
    }
    assert room.hub.handle(peer, message) is None
    assert read(regia) == [] and read(cam) == [] and room.hub.scene == "idle"
    assert room.hub.theme == "oscar"


@pytest.mark.parametrize(
    "message",
    [
        {},
        {"type": 5},
        {"type": ["offer"]},
        {"type": "nope"},
        {"type": "hello", "ticket": "x"},
        {"type": "present"},
        {"type": "present", "season": "2026", "award": "trono_oro"},
        {"type": "present", "season": True, "award": "trono_oro"},
        {"type": "present", "season": 2026, "award": 5},
        {"type": "present", "season": 2026, "award": ""},
        {"type": "present", "season": 2026, "award": "x" * 65},
        {"type": "live"},
        {"type": "live", "cam": 5},
        {"type": "live", "cam": ["a"]},
        {"type": "live", "cam": "missing"},
        {"type": "theme"},
        {"type": "theme", "theme": "neon"},
        {"type": "theme", "theme": ["oscar"]},
    ],
)
def test_malformed_regia_messages_are_ignored(room, message):
    regia, cam = room.join("regia"), room.cam(1)
    read(regia), read(cam)
    assert room.hub.handle(regia, message) is None
    assert read(regia) == [] and read(cam) == []
    assert (room.hub.scene, room.hub.seq) == ("idle", 0)


def test_a_regia_cannot_go_live_on_a_tv_or_a_regia(room):
    regia, tv = room.join("regia"), room.join("tv")
    read(regia)
    room.send(regia, type="live", cam=tv.id)
    room.send(regia, type="live", cam=regia.id)
    assert room.hub.scene == "idle"


def test_theme_reaches_everyone_and_late_joiners(room):
    regia, cam, tv = room.join("regia"), room.cam(1), room.join("tv")
    for p in (regia, cam, tv):
        read(p)
    room.send(regia, type="theme", theme="arcade")
    for p in (regia, cam, tv):
        assert read(p) == [{"type": "theme", "theme": "arcade"}]
    assert read(room.cam(2))[1] == {"type": "theme", "theme": "arcade"}


def test_present_asks_for_the_award_and_shows_nominees_without_spoilers_to_tv(room):
    regia, tv = room.join("regia"), room.join("tv")
    read(regia), read(tv)
    request = room.hub.handle(regia, {"type": "present", "season": 2026, "award": "trono_oro"})
    assert (request.season, request.code, request.requester) == (2026, "trono_oro", regia.id)
    assert read(regia) == [] and room.hub.seq == 0
    room.hub.complete_present(request, GOLD)

    full = [m for m in read(regia) if m["type"] == "state"][0]["state"]
    assert full["seq"] == 1 and full["scene"] == "nominees" and full["cam"] is None
    assert full["show"]["title"] == "Trono d'Oro"
    assert {
        (n["name"], n["rank"], n["display"], n["winner"]) for n in full["show"]["nominees"]
    } == {
        ("Ann", 1, "99", True),
        ("Bea", 2, "98", False),
        ("Cleo", 3, "97", False),
    }
    hidden = [m for m in read(tv) if m["type"] == "state"][0]["state"]
    assert hidden["scene"] == "nominees"
    assert {n["name"] for n in hidden["show"]["nominees"]} == {"Ann", "Bea", "Cleo"}
    for n in hidden["show"]["nominees"]:
        assert (n["rank"], n["display"], n["winner"]) == (None, None, False)
    assert set(hidden["show"]) == set(full["show"])


def test_nothing_on_the_tvs_wire_spoils_the_winner_before_the_reveal(room):
    regia, tv = room.join("regia"), room.join("tv")
    room.cam(1, "Ann")
    room.present(regia, TIE)
    raw = "".join(tv.drain())
    assert '"rank":1' not in raw and '"winner":true' not in raw
    for number in ("99", "98", "97"):
        assert f'"{number}"' not in raw


def test_a_tv_that_joins_late_is_also_kept_in_the_dark_until_the_reveal(room):
    regia = room.join("regia")
    room.present(regia)
    late = room.join("tv")
    state = [m for m in read(late) if m["type"] == "state"][0]["state"]
    assert all(n["rank"] is None and n["display"] is None for n in state["show"]["nominees"])
    room.send(regia, type="reveal")
    revealed = [m for m in read(late) if m["type"] == "state"][-1]["state"]
    assert revealed["scene"] == "winner"
    assert {
        (n["name"], n["rank"], n["display"], n["winner"]) for n in revealed["show"]["nominees"]
    } == {
        ("Ann", 1, "99", True),
        ("Bea", 2, "98", False),
        ("Cleo", 3, "97", False),
    }


def test_the_order_is_shuffled_once_by_the_server_not_by_rank(room):
    outcomes = set()
    for seed in range(30):
        shuffled = Room()
        shuffled.hub = Hub(rng=random.Random(seed))
        regia = shuffled.join("regia")
        shuffled.present(regia)
        state = [m for m in read(regia) if m["type"] == "state"][-1]["state"]
        outcomes.add(tuple(n["name"] for n in state["show"]["nominees"]))
    assert len(outcomes) > 1
    regia, tv = room.join("regia"), room.join("tv")
    room.present(regia)
    a = [m for m in read(regia) if m["type"] == "state"][-1]["state"]["show"]["nominees"]
    b = [m for m in read(tv) if m["type"] == "state"][-1]["state"]["show"]["nominees"]
    assert [n["name"] for n in a] == [n["name"] for n in b]
    room.send(regia, type="reveal")
    c = [m for m in read(tv) if m["type"] == "state"][-1]["state"]["show"]["nominees"]
    assert [n["name"] for n in a] == [n["name"] for n in c]


def test_a_failed_present_tells_only_the_asking_regia_and_changes_nothing(room):
    regia, other, tv = room.join("regia"), room.join("regia"), room.join("tv")
    for p in (regia, other, tv):
        read(p)
    request = room.hub.handle(regia, {"type": "present", "season": 1999, "award": "nope"})
    room.hub.complete_present(request, None)
    assert read(regia) == [{"type": "error", "code": "award_unavailable"}]
    assert read(other) == [] and read(tv) == []
    assert (room.hub.scene, room.hub.seq, room.hub.show) == ("idle", 0, None)


def test_a_failed_present_keeps_the_current_show(room):
    regia = room.join("regia")
    room.present(regia)
    read(regia)
    request = room.hub.handle(regia, {"type": "present", "season": 2026, "award": "x"})
    room.hub.complete_present(request, None)
    assert room.hub.scene == "nominees" and room.hub.seq == 1


def test_a_present_with_no_one_on_the_podium_is_a_failure(room):
    regia = room.join("regia")
    request = room.hub.handle(regia, {"type": "present", "season": 2026, "award": "x"})
    room.hub.complete_present(request, podium())
    assert kinds(regia)[-1] == "error" and room.hub.scene == "idle"


def test_a_later_command_wins_over_a_present_still_computing(room):
    regia, cam = room.join("regia"), room.cam(1)
    room.present(regia)
    request = room.hub.handle(regia, {"type": "present", "season": 2026, "award": "second"})
    room.send(regia, type="clear")
    for p in (regia, cam):
        read(p)
    assert not room.hub.is_current(request)
    room.hub.complete_present(request, podium(nominee(1, "Ann", 1), code="second"))
    assert room.hub.scene == "idle" and room.hub.show is None
    assert read(regia) == [] and read(cam) == []


def test_a_cam_leaving_does_not_cancel_a_present_still_computing(room):
    regia, cam = room.join("regia"), room.cam(1)
    room.send(regia, type="live", cam=cam.id)
    request = room.hub.handle(regia, {"type": "present", "season": 2026, "award": "a"})
    room.hub.leave(cam)
    assert room.hub.scene == "idle"
    room.hub.complete_present(request, GOLD)
    assert room.hub.scene == "nominees"


def test_every_accepted_state_command_overtakes_a_present(room):
    regia, cam = room.join("regia"), room.cam(1)
    room.present(regia)
    commands = [
        {"type": "reveal"},
        {"type": "clear"},
        {"type": "live", "cam": cam.id},
        {"type": "present", "season": 2026, "award": "b"},
    ]
    for command in commands:
        room.present(regia)
        request = room.hub.handle(regia, {"type": "present", "season": 2026, "award": "a"})
        room.hub.handle(regia, command)
        assert not room.hub.is_current(request), command


def test_the_last_of_two_presents_wins_whatever_order_they_finish_in(room):
    regia = room.join("regia")
    first = room.hub.handle(regia, {"type": "present", "season": 2026, "award": "a"})
    second = room.hub.handle(regia, {"type": "present", "season": 2026, "award": "b"})
    room.hub.complete_present(second, podium(nominee(1, "Ann", 1), code="b"))
    room.hub.complete_present(first, podium(nominee(2, "Bea", 1), code="a"))
    assert room.hub.show.code == "b" and room.hub.seq == 1


def test_a_failure_of_a_superseded_present_is_silent(room):
    regia = room.join("regia")
    first = room.hub.handle(regia, {"type": "present", "season": 2026, "award": "a"})
    room.hub.handle(regia, {"type": "present", "season": 2026, "award": "b"})
    read(regia)
    room.hub.complete_present(first, None)
    assert read(regia) == []


def test_an_ignored_command_does_not_cancel_a_present(room):
    regia = room.join("regia")
    request = room.hub.handle(regia, {"type": "present", "season": 2026, "award": "a"})
    room.send(regia, type="reveal")
    room.send(regia, type="live", cam="nobody")
    room.send(regia, type="theme", theme="arcade")
    room.hub.complete_present(request, GOLD)
    assert room.hub.scene == "nominees"


def test_a_present_whose_asker_left_still_applies_but_cannot_report_failure(room):
    regia = room.join("regia")
    request = room.hub.handle(regia, {"type": "present", "season": 2026, "award": "a"})
    room.hub.leave(regia)
    room.hub.complete_present(request, None)
    request = room.hub.handle(room.join("regia"), {"type": "present", "season": 2026, "award": "a"})
    room.hub.complete_present(request, GOLD)
    assert room.hub.scene == "nominees"


def test_reveal_only_works_from_nominees(room):
    regia, tv = room.join("regia"), room.join("tv")
    read(regia), read(tv)
    room.send(regia, type="reveal")
    assert room.hub.scene == "idle" and read(regia) == [] and read(tv) == []
    room.present(regia)
    room.send(regia, type="reveal")
    assert room.hub.scene == "winner"
    seq = room.hub.seq
    room.send(regia, type="reveal")
    assert room.hub.seq == seq


def test_open_takes_the_letter_out_without_spoiling_it_and_reveal_turns_it(room):
    regia, tv = room.join("regia"), room.join("tv")
    ann = room.cam(1, "Ann")
    room.send(regia, type="open")
    assert room.hub.scene == "idle"
    room.present(regia)
    read(tv), read(ann)
    room.send(regia, type="open")
    raw = "".join(tv.drain())
    assert '"scene":"envelope"' in raw
    assert '"rank":1' not in raw and '"winner":true' not in raw and '"99"' not in raw
    assert read(ann) == []
    seq = room.hub.seq
    room.send(regia, type="open")
    assert room.hub.seq == seq
    late = room.cam(2, "Bea")
    assert {"type": "cue", "kind": "nominee", "category": room.hub.show.title} in read(late)
    room.send(regia, type="reveal")
    assert room.hub.scene == "winner"


def test_only_the_regia_can_open(room):
    regia, tv, cam = room.join("regia"), room.join("tv"), room.cam(1)
    room.present(regia)
    for peer in (tv, cam):
        room.send(peer, type="open")
    assert room.hub.scene == "nominees"


def test_clear_goes_idle_from_anywhere_and_tvs_see_it(room):
    regia, tv = room.join("regia"), room.join("tv")
    room.present(regia)
    room.send(regia, type="reveal")
    read(tv)
    room.send(regia, type="clear")
    state = [m for m in read(tv) if m["type"] == "state"][-1]["state"]
    assert state["scene"] == "idle" and state["show"] is None and state["cam"] is None


def test_seq_grows_on_every_change(room):
    regia, cam = room.join("regia"), room.cam(1)
    seqs = [room.hub.seq]
    room.present(regia)
    seqs.append(room.hub.seq)
    room.send(regia, type="reveal")
    seqs.append(room.hub.seq)
    room.send(regia, type="live", cam=cam.id)
    seqs.append(room.hub.seq)
    room.send(regia, type="clear")
    seqs.append(room.hub.seq)
    assert seqs == [0, 1, 2, 3, 4]


def test_live_puts_one_cam_on_screen_and_drops_the_show(room):
    regia, tv = room.join("regia"), room.join("tv")
    cam, other = room.cam(1), room.cam(2)
    room.present(regia)
    for p in (regia, tv, cam, other):
        read(p)
    room.send(regia, type="live", cam=cam.id)
    state = [m for m in read(tv) if m["type"] == "state"][-1]["state"]
    assert state == {"seq": 2, "scene": "live", "cam": cam.id, "show": None}
    assert [m for m in read(regia) if m["type"] == "state"][-1]["state"] == state
    assert {"type": "onair", "on": True} in read(cam)
    assert {"type": "onair", "on": False} in read(other)


def test_a_cam_that_leaves_while_live_sends_the_scene_back_to_idle(room):
    regia, tv = room.join("regia"), room.join("tv")
    cam, other = room.cam(1), room.cam(2)
    room.send(regia, type="live", cam=cam.id)
    for p in (regia, tv):
        read(p)
    room.hub.leave(other)
    assert room.hub.scene == "live"
    for p in (regia, tv):
        read(p)
    room.hub.leave(cam)
    for p in (regia, tv):
        state = [m for m in read(p) if m["type"] == "state"][-1]["state"]
        assert (state["scene"], state["cam"], state["show"]) == ("idle", None, None)


def test_the_live_cam_being_replaced_by_its_own_user_also_goes_idle(room):
    regia = room.join("regia")
    cam = room.cam(1)
    room.send(regia, type="live", cam=cam.id)
    room.cam(1)
    assert room.hub.scene == "idle"


def test_a_cam_leaving_during_the_nominees_does_not_touch_the_scene(room):
    regia, cam = room.join("regia"), room.cam(1)
    room.present(regia)
    seq = room.hub.seq
    room.hub.leave(cam)
    assert (room.hub.scene, room.hub.seq) == ("nominees", seq)


def test_nominees_get_a_cue_and_nobody_else(room):
    regia = room.join("regia")
    ann, bea, zed = room.cam(1), room.cam(2), room.cam(99)
    for p in (ann, bea, zed):
        read(p)
    room.present(regia)
    cue = {"type": "cue", "kind": "nominee", "category": "Trono d'Oro"}
    assert read(ann) == [cue] and read(bea) == [cue] and read(zed) == []


def test_presenting_another_award_clears_the_cams_cued_before(room):
    regia = room.join("regia")
    ann, bea = room.cam(1), room.cam(2)
    room.present(regia)
    for p in (ann, bea):
        read(p)
    room.present(regia, podium(nominee(2, "Bea", 1), code="b", title="Kg Totali"))
    assert read(ann) == [{"type": "cue", "kind": "clear"}]
    assert read(bea) == [{"type": "cue", "kind": "nominee", "category": "Kg Totali"}]


def test_presenting_after_a_reveal_takes_the_winners_off_air(room):
    regia = room.join("regia")
    ann = room.cam(1)
    room.present(regia)
    room.send(regia, type="reveal")
    read(ann)
    room.present(regia, podium(nominee(1, "Ann", 2), nominee(2, "Bea", 1), code="b", title="B"))
    assert read(ann) == [
        {"type": "onair", "on": False},
        {"type": "cue", "kind": "nominee", "category": "B"},
    ]


def test_reveal_puts_the_winners_on_air_and_clears_everyone_else(room):
    regia = room.join("regia")
    ann, bea, zed = room.cam(1), room.cam(2), room.cam(99)
    room.present(regia)
    for p in (ann, bea, zed):
        read(p)
    room.send(regia, type="reveal")
    assert read(ann) == [{"type": "onair", "on": True}, {"type": "win", "category": "Trono d'Oro"}]
    assert read(bea) == [{"type": "cue", "kind": "clear"}]
    assert read(zed) == [{"type": "cue", "kind": "clear"}]


def test_a_tie_puts_every_winner_on_air(room):
    regia = room.join("regia")
    ann, bea, cleo = room.cam(1), room.cam(2), room.cam(3)
    room.present(regia, TIE)
    for p in (ann, bea, cleo):
        read(p)
    room.send(regia, type="reveal")
    for winner in (ann, bea):
        assert {"type": "onair", "on": True} in read(winner)
    assert read(cleo) == [{"type": "cue", "kind": "clear"}]
    state = room.hub.state_for("regia")
    assert [n["winner"] for n in state["show"]["nominees"] if n["rank"] == 1] == [True, True]


def test_a_winner_without_a_camera_is_simply_not_on_air(room):
    regia, bea = room.join("regia"), room.cam(2)
    room.present(regia)
    read(bea)
    room.send(regia, type="reveal")
    assert read(bea) == [{"type": "cue", "kind": "clear"}]


def test_clear_sends_cue_clear_and_off_air_to_every_cam(room):
    regia = room.join("regia")
    ann, zed = room.cam(1), room.cam(99)
    room.present(regia)
    room.send(regia, type="reveal")
    for p in (ann, zed):
        read(p)
    room.send(regia, type="clear")
    for p in (ann, zed):
        assert read(p) == [{"type": "cue", "kind": "clear"}, {"type": "onair", "on": False}]


def test_live_clears_cues_and_moves_the_air_to_the_chosen_cam(room):
    regia = room.join("regia")
    ann, bea, zed = room.cam(1), room.cam(2), room.cam(99)
    room.present(regia)
    for p in (ann, bea, zed):
        read(p)
    room.send(regia, type="live", cam=zed.id)
    assert read(zed) == [{"type": "onair", "on": True}]
    for p in (ann, bea):
        assert read(p) == [{"type": "cue", "kind": "clear"}, {"type": "onair", "on": False}]
    room.send(regia, type="live", cam=ann.id)
    assert read(ann) == [{"type": "onair", "on": True}]
    assert read(zed) == [{"type": "onair", "on": False}]
    assert read(bea) == [{"type": "onair", "on": False}]


def test_a_cam_joining_mid_show_gets_the_cue_that_applies_to_it(room):
    regia = room.join("regia")
    room.present(regia)
    nominated = read(room.cam(1))
    assert nominated[-1] == {"type": "cue", "kind": "nominee", "category": "Trono d'Oro"}
    assert kinds(room.cam(99)) == ["welcome", "theme"]
    room.send(regia, type="reveal")
    winner = read(room.cam(1))
    assert winner[-2:] == [
        {"type": "onair", "on": True},
        {"type": "win", "category": "Trono d'Oro"},
    ]
    loser = read(room.cam(2))
    assert [m["type"] for m in loser] == ["welcome", "theme"]
    room.send(regia, type="clear")
    assert kinds(room.cam(1)) == ["welcome", "theme"]


def test_a_late_cam_cued_as_nominee_is_cleared_by_the_next_present(room):
    regia = room.join("regia")
    room.present(regia)
    late = room.cam(1)
    read(late)
    room.present(regia, podium(nominee(2, "Bea", 1), code="b", title="B"))
    assert read(late) == [{"type": "cue", "kind": "clear"}]


def test_a_cam_that_left_is_not_cued_nor_cleared(room):
    regia, ann = room.join("regia"), room.cam(1)
    room.present(regia)
    read(ann)
    room.hub.leave(ann)
    room.send(regia, type="reveal")
    room.send(regia, type="clear")
    assert ann.drain() == []


def test_nobody_is_cued_by_a_connection_that_only_shares_a_name(room):
    regia = room.join("regia")
    impostor = room.cam(50, "Ann")
    read(impostor)
    room.present(regia)
    assert read(impostor) == []


def test_no_state_ever_reaches_a_cam(room):
    regia = room.join("regia")
    cam = room.cam(1)
    room.present(regia)
    room.send(regia, type="reveal")
    room.send(regia, type="live", cam=cam.id)
    room.send(regia, type="clear")
    assert "state" not in kinds(cam) and "cams" not in kinds(cam)


def flood_theme(
    room: Room, regia: Peer, *healthy: Peer, rounds: int = 400
) -> dict[str, list[dict]]:
    """Theme changes reach every peer; the healthy ones read theirs, the slow one never does."""
    seen: dict[str, list[dict]] = {p.id: [] for p in (regia, *healthy)}
    for n in range(rounds):
        room.send(regia, type="theme", theme=("arcade", "oscar")[n % 2])
        for peer in (regia, *healthy):
            seen[peer.id] += [json.loads(m) for m in peer.drain()]
    return seen


class TestSlowClients:
    def test_a_peer_that_never_reads_is_dropped_without_touching_the_others(self, room):
        regia, tv = room.join("regia"), room.join("tv")
        slow = room.cam(1)
        seen = flood_theme(room, regia, tv)
        assert slow.close_code == 4429
        assert slow.id not in room.hub.peers
        assert slow.drain() == []
        assert regia.close_code is None and tv.close_code is None
        assert {"type": "bye", "peer": slow.id} in seen[tv.id]
        assert [m for m in seen[regia.id] if m["type"] == "cams"][-1]["cams"] == []

    def test_the_byte_budget_drops_a_peer_before_the_message_count_does(self, room):
        regia = room.join("regia")
        tv, cam = room.join("tv"), room.cam(1)
        big = {"blob": "x" * 60_000}
        for _ in range(100):
            if tv.close_code is not None:
                break
            room.send(cam, type="offer", to=tv.id, data=big)
        assert tv.close_code == 4429
        assert len(tv.outbox) < 100
        assert regia.close_code is None and cam.close_code is None

    def test_a_dropped_peer_is_not_sent_anything_afterwards(self, room):
        regia = room.join("regia")
        slow = room.cam(1)
        flood_theme(room, regia)
        room.send(regia, type="theme", theme="arcade")
        assert slow.drain() == []

    def test_dropping_a_live_cam_for_overflow_also_ends_the_live(self, room):
        regia = room.join("regia")
        slow = room.cam(1)
        room.send(regia, type="live", cam=slow.id)
        flood_theme(room, regia)
        assert room.hub.scene == "idle"

    def test_a_peer_that_keeps_reading_is_never_dropped(self, room):
        regia, cam = room.join("regia"), room.cam(1)
        flood_theme(room, regia, cam, rounds=2000)
        assert cam.close_code is None and regia.close_code is None

    def test_a_flooding_peer_is_dropped_on_request(self, room):
        regia, tv, cam = room.join("regia"), room.join("tv"), room.cam(1)
        read(tv)
        room.hub.drop_flooder(cam)
        assert cam.close_code == 4429 and cam.id not in room.hub.peers
        assert {"type": "bye", "peer": cam.id} in read(tv)
        assert regia.close_code is None


def test_a_peer_gets_at_most_a_burst_of_messages_and_then_a_refill_over_time():
    now = [0.0]
    hub = Hub(clock=lambda: now[0], limits=Limits(message_burst=10, message_per_s=5))
    peer = hub.join(role="cam", user_id=1, name="x")
    assert [peer.allow_message() for _ in range(12)] == [True] * 10 + [False] * 2
    now[0] += 1.0
    assert [peer.allow_message() for _ in range(6)] == [True] * 5 + [False]


def test_wake_is_called_when_something_is_queued(room):
    woken = []
    regia = room.join("regia")
    cam = room.cam(1)
    cam.wake = lambda: woken.append(1)
    room.send(regia, type="theme", theme="arcade")
    assert woken


def test_no_message_leaves_with_nan(room):
    cam, tv = room.cam(1), room.join("tv")
    read(tv)
    room.send(cam, type="offer", to=tv.id, data={"x": float("nan")})
    assert read(tv) == []
