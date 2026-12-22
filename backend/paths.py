"""Resolve application root and canonical save paths."""
from __future__ import annotations

import os
import sys
from pathlib import Path

STAGE_DIRS = (
    "original",
    "decrypted",
    "edit",
    "encrypted",
    "upload",
    "temp",
    "logs",
)


def app_root() -> Path:
    """Folder that holds config.json / saves / data (exe dir when frozen)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def config_path() -> Path:
    return app_root() / "config.json"


def games_path() -> Path:
    p = app_root() / "games.json"
    if p.is_file():
        return p
    return app_root() / "games.example.json"


def saves_root() -> Path:
    return app_root() / "saves"


def data_root() -> Path:
    return app_root() / "data"


def logs_root() -> Path:
    return app_root() / "logs"


def ui_dist() -> Path:
    """UI assets: next to source in dev; PyInstaller bundle (_MEIPASS) when frozen."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            bundled = Path(meipass) / "ui" / "dist"
            if bundled.is_dir():
                return bundled
        # one-folder layout fallback
        alt = Path(sys.executable).resolve().parent / "_internal" / "ui" / "dist"
        if alt.is_dir():
            return alt
    return app_root() / "ui" / "dist"


def save_root(game_id: str, save_id: str) -> Path:
    return saves_root() / _safe(game_id) / _safe(save_id)


def ensure_save_tree(game_id: str, save_id: str) -> Path:
    root = save_root(game_id, save_id)
    for name in STAGE_DIRS:
        (root / name).mkdir(parents=True, exist_ok=True)
    (root / "encrypted" / "current").mkdir(parents=True, exist_ok=True)
    return root


def _safe(part: str) -> str:
    cleaned = "".join(c if c.isalnum() or c in "-_." else "_" for c in (part or "").strip())
    if not cleaned or cleaned in (".", ".."):
        raise ValueError(f"unsafe path segment: {part!r}")
    return cleaned


def long_path(p: Path | str) -> str:
    s = os.fspath(p)
    if os.name == "nt" and not s.startswith("\\\\?\\") and len(s) >= 240:
        return "\\\\?\\" + os.path.abspath(s)
    return s