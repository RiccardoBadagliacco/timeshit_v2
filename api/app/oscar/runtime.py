"""The WebSocket side of the ceremony: handshake, one reader and one writer task per connection.

All state lives in `Hub`; this module only moves bytes. A slow client stalls its own writer and
nobody else's: the hub queues for it in a bounded outbox and drops it if that overflows.
"""

import asyncio
import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from starlette.websockets import WebSocket, WebSocketDisconnect

from app.oscar.hub import (
    CLOSE_FULL_OR_FLOODING,
    Hub,
    Limits,
    Peer,
    PresentRequest,
)
from app.oscar.show import ShowLoader
from app.oscar.tickets import TicketStore
from app.security.rate_limit import TokenBucketLimiter

logger = logging.getLogger(__name__)

CLOSE_BAD_TICKET = 4401
CLOSE_TOO_BIG = 1009
MAX_MESSAGE_BYTES = 64 * 1024


@dataclass(frozen=True, slots=True)
class OscarConfig:
    hello_timeout_s: float = 5.0
    send_timeout_s: float = 10.0
    # Sockets that were accepted but have not shown a ticket yet: they cost a task each.
    max_pending: int = 100
    # Per client address, per minute: a party of phones behind one wifi must still fit.
    handshakes_per_min: int = 120
    limits: Limits = field(default_factory=Limits)


def _reject_constant(name: str) -> None:
    raise ValueError(name)


def parse_message(text: str) -> dict | None:
    """A JSON object, or None. NaN/Infinity are not JSON and would break a browser's parse."""
    if len(text.encode()) > MAX_MESSAGE_BYTES:
        return None
    try:
        value = json.loads(text, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


async def _close(ws: WebSocket, code: int) -> None:
    try:
        await ws.close(code=code)
    except (RuntimeError, OSError, WebSocketDisconnect):
        pass  # the client is already gone


class OscarRuntime:
    def __init__(
        self,
        *,
        allowed_origins: frozenset[str],
        loader: ShowLoader,
        config: OscarConfig = OscarConfig(),
        clock: Callable[[], float] = time.monotonic,
        hub: Hub | None = None,
    ) -> None:
        self.config = config
        self.hub = hub or Hub(clock=clock, limits=config.limits)
        self.tickets = TicketStore(clock=clock)
        self._origins = allowed_origins
        self._loader = loader
        self._handshakes = TokenBucketLimiter(
            capacity=config.handshakes_per_min, per_seconds=60, clock=clock
        )
        self._pending = 0
        # One award is computed at a time; a newer present makes the waiting ones skip the work.
        self._computing = asyncio.Lock()
        self._tasks: set[asyncio.Task] = set()

    async def serve(self, ws: WebSocket) -> None:
        # Browsers always send Origin on a WebSocket, and nothing else protects the handshake.
        if ws.headers.get("origin") not in self._origins:
            await ws.close()
            return
        client = ws.client.host if ws.client else "unknown"
        if self._pending >= self.config.max_pending or self._handshakes.acquire(client) > 0:
            await ws.close()
            return
        self._pending += 1
        try:
            await ws.accept()
            peer = await self._authenticate(ws)
        finally:
            self._pending -= 1
        if peer is not None:
            await self._run(ws, peer)

    async def _authenticate(self, ws: WebSocket) -> Peer | None:
        """Every failure looks the same from outside: close 4401, no reason, no detail."""
        ticket = None
        try:
            event = await asyncio.wait_for(ws.receive(), self.config.hello_timeout_s)
        except TimeoutError:
            event = {}
        text = event.get("text")
        message = parse_message(text) if isinstance(text, str) else None
        if message is not None and message.get("type") == "hello":
            ticket = self.tickets.consume(message.get("ticket"))
        if ticket is None:
            await _close(ws, CLOSE_BAD_TICKET)
            return None
        peer = self.hub.join(role=ticket.role, user_id=ticket.user_id, name=ticket.name)
        if peer is None:
            await _close(ws, CLOSE_FULL_OR_FLOODING)
        return peer

    async def _run(self, ws: WebSocket, peer: Peer) -> None:
        wake = asyncio.Event()
        peer.wake = wake.set
        wake.set()
        reader = asyncio.create_task(self._read(ws, peer))
        writer = asyncio.create_task(self._write(ws, peer, wake))
        try:
            done, _ = await asyncio.wait({reader, writer}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            self.hub.leave(peer)
            for task in (reader, writer):
                task.cancel()
            await asyncio.gather(reader, writer, return_exceptions=True)
        for task in done:
            if not task.cancelled() and task.exception() is not None:
                logger.error("oscar connection task failed: %s", type(task.exception()).__name__)

    async def _read(self, ws: WebSocket, peer: Peer) -> None:
        while True:
            event = await ws.receive()
            if event["type"] == "websocket.disconnect":
                return
            if not peer.allow_message():
                self.hub.drop_flooder(peer)
                await _close(ws, CLOSE_FULL_OR_FLOODING)
                return
            text = event.get("text")
            if not isinstance(text, str):
                continue
            if len(text.encode()) > MAX_MESSAGE_BYTES:
                self.hub.leave(peer)
                await _close(ws, CLOSE_TOO_BIG)
                return
            message = parse_message(text)
            if message is None:
                continue
            request = self.hub.handle(peer, message)
            if request is not None:
                task = asyncio.create_task(self._present(request))
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)

    async def _write(self, ws: WebSocket, peer: Peer, wake: asyncio.Event) -> None:
        while True:
            await wake.wait()
            wake.clear()
            for text in peer.drain():
                if peer.close_code is not None:
                    break
                try:
                    await asyncio.wait_for(ws.send_text(text), self.config.send_timeout_s)
                except (TimeoutError, RuntimeError, OSError, WebSocketDisconnect):
                    return
            if peer.close_code is not None:
                await _close(ws, peer.close_code)
                return

    async def _present(self, request: PresentRequest) -> None:
        async with self._computing:
            if not self.hub.is_current(request):
                return
            try:
                show = await asyncio.to_thread(self._loader, request.season, request.code)
            except Exception as exc:
                logger.error("oscar present failed: %s", type(exc).__name__)
                show = None
        self.hub.complete_present(request, show)
