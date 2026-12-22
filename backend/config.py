"""Load / save non-secret config.json."""
from __future__ import annotations

import json
import os
import threading
import uuid
from copy import deepcopy
from pathlib import Path
from tempfile import NamedTemporaryFile

from .paths import app_root, config_path

_lock = threading.RLock()

DEFAULT = {
    "display": {
        "host_name": "Whiteshark Save Manager",
        "host_id": "",
    },
    "remember_pairing": True,
    "api": {"host": "127.0.0.1", "port": 8787},
    "garlic": {"server": "https://garlicsaves.com"},
    "active": {
        "game_id": None,
        "save_id": None,
        "source_user_id": None,
        "destination_user_id": None,
    },
}


def _atomic_write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def write_new_config(path: Path, text: str) -> None:
    """Publish a complete file while preserving a config another launch creates."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(text)
            handle.close()
            try:
                if os.name == "nt":
                    temporary.rename(path)  # Windows rename fails if the destination exists.
                else:
                    os.link(temporary, path)
            except FileExistsError:
                if not path.is_file():
                    raise
        finally:
            handle.close()
            temporary.unlink(missing_ok=True)


def load_config() -> dict:
    with _lock:
        path = config_path()
        if not path.is_file():
            example = app_root() / "config.example.json"
            cfg = deepcopy(DEFAULT)
            if example.is_file():
                try:
                    template = json.loads(example.read_text(encoding="utf-8"))
                    for key in ("display", "api", "garlic"):
                        values = template.get(key, {})
                        cfg[key].update({name: values[name] for name in cfg[key] if name in values})
                    for key in ("remember_pairing", "catalog_synced"):
                        if key in template:
                            cfg[key] = template[key]
                except (OSError, ValueError, TypeError, AttributeError):
                    pass
            cfg["display"]["host_id"] = uuid.uuid4().hex[:12]
            write_new_config(path, json.dumps(cfg, indent=2) + "\n")
        data = json.loads(path.read_text(encoding="utf-8"))
        # never persist garlic secrets in config even if someone pastes them
        if "garlic" in data and isinstance(data["garlic"], dict):
            data["garlic"].pop("worker_key", None)
            data["garlic"].pop("install_id", None)
        merged = deepcopy(DEFAULT)
        for k, v in data.items():
            if isinstance(v, dict) and isinstance(merged.get(k), dict):
                merged[k] = {**merged[k], **v}
            else:
                merged[k] = v
        if not merged.get("display", {}).get("host_id"):
            merged.setdefault("display", {})["host_id"] = uuid.uuid4().hex[:12]
            _atomic_write(path, merged)
        return merged


def save_config(cfg: dict) -> dict:
    with _lock:
        clean = deepcopy(cfg)
        if "garlic" in clean and isinstance(clean["garlic"], dict):
            clean["garlic"].pop("worker_key", None)
            clean["garlic"].pop("install_id", None)
        _atomic_write(config_path(), clean)
        return clean


def update_config(patch: dict) -> dict:
    with _lock:
        cfg = load_config()
        for k, v in patch.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k] = {**cfg[k], **v}
            else:
                cfg[k] = v
        return save_config(cfg)


def public_settings() -> dict:
    """Safe for API — no secrets."""
    cfg = load_config()
    from . import credentials

    return {
        "host": cfg.get("display", {}).get("host_name") or "Whiteshark Save Manager",
        "host_id": cfg.get("display", {}).get("host_id") or "",
        "username": "",  # reserved; garlic uses worker key via DPAPI
        "has_password": credentials.has_garlic_credentials(),
        "has_garlic_credentials": credentials.has_garlic_credentials(),
        "remember_pairing": bool(cfg.get("remember_pairing", True)),
        "garlic_server": cfg.get("garlic", {}).get("server") or "https://garlicsaves.com",
        "active": cfg.get("active") or {},
    }
