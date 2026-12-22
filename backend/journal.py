"""Append-only operation journal per save."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import ensure_save_tree

_lock = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def journal_path(game_id: str, save_id: str) -> Path:
    return ensure_save_tree(game_id, save_id) / "journal.jsonl"


def append_event(game_id: str, save_id: str, event: dict[str, Any]) -> None:
    row = {"timestamp": _now(), "game_id": game_id, "save_id": save_id, **event}
    path = journal_path(game_id, save_id)
    line = json.dumps(row, ensure_ascii=False) + "\n"
    with _lock:
        with path.open("a", encoding="utf-8") as f:
            f.write(line)


def read_tail(game_id: str, save_id: str, limit: int = 50) -> list[dict]:
    path = journal_path(game_id, save_id)
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out