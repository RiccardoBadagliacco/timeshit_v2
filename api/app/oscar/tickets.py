"""One-time WebSocket tickets: 30 s, bound to a user and a role, kept in this process's memory.

The browser cannot send an Authorization header on a WebSocket, and a ticket in the URL would end
up in access logs, so the client trades its normal login for a ticket over HTTP and then sends it
as the first WebSocket message. Only digests are kept, so a memory dump holds nothing replayable.
"""

import hashlib
import secrets
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass

TICKET_TTL_S = 30
MAX_PER_USER = 5
MAX_TOTAL = 1000
MAX_TOKEN_LEN = 128


class TicketStoreFull(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class Ticket:
    user_id: int
    name: str
    role: str
    expires_at: float


def _digest(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()


class TicketStore:
    def __init__(
        self,
        *,
        clock: Callable[[], float] = time.monotonic,
        max_per_user: int = MAX_PER_USER,
        max_total: int = MAX_TOTAL,
    ) -> None:
        self._clock = clock
        self._max_per_user = max_per_user
        self._max_total = max_total
        # Insertion order is expiry order (the TTL is constant): expired ones sit at the front.
        self._tickets: OrderedDict[bytes, Ticket] = OrderedDict()
        self._by_user: dict[int, list[bytes]] = {}
        # issue() runs in the threadpool (sync route), consume() on the event loop.
        self._lock = threading.Lock()

    def __len__(self) -> int:
        with self._lock:
            return len(self._tickets)

    def issue(self, *, user_id: int, name: str, role: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            now = self._clock()
            self._prune(now)
            owned = self._by_user.get(user_id, [])
            if len(owned) >= self._max_per_user:
                self._remove(owned[0])
            if len(self._tickets) >= self._max_total:
                raise TicketStoreFull
            key = _digest(token)
            self._tickets[key] = Ticket(user_id, name, role, now + TICKET_TTL_S)
            self._by_user.setdefault(user_id, []).append(key)
        return token

    def consume(self, token: object) -> Ticket | None:
        if not isinstance(token, str) or not token.isascii() or len(token) > MAX_TOKEN_LEN:
            return None
        key = _digest(token)
        with self._lock:
            now = self._clock()
            self._prune(now)
            ticket = self._tickets.get(key)
            if ticket is None:
                return None
            self._remove(key)
            return ticket

    def _prune(self, now: float) -> None:
        while self._tickets:
            key, ticket = next(iter(self._tickets.items()))
            if ticket.expires_at > now:
                break
            self._remove(key)

    def _remove(self, key: bytes) -> None:
        ticket = self._tickets.pop(key)
        owned = self._by_user[ticket.user_id]
        owned.remove(key)
        if not owned:
            del self._by_user[ticket.user_id]
