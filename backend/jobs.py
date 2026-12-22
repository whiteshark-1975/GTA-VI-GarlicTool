"""Job queue with duplicate request-id protection."""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from .config import load_config, update_config
from .dt import pairing
from . import registries
from .workflow import ops
from .garlic_client import GarlicError, format_garlic_ui, is_transient
from .workflow.ops import WorkflowError


def _job_error_message(exc: BaseException) -> str:
    if isinstance(exc, GarlicError):
        return format_garlic_ui(exc)
    return str(exc)[:160]

_lock = threading.RLock()
_jobs: dict[str, dict] = {}
_by_request: dict[str, str] = {}
_active_job: str | None = None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _require_target(body: dict, *, need_source: bool = False) -> tuple[str, str, str, str]:
    game_id = str(body.get("game_id") or "").strip()
    source = str(body.get("source_user_id") or "").strip()
    dest = str(body.get("destination_user_id") or "").strip()
    if not game_id:
        raise WorkflowError("Select game before this action")
    save_id = str(body.get("save_id") or "").strip() or registries.default_save_id(game_id)
    if need_source and not source:
        raise WorkflowError("Select PS5 user before Download")
    return game_id, save_id, source, dest


def get_job(job_id: str) -> dict | None:
    with _lock:
        j = _jobs.get(job_id)
        return dict(j) if j else None


def list_recent(limit: int = 30) -> list[dict]:
    with _lock:
        jobs = sorted(_jobs.values(), key=lambda j: j.get("created_at") or "", reverse=True)
        return [dict(j) for j in jobs[:limit]]


def active_job_id() -> str | None:
    with _lock:
        return _active_job


def _ui_log_lines(log: list | None) -> list[str]:
    """Short human lines only — never stack traces in the Now panel."""
    out: list[str] = []
    for raw in log or []:
        line = str(raw or "").strip()
        if not line:
            continue
        if "Traceback (most recent call last)" in line or (
            line.startswith("File ") and ", line " in line
        ):
            parts = [p.strip() for p in line.splitlines() if p.strip()]
            # Prefer the final Exception: message line
            pick = next(
                (p for p in reversed(parts) if "Error:" in p or p.startswith("failed")),
                parts[-1] if parts else "failed",
            )
            if "Error:" in pick:
                pick = pick.split("Error:", 1)[-1].strip()
            line = pick or "failed"
        if len(line) > 160:
            line = line[:157] + "…"
        if not out or out[-1] != line:
            out.append(line)
    return out[-8:]


def _persist_live(job: dict) -> None:
    try:
        from .paths import data_root

        path = data_root() / "live_job.json"
        slim = {
            "id": job.get("id"),
            "operation": job.get("operation"),
            "status": job.get("status"),
            "progress": job.get("progress"),
            "message": job.get("message"),
            "error": job.get("error"),
            "updated_at": job.get("updated_at"),
            "log": _ui_log_lines(job.get("log")),
            "game_id": job.get("game_id"),
            "save_id": job.get("save_id"),
        }
        path.write_text(json.dumps(slim), encoding="utf-8")
    except Exception:
        pass


def _scrub_job(job: dict) -> dict:
    out = dict(job)
    out["log"] = _ui_log_lines(out.get("log"))
    msg = str(out.get("message") or "")
    err = str(out.get("error") or "")
    if "Traceback (most recent call last)" in msg:
        out["message"] = _ui_log_lines([msg])[-1] if _ui_log_lines([msg]) else "failed"
    if "Traceback (most recent call last)" in err:
        out["error"] = _ui_log_lines([err])[-1] if _ui_log_lines([err]) else "failed"
    return out


def clear_live_panel(message: str = "idle") -> None:
    """Wipe Now-panel state (in-memory + live_job.json)."""
    global _active_job
    with _lock:
        _jobs.clear()
        _by_request.clear()
        _active_job = None
    try:
        from .paths import data_root
        from datetime import datetime, timezone

        path = data_root() / "live_job.json"
        path.write_text(
            json.dumps(
                {
                    "id": None,
                    "operation": None,
                    "status": "idle",
                    "progress": 0,
                    "message": message,
                    "error": None,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "log": [message] if message else [],
                    "game_id": None,
                    "save_id": None,
                }
            ),
            encoding="utf-8",
        )
    except Exception:
        pass


def live_snapshot() -> dict | None:
    with _lock:
        if _active_job and _active_job in _jobs:
            return _scrub_job(_jobs[_active_job])
        recent = sorted(_jobs.values(), key=lambda j: j.get("updated_at") or "", reverse=True)
        if recent:
            return _scrub_job(recent[0])
    try:
        from .paths import data_root

        path = data_root() / "live_job.json"
        if path.is_file():
            return _scrub_job(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        return None
    return None


def _update(job_id: str, **fields) -> None:
    with _lock:
        j = _jobs[job_id]
        j.update(fields)
        j["updated_at"] = _now()
        if "message" in fields and fields["message"]:
            log = j.setdefault("log", [])
            msg = str(fields["message"])
            if not log or log[-1] != msg:
                log.append(msg)
        snap = dict(j)
    _persist_live(snap)


def submit(body: dict) -> dict:
    request_id = str(body.get("request_id") or "").strip()
    operation = str(body.get("operation") or "").strip()
    if not request_id:
        raise ValueError("request_id required")
    if not operation:
        raise ValueError("operation required")

    with _lock:
        if request_id in _by_request:
            existing = _jobs[_by_request[request_id]]
            return dict(existing)
        for j in _jobs.values():
            if j.get("status") in ("queued", "running") and j.get("operation") == operation:
                if str(j.get("game_id") or "") == str(body.get("game_id") or "") and str(
                    j.get("save_id") or ""
                ) == str(body.get("save_id") or ""):
                    return dict(j)
        job_id = uuid.uuid4().hex
        job = {
            "id": job_id,
            "request_id": request_id,
            "operation": operation,
            "status": "queued",
            "progress": 0.0,
            "message": "queued",
            "created_at": _now(),
            "updated_at": _now(),
            "error": None,
            "log": [],
            "game_id": body.get("game_id"),
            "save_id": body.get("save_id"),
            "source_user_id": body.get("source_user_id"),
            "destination_user_id": body.get("destination_user_id"),
            "result": None,
        }
        _jobs[job_id] = job
        _by_request[request_id] = job_id

    t = threading.Thread(target=_run, args=(job_id, body), daemon=True)
    t.start()
    return dict(job)


def _run(job_id: str, body: dict) -> None:
    global _active_job
    with _lock:
        _active_job = job_id
    _update(job_id, status="running", message="Starting…", progress=0.02)

    def progress(msg: str, pct: float | None) -> None:
        fields: dict[str, Any] = {"message": msg}
        if pct is not None:
            fields["progress"] = float(pct)
        _update(job_id, **fields)

    op = body.get("operation")
    game_id = body.get("game_id")
    save_id = body.get("save_id")
    source = body.get("source_user_id") or ""
    dest = body.get("destination_user_id") or ""

    try:
        # persist active selection
        if game_id or save_id:
            update_config(
                {
                    "active": {
                        "game_id": game_id,
                        "save_id": save_id,
                        "source_user_id": source or None,
                        "destination_user_id": dest or None,
                    }
                }
            )

        result: Any = None
        if op == "pair":
            result = pairing.start_pairing(float(body.get("timeout_sec") or 180))
        elif op == "init":
            result = ops.op_init(game_id, save_id, progress=progress)
        elif op == "download":
            game_id, save_id, source, dest = _require_target(body, need_source=True)
            # Prefer inbox/import_path; else live DT pull via Shuttle engine (POWER_NOW).
            import_path = body.get("import_path")
            from pathlib import Path
            from .paths import data_root, app_root
            from .dt import transfer as dt_transfer

            force_new = bool(body.get("force_new") or body.get("new_download"))
            live_pull = body.get("live") is True
            if import_path:
                src = Path(import_path)
                result = ops.op_import_original(
                    game_id, save_id, src, source_user_id=source, force_new=force_new, progress=progress
                )
            else:
                candidates = [
                    data_root() / "inbox" / str(game_id) / str(save_id),
                    app_root() / "inbox" / str(game_id) / str(save_id),
                ]
                src = next((p for p in candidates if p.is_dir() and any(p.iterdir())), None)
                if src is not None and not live_pull:
                    result = ops.op_import_original(
                        game_id, save_id, src, source_user_id=source, force_new=force_new, progress=progress
                    )
                else:
                    result = dt_transfer.live_pull(
                        game_id,
                        save_id,
                        source_user_id=source,
                        force_new=True,
                        progress=progress,
                    )
            from .manifest import load_manifest as _lm

            mm = _lm(game_id, save_id)
            if mm["states"]["decrypted"].get("valid"):
                progress("original + decrypted locked — work in edit/ only", 1.0)
            else:
                progress("Base sealed — decrypting (copy → edit/)", 0.92)
                dec = ops.op_decrypt(game_id, save_id, progress=progress)
                result = {**(result or {}), "decrypt": dec}
        elif op == "decrypt":
            result = ops.op_decrypt(game_id, save_id, progress=progress)
            # autofill ACCOUNT_ID onto source user from param.sfo (once per decrypt)
            try:
                from . import catalog_sync
                from .paths import save_root

                catalog_sync.fill_account_id_from_tree(
                    source or (load_config().get("active") or {}).get("source_user_id") or "",
                    save_root(game_id, save_id) / "edit",
                )
            except Exception:
                pass
        elif op == "encrypt":
            if not dest:
                dest = source
            if not dest:
                raise WorkflowError("destination_user_id required for encrypt")
            result = ops.op_encrypt(game_id, save_id, dest, resign=False, progress=progress)
        elif op == "encrypt_resign":
            if not dest:
                raise WorkflowError("destination_user_id required for encrypt_resign")
            result = ops.op_encrypt(game_id, save_id, dest, resign=True, progress=progress)
        elif op == "sealed_resign":
            if not dest:
                raise WorkflowError("destination_user_id required for sealed_resign")
            result = ops.op_sealed_resign(game_id, save_id, dest, progress=progress)
        elif op == "prepare_upload":
            result = ops.op_prepare_upload(game_id, save_id, progress=progress)
        elif op == "upload":
            from .dt import transfer as dt_transfer

            if body.get("simulate") or body.get("mark_only") or body.get("confirm_transfer"):
                gate = ops.op_upload_local_gate(game_id, save_id, dest)
                ops.op_mark_uploaded(game_id, save_id, gate["generation"], transfer_ok=True, verified=False)
                result = {
                    **gate,
                    "transfer": "marked_local",
                    "note": "transfer_ok_unverified — remote read-back not performed",
                }
            elif body.get("package_only"):
                gate = ops.op_upload_local_gate(game_id, save_id, dest)
                ops.op_mark_uploaded(game_id, save_id, gate["generation"], transfer_ok=True, verified=False)
                result = {
                    **gate,
                    "transfer": "package_ready",
                    "note": "Upload package validated — package_only=true skipped live DT",
                }
            else:
                result = dt_transfer.live_upload(game_id, save_id, dest, progress=progress)
        elif op == "continue_editing":
            result = ops.op_continue_editing(game_id, save_id, progress=progress)
        elif op == "rebuild_from_base":
            game_id, save_id, _, _ = _require_target(body)
            result = ops.op_rebuild_from_base(game_id, save_id, progress=progress)
        elif op == "reset_edit":
            result = ops.op_reset_edit(game_id, save_id, progress=progress)
        elif op == "rollback":
            result = ops.op_rollback(game_id, save_id, progress=progress)
        elif op == "new_download":
            from .dt import transfer as dt_transfer
            from pathlib import Path
            from .paths import data_root, app_root

            import_path = body.get("import_path")
            if import_path:
                result = ops.op_import_original(
                    game_id, save_id, Path(import_path), source_user_id=source, force_new=True, progress=progress
                )
            else:
                candidates = [
                    data_root() / "inbox" / str(game_id) / str(save_id),
                    app_root() / "inbox" / str(game_id) / str(save_id),
                ]
                src = next((p for p in candidates if p.is_dir() and any(p.iterdir())), None)
                if src is not None and body.get("inbox_only"):
                    result = ops.op_import_original(
                        game_id, save_id, src, source_user_id=source, force_new=True, progress=progress
                    )
                else:
                    result = dt_transfer.live_pull(
                        game_id,
                        save_id,
                        source_user_id=source,
                        force_new=True,
                        progress=progress,
                    )
        else:
            raise WorkflowError(f"unknown operation: {op}")

        _update(job_id, status="succeeded", progress=1.0, message="succeeded", result=result, error=None)
    except Exception as e:
        err = _job_error_message(e)
        # Never dump Python tracebacks into the UI log — one short error line only.
        _update(
            job_id,
            status="failed",
            message=err,
            error=err,
        )
    finally:
        with _lock:
            if _active_job == job_id:
                _active_job = None


# silence unused import warning helpers
Callable = Callable  # noqa