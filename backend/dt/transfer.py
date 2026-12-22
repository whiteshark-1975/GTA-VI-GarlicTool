"""Transfer helpers — live DT pull via Shuttle engine + inbox import + upload handoff."""
from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Callable

from .. import catalog_sync, registries
from ..paths import data_root
from ..workflow import ops
from . import engine as eng

Progress = Callable[[str, float | None], None]


def inbox_path(game_id: str, save_id: str) -> Path:
    return data_root() / "inbox" / game_id / save_id


def import_from_inbox(game_id: str, save_id: str, source_user_id: str = "", force_new: bool = False) -> dict:
    src = inbox_path(game_id, save_id)
    if not src.is_dir():
        raise ops.WorkflowError(
            f"No inbox at {src}. Drop sealed transfer files there, or pass import_path."
        )
    return ops.op_import_original(game_id, save_id, src, source_user_id=source_user_id, force_new=force_new)


def _resolve_prefer_owner(source_user_id: str) -> str:
    users = registries.load_users()
    if source_user_id:
        for u in users:
            if u.get("id") == source_user_id:
                owner = (u.get("console_owner_id") or "").strip().lower()
                if owner:
                    return owner
                raise ops.WorkflowError(
                    f"user {source_user_id} has no console_owner_id — Sync catalog first"
                )
        raise ops.WorkflowError(f"unknown source user: {source_user_id}")
    for u in users:
        if u.get("console_owner_id"):
            return str(u["console_owner_id"]).lower()
    raise ops.WorkflowError("No PS5 user is selected. Download a session first.")


def live_pull(
    game_id: str,
    save_id: str,
    source_user_id: str = "",
    *,
    force_new: bool = False,
    progress: Progress | None = None,
) -> dict:
    """Live PS5 DT pull — entire sealed save into original/ (never one slot)."""
    if not source_user_id:
        raise ops.WorkflowError("Select source user before Download")
    client = eng.EngineClient()
    if not client.reachable():
        raise ops.WorkflowError(
            "Shuttle engine unavailable. Check the shuttle folder in this installation."
        )

    prefer_owner = _resolve_prefer_owner(source_user_id)
    game = registries.get_game(game_id) or {}
    prefer_titles: list[str] = []
    if str(game_id or "").strip():
        prefer_titles.append(str(game_id).strip().upper())
    for tid in game.get("title_ids") or []:
        t = str(tid).strip().upper()
        if t and t not in prefer_titles:
            prefer_titles.append(t)

    def on_accounts(accounts: list) -> dict:
        catalog_sync.sync_accounts_live(accounts)
        owner = _resolve_prefer_owner(source_user_id) or prefer_owner
        if not source_user_id:
            raise ops.WorkflowError("Select source user before Download")
        return eng._pick_owner(accounts, owner, prefer_titles=prefer_titles)

    pull_since = time.time() - 5.0
    try:
        client.wait_download(
            prefer_owner=prefer_owner,
            prefer_titles=prefer_titles,
            progress=progress,
            on_accounts=on_accounts,
        )
        session = client.find_pull_session(since=pull_since)
    except eng.EngineError as e:
        raise ops.WorkflowError(str(e)) from e

    dest = inbox_path(game_id, save_id)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    file_count = client.copy_pull_orig_to_dir(session, dest)
    if progress:
        progress(f"imported full save ({file_count} files) → inbox", 0.9)

    result = ops.op_import_original(
        game_id,
        save_id,
        dest,
        source_user_id=source_user_id or "",
        force_new=force_new or True,
        progress=progress,
    )
    if progress:
        progress("Download complete — original/ sealed (never edited again)", 1.0)
    result["pull_session"] = str(session)
    result["pull_files"] = file_count
    result["prefer_owner"] = prefer_owner
    result["prefer_titles"] = prefer_titles
    return result


def live_upload(game_id: str, save_id: str, destination_user_id: str, progress: Progress | None = None) -> dict:
    """Validate upload package then drive Shuttle engine upload (POWER_NOW)."""
    gate = ops.op_upload_local_gate(game_id, save_id, destination_user_id)
    client = eng.EngineClient()
    if not client.reachable():
        raise ops.WorkflowError(
            "Upload package ready but Shuttle engine not up — "
            f"package at {gate.get('upload_dir')}. Start serve-bg then retry upload."
        )
    if progress:
        progress("Upload — open Data Transfer on PS5", 0.05)
    try:
        client.start_upload(progress=progress, package_dir=Path(gate["upload_dir"]))
    except eng.EngineError as e:
        raise ops.WorkflowError(str(e)) from e
    ops.op_mark_uploaded(game_id, save_id, gate["generation"], transfer_ok=True, verified=False)
    if progress:
        progress("Upload finished", 1.0)
    return {**gate, "transfer": "live_dt", "note": "upload finished"}


def stage_upload_for_manual(game_id: str, save_id: str, destination_user_id: str, out_dir: Path) -> dict:
    """Copy validated upload/ package to an external folder (USB / DT drop)."""
    gate = ops.op_upload_local_gate(game_id, save_id, destination_user_id)
    out_dir = Path(out_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(gate["upload_dir"], out_dir)
    return {**gate, "staged_to": str(out_dir.resolve())}
