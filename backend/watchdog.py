"""Finish download+decrypt without babysitting. Poll only when delivery is incomplete."""
from __future__ import annotations

import threading
import time
import uuid

from .config import load_config
from .manifest import load_manifest
from .paths import save_root


def _undelivered(game_id: str, save_id: str) -> bool:
    root = save_root(game_id, save_id)
    if not (root / "original").is_dir():
        return False
    m = load_manifest(game_id, save_id)
    orig = (m.get("states") or {}).get("original") or {}
    dec = (m.get("states") or {}).get("decrypted") or {}
    return bool(orig.get("valid")) and not bool(dec.get("valid"))


def _tick() -> None:
    from . import jobs

    if jobs.active_job_id():
        return
    cfg = load_config()
    active = cfg.get("active") or {}
    game_id = str(active.get("game_id") or "").strip()
    save_id = str(active.get("save_id") or "full").strip() or "full"
    source = str(active.get("source_user_id") or "whiteshark").strip()
    if not game_id or not _undelivered(game_id, save_id):
        return
    jobs.submit(
        {
            "operation": "decrypt",
            "request_id": uuid.uuid4().hex,
            "game_id": game_id,
            "save_id": save_id,
            "source_user_id": source,
        }
    )


def _loop() -> None:
    time.sleep(8)
    while True:
        try:
            _tick()
        except Exception as e:
            print(f"watchdog: {e}")
        time.sleep(60)


def start() -> None:
    t = threading.Thread(target=_loop, name="wsm-watchdog", daemon=True)
    t.start()
