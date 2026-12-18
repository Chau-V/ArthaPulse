"""Thread-safe atomic file I/O and single-flight coalescing cache helpers for ArthaPulse."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from collections.abc import Callable, Hashable
from pathlib import Path
from typing import Any

_PATH_LOCKS_GUARD = threading.Lock()
_PATH_LOCKS: dict[Path, threading.Lock] = {}


def get_path_lock(path: Path) -> threading.Lock:
    """Return a per-resolved-path threading lock for safe concurrent writes."""
    resolved = path.resolve()
    with _PATH_LOCKS_GUARD:
        lock = _PATH_LOCKS.get(resolved)
        if lock is None:
            lock = threading.Lock()
            _PATH_LOCKS[resolved] = lock
        return lock


def atomic_write_text(path: Path, content: str, encoding: str = "utf-8") -> Path:
    """Write text to disk via temp file + fsync + os.replace so readers never see partial writes."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    lock = get_path_lock(target)
    with lock:
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding=encoding,
                dir=str(target.parent),
                prefix=f".{target.stem}.",
                suffix=".tmp",
                delete=False,
            ) as tmp:
                tmp_path = tmp.name
                tmp.write(content)
                tmp.flush()
                os.fsync(tmp.fileno())
            # Windows NTFS raises PermissionError if a concurrent reader briefly holds target open
            for attempt in range(8):
                try:
                    os.replace(tmp_path, target)
                    tmp_path = None
                    break
                except PermissionError:
                    if attempt == 7:
                        raise
                    time.sleep(0.004 * (attempt + 1))
        finally:
            if tmp_path is not None:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
    return target


def atomic_read_text(path: Path, encoding: str = "utf-8") -> str:
    """Read text under the per-path lock with brief Windows sharing-violation retry."""
    target = Path(path)
    lock = get_path_lock(target)
    with lock:
        for attempt in range(6):
            try:
                return target.read_text(encoding=encoding)
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.004 * (attempt + 1))
    return target.read_text(encoding=encoding)


def atomic_read_json(path: Path) -> Any:
    """Read and parse JSON safely under the per-path lock."""
    return json.loads(atomic_read_text(path, encoding="utf-8"))


def atomic_write_json(path: Path, payload: Any, *, indent: int | None = None) -> Path:
    """Serialize JSON payload with UTF-8 encoding and write atomically."""
    serialized = json.dumps(payload, ensure_ascii=False, indent=indent)
    return atomic_write_text(path, serialized, encoding="utf-8")


class SingleFlightCache:
    """TTL cache with per-key single-flight coalescing and refresh cooldown protection."""

    def __init__(self, ttl_sec: float = 180.0, cooldown_sec: float = 10.0) -> None:
        self.ttl_sec = float(ttl_sec)
        self.cooldown_sec = float(cooldown_sec)
        self._guard = threading.Lock()
        self._data: dict[Hashable, tuple[float, Any]] = {}
        self._last_refresh_at: dict[Hashable, float] = {}
        self._inflight: dict[Hashable, tuple[threading.Event, list[Any]]] = {}
        self._hits = 0
        self._misses = 0
        self._coalesced = 0
        self._cooldown_skips = 0

    def seed(self, key: Hashable, value: Any, timestamp: float | None = None) -> None:
        """Seed the cache with an initial value (e.g., from disk warmup)."""
        ts = time.time() if timestamp is None else float(timestamp)
        with self._guard:
            self._data[key] = (ts, value)

    def get_if_fresh(self, key: Hashable) -> Any | None:
        """Return cached value if present and within TTL, else None."""
        now = time.time()
        with self._guard:
            entry = self._data.get(key)
            if entry is not None and (now - entry[0]) < self.ttl_sec:
                return entry[1]
            return None

    def get_or_run(
        self,
        key: Hashable,
        fn: Callable[[], Any],
        *,
        force_refresh: bool = False,
        wait_timeout_sec: float = 120.0,
    ) -> tuple[Any, str]:
        """Execute fn() at most once concurrently per key and return (value, cache_status)."""
        leader = False

        with self._guard:
            now = time.time()
            entry = self._data.get(key)

            if not force_refresh and entry is not None and (now - entry[0]) < self.ttl_sec:
                self._hits += 1
                return entry[1], "HIT"

            if (
                force_refresh
                and self.cooldown_sec > 0
                and entry is not None
                and (now - self._last_refresh_at.get(key, 0.0)) < self.cooldown_sec
            ):
                self._cooldown_skips += 1
                return entry[1], "COOLDOWN"

            existing = self._inflight.get(key)
            if existing is not None:
                wait_event, holder = existing
                self._coalesced += 1
            else:
                wait_event = threading.Event()
                holder = [None, None]
                self._inflight[key] = (wait_event, holder)
                self._misses += 1
                leader = True

        if not leader:
            completed = wait_event.wait(timeout=wait_timeout_sec)
            if not completed:
                raise TimeoutError(f"Timed out waiting for in-flight computation of {key!r}")
            val, err = holder[0], holder[1]
            if err is not None:
                raise err
            return val, "COALESCED"

        try:
            val_out = fn()
            done_at = time.time()
            holder[0] = val_out
            with self._guard:
                self._data[key] = (done_at, val_out)
                if force_refresh:
                    self._last_refresh_at[key] = done_at
            return val_out, "MISS"
        except BaseException as exc:
            holder[1] = exc
            raise
        finally:
            with self._guard:
                current = self._inflight.get(key)
                if current is not None and current[0] is wait_event:
                    self._inflight.pop(key, None)
            wait_event.set()

    def stats(self) -> dict[str, Any]:
        """Return cache telemetry for readiness & observability endpoints."""
        now = time.time()
        with self._guard:
            newest_age = (
                round(min(max(0.0, now - ts) for ts, _ in self._data.values()), 2)
                if self._data
                else None
            )
            return {
                "entries": len(self._data),
                "inflight": len(self._inflight),
                "hits": self._hits,
                "misses": self._misses,
                "coalesced": self._coalesced,
                "cooldown_skips": self._cooldown_skips,
                "ttl_sec": self.ttl_sec,
                "cooldown_sec": self.cooldown_sec,
                "freshest_entry_age_sec": newest_age,
                "keys": [str(k) for k in self._data.keys()],
            }
