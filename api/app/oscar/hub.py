"""The ceremony's state machine: who is connected, which scene is on, what goes to whom.

Pure and synchronous: it never awaits, never touches a socket and never reads the database. A
connection is a `Peer` whose `send` only appends to a bounded outbox; the transport (`runtime`)
drains it. Everything runs on the event loop thread, so no method here needs a lock.
"""

import json
import random
import secrets
import time
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Literal

from app.security.rate_limit import TokenBucketLimiter

Role = Literal["cam", "regia", "tv"]
# "envelope": the letter is out, face down (only the award on it); "winner": it has been turned.
Scene = Literal["idle", "nominees", "envelope", "winner", "live"]

MAX_CAMS = 30
MAX_TVS = 3
MAX_REGIAS = 5
ROLE_LIMITS: dict[str, int] = {"cam": MAX_CAMS, "tv": MAX_TVS, "regia": MAX_REGIAS}

CLOSE_REPLACED = 4409
CLOSE_FULL_OR_FLOODING = 4429

THEMES = ("oscar", "arcade")
RELAYED = frozenset({"offer", "answer", "ice"})
MAX_CODE_LEN = 64

OUTBOX_MAX_MESSAGES = 256
OUTBOX_MAX_BYTES = 1 << 20
# A WebRTC negotiation sends a burst of ICE candidates per tv, then goes quiet.
MESSAGE_BURST = 200
MESSAGE_PER_S = 50.0


@dataclass(frozen=True, slots=True)
class Nominee:
    user_id: int
    name: str
    photo_url: str | None
    display: str
    rank: int
    winner: bool


@dataclass(frozen=True, slots=True)
class Show:
    season: int
    code: str
    title: str
    icon: str
    subtitle: str
    nominees: tuple[Nominee, ...]


@dataclass(frozen=True, slots=True)
class PresentRequest:
    """What the transport must compute; `epoch` tells whether a later command overtook it."""

    epoch: int
    requester: str
    season: int
    code: str


@dataclass(frozen=True, slots=True)
class Limits:
    outbox_messages: int = OUTBOX_MAX_MESSAGES
    outbox_bytes: int = OUTBOX_MAX_BYTES
    message_burst: int = MESSAGE_BURST
    message_per_s: float = MESSAGE_PER_S


class Peer:
    def __init__(
        self,
        *,
        id: str,
        role: Role,
        user_id: int,
        name: str,
        limits: Limits,
        clock: Callable[[], float],
    ) -> None:
        self.id = id
        self.role = role
        self.user_id = user_id
        self.name = name
        self.outbox: deque[str] = deque()
        self.queued_bytes = 0
        self.close_code: int | None = None
        self.gone = False
        self.overflowed = False
        self.wake: Callable[[], None] = lambda: None
        self._limits = limits
        self._messages = TokenBucketLimiter(
            capacity=limits.message_burst,
            per_seconds=limits.message_burst / limits.message_per_s,
            clock=clock,
        )

    def allow_message(self) -> bool:
        return self._messages.acquire("in") == 0

    def send(self, message: dict) -> None:
        if self.gone:
            return
        try:
            text = json.dumps(message, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        except (ValueError, RecursionError):
            # Only relayed client data can fail here (NaN would break the receiver's JSON.parse).
            return
        size = len(text.encode())
        if (
            len(self.outbox) >= self._limits.outbox_messages
            or self.queued_bytes + size > self._limits.outbox_bytes
        ):
            self.overflowed = True
            return
        self.outbox.append(text)
        self.queued_bytes += size
        self.wake()

    def drain(self) -> list[str]:
        batch = list(self.outbox)
        self.outbox.clear()
        self.queued_bytes = 0
        return batch


def _nominee_out(n: Nominee, *, reveal: bool) -> dict:
    return {
        "user_id": n.user_id,
        "name": n.name,
        "photo_url": n.photo_url,
        "display": n.display if reveal else None,
        "rank": n.rank if reveal else None,
        "winner": n.winner if reveal else False,
    }


def _nonempty_str(value: object, limit: int = MAX_CODE_LEN) -> str | None:
    return value if isinstance(value, str) and 0 < len(value) <= limit else None


class Hub:
    def __init__(
        self,
        *,
        rng: random.Random | None = None,
        clock: Callable[[], float] = time.monotonic,
        limits: Limits = Limits(),
    ) -> None:
        self._rng = rng or random.Random()
        self._clock = clock
        self._limits = limits
        self.peers: dict[str, Peer] = {}
        self._cam_of_user: dict[int, Peer] = {}
        self.scene: Scene = "idle"
        self.cam: str | None = None
        self.show: Show | None = None
        self.seq = 0
        self.theme = "oscar"
        # Bumped by every accepted state command: a present computed before it is stale.
        self._epoch = 0
        # Cams currently showing a cue/win banner, and cams on air: what the next scene must undo.
        self._cued: set[str] = set()
        self._on_air: set[str] = set()

    # -- membership --------------------------------------------------------------------------

    def join(self, *, role: Role, user_id: int, name: str) -> Peer | None:
        """None when that role is full; a user's older cam is replaced (it gets 4409)."""
        replaced = self._cam_of_user.get(user_id) if role == "cam" else None
        count = sum(1 for p in self.peers.values() if p.role == role)
        if count - (1 if replaced else 0) >= ROLE_LIMITS[role]:
            return None
        if replaced is not None:
            self._drop(replaced, CLOSE_REPLACED)
        peer = Peer(
            id=secrets.token_urlsafe(12),
            role=role,
            user_id=user_id,
            name=name,
            limits=self._limits,
            clock=self._clock,
        )
        self.peers[peer.id] = peer
        peer.send({"type": "welcome", "id": peer.id, "role": role})
        peer.send({"type": "theme", "theme": self.theme})
        if role == "cam":
            self._cam_of_user[user_id] = peer
            for tv in self._with_role("tv"):
                peer.send({"type": "start", "peer": tv.id})
            self._catch_up(peer)
            self._broadcast_cams()
        else:
            peer.send(self._cams_message())
            peer.send({"type": "state", "state": self.state_for(role)})
            if role == "tv":
                for cam in self._with_role("cam"):
                    cam.send({"type": "start", "peer": peer.id})
                self._broadcast_tvs()
            else:
                peer.send(self._tvs_message())
        self._reap()
        return peer

    def leave(self, peer: Peer) -> None:
        self._leave(peer)
        self._reap()

    def _leave(self, peer: Peer) -> None:
        if self.peers.get(peer.id) is not peer:
            return
        del self.peers[peer.id]
        peer.gone = True
        self._cued.discard(peer.id)
        self._on_air.discard(peer.id)
        if peer.role == "cam":
            if self._cam_of_user.get(peer.user_id) is peer:
                del self._cam_of_user[peer.user_id]
            for tv in self._with_role("tv"):
                tv.send({"type": "bye", "peer": peer.id})
            if self.scene == "live" and self.cam == peer.id:
                self._set_scene("idle")
                self._broadcast_state()
            self._broadcast_cams()
        elif peer.role == "tv":
            for cam in self._with_role("cam"):
                cam.send({"type": "bye", "peer": peer.id})
            self._broadcast_tvs()

    def _drop(self, peer: Peer, code: int) -> None:
        peer.close_code = code
        peer.outbox.clear()
        peer.queued_bytes = 0
        self._leave(peer)
        peer.wake()

    def _reap(self) -> None:
        """Drop whoever's outbox overflowed; telling the others about it may overflow theirs."""
        while victims := [p for p in self.peers.values() if p.overflowed]:
            for peer in victims:
                self._drop(peer, CLOSE_FULL_OR_FLOODING)

    def drop_flooder(self, peer: Peer) -> None:
        self._drop(peer, CLOSE_FULL_OR_FLOODING)
        self._reap()

    # -- inbound messages --------------------------------------------------------------------

    def handle(self, peer: Peer, message: dict) -> PresentRequest | None:
        """Apply one client message. Malformed or not allowed for the role: ignored."""
        kind = message.get("type")
        if not isinstance(kind, str) or peer.gone:
            return None
        request = None
        if kind in RELAYED:
            self._relay(peer, kind, message)
        elif peer.role == "regia":
            request = self._command(peer, kind, message)
        self._reap()
        return request

    def _relay(self, peer: Peer, kind: str, message: dict) -> None:
        target = self.peers.get(message["to"]) if isinstance(message.get("to"), str) else None
        data = message.get("data")
        if target is None or not isinstance(data, dict):
            return
        if {peer.role, target.role} != {"cam", "tv"}:
            return
        target.send({"type": kind, "from": peer.id, "data": data})

    def _command(self, peer: Peer, kind: str, message: dict) -> PresentRequest | None:
        if kind == "present":
            season, code = message.get("season"), _nonempty_str(message.get("award"))
            if isinstance(season, int) and not isinstance(season, bool) and code:
                self._epoch += 1
                return PresentRequest(self._epoch, peer.id, season, code)
        elif kind == "open":
            if self.scene == "nominees":
                self._epoch += 1
                self._set_scene("envelope", show=self.show)
                self._broadcast_state()
        elif kind == "reveal":
            if self.scene in ("nominees", "envelope"):
                self._epoch += 1
                self._reveal()
        elif kind == "clear":
            self._epoch += 1
            self._clear()
        elif kind == "live":
            target = self.peers.get(message["cam"]) if isinstance(message.get("cam"), str) else None
            if target is not None and target.role == "cam":
                self._epoch += 1
                self._live(target)
        elif kind == "theme":
            if message.get("theme") in THEMES:
                self.theme = message["theme"]
                self._send_all(self.peers.values(), {"type": "theme", "theme": self.theme})
        return None

    # -- present, which needs the database ---------------------------------------------------

    def is_current(self, request: PresentRequest) -> bool:
        return request.epoch == self._epoch

    def complete_present(self, request: PresentRequest, show: Show | None) -> None:
        """Apply the computed award, unless a later command (or present) overtook it."""
        if not self.is_current(request):
            return
        if show is None or not show.nominees:
            asker = self.peers.get(request.requester)
            if asker is not None:
                asker.send({"type": "error", "code": "award_unavailable"})
            self._reap()
            return
        shuffled = list(show.nominees)
        self._rng.shuffle(shuffled)
        self.show = Show(
            season=show.season,
            code=show.code,
            title=show.title,
            icon=show.icon,
            subtitle=show.subtitle,
            nominees=tuple(shuffled),
        )
        self._set_scene("nominees", show=self.show)
        nominated = {n.user_id for n in self.show.nominees}
        cams = self._with_role("cam")
        for cam in cams:
            if cam.id in self._on_air:
                cam.send({"type": "onair", "on": False})
        now_cued = set()
        for cam in cams:
            if cam.user_id in nominated:
                cam.send({"type": "cue", "kind": "nominee", "category": self.show.title})
                now_cued.add(cam.id)
            elif cam.id in self._cued:
                cam.send({"type": "cue", "kind": "clear"})
        self._cued, self._on_air = now_cued, set()
        self._broadcast_state()
        self._reap()

    # -- scenes ------------------------------------------------------------------------------

    def _set_scene(self, scene: Scene, *, show: Show | None = None, cam: str | None = None) -> None:
        self.scene, self.show, self.cam = scene, show, cam
        self.seq += 1

    def _reveal(self) -> None:
        assert self.show is not None
        winners = {n.user_id for n in self.show.nominees if n.winner}
        self._set_scene("winner", show=self.show)
        self._cued, self._on_air = set(), set()
        for cam in self._with_role("cam"):
            if cam.user_id in winners:
                cam.send({"type": "onair", "on": True})
                cam.send({"type": "win", "category": self.show.title})
                self._cued.add(cam.id)
                self._on_air.add(cam.id)
            else:
                cam.send({"type": "cue", "kind": "clear"})
        self._broadcast_state()

    def _clear(self) -> None:
        self._set_scene("idle")
        self._cued, self._on_air = set(), set()
        for cam in self._with_role("cam"):
            cam.send({"type": "cue", "kind": "clear"})
            cam.send({"type": "onair", "on": False})
        self._broadcast_state()

    def _live(self, target: Peer) -> None:
        self._set_scene("live", cam=target.id)
        for cam in self._with_role("cam"):
            if cam.id in self._cued:
                cam.send({"type": "cue", "kind": "clear"})
            cam.send({"type": "onair", "on": cam is target})
        self._cued, self._on_air = set(), {target.id}
        self._broadcast_state()

    def _catch_up(self, cam: Peer) -> None:
        """A cam arriving mid-show gets the cue that applies to it."""
        if self.show is None:
            return
        mine = [n for n in self.show.nominees if n.user_id == cam.user_id]
        if not mine:
            return
        if self.scene in ("nominees", "envelope"):
            cam.send({"type": "cue", "kind": "nominee", "category": self.show.title})
            self._cued.add(cam.id)
        elif self.scene == "winner" and any(n.winner for n in mine):
            cam.send({"type": "onair", "on": True})
            cam.send({"type": "win", "category": self.show.title})
            self._cued.add(cam.id)
            self._on_air.add(cam.id)

    # -- outbound ----------------------------------------------------------------------------

    def state_for(self, role: str) -> dict:
        """The TV gets no rank, display or winner before the reveal: its wire spoils nothing."""
        reveal = role == "regia" or self.scene == "winner"
        show = None
        if self.show is not None:
            s = self.show
            show = {
                "season": s.season,
                "code": s.code,
                "title": s.title,
                "icon": s.icon,
                "subtitle": s.subtitle,
                "nominees": [_nominee_out(n, reveal=reveal) for n in s.nominees],
            }
        return {"seq": self.seq, "scene": self.scene, "cam": self.cam, "show": show}

    def _with_role(self, *roles: str) -> list[Peer]:
        return [p for p in self.peers.values() if p.role in roles]

    def _send_all(self, peers: Iterable[Peer], message: dict) -> None:
        for peer in list(peers):
            peer.send(message)

    def _cams_message(self) -> dict:
        cams = [{"id": c.id, "user_id": c.user_id, "name": c.name} for c in self._with_role("cam")]
        return {"type": "cams", "cams": cams}

    def _tvs_message(self) -> dict:
        return {"type": "tvs", "count": len(self._with_role("tv"))}

    def _broadcast_cams(self) -> None:
        self._send_all(self._with_role("regia", "tv"), self._cams_message())

    def _broadcast_tvs(self) -> None:
        self._send_all(self._with_role("regia"), self._tvs_message())

    def _broadcast_state(self) -> None:
        for peer in self._with_role("regia", "tv"):
            peer.send({"type": "state", "state": self.state_for(peer.role)})
