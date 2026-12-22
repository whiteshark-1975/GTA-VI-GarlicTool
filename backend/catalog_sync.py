"""Populate users/games once on launch; on-demand sync after that.

Launch: fill missing entries from Shuttle ACCOUNTS + known GTA titles +
recent session param.sfo ACCOUNT_IDs.
On demand: same merge, called explicitly (Pair / Sync catalog / live pull accounts).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import registries
from .account_id import read_sfo_account
from .config import load_config, update_config
from .dt.engine import SHUTTLE_ROOT, _load_shuttle_defaults
from .paths import app_root, data_root, games_path


def _slug(name: str, owner: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (name or "").strip().lower()).strip("-")
    if not base:
        base = f"user-{owner[-4:]}" if owner else "user"
    return base[:48]


def _shuttle_accounts() -> list[dict]:
    cfg = SHUTTLE_ROOT / "config.py"
    if not cfg.is_file():
        return []
    try:
        ns: dict[str, Any] = {"__file__": str(cfg)}
        exec(compile(cfg.read_text(encoding="utf-8"), str(cfg), "exec"), ns)  # noqa: S102
        acc = ns.get("ACCOUNTS") or ()
        return [dict(a) for a in acc]
    except Exception as e:
        print(f"shuttle accounts load failed: {e}")
        return []


def _known_games() -> list[dict]:
    return [
        {
            "id": "PPSA26498",
            "name": "Grand Theft Auto VI",
            "platform": "ps5",
            "title_ids": ["PPSA26498", "PPSA01547"],
            "transfer_files": ["*"],
        },
        {
            "id": "PPSA01547",
            "name": "Grand Theft Auto VI (alt title id)",
            "platform": "ps5",
            "title_ids": ["PPSA01547"],
            "transfer_files": ["*"],
        },
    ]


def _account_ids_from_sessions() -> dict[str, str]:
    """Map console_owner_id (8-hex folder under Saves/copies) → 16-hex ACCOUNT_ID from param.sfo."""
    _, _, data = _load_shuttle_defaults()
    consoles = Path(data) / "consoles"
    out: dict[str, str] = {}
    if not consoles.is_dir():
        return out
    # copies/<owner>/check/.../param.sfo is the strongest signal
    for sfo in consoles.rglob("param.sfo"):
        parts = sfo.parts
        owner = None
        if "copies" in parts:
            i = parts.index("copies")
            if i + 1 < len(parts):
                cand = parts[i + 1]
                if re.fullmatch(r"[0-9a-fA-F]{8}", cand):
                    owner = cand.lower()
        if "Saves" in parts:
            i = parts.index("Saves")
            if i + 1 < len(parts):
                cand = parts[i + 1]
                if re.fullmatch(r"[0-9a-fA-F]{8}", cand):
                    owner = cand.lower()
        if not owner:
            continue
        acct = read_sfo_account(sfo)
        if acct and len(acct) == 16:
            out[owner] = acct.lower()
    return out


def upsert_users_from_accounts(accounts: list[dict]) -> list[dict]:
    """Merge console account list into users registry. Returns upserted rows."""
    owner_to_acct = _account_ids_from_sessions()
    existing = {u.get("id"): u for u in registries.load_users()}
    by_owner = {
        str(u.get("console_owner_id") or "").lower(): u
        for u in existing.values()
        if u.get("console_owner_id")
    }
    upserted: list[dict] = []
    for a in accounts:
        owner = str(a.get("id") or a.get("owner") or "").strip().lower()
        if not owner:
            continue
        name = str(a.get("name") or owner)
        uid = None
        if owner in by_owner:
            uid = by_owner[owner].get("id")
        if not uid:
            uid = _slug(name, owner)
        prev = existing.get(uid) or by_owner.get(owner) or {}
        row = {
            **prev,
            "id": uid,
            "name": name or prev.get("name") or uid,
            "console_owner_id": owner,
            "platform": prev.get("platform") or "ps5",
        }
        acct = owner_to_acct.get(owner) or prev.get("account_id")
        if acct:
            row["account_id"] = str(acct).lower()
        registries.upsert_user(row)
        upserted.append(row)
        existing[uid] = row
        by_owner[owner] = row
    return upserted


def ensure_games(extra: list[dict] | None = None) -> list[dict]:
    """Merge known + extra games into games.json; never delete existing."""
    path = games_path()
    if path.name.endswith(".example.json"):
        path = app_root() / "games.json"
    current: list[dict] = []
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            current = list(data.get("games") or data if isinstance(data, list) else [])
        except Exception:
            current = []
    by_id = {str(g.get("id")): g for g in current if g.get("id")}
    for g in (_known_games() + list(extra or [])):
        gid = str(g.get("id") or "")
        if not gid:
            continue
        if gid in by_id:
            # fill missing fields only
            merged = {**g, **by_id[gid]}
            by_id[gid] = merged
        else:
            by_id[gid] = g
    games = list(by_id.values())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"games": games}, indent=2) + "\n", encoding="utf-8")
    return games


def fill_account_id_from_tree(user_id: str, tree: Path) -> str | None:
    """After decrypt: write ACCOUNT_ID from param.sfo onto the user."""
    from .account_id import find_param_sfos

    for sfo in find_param_sfos(Path(tree)):
        acct = read_sfo_account(sfo)
        if acct and len(acct) == 16:
            for u in registries.load_users():
                if u.get("id") == user_id:
                    registries.upsert_user({**u, "account_id": acct.lower()})
                    return acct.lower()
            registries.upsert_user(
                {"id": user_id, "name": user_id, "account_id": acct.lower(), "platform": "ps5"}
            )
            return acct.lower()
    return None


def catalog_populated() -> bool:
    users = registries.load_users()
    games = registries.load_games()
    has_users = len(users) >= 1 and any(u.get("console_owner_id") or u.get("account_id") for u in users)
    has_gta = any(g.get("id") in ("PPSA26498", "PPSA01547") for g in games)
    return has_users and has_gta


def sync_catalog(*, force: bool = False) -> dict:
    """
    Merge Shuttle accounts + games into registries.
    force=False: skip if already populated (launch path).
    force=True: on-demand sync.
    """
    cfg = load_config()
    already = bool(cfg.get("catalog_synced")) and catalog_populated()
    if already and not force:
        return {
            "skipped": True,
            "reason": "already populated — use on-demand sync",
            "users": len(registries.load_users()),
            "games": len(registries.load_games()),
        }

    accounts = _shuttle_accounts()
    users = upsert_users_from_accounts(accounts) if accounts else []

    games = ensure_games()
    registries.upsert_save({"id": "full", "name": "Full save", "game_id": "PPSA26498"})

    update_config({"catalog_synced": True})
    return {
        "skipped": False,
        "users_upserted": len(users) or len(registries.load_users()),
        "users": registries.load_users(),
        "games": games,
        "forced": force,
    }


def sync_accounts_live(accounts: list[dict]) -> list[dict]:
    """On-demand during DT choose_account — merge whatever the console just listed."""
    return upsert_users_from_accounts(accounts)
