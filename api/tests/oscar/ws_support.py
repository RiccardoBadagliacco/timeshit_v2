"""Test-client helpers for sockets whose server side must finish its cleanup."""

import threading
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager

from starlette.testclient import WebSocketTestSession
from starlette.types import ASGIApp, Receive, Scope, Send

PATIENCE_S = 5


class Tracked:
    """Tells the test when the server side of a socket has really finished.

    The test client cancels the app right after it sends the disconnect, which would cut the
    cleanup short: the tests wait for it instead, so a connection that is not cleaned up shows.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "websocket":
            await self.app(scope, receive, send)
            return
        done = scope["finished"] = threading.Event()
        try:
            await self.app(scope, receive, send)
        finally:
            done.set()


@contextmanager
def finished(
    session: AbstractContextManager[WebSocketTestSession],
) -> Iterator[WebSocketTestSession]:
    ws = session.__enter__()
    try:
        yield ws
    finally:
        ws.close(1000)
        assert ws.scope["finished"].wait(PATIENCE_S), "the server kept serving a closed socket"
        session.__exit__(None, None, None)
