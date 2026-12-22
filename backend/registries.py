"""Game, save, and user registries."""
from __future__ import annotations

import json
import threading
from copy import deepcopy
from pathlib import Path

from .paths import data_root, games_path, saves_root

_lock = threading.RLock()


def load_games() -> list[dict]:
    path = games_path()
    if not path.is_file():
        # fall back
        alt = Path(__file__).resolve().parent.parent / "games.json"
        path = alt if alt.is_file() else path
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return list(data)
    return list(data.get("games") or [])


def get_game(game_id: str) -> dict | None:
    for g in load_games():
        if g.get("id") == game_id:
            return g
    return None


def _users_path() -> Path:
    return data_root() / "users.json"


def _saves_registry_path() -> Path:
    return data_root() / "saves_registry.json"


def load_users() -> list[dict]:
    with _lock:
        path = _users_path()
        if not path.is_file():
            return []
        return list(json.loads(path.read_text(encoding="utf-8")).get("users") or [])


def upsert_user(user: dict) -> dict:
    with _lock:
        users = load_users()
        uid = str(user.get("id") or "")
        if not uid:
            raise ValueError("user id required")
        found = False
        for i, u in enumerate(users):
            if u.get("id") == uid:
                users[i] = {**u, **user}
                found = True
                break
        if not found:
            users.append(user)
        data_root().mkdir(parents=True, exist_ok=True)
        _users_path().write_text(json.dumps({"users": users}, indent=2) + "\n", encoding="utf-8")
        return user


def resolve_account_id(user_id: str) -> str:
    """Return 16-hex account_id for a registered user."""
    for u in load_users():
        if u.get("id") == user_id:
            acct = (u.get("account_id") or "").strip().lower()
            if len(acct) == 16:
                return acct
            raise ValueError(f"user {user_id} has no account_id — add it in users registry")
    raise ValueError(f"unknown user: {user_id}")


def load_saves_registry() -> list[dict]:
    with _lock:
        path = _saves_registry_path()
        if path.is_file():
            return list(json.loads(path.read_text(encoding="utf-8")).get("saves") or [])
        # discover from filesystem
        discovered = []
        root = saves_root()
        if root.is_dir():
            for game_dir in root.iterdir():
                if not game_dir.is_dir():
                    continue
                for save_dir in game_dir.iterdir():
                    if save_dir.is_dir() and (save_dir / "manifest.json").is_file():
                        discovered.append(
                            {
                                "id": save_dir.name,
                                "name": save_dir.name,
                                "game_id": game_dir.name,
                            }
                        )
        return discovered


def upsert_save(entry: dict) -> dict:
    with _lock:
        saves = load_saves_registry()
        key = (entry.get("game_id"), entry.get("id"))
        for i, s in enumerate(saves):
            if (s.get("game_id"), s.get("id")) == key:
                saves[i] = {**s, **entry}
                break
        else:
            saves.append(entry)
        data_root().mkdir(parents=True, exist_ok=True)
        _saves_registry_path().write_text(
            json.dumps({"saves": saves}, indent=2) + "\n", encoding="utf-8"
        )
        return entry


def list_saves(game_id: str | None = None) -> list[dict]:
    saves = load_saves_registry()
    if game_id:
        saves = [s for s in saves if s.get("game_id") == game_id]
    return deepcopy(saves)


def default_save_id(game_id: str) -> str:
    """One full-save workspace per game — never ask the user to pick internal slot ids."""
    saves = list_saves(game_id)
    for s in saves:
        if s.get("id") == "full":
            return "full"
    if saves:
        return str(saves[0]["id"])
    return "full"