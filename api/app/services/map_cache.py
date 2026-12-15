import logging
import os
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

logger = logging.getLogger(__name__)

# A rewrite that never finished (crash between write and rename) is swept after this long.
_ORPHAN_TMP_S = 3600
# Hits refresh the access time at most this often: the prune order is by atime, not mtime.
_TOUCH_EVERY_S = 3600
_PRUNE_TO = 0.8


@dataclass(frozen=True)
class CacheHit:
    body: bytes
    fresh: bool


class DiskCache:
    """Files under one directory, keyed by a validated relative path.

    mtime is when the bytes were fetched (the TTL clock), atime is the last hit (the eviction
    order). Writes go to a temporary file and are renamed into place, so a reader never sees half.
    """

    def __init__(
        self,
        root: str | Path,
        *,
        ttl_s: float,
        max_bytes: int,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._root = Path(root)
        self._ttl_s = ttl_s
        self._max_bytes = max_bytes
        self._clock = clock
        self._size: int | None = None
        self._size_lock = threading.Lock()
        self._pruning = threading.Lock()

    def _path(self, key: str) -> Path:
        parts = PurePosixPath(key).parts
        if not parts or any(
            part in ("", ".", "..") or "/" in part or "\0" in part for part in parts
        ):
            raise ValueError("invalid cache key")
        return self._root.joinpath(*parts)

    def read(self, key: str) -> CacheHit | None:
        path = self._path(key)
        try:
            with path.open("rb") as handle:
                stat = os.fstat(handle.fileno())
                body = handle.read()
        except FileNotFoundError:
            return None
        except OSError as exc:
            logger.warning("map cache read failed: %s", type(exc).__name__)
            return None
        now = self._clock()
        if now - stat.st_atime > _TOUCH_EVERY_S:
            try:
                os.utime(path, (now, stat.st_mtime))
            except OSError:
                pass
        return CacheHit(body=body, fresh=now - stat.st_mtime <= self._ttl_s)

    def write(self, key: str, body: bytes) -> None:
        path = self._path(key)
        tmp = path.with_name(f".{secrets.token_hex(8)}.tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_bytes(body)
            os.replace(tmp, path)
        except OSError as exc:
            logger.warning("map cache write failed: %s", type(exc).__name__)
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            return
        self._account(len(body))

    def _account(self, added: int) -> None:
        with self._size_lock:
            if self._size is not None:
                self._size += added
            known = self._size
        if known is None or known > self._max_bytes:
            self.prune()

    def prune(self) -> None:
        """Under the cap nothing goes: an expired file is still the fallback for an upstream outage.

        Over it, expired files go first (oldest fetch first), then the least recently used, down
        to 80% of the cap. Orphaned temporary files are always swept.
        """
        if not self._pruning.acquire(blocking=False):
            return
        try:
            now = self._clock()
            files: list[tuple[bool, float, int, Path]] = []  # (live, eviction time, size, path)
            total = 0
            for path, stat in self._walk(self._root):
                if path.name.endswith(".tmp"):
                    if now - stat.st_mtime > _ORPHAN_TMP_S:
                        self._remove(path)
                    continue
                if now - stat.st_mtime > self._ttl_s:
                    files.append((False, stat.st_mtime, stat.st_size, path))
                else:
                    files.append((True, stat.st_atime, stat.st_size, path))
                total += stat.st_size
            if total > self._max_bytes:
                files.sort(key=lambda entry: entry[:2])
                for _, _, size, path in files:
                    if total <= self._max_bytes * _PRUNE_TO:
                        break
                    if self._remove(path):
                        total -= size
            with self._size_lock:
                self._size = total
        finally:
            self._pruning.release()

    @staticmethod
    def _walk(root: Path):
        stack = [root]
        while stack:
            directory = stack.pop()
            try:
                entries = list(os.scandir(directory))
            except OSError:
                continue
            for entry in entries:
                try:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(Path(entry.path))
                    elif entry.is_file(follow_symlinks=False):
                        yield Path(entry.path), entry.stat(follow_symlinks=False)
                except OSError:
                    continue

    @staticmethod
    def _remove(path: Path) -> bool:
        try:
            path.unlink()
        except OSError:
            return False
        return True
