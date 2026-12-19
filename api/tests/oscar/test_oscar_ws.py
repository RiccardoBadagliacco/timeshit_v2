"""The ceremony over a real WebSocket (the ASGI app, not a browser), with a fake database."""

import time

import pytest
from starlette.websockets import WebSocketDisconnect

from app.oscar.hub import Limits
from app.oscar.runtime import MAX_MESSAGE_BYTES
from tests.auth.helpers import ORIGIN
from tests.oscar.conftest import nominee, podium, small


def eventually(check, patience: float = 3.0) -> None:
    deadline = time.monotonic() + patience
    while not check():
        assert time.monotonic() < deadline, "condition never became true"
        time.sleep(0.01)


# -- handshake ------------------------------------------------------------------------------


def test_a_ticket_opens_the_socket_with_the_role_it_was_issued_for(stage):
    for role in ("cam", "regia", "tv"):
        assert stage.connect(role, user_id=hash(role) % 1000).role == role


def test_the_hello_must_come_within_the_deadline(stage):
    sock = stage.raw()
    started = time.monotonic()
    assert sock.close_code() == 4401
    assert time.monotonic() - started < 3
    assert stage.peers() == 0


@pytest.mark.parametrize(
    "first",
    [
        {"type": "hello"},
        {"type": "hello", "ticket": None},
        {"type": "hello", "ticket": 5},
        {"type": "hello", "ticket": ["x"]},
        {"type": "hello", "ticket": "not-a-ticket"},
        {"type": "hello", "ticket": "x" * 70_000},
        {"type": "theme", "theme": "arcade"},
        {"type": "offer", "to": "x", "data": {}},
        {"type": "present", "season": 2026, "award": "trono_oro"},
        {"ticket": "whatever"},
        [],
    ],
)
def test_anything_but_a_good_hello_is_4401(stage, first):
    sock = stage.raw()
    sock.ws.send_json(first)
    assert sock.close_code() == 4401


@pytest.mark.parametrize("raw", ["not json", "", "{", "[1,2]", '"hello"', "NaN", '{"type":"hello"'])
def test_garbage_instead_of_a_hello_is_4401(stage, raw):
    sock = stage.raw()
    sock.send_text(raw)
    assert sock.close_code() == 4401


def test_a_binary_first_frame_is_4401(stage):
    sock = stage.raw()
    sock.send_bytes(b'{"type":"hello","ticket":"x"}')
    assert sock.close_code() == 4401


def test_a_ticket_is_single_use(stage):
    token = stage.runtime.tickets.issue(user_id=1, name="Ann", role="cam")
    first = stage.connect("cam", ticket=token)
    sock = stage.raw()
    sock.send(type="hello", ticket=token)
    assert sock.close_code() == 4401
    assert first.id


def test_an_expired_ticket_is_4401(make_stage):
    now = [100.0]
    stage = make_stage()
    stage.runtime.tickets._clock = lambda: now[0]
    token = stage.runtime.tickets.issue(user_id=1, name="Ann", role="cam")
    now[0] += 31
    sock = stage.raw()
    sock.send(type="hello", ticket=token)
    assert sock.close_code() == 4401


def test_every_kind_of_bad_ticket_gets_the_same_answer(stage):
    used = stage.runtime.tickets.issue(user_id=1, name="Ann", role="cam")
    stage.connect("cam", ticket=used)
    answers = set()
    for token in (used, "unknown", "", "x" * 300):
        sock = stage.raw()
        sock.send(type="hello", ticket=token)
        message = sock.ws.receive()
        answers.add((message["type"], message.get("code"), message.get("reason")))
    assert answers == {("websocket.close", 4401, "")}


@pytest.mark.parametrize(
    "origin",
    [
        None,
        "",
        "null",
        "https://evil.example",
        ORIGIN + ".evil.example",
        ORIGIN + "/",
        "http://pooplog.example",
    ],
)
def test_a_wrong_or_missing_origin_is_refused_before_accepting(stage, origin):
    token = stage.runtime.tickets.issue(user_id=1, name="Ann", role="cam")
    with pytest.raises(WebSocketDisconnect) as refused:
        stage.raw(origin=origin)
    assert refused.value.code != 4401
    assert stage.peers() == 0
    assert stage.connect("cam", ticket=token)


def test_the_dev_frontend_is_an_allowed_origin_only_in_dev(make_stage):
    dev = make_stage(ENV="dev", COOKIE_SECURE=False)
    assert dev.connect("cam", origin="http://localhost:3000")
    prod = make_stage()
    with pytest.raises(WebSocketDisconnect):
        prod.raw(origin="http://localhost:3000")


def test_the_role_is_the_ticket_and_never_what_the_client_says(stage):
    cam, tv, regia = stage.connect("cam", 1), stage.connect("tv", 2), stage.connect("regia", 3)
    stage.settle(regia)
    cam.send(type="hello", role="regia", ticket="whatever")
    cam.send(type="present", season=2026, award="trono_oro", role="regia")
    cam.send(type="theme", theme="arcade", role="regia")
    cam.send(type="reveal")
    cam.send(type="clear")
    cam.send(type="live", cam=cam.id)
    tv.send(type="present", season=2026, award="trono_oro")
    tv.send(type="live", cam=cam.id)
    seen = stage.settle(regia)
    assert seen == {cam.id: [], tv.id: [], regia.id: []}
    assert stage.runtime.hub.scene == "idle" and stage.loader.calls == []


# -- limits ---------------------------------------------------------------------------------


@pytest.mark.parametrize("role, limit", [("cam", 30), ("tv", 3), ("regia", 5)])
def test_the_roles_are_capped_and_the_overflow_is_4429(stage, role, limit):
    socks = [stage.connect(role, user_id=n) for n in range(limit)]
    token = stage.runtime.tickets.issue(user_id=999, name="Late", role=role)
    sock = stage.raw()
    sock.send(type="hello", ticket=token)
    assert sock.close_code() == 4429
    assert stage.peers() == limit
    socks[0].close()
    eventually(lambda: stage.peers() == limit - 1)
    assert stage.connect(role, user_id=999)


def test_a_second_cam_of_the_same_user_replaces_the_first_with_4409(stage):
    regia, tv = stage.connect("regia", 1), stage.connect("tv", 2)
    first = stage.connect("cam", 10, "Ann")
    stage.settle(regia)
    second = stage.connect("cam", 10, "Ann")
    assert first.close_code() == 4409
    seen = stage.settle(regia)
    assert {"type": "bye", "peer": first.id} in seen[tv.id]
    assert seen[tv.id][-1] == {
        "type": "cams",
        "cams": [{"id": second.id, "user_id": 10, "name": "Ann"}],
    }
    assert {"type": "start", "peer": tv.id} in seen[second.id]
    assert stage.peers() == 3


def test_a_user_can_be_cam_and_regia_together(stage):
    regia = stage.connect("regia", 5)
    stage.connect("cam", 5)
    stage.settle(regia)
    assert stage.peers() == 2


def test_sockets_that_have_not_said_hello_are_capped_and_the_cap_frees_up(make_stage):
    stage = make_stage(small(max_pending=2))
    waiting = [stage.raw(), stage.raw()]
    with pytest.raises(WebSocketDisconnect):
        stage.raw()
    waiting[0].send(type="hello", ticket="nope")
    assert waiting[0].close_code() == 4401
    assert stage.connect("cam", 1)


def test_handshakes_from_one_address_are_limited(make_stage):
    stage = make_stage(small(handshakes_per_min=3))
    for n in range(3):
        stage.connect("cam", n)
    with pytest.raises(WebSocketDisconnect):
        stage.raw()


def test_a_connection_that_floods_is_closed_with_4429_and_forgotten(make_stage):
    stage = make_stage(small(limits=Limits(message_burst=20, message_per_s=1)))
    regia, tv = stage.connect("regia", 1), stage.connect("tv", 2)
    cam = stage.connect("cam", 3)
    for _ in range(40):
        cam.send(type="offer", to=tv.id, data={})
    assert cam.close_code() == 4429
    eventually(lambda: stage.peers() == 2)
    seen = stage.settle(regia)
    assert {"type": "bye", "peer": cam.id} in seen[tv.id]


def test_a_normal_burst_of_ice_candidates_is_fine(stage):
    regia, tv, cam = stage.connect("regia", 1), stage.connect("tv", 2), stage.connect("cam", 3)
    stage.settle(regia)
    for n in range(60):
        cam.send(type="ice", to=tv.id, data={"candidate": f"c{n}"})
    seen = stage.settle(regia)
    assert [m["data"]["candidate"] for m in seen[tv.id]] == [f"c{n}" for n in range(60)]


def test_a_message_of_exactly_64_kib_is_read_and_one_byte_more_closes_with_1009(stage):
    cam, tv = stage.connect("cam", 1), stage.connect("tv", 2)
    stage.settle(stage.connect("regia", 3))
    padding = MAX_MESSAGE_BYTES - len('{"type":"offer","to":"' + tv.id + '","data":{"x":""}}')
    exact = f'{{"type":"offer","to":"{tv.id}","data":{{"x":"{"a" * padding}"}}}}'
    assert len(exact.encode()) == MAX_MESSAGE_BYTES
    cam.send_text(exact)
    assert tv.recv()["data"]["x"] == "a" * padding
    cam.send_text(exact.replace('"x":"', '"x":"a'))
    assert cam.close_code() == 1009


def test_an_oversized_message_made_of_multibyte_text_is_measured_in_bytes(stage):
    cam = stage.connect("cam", 1)
    cam.send_text('{"type":"offer","to":"x","data":{"x":"' + "è" * (MAX_MESSAGE_BYTES // 2) + '"}}')
    assert cam.close_code() == 1009


@pytest.mark.parametrize(
    "junk",
    [
        "not json",
        "",
        "[1]",
        "5",
        "null",
        '"offer"',
        "NaN",
        '{"type":NaN}',
        "[" * 30_000,
        "9" * 20_000,
    ],
)
def test_junk_after_login_is_ignored_and_the_connection_stays_up(stage, junk):
    regia, cam = stage.connect("regia", 1), stage.connect("cam", 2)
    cam.send_text(junk)
    cam.send_bytes(b"\x00\x01")
    regia.send_text(junk)
    seen = stage.settle(regia)
    assert seen[regia.id] == [] or all(m["type"] != "error" for m in seen[regia.id])
    assert stage.peers() == 2


# -- relay ----------------------------------------------------------------------------------


def test_offers_answers_and_ice_flow_between_a_cam_and_a_tv_only(stage):
    regia, tv, cam, cam2 = (
        stage.connect("regia", 1),
        stage.connect("tv", 2),
        stage.connect("cam", 3),
        stage.connect("cam", 4),
    )
    stage.settle(regia)
    cam.send(type="offer", to=tv.id, data={"sdp": "o"})
    tv.send(type="answer", to=cam.id, data={"sdp": "a"})
    cam.send(type="ice", to=tv.id, data={"candidate": "c"})
    cam.send(type="offer", to=cam2.id, data={})
    cam.send(type="offer", to=regia.id, data={})
    regia.send(type="offer", to=tv.id, data={})
    regia.send(type="answer", to=cam.id, data={})
    tv.send(type="answer", to=regia.id, data={})
    seen = stage.settle(regia)
    assert seen[tv.id] == [
        {"type": "offer", "from": cam.id, "data": {"sdp": "o"}},
        {"type": "ice", "from": cam.id, "data": {"candidate": "c"}},
    ]
    assert seen[cam.id] == [{"type": "answer", "from": tv.id, "data": {"sdp": "a"}}]
    assert seen[cam2.id] == [] and seen[regia.id] == []


def test_a_cam_that_leaves_is_forgotten_and_the_tv_is_told(stage):
    regia, tv, cam = stage.connect("regia", 1), stage.connect("tv", 2), stage.connect("cam", 3)
    stage.settle(regia)
    cam.close()
    eventually(lambda: stage.peers() == 2)
    seen = stage.settle(regia)
    assert seen[tv.id] == [
        {"type": "bye", "peer": cam.id},
        {"type": "cams", "cams": []},
    ]
    assert seen[regia.id] == [{"type": "cams", "cams": []}]


def test_a_tv_that_leaves_tells_the_cams_and_the_regia_count(stage):
    regia, tv, cam = stage.connect("regia", 1), stage.connect("tv", 2), stage.connect("cam", 3)
    stage.settle(regia)
    tv.close()
    eventually(lambda: stage.peers() == 2)
    seen = stage.settle(regia)
    assert seen[cam.id] == [{"type": "bye", "peer": tv.id}]
    assert seen[regia.id] == [{"type": "tvs", "count": 0}]


def test_a_cam_is_told_to_call_the_tvs_already_there_and_the_ones_that_come(stage):
    tv1 = stage.connect("tv", 1)
    cam = stage.connect("cam", 2)
    assert cam.recv() == {"type": "start", "peer": tv1.id}
    tv2 = stage.connect("tv", 3)
    assert cam.recv() == {"type": "start", "peer": tv2.id}


def test_everything_is_cleaned_up_when_everyone_goes(stage):
    socks = [stage.connect(role, n) for n, role in enumerate(("regia", "tv", "cam", "cam"))]
    for sock in socks:
        sock.close()
    eventually(lambda: stage.peers() == 0)
    hub = stage.runtime.hub
    assert not hub._cam_of_user and not hub._cued and not hub._on_air


def test_a_connection_whose_outbox_overflows_is_closed_with_4429_without_hurting_others(make_stage):
    stage = make_stage(small(limits=Limits(outbox_messages=4)))
    tv = stage.connect("tv", 1)
    # welcome, theme, cams, state and tvs are five messages queued in one go.
    sock = stage.raw()
    sock.send(type="hello", ticket=stage.runtime.tickets.issue(user_id=2, name="R", role="regia"))
    assert sock.close_code() == 4429
    assert tv.recv()["type"] == "cams"
    assert stage.peers() == 1


# -- the ceremony ---------------------------------------------------------------------------


def nominees_of(state: dict) -> dict[str, tuple]:
    return {n["name"]: (n["rank"], n["display"], n["winner"]) for n in state["show"]["nominees"]}


def test_present_reveal_clear_end_to_end(stage):
    regia, tv = stage.connect("regia", 1), stage.connect("tv", 2)
    ann, bea, zed = (
        stage.connect("cam", 1, "Ann"),
        stage.connect("cam", 2, "Bea"),
        stage.connect("cam", 99, "Zed"),
    )
    stage.settle(regia)

    regia.send(type="present", season=2026, award="trono_oro")
    seen = stage.settle(regia)
    assert stage.loader.calls == [(2026, "trono_oro")]
    cue = {"type": "cue", "kind": "nominee", "category": "Trono d'Oro"}
    assert seen[ann.id] == [cue] and seen[bea.id] == [cue] and seen[zed.id] == []

    (full,) = [m for m in seen[regia.id] if m["type"] == "state"]
    assert nominees_of(full["state"]) == {
        "Ann": (1, "504", True),
        "Bea": (2, "400", False),
        "Cleo": (3, "300", False),
    }
    (hidden,) = [m for m in seen[tv.id] if m["type"] == "state"]
    assert nominees_of(hidden["state"]) == {
        "Ann": (None, None, False),
        "Bea": (None, None, False),
        "Cleo": (None, None, False),
    }
    assert "504" not in str(seen[tv.id]) and not any(
        m["type"] in ("cue", "win") for m in seen[tv.id]
    )

    regia.send(type="reveal")
    seen = stage.settle(regia)
    assert seen[ann.id] == [
        {"type": "onair", "on": True},
        {"type": "win", "category": "Trono d'Oro"},
    ]
    assert seen[bea.id] == [{"type": "cue", "kind": "clear"}]
    (revealed,) = [m for m in seen[tv.id] if m["type"] == "state"]
    assert revealed["state"]["scene"] == "winner"
    assert nominees_of(revealed["state"])["Ann"] == (1, "504", True)

    regia.send(type="live", cam=zed.id)
    seen = stage.settle(regia)
    assert seen[zed.id] == [{"type": "onair", "on": True}]
    assert {"type": "onair", "on": False} in seen[ann.id]

    zed.close()
    eventually(lambda: stage.runtime.hub.scene == "idle")
    seen = stage.settle(regia)
    assert [m for m in seen[tv.id] if m["type"] == "state"][-1]["state"]["scene"] == "idle"

    regia.send(type="clear")
    seen = stage.settle(regia)
    assert seen[ann.id] == [{"type": "cue", "kind": "clear"}, {"type": "onair", "on": False}]


def test_cams_never_get_a_state_or_a_cam_list(stage):
    regia, cam = stage.connect("regia", 1), stage.connect("cam", 2)
    regia.send(type="present", season=2026, award="trono_oro")
    regia.send(type="reveal")
    regia.send(type="clear")
    seen = stage.settle(regia)
    assert {m["type"] for m in seen[cam.id]} <= {"cue", "onair", "win"}


def test_an_unavailable_award_tells_only_the_asking_regia(stage):
    one, two, tv = stage.connect("regia", 1), stage.connect("regia", 2), stage.connect("tv", 3)
    stage.settle(one)
    one.send(type="present", season=1999, award="nope")
    seen = stage.settle(one)
    assert seen[one.id] == [{"type": "error", "code": "award_unavailable"}]
    assert seen[two.id] == [] and seen[tv.id] == []
    assert stage.runtime.hub.scene == "idle"


def test_a_crashing_loader_is_an_unavailable_award_and_not_a_dead_socket(stage):
    def boom(season, code):
        raise RuntimeError("secret detail")

    stage.runtime._loader = boom
    regia = stage.connect("regia", 1)
    stage.settle(regia)
    regia.send(type="present", season=2026, award="trono_oro")
    assert stage.settle(regia)[regia.id] == [{"type": "error", "code": "award_unavailable"}]


def test_a_later_command_wins_over_a_present_still_computing(stage):
    regia, tv, ann = stage.connect("regia", 1), stage.connect("tv", 2), stage.connect("cam", 1)
    stage.settle(regia)
    stage.loader.shows[(2026, "slow")] = podium("slow", "Lento", nominee(1, "Ann", 1, "9"))
    gate = stage.loader.hold("slow")
    regia.send(type="present", season=2026, award="slow")
    eventually(lambda: "slow" in [c for _, c in stage.loader.calls])
    regia.send(type="clear")
    stage.settle(regia, computing=True)
    gate.set()
    seen = stage.settle(regia)
    assert seen[regia.id] == [] and seen[tv.id] == [] and seen[ann.id] == []
    assert stage.runtime.hub.scene == "idle"


def test_a_present_waiting_behind_another_is_skipped_when_it_was_overtaken(stage):
    regia = stage.connect("regia", 1)
    stage.loader.shows[(2026, "slow")] = podium("slow", "Lento", nominee(1, "Ann", 1, "9"))
    stage.loader.shows[(2026, "last")] = podium("last", "Ultimo", nominee(2, "Bea", 1, "9"))
    gate = stage.loader.hold("slow")
    regia.send(type="present", season=2026, award="slow")
    eventually(lambda: stage.loader.calls == [(2026, "slow")])
    regia.send(type="present", season=2026, award="trono_oro")
    regia.send(type="present", season=2026, award="last")
    stage.settle(regia, computing=True)
    gate.set()
    stage.settle(regia)
    assert stage.runtime.hub.show.code == "last"
    assert stage.loader.calls == [(2026, "slow"), (2026, "last")]


def test_while_an_award_is_computing_the_regia_can_still_command_the_rest(stage):
    regia = stage.connect("regia", 1)
    stage.loader.shows[(2026, "slow")] = podium("slow", "Lento", nominee(2, "Bea", 1, "9"))
    gate = stage.loader.hold("slow")
    regia.send(type="present", season=2026, award="slow")
    regia.send(type="theme", theme="arcade")
    assert regia.until("theme")[-1]["theme"] == "arcade"
    gate.set()
    stage.settle(regia)
    assert stage.runtime.hub.scene == "nominees"


def test_late_joiners_get_the_state_and_the_cue_that_apply_to_them(stage):
    regia = stage.connect("regia", 1)
    regia.send(type="present", season=2026, award="trono_oro")
    stage.settle(regia)
    tv = stage.connect("tv", 2)
    state = [m for m in tv.until("state")][-1]["state"]
    assert state["scene"] == "nominees"
    assert nominees_of(state)["Ann"] == (None, None, False)
    ann = stage.connect("cam", 1, "Ann")
    assert ann.until("cue")[-1] == {"type": "cue", "kind": "nominee", "category": "Trono d'Oro"}
    regia.send(type="reveal")
    stage.settle(regia)
    late_tv = stage.connect("tv", 3)
    assert nominees_of(late_tv.until("state")[-1]["state"])["Ann"] == (1, "504", True)
    again = stage.connect("cam", 1, "Ann")
    assert again.until("win")[-2:] == [
        {"type": "onair", "on": True},
        {"type": "win", "category": "Trono d'Oro"},
    ]


def test_ties_put_every_winner_on_air(stage):
    stage.loader.shows[(2026, "tie")] = podium(
        "tie",
        "Pari",
        nominee(1, "Ann", 1, "5"),
        nominee(2, "Bea", 1, "5"),
        nominee(3, "Cleo", 2, "4"),
    )
    regia, tv = stage.connect("regia", 1), stage.connect("tv", 2)
    ann, bea, cleo = stage.connect("cam", 1), stage.connect("cam", 2), stage.connect("cam", 3)
    regia.send(type="present", season=2026, award="tie")
    stage.settle(regia)
    regia.send(type="reveal")
    seen = stage.settle(regia)
    for winner in (ann, bea):
        assert {"type": "onair", "on": True} in seen[winner.id]
    assert seen[cleo.id] == [{"type": "cue", "kind": "clear"}]
    state = [m for m in seen[tv.id] if m["type"] == "state"][-1]["state"]
    assert sorted(n for n, (_, _, w) in nominees_of(state).items() if w) == ["Ann", "Bea"]


def test_nothing_secret_reaches_the_logs(stage, caplog):
    caplog.set_level("DEBUG")
    token = stage.runtime.tickets.issue(user_id=1, name="Ann Segreta", role="cam")
    cam = stage.connect("cam", 1, ticket=token)
    tv = stage.connect("tv", 2)
    cam.send(type="offer", to=tv.id, data={"sdp": "v=0 candidate:SECRET-ICE"})
    cam.send_text("not json SECRET-JUNK")
    sock = stage.raw()
    sock.send(type="hello", ticket="BAD-TICKET-VALUE")
    sock.close_code()
    stage.runtime._loader = lambda *_: (_ for _ in ()).throw(RuntimeError("Ann Segreta"))
    regia = stage.connect("regia", 3)
    regia.send(type="present", season=2026, award="trono_oro")
    stage.settle(regia)
    logged = "\n".join(r.getMessage() for r in caplog.records)
    for secret in (
        token,
        "Ann Segreta",
        "SECRET-ICE",
        "SECRET-JUNK",
        "BAD-TICKET-VALUE",
        cam.id,
        tv.id,
    ):
        assert secret not in logged
