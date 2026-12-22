"""Per-save operation locks."""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager

_locks: dict[str, threading.RLock] = {}
_meta: dict[str, dict] = {}
_guard = threading.Lock()


def _key(game_id: str, save_id: str) -> str:
    return f"{game_id}::{save_id}"


def is_locked(game_id: str, save_id: str) -> bool:
    k = _key(game_id, save_id)
    with _guard:
        lock = _locks.get(k)
        meta = _meta.get(k)
        if not lock:
            return False
        if lock.locked():
            return True
        return bool(meta and meta.get("held"))


def lock_info(game_id: str, save_id: str) -> dict | None:
    with _guard:
        return dict(_meta.get(_key(game_id, save_id)) or {}) or None


@contextmanager
def save_lock(game_id: str, save_id: str, operation: str, timeout: float = 0.0):
    k = _key(game_id, save_id)
    with _guard:
        if k not in _locks:
            _locks[k] = threading.RLock()
        lock = _locks[k]
    acquired = lock.acquire(timeout=timeout if timeout > 0 else -1)
    if not acquired:
        raise RuntimeError(f"save locked: {game_id}/{save_id}")
    with _guard:
        _meta[k] = {
            "held": True,
            "operation": operation,
            "since": time.time(),
            "game_id": game_id,
            "save_id": save_id,
        }
    try:
        yield
    finally:
        with _guard:
            _meta.pop(k, None)
        lock.release()