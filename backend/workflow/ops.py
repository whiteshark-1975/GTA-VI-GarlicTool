"""Core workflow operations — reliability gates enforced."""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from typing import Any, Callable

from .. import journal, registries
from ..account_id import verify_account_in_tree
from ..garlic_client import GarlicClient, format_garlic_ui, make_workspace_zip, reset_progress_chime
from ..generations import generation_number, new_session_id, next_download, next_edit
from ..hashing import directory_manifest, hashes_equal
from ..locks import save_lock
from ..manifest import enrich_artifacts_from_disk, load_manifest, save_manifest, update_manifest
from ..paths import ensure_save_tree, save_root
from . import fsutil

Progress = Callable[[str, float | None], None]


class WorkflowError(RuntimeError):
    pass


def _progress(cb: Progress | None, message: str, pct: float | None = None) -> None:
    if cb:
        cb(message, pct)


def _assert_original_unchanged(m: dict, root: Path) -> None:
    """original/ is written once at download — never modified by edit/encrypt/upload."""
    _assert_stage_frozen(m, root, "original")


def _assert_decrypted_unchanged(m: dict, root: Path) -> None:
    """decrypted/ is the locked Garlic copy. Work only happens in edit/."""
    _assert_stage_frozen(m, root, "decrypted")


def _assert_stage_frozen(m: dict, root: Path, name: str) -> None:
    st = (m.get("states") or {}).get(name) or {}
    if not st.get("valid"):
        return
    recorded = st.get("directory_hash") or ""
    if not recorded:
        return
    cur = directory_manifest(root / name)
    if cur["directory_hash"] != recorded:
        raise WorkflowError(f"{name}/ is locked — only edit/ may change. {name}/ hash mismatch.")


def _mark_stage(m: dict, name: str, *, valid: bool, dirty: bool, generation: str | None, man: dict) -> None:
    m["states"][name] = {
        "valid": valid,
        "dirty": dirty,
        "hash": man.get("directory_hash", ""),
        "directory_hash": man.get("directory_hash", ""),
        "file_count": man.get("file_count", 0),
        "generation": generation,
    }


def _dirty_downstream(m: dict, from_stage: str) -> None:
    order = ["original", "decrypted", "edit", "encrypted", "upload"]
    try:
        idx = order.index(from_stage)
    except ValueError:
        return
    for name in order[idx + 1 :]:
        st = m["states"][name]
        if st.get("valid") or st.get("directory_hash"):
            st["dirty"] = True
            st["valid"] = False


def session_status(game_id: str | None, save_id: str | None, busy: bool = False, job_id: str | None = None) -> dict:
    if not game_id or not save_id:
        return {
            "active": False,
            "generation": 0,
            "game_id": game_id,
            "save_id": save_id,
            "source_user_id": None,
            "destination_user_id": None,
            "artifacts": {
                "original": "missing",
                "decrypted": "missing",
                "edit": "missing",
                "encrypted": "missing",
                "upload": "missing",
            },
            "busy": busy,
            "current_job_id": job_id,
            "message": "Select a game and save",
            "download_generation_id": None,
            "active_edit_generation": None,
            "last_encrypted_generation": None,
            "last_uploaded_generation": None,
            "resigned_to": "",
            "recommended_next": "download",
        }
    ensure_save_tree(game_id, save_id)
    m = load_manifest(game_id, save_id)
    artifacts = enrich_artifacts_from_disk(game_id, save_id, m)
    recommended = "download"
    if artifacts["original"] == "missing":
        recommended = "download"
    elif artifacts["decrypted"] == "missing":
        recommended = "decrypt"
    elif artifacts["edit"] in ("valid", "dirty") and artifacts["encrypted"] != "valid":
        recommended = "encrypt"
    elif artifacts["encrypted"] == "valid" and artifacts["upload"] != "valid":
        recommended = "prepare_upload"
    elif artifacts["upload"] == "valid":
        recommended = "upload"
    else:
        recommended = "continue_editing"
    return {
        "active": True,
        "generation": generation_number(m.get("active_edit_generation")),
        "game_id": game_id,
        "save_id": save_id,
        "source_user_id": m.get("source_user_id") or None,
        "destination_user_id": m.get("destination_user_id") or None,
        "artifacts": artifacts,
        "busy": busy,
        "current_job_id": job_id,
        "message": m.get("last_operation_status") or None,
        "active_session_id": m.get("active_session_id"),
        "download_generation_id": m.get("download_generation_id"),
        "active_edit_generation": m.get("active_edit_generation"),
        "last_encrypted_generation": m.get("last_encrypted_generation"),
        "last_uploaded_generation": m.get("last_uploaded_generation"),
        "resigned_to": m.get("resigned_to") or "",
        "destination_account_id": m.get("destination_account_id") or "",
        "edit_path": str((save_root(game_id, save_id) / "edit").resolve()),
        "recommended_next": recommended,
        "states": m.get("states"),
    }


def op_init(game_id: str, save_id: str, progress: Progress | None = None) -> dict:
    root = ensure_save_tree(game_id, save_id)
    fsutil.clear_dir(root / "temp")
    m = load_manifest(game_id, save_id)
    # drop incomplete staging
    enc = root / "encrypted"
    if enc.is_dir():
        for child in enc.iterdir():
            if child.is_dir() and child.name.startswith(".staging_"):
                shutil.rmtree(child, ignore_errors=True)
    journal.append_event(game_id, save_id, {"operation": "init", "status": "ok"})
    _progress(progress, "Initialized", 1.0)
    return {"manifest": m, "root": str(root)}


def op_import_original(
    game_id: str,
    save_id: str,
    source_dir: Path,
    source_user_id: str = "",
    *,
    force_new: bool = False,
    progress: Progress | None = None,
) -> dict:
    """Write original/ — the only operation allowed to change it (live DT download or forced re-pull)."""
    source_dir = Path(source_dir)
    if not source_dir.is_dir():
        raise WorkflowError(f"source not found: {source_dir}")
    with save_lock(game_id, save_id, "download"):
        root = ensure_save_tree(game_id, save_id)
        m = load_manifest(game_id, save_id)
        if m["states"]["original"].get("valid") and not force_new:
            raise WorkflowError(
                "original/ already valid — use new_download (force) to create a new source generation"
            )
        # archive previous original if replacing
        if fsutil.dir_has_files(root / "original"):
            archive = root / "logs" / f"original_archive_{m.get('download_generation_id') or 'prev'}"
            archive.parent.mkdir(parents=True, exist_ok=True)
            if archive.exists():
                shutil.rmtree(archive)
            shutil.copytree(root / "original", archive)
        gen = next_download(m.get("download_generation_id"))
        staging = root / "temp" / f"original_{gen}"
        fsutil.clear_dir(root / "temp")
        fsutil.copy_tree(source_dir, staging)
        man = directory_manifest(staging)
        if man["file_count"] == 0:
            raise WorkflowError("download/import produced empty transfer set")
        fsutil.thaw_tree(root / "original")
        fsutil.clear_dir(root / "original")
        fsutil.copy_tree(staging, root / "original")
        fsutil.clear_dir(staging.parent)
        fsutil.freeze_tree(root / "original")

        def mut(mm: dict) -> None:
            mm["download_generation_id"] = gen
            mm["source_user_id"] = source_user_id or mm.get("source_user_id") or ""
            mm["active_session_id"] = new_session_id()
            mm["active_edit_generation"] = None
            mm["last_encrypted_generation"] = None
            mm["encrypted_from"] = None
            mm["upload_from"] = None
            mm["resigned_to"] = ""
            _mark_stage(mm, "original", valid=True, dirty=False, generation=gen, man=man)
            for name in ("decrypted", "edit", "encrypted", "upload"):
                mm["states"][name] = {
                    "valid": False,
                    "dirty": True,
                    "hash": "",
                    "directory_hash": "",
                    "generation": None,
                }
            mm["last_operation"] = "download"
            mm["last_operation_status"] = f"base sealed {gen} — read-only reference for all edits"
            mm.setdefault("history", []).append({"op": "download", "generation": gen})

        m = update_manifest(game_id, save_id, mut)
        registries.upsert_save({"id": save_id, "name": save_id, "game_id": game_id})
        journal.append_event(
            game_id,
            save_id,
            {
                "operation": "download",
                "status": "ok",
                "generation": gen,
                "output_hash": man["directory_hash"],
            },
        )
        _progress(progress, f"Original {gen} ready", 1.0)
        return {"generation": gen, "hash": man["directory_hash"], "manifest": m}


def _decrypt_from_original(
    game_id: str,
    save_id: str,
    m: dict,
    root: Path,
    *,
    platform: str,
    from_base: bool,
    progress: Progress | None,
) -> dict:
    """Read sealed original/ once → lock decrypted/; copy that into edit/ to work on."""
    if m["states"]["decrypted"].get("valid"):
        raise WorkflowError("decrypted/ is locked — work in edit/ only (copy of decrypted)")
    images = fsutil.list_sealed_images(root / "original")
    if not images:
        raise WorkflowError("no sealed save files in original/ — need full DT download")
    client = GarlicClient()
    reset_progress_chime()
    staging = root / "temp" / "decrypt_out"
    staging.mkdir(parents=True, exist_ok=True)

    def _slot_done(slot: Path) -> bool:
        if not slot.is_dir():
            return False
        for p in slot.rglob("*"):
            if not p.is_file() or p.suffix.lower() == ".zip" or p.stat().st_size < 32:
                continue
            if p.name in ("chives.json", "param.sfo", "keystone"):
                return True
        return False

    n = max(len(images), 1)
    pending = [im for im in images if not _slot_done(staging / im.name)]
    if pending:
        short0 = pending[0].name[6:] if pending[0].name.startswith("sdimg_") else pending[0].name
        idx0 = next(i for i, im in enumerate(images) if im == pending[0]) + 1
        _progress(progress, f"{idx0}/{n} next {short0}", (idx0 - 1) / n)
    for i, img in enumerate(images):
        slot_out = staging / img.name
        slot_out.mkdir(parents=True, exist_ok=True)
        if _slot_done(slot_out):
            continue
        short = img.name[6:] if img.name.startswith("sdimg_") else img.name
        label = f"{i + 1}/{n} next {short}"
        pct = i / n

        def on_garlic(j, label=label, pct=pct):
            extra = str((j or {}).get("message") or "").strip()
            if extra.lower() in ("done", "completed", "success", "succeeded", ""):
                _progress(progress, label, pct)
                return
            if extra.startswith("HTTP") or "error code" in extra.lower() or extra[:3].isdigit():
                extra = format_garlic_ui(extra)
            _progress(progress, f"{label} — {extra}"[:160], pct)

        _progress(progress, label, pct)
        client.decrypt(img, slot_out, platform=platform, on_status=on_garlic)
    man = directory_manifest(staging)
    if fsutil.dir_has_files(root / "decrypted"):
        arch = root / "logs" / f"decrypted_archive_{m.get('download_generation_id')}"
        if arch.exists():
            shutil.rmtree(arch)
        shutil.copytree(root / "decrypted", arch)
    fsutil.thaw_tree(root / "decrypted")
    fsutil.clear_dir(root / "decrypted")
    fsutil.copy_tree(staging, root / "decrypted")
    fsutil.freeze_tree(root / "decrypted")
    fsutil.freeze_tree(root / "original")
    if fsutil.dir_has_files(root / "edit"):
        arch_e = root / "logs" / f"edit_before_decrypt_{m.get('active_edit_generation') or 'prev'}"
        if arch_e.exists():
            shutil.rmtree(arch_e)
        shutil.copytree(root / "edit", arch_e)
    fsutil.clear_dir(root / "edit")
    fsutil.copy_tree(root / "decrypted", root / "edit")
    fsutil.thaw_tree(root / "edit")
    edit_man = directory_manifest(root / "edit")
    edit_gen = next_edit(m.get("active_edit_generation") if from_base else None)
    gen = m["download_generation_id"]

    def mut(mm: dict) -> None:
        _mark_stage(mm, "decrypted", valid=True, dirty=False, generation=gen, man=man)
        _mark_stage(mm, "edit", valid=True, dirty=False, generation=edit_gen, man=edit_man)
        mm["active_edit_generation"] = edit_gen
        mm["parent_generation_id"] = gen
        mm["states"]["encrypted"] = {
            "valid": False,
            "dirty": True,
            "hash": "",
            "directory_hash": "",
            "generation": None,
        }
        mm["states"]["upload"] = {
            "valid": False,
            "dirty": True,
            "hash": "",
            "directory_hash": "",
            "generation": None,
        }
        op_name = "rebuild_from_base" if from_base else "decrypt"
        mm["last_operation"] = op_name
        mm["last_operation_status"] = f"from base {gen} → edit {edit_gen}"

    m = update_manifest(game_id, save_id, mut)
    fsutil.clear_dir(root / "temp")
    journal.append_event(
        game_id,
        save_id,
        {
            "operation": "rebuild_from_base" if from_base else "decrypt",
            "status": "ok",
            "generation": gen,
            "edit": edit_gen,
        },
    )
    _progress(progress, "Decrypt complete", 1.0)
    return {"download_generation": gen, "edit_generation": edit_gen, "edit_path": str(root / "edit")}


def op_decrypt(game_id: str, save_id: str, progress: Progress | None = None) -> dict:
    game = registries.get_game(game_id) or {}
    platform = (game.get("platform") or "ps5").lower()
    with save_lock(game_id, save_id, "decrypt"):
        root = ensure_save_tree(game_id, save_id)
        m = load_manifest(game_id, save_id)
        if not m["states"]["original"].get("valid"):
            raise WorkflowError("original/ not valid — download first")
        _assert_original_unchanged(m, root)
        if m["states"]["decrypted"].get("valid"):
            _assert_decrypted_unchanged(m, root)
            raise WorkflowError("decrypted/ is locked — work in edit/ only")
        return _decrypt_from_original(
            game_id, save_id, m, root, platform=platform, from_base=False, progress=progress
        )


def op_rebuild_from_base(game_id: str, save_id: str, progress: Progress | None = None) -> dict:
    """Reset edit/ from locked decrypted/ — never rewrite decrypted/ or original/."""
    with save_lock(game_id, save_id, "rebuild_from_base"):
        root = ensure_save_tree(game_id, save_id)
        m = load_manifest(game_id, save_id)
        _assert_original_unchanged(m, root)
        _assert_decrypted_unchanged(m, root)
        if not m["states"]["decrypted"].get("valid"):
            raise WorkflowError("decrypted/ not valid — decrypt once first")
        return op_reset_edit(game_id, save_id, progress=progress)


def _refresh_edit_generation(game_id: str, save_id: str) -> dict:
    """If edit/ hash differs from recorded, bump edit generation and dirty downstream."""
    root = save_root(game_id, save_id)
    m = load_manifest(game_id, save_id)
    man = directory_manifest(root / "edit")
    recorded = m["states"]["edit"].get("directory_hash")
    if recorded and man["directory_hash"] == recorded and m["states"]["edit"].get("valid"):
        return m
    edit_gen = next_edit(m.get("active_edit_generation"))

    def mut(mm: dict) -> None:
        mm["parent_generation_id"] = mm.get("active_edit_generation")
        mm["active_edit_generation"] = edit_gen
        _mark_stage(mm, "edit", valid=True, dirty=False, generation=edit_gen, man=man)
        _dirty_downstream(mm, "edit")
        mm["last_operation"] = "edit_detected"
        mm["last_operation_status"] = f"edit advanced to {edit_gen}"

    return update_manifest(game_id, save_id, mut)


def op_continue_editing(game_id: str, save_id: str, progress: Progress | None = None) -> dict:
    with save_lock(game_id, save_id, "continue_editing"):
        m = load_manifest(game_id, save_id)
        if not m["states"]["edit"].get("valid") and not fsutil.dir_has_files(save_root(game_id, save_id) / "edit"):
            raise WorkflowError("no edit workspace — decrypt first")
        m = _refresh_edit_generation(game_id, save_id)
        root = save_root(game_id, save_id)
        journal.append_event(
            game_id,
            save_id,
            {
                "operation": "continue_editing",
                "status": "ok",
                "generation": m.get("active_edit_generation"),
                "edit_path": str((root / "edit").resolve()),
            },
        )
        _progress(progress, "Continue from edit", 1.0)
        return {
            "edit_generation": m.get("active_edit_generation"),
            "edit_path": str((root / "edit").resolve()),
            "message": "Continue from existing edit/ — no download/decrypt",
        }


def op_encrypt(
    game_id: str,
    save_id: str,
    destination_user_id: str,
    *,
    resign: bool = False,
    progress: Progress | None = None,
) -> dict:
    game = registries.get_game(game_id) or {}
    platform = (game.get("platform") or "ps5").lower()
    if not destination_user_id:
        raise WorkflowError("destination user required")
    account_id = registries.resolve_account_id(destination_user_id)
    with save_lock(game_id, save_id, "encrypt_resign" if resign else "encrypt"):
        root = ensure_save_tree(game_id, save_id)
        m = _refresh_edit_generation(game_id, save_id)
        _assert_original_unchanged(m, root)
        _assert_decrypted_unchanged(m, root)
        if not fsutil.dir_has_files(root / "edit"):
            raise WorkflowError("edit/ empty")
        extra_14 = root / "edit" / "sdimg_SAVEDATASARC0000" / "sdimg_SAVEDATASARC0000" / "SARC0014"
        if extra_14.is_file():
            extra_14.unlink()
        edit_gen = m["active_edit_generation"]
        snap = root / "temp" / f"edit_snap_{edit_gen}"
        fsutil.clear_dir(root / "temp")
        fsutil.snapshot_dir(root / "edit", snap)
        snap_hash = directory_manifest(snap)
        workspaces: list[Path] = []
        for p in sorted(snap.iterdir()):
            if not p.is_dir() or not p.name.startswith("sdimg_"):
                continue
            inner = p / p.name
            work = inner if inner.is_dir() else p
            if (work / "chives.json").is_file() or list(work.rglob("param.sfo")):
                workspaces.append(work)
        if not workspaces:
            raise WorkflowError("edit/ has no Garlic workspaces to encrypt")
        staging = root / "encrypted" / f".staging_{edit_gen}"
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir(parents=True)
        client = GarlicClient()
        reset_progress_chime()
        n = len(workspaces)
        story_out: Path | None = None
        for i, work in enumerate(workspaces):
            short = work.name[6:] if work.name.startswith("sdimg_") else work.name
            label = f"{i + 1}/{n} encrypt {short}"
            _progress(progress, label, i / n)

            def on_enc(j, label=label, pct=i / n):
                extra = str((j or {}).get("message") or (j or {}).get("status") or "").strip()
                if extra.lower() in ("", "done", "completed", "success", "succeeded"):
                    _progress(progress, label, pct)
                    return
                if extra.startswith("HTTP") or "error code" in extra.lower():
                    extra = format_garlic_ui(extra)
                _progress(progress, f"{label} — {extra}"[:160], pct)

            zip_path = root / "temp" / f"ws_{work.name}.zip"
            make_workspace_zip(work, zip_path)
            out_image = staging / work.name
            client.encrypt(zip_path, account_id, out_image, platform=platform, on_status=on_enc)
            if "SARC" in work.name.upper():
                story_out = out_image
        out_image = story_out or next(staging.iterdir())
        # copy PS4 companion bins from original if present
        if platform == "ps4" and (root / "original").is_dir():
            for p in (root / "original").iterdir():
                if p.is_file() and p.suffix.lower() == ".bin":
                    shutil.copy2(p, staging / p.name)
        # race check
        after = directory_manifest(root / "edit")
        if after["directory_hash"] != snap_hash["directory_hash"]:
            shutil.rmtree(staging, ignore_errors=True)
            raise WorkflowError("edit/ changed during encrypt — output rejected")
        # optional verify by decrypt one image into temp and check ACCOUNT_ID
        verify_dir = root / "temp" / "acct_verify"
        fsutil.clear_dir(verify_dir)
        try:
            client.decrypt(out_image, verify_dir, platform=platform)
            ok, detail = verify_account_in_tree(verify_dir, account_id)
            if not ok:
                shutil.rmtree(staging, ignore_errors=True)
                raise WorkflowError(f"ACCOUNT_ID verify failed: {detail}")
        except WorkflowError:
            raise
        except Exception as e:
            # If decrypt verify fails for structural reasons, still refuse rather than silent success
            shutil.rmtree(staging, ignore_errors=True)
            raise WorkflowError(f"ACCOUNT_ID verify could not complete: {e}") from e
        current = root / "encrypted" / "current"
        fsutil.promote_staging(staging, current)
        enc_man = directory_manifest(current)

        def mut(mm: dict) -> None:
            mm["destination_user_id"] = destination_user_id
            mm["destination_account_id"] = account_id
            mm["resigned_to"] = account_id
            mm["encrypted_from"] = edit_gen
            mm["last_encrypted_generation"] = edit_gen
            _mark_stage(mm, "encrypted", valid=True, dirty=False, generation=edit_gen, man=enc_man)
            mm["states"]["upload"] = {
                "valid": False,
                "dirty": True,
                "hash": "",
                "directory_hash": "",
                "generation": None,
            }
            mm["last_operation"] = "encrypt_resign" if resign else "encrypt"
            mm["last_operation_status"] = f"encrypted {edit_gen} → {account_id}"

        m = update_manifest(game_id, save_id, mut)
        # auto prepare upload package
        op_prepare_upload(game_id, save_id, progress=progress, _already_locked=True)
        journal.append_event(
            game_id,
            save_id,
            {
                "operation": "encrypt_resign" if resign else "encrypt",
                "status": "ok",
                "generation": edit_gen,
                "destination_account_id": account_id,
                "output_hash": enc_man["directory_hash"],
            },
        )
        _progress(progress, "Encrypt complete", 1.0)
        return {
            "edit_generation": edit_gen,
            "destination_account_id": account_id,
            "hash": enc_man["directory_hash"],
        }


def op_prepare_upload(
    game_id: str,
    save_id: str,
    progress: Progress | None = None,
    _already_locked: bool = False,
) -> dict:
    def run() -> dict:
        root = ensure_save_tree(game_id, save_id)
        m = load_manifest(game_id, save_id)
        _assert_original_unchanged(m, root)
        if not m["states"]["encrypted"].get("valid"):
            raise WorkflowError("encrypted/ not valid")
        current = root / "encrypted" / "current"
        enc_hash = directory_manifest(current)
        if enc_hash["directory_hash"] != m["states"]["encrypted"].get("directory_hash"):
            raise WorkflowError("encrypted package hash mismatch")
        # for edit-based encrypt, edit must still match encrypted_from
        if m.get("encrypted_from"):
            edit_hash = directory_manifest(root / "edit")
            if edit_hash["directory_hash"] != m["states"]["edit"].get("directory_hash"):
                raise WorkflowError("edit/ changed since encrypt — re-encrypt before upload")
            if m["encrypted_from"] != m.get("active_edit_generation"):
                # allow if edit gen matches encrypted_from still recorded as last
                if m["encrypted_from"] != m.get("last_encrypted_generation"):
                    raise WorkflowError("stale encrypt generation")
        fsutil.clear_dir(root / "upload")
        fsutil.copy_tree(current, root / "upload")
        # include original companions not in encrypted if missing
        for p in (root / "original").iterdir() if (root / "original").is_dir() else []:
            if p.is_file() and p.suffix.lower() == ".bin":
                dest = root / "upload" / p.name
                if not dest.exists():
                    shutil.copy2(p, dest)
        up_man = directory_manifest(root / "upload")
        if up_man["file_count"] == 0:
            raise WorkflowError("upload package empty")

        def mut(mm: dict) -> None:
            mm["upload_from"] = mm.get("last_encrypted_generation")
            _mark_stage(
                mm,
                "upload",
                valid=True,
                dirty=False,
                generation=mm.get("last_encrypted_generation"),
                man=up_man,
            )
            mm["last_operation"] = "prepare_upload"
            mm["last_operation_status"] = "upload package ready"

        m = update_manifest(game_id, save_id, mut)
        _progress(progress, "Upload package ready", 1.0)
        return {"hash": up_man["directory_hash"], "files": up_man["file_count"]}

    if _already_locked:
        return run()
    with save_lock(game_id, save_id, "prepare_upload"):
        return run()


def op_sealed_resign(
    game_id: str,
    save_id: str,
    destination_user_id: str,
    progress: Progress | None = None,
) -> dict:
    game = registries.get_game(game_id) or {}
    platform = (game.get("platform") or "ps5").lower()
    if not destination_user_id:
        raise WorkflowError("destination user required")
    account_id = registries.resolve_account_id(destination_user_id)
    with save_lock(game_id, save_id, "sealed_resign"):
        root = ensure_save_tree(game_id, save_id)
        m = load_manifest(game_id, save_id)
        if not m["states"]["original"].get("valid"):
            raise WorkflowError("original/ not valid — need sealed source")
        _assert_original_unchanged(m, root)
        images = fsutil.list_sealed_images(root / "original")
        if not images:
            raise WorkflowError("no sealed save files in original/ — need full DT download")
        # read original only — resign output goes to encrypted staging
        edit_gen = next_edit(m.get("active_edit_generation"))
        staging = root / "encrypted" / f".staging_sealed_{edit_gen}"
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir(parents=True)
        client = GarlicClient()
        for i, img in enumerate(images):
            out = staging / img.name
            _progress(progress, f"Resigning {img.name}", i / max(len(images), 1))
            client.resign(img, account_id, out, platform=platform)
        for p in (root / "original").iterdir():
            if p.is_file() and p.suffix.lower() == ".bin":
                shutil.copy2(p, staging / p.name)
        # verify
        verify_dir = root / "temp" / "sealed_verify"
        fsutil.clear_dir(verify_dir)
        sample = fsutil.list_sealed_images(staging)[0]
        client.decrypt(sample, verify_dir, platform=platform)
        ok, detail = verify_account_in_tree(verify_dir, account_id)
        if not ok:
            shutil.rmtree(staging, ignore_errors=True)
            raise WorkflowError(f"ACCOUNT_ID verify failed: {detail}")
        current = root / "encrypted" / "current"
        fsutil.promote_staging(staging, current)
        enc_man = directory_manifest(current)

        def mut(mm: dict) -> None:
            mm["destination_user_id"] = destination_user_id
            mm["destination_account_id"] = account_id
            mm["resigned_to"] = account_id
            mm["encrypted_from"] = f"sealed:{mm.get('download_generation_id')}"
            mm["last_encrypted_generation"] = edit_gen
            mm["active_edit_generation"] = mm.get("active_edit_generation") or edit_gen
            _mark_stage(mm, "encrypted", valid=True, dirty=False, generation=edit_gen, man=enc_man)
            mm["states"]["upload"] = {
                "valid": False,
                "dirty": True,
                "hash": "",
                "directory_hash": "",
                "generation": None,
            }
            mm["last_operation"] = "sealed_resign"
            mm["last_operation_status"] = f"sealed resign → {account_id}"

        update_manifest(game_id, save_id, mut)
        op_prepare_upload(game_id, save_id, progress=progress, _already_locked=True)
        journal.append_event(
            game_id,
            save_id,
            {
                "operation": "sealed_resign",
                "status": "ok",
                "destination_account_id": account_id,
                "output_hash": enc_man["directory_hash"],
            },
        )
        _progress(progress, "Sealed resign complete", 1.0)
        return {"destination_account_id": account_id, "hash": enc_man["directory_hash"]}


def op_upload_local_gate(game_id: str, save_id: str, destination_user_id: str) -> dict:
    """Validate upload package before DT send. Returns package path + checks."""
    root = ensure_save_tree(game_id, save_id)
    m = load_manifest(game_id, save_id)
    if not m["states"]["upload"].get("valid"):
        raise WorkflowError("upload/ not valid — encrypt/prepare first")
    up = directory_manifest(root / "upload")
    if up["directory_hash"] != m["states"]["upload"].get("directory_hash"):
        raise WorkflowError("upload package hash mismatch — refuse")
    dest = destination_user_id or m.get("destination_user_id")
    if not dest:
        raise WorkflowError("destination user required")
    account_id = registries.resolve_account_id(dest)
    if m.get("resigned_to") and m["resigned_to"].lower() != account_id.lower():
        raise WorkflowError(
            f"destination account {account_id} != resigned_to {m['resigned_to']} — refuse upload"
        )
    # edit-based: require encrypted_from still matches active edit
    if m.get("encrypted_from") and not str(m["encrypted_from"]).startswith("sealed:"):
        if m["encrypted_from"] != m.get("active_edit_generation"):
            raise WorkflowError(
                f"stale upload: encrypted from {m['encrypted_from']} but active edit is {m.get('active_edit_generation')}"
            )
        edit_hash = directory_manifest(root / "edit")
        if edit_hash["directory_hash"] != m["states"]["edit"].get("directory_hash"):
            raise WorkflowError("edit/ changed after encrypt — re-encrypt; refuse stale upload")
    return {
        "upload_dir": str((root / "upload").resolve()),
        "hash": up["directory_hash"],
        "destination_user_id": dest,
        "destination_account_id": account_id,
        "generation": m.get("last_encrypted_generation"),
    }


def op_mark_uploaded(game_id: str, save_id: str, generation: str, transfer_ok: bool, verified: bool = False) -> dict:
    def mut(mm: dict) -> None:
        mm["last_uploaded_generation"] = generation
        mm["last_operation"] = "upload"
        if verified:
            mm["last_operation_status"] = f"uploaded+verified {generation}"
        elif transfer_ok:
            mm["last_operation_status"] = f"transfer_ok_unverified {generation}"
        else:
            mm["last_operation_status"] = f"upload_failed {generation}"
        # upload never invalidates edit
        mm.setdefault("history", []).append(
            {"op": "upload", "generation": generation, "verified": verified, "transfer_ok": transfer_ok}
        )

    m = update_manifest(game_id, save_id, mut)
    journal.append_event(
        game_id,
        save_id,
        {
            "operation": "upload",
            "status": "ok" if transfer_ok else "failed",
            "generation": generation,
            "verified": verified,
        },
    )
    return m


def op_reset_edit(game_id: str, save_id: str, progress: Progress | None = None) -> dict:
    with save_lock(game_id, save_id, "reset_edit"):
        root = ensure_save_tree(game_id, save_id)
        m = load_manifest(game_id, save_id)
        if not m["states"]["decrypted"].get("valid"):
            raise WorkflowError("decrypted/ not valid — cannot reset")
        if fsutil.dir_has_files(root / "edit"):
            arch = root / "logs" / f"edit_archive_{m.get('active_edit_generation') or uuid.uuid4().hex[:6]}"
            if arch.exists():
                shutil.rmtree(arch)
            shutil.copytree(root / "edit", arch)
        fsutil.clear_dir(root / "edit")
        fsutil.copy_tree(root / "decrypted", root / "edit")
        fsutil.thaw_tree(root / "edit")
        edit_man = directory_manifest(root / "edit")
        edit_gen = next_edit(m.get("active_edit_generation"))

        def mut(mm: dict) -> None:
            mm["parent_generation_id"] = mm.get("active_edit_generation")
            mm["active_edit_generation"] = edit_gen
            _mark_stage(mm, "edit", valid=True, dirty=False, generation=edit_gen, man=edit_man)
            _dirty_downstream(mm, "edit")
            mm["last_operation"] = "reset_edit"
            mm["last_operation_status"] = f"edit reset to decrypted → {edit_gen}"

        m = update_manifest(game_id, save_id, mut)
        journal.append_event(game_id, save_id, {"operation": "reset_edit", "status": "ok", "generation": edit_gen})
        _progress(progress, "Edit reset from decrypted", 1.0)
        return {"edit_generation": edit_gen}


def op_rollback(game_id: str, save_id: str, progress: Progress | None = None) -> dict:
    """Restore edit from latest edit archive if present; else reset_edit. Creates new generation."""
    with save_lock(game_id, save_id, "rollback"):
        root = ensure_save_tree(game_id, save_id)
        logs = root / "logs"
        archives = sorted(logs.glob("edit_archive_*"), key=lambda p: p.stat().st_mtime if p.exists() else 0)
        if not archives:
            return op_reset_edit(game_id, save_id, progress=progress)
        src = archives[-1]
        # archive current first
        m = load_manifest(game_id, save_id)
        if fsutil.dir_has_files(root / "edit"):
            arch = logs / f"edit_archive_pre_rollback_{m.get('active_edit_generation')}"
            if arch.exists():
                shutil.rmtree(arch)
            shutil.copytree(root / "edit", arch)
        fsutil.clear_dir(root / "edit")
        fsutil.copy_tree(src, root / "edit")
        edit_man = directory_manifest(root / "edit")
        edit_gen = next_edit(m.get("active_edit_generation"))

        def mut(mm: dict) -> None:
            mm["parent_generation_id"] = mm.get("active_edit_generation")
            mm["active_edit_generation"] = edit_gen
            _mark_stage(mm, "edit", valid=True, dirty=False, generation=edit_gen, man=edit_man)
            _dirty_downstream(mm, "edit")
            mm["last_operation"] = "rollback"
            mm["last_operation_status"] = f"rollback from {src.name} → {edit_gen}"

        update_manifest(game_id, save_id, mut)
        journal.append_event(game_id, save_id, {"operation": "rollback", "status": "ok", "generation": edit_gen})
        _progress(progress, "Rollback complete", 1.0)
        return {"edit_generation": edit_gen, "restored_from": str(src)}