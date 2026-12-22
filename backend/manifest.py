"""Persistent per-save manifest — filesystem source of truth."""
from __future__ import annotations

import json
import threading
from copy import deepcopy
from pathlib import Path

from .paths import ensure_save_tree, save_root

_locks: dict[str, threading.RLock] = {}
_global = threading.Lock()


def _mlock(game_id: str, save_id: str) -> threading.RLock:
    key = f"{game_id}/{save_id}"
    with _global:
        if key not in _locks:
            _locks[key] = threading.RLock()
        return _locks[key]


def empty_manifest(game_id: str, save_id: str) -> dict:
    stage = {"valid": False, "dirty": True, "hash": "", "directory_hash": "", "generation": None}
    return {
        "game_id": game_id,
        "save_id": save_id,
        "active_session_id": None,
        "source_user_id": "",
        "destination_user_id": "",
        "destination_account_id": "",
        "download_generation_id": None,
        "active_edit_generation": None,
        "last_encrypted_generation": None,
        "last_uploaded_generation": None,
        "parent_generation_id": None,
        "encrypted_from": None,
        "upload_from": None,
        "resigned_to": "",
        "states": {
            "original": deepcopy(stage),
            "decrypted": deepcopy(stage),
            "edit": deepcopy(stage),
            "encrypted": deepcopy(stage),
            "upload": deepcopy(stage),
        },
        "last_operation": "",
        "last_operation_status": "",
        "history": [],
    }


def manifest_path(game_id: str, save_id: str) -> Path:
    return ensure_save_tree(game_id, save_id) / "manifest.json"


def load_manifest(game_id: str, save_id: str) -> dict:
    with _mlock(game_id, save_id):
        path = manifest_path(game_id, save_id)
        if not path.is_file():
            m = empty_manifest(game_id, save_id)
            _atomic_write(path, m)
            return deepcopy(m)
        data = json.loads(path.read_text(encoding="utf-8"))
        base = empty_manifest(game_id, save_id)
        base.update({k: v for k, v in data.items() if k != "states"})
        for stage, st in (data.get("states") or {}).items():
            if stage in base["states"] and isinstance(st, dict):
                base["states"][stage] = {**base["states"][stage], **st}
        return base


def save_manifest(game_id: str, save_id: str, manifest: dict) -> dict:
    with _mlock(game_id, save_id):
        path = manifest_path(game_id, save_id)
        _atomic_write(path, manifest)
        return deepcopy(manifest)


def update_manifest(game_id: str, save_id: str, mutator) -> dict:
    with _mlock(game_id, save_id):
        m = load_manifest(game_id, save_id)
        mutator(m)
        return save_manifest(game_id, save_id, m)


def artifact_ui_state(stage: dict) -> str:
    if not stage.get("valid") and not stage.get("hash") and not stage.get("directory_hash"):
        # check if folder has files? caller may pass enriched
        return "missing"
    if stage.get("dirty"):
        return "dirty"
    if stage.get("valid"):
        return "valid"
    return "missing"


def enrich_artifacts_from_disk(game_id: str, save_id: str, manifest: dict) -> dict:
    """If state says missing but folder has files, treat as dirty until rehashed."""
    root = save_root(game_id, save_id)
    out = {}
    for name in ("original", "decrypted", "edit", "encrypted", "upload"):
        st = dict(manifest["states"].get(name) or {})
        folder = root / name
        if name == "encrypted":
            folder = root / "encrypted" / "current"
        has_files = folder.is_dir() and any(p.is_file() for p in folder.rglob("*"))
        if not st.get("valid") and not st.get("directory_hash") and not has_files:
            out[name] = "missing"
        elif st.get("dirty") or (has_files and not st.get("valid")):
            out[name] = "dirty" if has_files or st.get("directory_hash") else "missing"
        elif st.get("valid"):
            out[name] = "valid"
        else:
            out[name] = "missing" if not has_files else "dirty"
    return out


def _atomic_write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)