import json
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import ExitStack

import anyio
import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession

from app.main import create_app
from app.oscar.hub import Limits, Nominee, Show
from app.oscar.runtime import OscarConfig, OscarRuntime
from tests.auth.helpers import ORIGIN, FakeChecker, make_settings
from tests.oscar.ws_support import PATIENCE_S, Tracked, finished

WS_PATH = "/oscar/ws"


class Closed(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(code)
        self.code = code


def nominee(user_id: int, name: str, rank: int, display: str) -> Nominee:
    return Nominee(user_id, name, f"https://t.me/{name}.jpg", display, rank, rank == 1)


def podium(code: str, title: str, *rows: Nominee) -> Show:
    return Show(2026, code, title, "crown", "log totali", rows)


GOLD = podium(
    "trono_oro",
    "Trono d'Oro",
    nominee(1, "Ann", 1, "504"),
    nominee(2, "Bea", 2, "400"),
    nominee(3, "Cleo", 3, "300"),
)


class Sock:
    """One client of the ceremony; recv() never waits forever."""

    def __init__(self, ws: WebSocketTestSession, role: str = "?", user_id: int = 0) -> None:
        self.ws, self.role, self.user_id = ws, role, user_id
        self.id = ""
        self.closed = False

    def send(self, **message: object) -> None:
        self.ws.send_json(message)

    def send_text(self, text: str) -> None:
        self.ws.send_text(text)

    def send_bytes(self, data: bytes) -> None:
        self.ws.send_bytes(data)

    def close(self) -> None:
        self.closed = True
        self.ws.close(1000)

    def recv(self) -> dict:
        async def one() -> dict:
            with anyio.fail_after(PATIENCE_S):
                return await self.ws._send_rx.receive()

        message = self.ws.portal.call(one)
        if message["type"] == "websocket.close":
            raise Closed(message["code"])
        return json.loads(message["text"])

    def close_code(self) -> int:
        """Skip whatever is still queued and return the code the server closed with."""
        while True:
            try:
                self.recv()
            except Closed as closed:
                self.closed = True
                return closed.code

    def until(self, kind: str) -> list[dict]:
        seen = []
        while True:
            seen.append(self.recv())
            if seen[-1]["type"] == kind:
                return seen


class Stage:
    def __init__(
        self,
        client: TestClient,
        runtime: OscarRuntime,
        stack: ExitStack,
        loader: "FakeLoader",
    ) -> None:
        self.client, self.runtime, self.stack, self.loader = client, runtime, stack, loader
        self.socks: list[Sock] = []

    def connect(
        self,
        role: str,
        user_id: int = 100,
        name: str | None = None,
        *,
        origin: str = ORIGIN,
        ticket: str | None = None,
    ) -> Sock:
        token = ticket or self.runtime.tickets.issue(
            user_id=user_id, name=name or f"user{user_id}", role=role
        )
        sock = self.raw(origin)
        sock.role, sock.user_id = role, user_id
        sock.send(type="hello", ticket=token)
        welcome = sock.recv()
        assert welcome["type"] == "welcome" and welcome["role"] == role
        sock.id = welcome["id"]
        assert sock.recv()["type"] == "theme"
        self.socks.append(sock)
        return sock

    def raw(self, origin: str | None = ORIGIN) -> Sock:
        """A socket that has not said hello; refused handshakes raise WebSocketDisconnect."""
        headers = {} if origin is None else {"origin": origin}
        session = self.client.websocket_connect(WS_PATH, headers=headers)
        return Sock(self.stack.enter_context(finished(session)))

    def settle(self, regia: Sock, *, computing: bool = False) -> dict[str, list[dict]]:
        """Everything every open socket was sent so far, by socket id.

        A theme flip goes to all, in order: reading each socket up to it proves nothing else is
        on its way, which is how the tests assert that something was NOT sent. The first flip
        shows the server has read every command sent so far; then the awards still being
        computed (unless `computing`, for the tests that hold one on purpose) are awaited, and
        a second flip collects their outcome.
        """
        seen = self._flip(regia)
        if not computing:
            deadline = time.monotonic() + PATIENCE_S
            while self.runtime._tasks:
                assert time.monotonic() < deadline, "an award is still being computed"
                time.sleep(0.005)
            for sock_id, messages in self._flip(regia).items():
                seen[sock_id] += messages
        return seen

    def _flip(self, regia: Sock) -> dict[str, list[dict]]:
        theme = "arcade" if self.runtime.hub.theme == "oscar" else "oscar"
        regia.send(type="theme", theme=theme)
        out = {}
        for sock in [s for s in self.socks if not s.closed]:
            out[sock.id] = sock.until("theme")
            assert out[sock.id][-1]["theme"] == theme
            out[sock.id].pop()
        return out

    def peers(self) -> int:
        return len(self.runtime.hub.peers)


class FakeLoader:
    """Stands in for the database; `hold` makes one award wait until released."""

    def __init__(self) -> None:
        self.shows: dict[tuple[int, str], Show] = {(2026, GOLD.code): GOLD}
        self.calls: list[tuple[int, str]] = []
        self.gates: dict[str, threading.Event] = {}

    def hold(self, code: str) -> threading.Event:
        self.gates[code] = threading.Event()
        return self.gates[code]

    def __call__(self, season: int, code: str) -> Show | None:
        self.calls.append((season, code))
        gate = self.gates.get(code)
        if gate is not None:
            assert gate.wait(PATIENCE_S)
        return self.shows.get((season, code))


@pytest.fixture
def loader() -> FakeLoader:
    return FakeLoader()


@pytest.fixture
def make_stage(loader: FakeLoader) -> Iterator[Callable[..., Stage]]:
    with ExitStack() as stack:

        def make(config: OscarConfig | None = None, **settings: object) -> Stage:
            app = create_app(make_settings(**settings), membership_checker=FakeChecker(True))
            app.state.oscar = OscarRuntime(
                allowed_origins=app.state.oscar._origins,
                loader=loader,
                config=config or OscarConfig(hello_timeout_s=0.5),
            )
            client = stack.enter_context(TestClient(Tracked(app)))
            return Stage(client, app.state.oscar, stack, loader)

        yield make


@pytest.fixture
def stage(make_stage: Callable[..., Stage]) -> Stage:
    return make_stage()


def small(**changes: object) -> OscarConfig:
    return OscarConfig(hello_timeout_s=0.5, **changes)


__all__ = ["GOLD", "Closed", "Limits", "OscarConfig", "Sock", "Stage", "small"]
