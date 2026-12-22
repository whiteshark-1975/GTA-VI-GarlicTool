"""FastAPI application — Whiteshark Save Manager."""
from __future__ import annotations

import secrets
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__, credentials, jobs, registries
from .config import load_config, public_settings, update_config
from .dt import pairing
from . import garlic_client
from .garlic_client import GarlicClient
from .paths import app_root, data_root, logs_root, saves_root, ui_dist
from .workflow import ops


def _load_or_create_api_token() -> str:
    path = data_root() / "api_token.txt"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_file():
            existing = path.read_text(encoding="utf-8").strip()
            if len(existing) >= 16:
                return existing
        tok = secrets.token_urlsafe(32)
        path.write_text(tok + "\n", encoding="utf-8")
        return tok
    except OSError:
        return secrets.token_urlsafe(32)


API_TOKEN = _load_or_create_api_token()
_GARLIC_STATUS_CACHE: dict[str, Any] = {"at": 0.0, "data": None}
_GARLIC_STATUS_TTL = 45.0

app = FastAPI(title="Whiteshark Save Manager", version=__version__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    for p in (saves_root(), data_root(), logs_root()):
        p.mkdir(parents=True, exist_ok=True)
    load_config()
    pairing.bootstrap_status_from_disk()
    # Launch setup once: fill missing users/games. Later = on-demand sync only.
    from . import catalog_sync

    try:
        catalog_sync.sync_catalog(force=False)
    except Exception as e:
        print(f"catalog sync on launch skipped: {e}")
    from . import watchdog

    watchdog.start()


def _auth(x_api_token: str | None, request: Request) -> None:
    # bootstrap is open; everything else needs token
    if request.url.path in ("/api/bootstrap", "/api/health"):
        return
    if request.url.path.startswith("/assets") or request.url.path in ("/", "/index.html"):
        return
    token = x_api_token or request.query_params.get("token")
    if token != API_TOKEN:
        raise HTTPException(401, "invalid or missing X-Api-Token")


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.url.path not in (
        "/api/bootstrap",
        "/api/health",
    ):
        token = request.headers.get("X-Api-Token") or request.query_params.get("token")
        if token != API_TOKEN:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
    return await call_next(request)


@app.get("/api/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/api/bootstrap")
def bootstrap():
    return {"token": API_TOKEN, "version": __version__}


@app.post("/api/catalog/sync")
async def catalog_sync_endpoint(body: dict[str, Any] | None = None):
    """On-demand users/games sync (launch already populated once)."""
    from . import catalog_sync

    body = body or {}
    return catalog_sync.sync_catalog(force=bool(body.get("force", True)))


@app.get("/api/session/status")
def session_status():
    cfg = load_config()
    active = cfg.get("active") or {}
    busy = jobs.active_job_id() is not None
    out = ops.session_status(
        active.get("game_id"),
        active.get("save_id"),
        busy=busy,
        job_id=jobs.active_job_id(),
    )
    live = jobs.live_snapshot()
    if live:
        out["live_job"] = {
            "id": live.get("id"),
            "operation": live.get("operation"),
            "status": live.get("status"),
            "progress": live.get("progress"),
            "message": live.get("message"),
            "error": live.get("error"),
            "updated_at": live.get("updated_at"),
            "log": jobs._ui_log_lines(live.get("log")),
        }
        if live.get("status") in ("queued", "running"):
            out["message"] = live.get("message")
        elif live.get("status") == "failed":
            out["message"] = live.get("error") or live.get("message")
    else:
        out["live_job"] = None
    return out


@app.post("/api/session/select")
async def session_select(body: dict[str, Any]):
    update_config(
        {
            "active": {
                "game_id": body.get("game_id"),
                "save_id": body.get("save_id"),
                "source_user_id": body.get("source_user_id"),
                "destination_user_id": body.get("destination_user_id"),
            }
        }
    )
    # also stamp onto manifest if save known
    gid, sid = body.get("game_id"), body.get("save_id")
    if gid and sid:
        def mut(m):
            if body.get("source_user_id"):
                m["source_user_id"] = body["source_user_id"]
            if body.get("destination_user_id"):
                m["destination_user_id"] = body["destination_user_id"]

        from .manifest import update_manifest

        try:
            update_manifest(gid, sid, mut)
        except Exception:
            pass
    return session_status()


@app.get("/api/games")
def get_games():
    return [
        {"id": g["id"], "name": g.get("name") or g["id"], "platform": g.get("platform")}
        for g in registries.load_games()
    ]


@app.get("/api/saves")
def get_saves(game_id: str | None = None):
    return registries.list_saves(game_id)


@app.get("/api/users")
def get_users():
    return registries.load_users()


@app.post("/api/users")
async def post_user(body: dict[str, Any]):
    return registries.upsert_user(body)


@app.get("/api/pair/status")
def pair_status():
    return pairing.status()


def _garlic_probe_bg() -> None:
    try:
        out = GarlicClient().probe()
        _GARLIC_STATUS_CACHE["at"] = time.time()
        _GARLIC_STATUS_CACHE["data"] = out
    except Exception as e:
        _GARLIC_STATUS_CACHE["at"] = time.time()
        _GARLIC_STATUS_CACHE["data"] = {
            "reachable": False,
            "host": load_config().get("garlic", {}).get("server"),
            "message": str(e)[:120],
            "last_probe_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }


@app.get("/api/garlic/status")
def garlic_status():
    host = load_config().get("garlic", {}).get("server")
    now = time.time()
    cached = garlic_client.LAST_STATUS or _GARLIC_STATUS_CACHE.get("data")
    age = now - float(_GARLIC_STATUS_CACHE.get("at") or 0)
    if not credentials.has_garlic_credentials():
        return {
            "reachable": False,
            "host": host,
            "message": "No Garlic credentials configured",
            "last_probe_at": None,
        }
    if age >= _GARLIC_STATUS_TTL or not cached:
        if not _GARLIC_STATUS_CACHE.get("probing"):
            _GARLIC_STATUS_CACHE["probing"] = True

            def _run() -> None:
                try:
                    _garlic_probe_bg()
                finally:
                    _GARLIC_STATUS_CACHE["probing"] = False

            threading.Thread(target=_run, name="wsm-garlic-probe", daemon=True).start()
    if cached:
        return cached
    return {
        "reachable": None,
        "host": host,
        "message": "checking Garlic…",
        "last_probe_at": None,
    }


@app.post("/api/garlic/probe")
async def garlic_probe(body: dict[str, Any] | None = None):
    body = body or {}
    # optional one-shot credentials from settings form (saved via DPAPI)
    wk = (body.get("password") or body.get("worker_key") or "").strip()
    iid = (body.get("username") or body.get("install_id") or "").strip()
    if wk:
        credentials.save_garlic_credentials(wk, iid)
    client = GarlicClient()
    return client.probe()


@app.get("/api/settings")
def get_settings():
    return public_settings()


@app.patch("/api/settings")
async def patch_settings(body: dict[str, Any]):
    patch: dict[str, Any] = {}
    if "host" in body and body["host"] is not None:
        patch["display"] = {"host_name": str(body["host"])}
    if body.get("host_id"):
        patch.setdefault("display", {})["host_id"] = str(body["host_id"])
    # Garlic secrets → DPAPI only
    wk = (body.get("password") or body.get("worker_key") or "").strip()
    iid = (body.get("username") or body.get("install_id") or "").strip()
    if wk:
        credentials.save_garlic_credentials(wk, iid or credentials.load_garlic_credentials().get("install_id", ""))
    if patch:
        update_config(patch)
    return public_settings()


@app.post("/api/jobs")
async def post_job(body: dict[str, Any]):
    try:
        return jobs.submit(body)
    except Exception as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    j = jobs.get_job(job_id)
    if not j:
        raise HTTPException(404, "job not found")
    return j


@app.get("/api/save/{game_id}/{save_id}/manifest")
def get_manifest(game_id: str, save_id: str):
    from .manifest import load_manifest

    return load_manifest(game_id, save_id)


@app.get("/api/save/{game_id}/{save_id}/journal")
def get_journal(game_id: str, save_id: str, limit: int = 50):
    from . import journal

    return journal.read_tail(game_id, save_id, limit)


@app.post("/api/save/{game_id}/{save_id}/export_upload")
async def export_upload(game_id: str, save_id: str, body: dict[str, Any] | None = None):
    """Copy validated upload package to a destination folder (USB / DT drop)."""
    body = body or {}
    dest = body.get("destination_user_id") or (load_config().get("active") or {}).get("destination_user_id")
    out = body.get("out_dir")
    if not out:
        raise HTTPException(400, "out_dir required")
    from .dt.transfer import stage_upload_for_manual

    try:
        return stage_upload_for_manual(game_id, save_id, dest or "", Path(out))
    except Exception as e:
        raise HTTPException(400, str(e)) from e


def _mount_ui() -> None:
    dist = ui_dist()
    if not dist.is_dir():
        return
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    @app.get("/")
    def index():
        return FileResponse(dist / "index.html")

    @app.get("/{path:path}")
    def spa(path: str):
        candidate = dist / path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(dist / "index.html")


_mount_ui()


def create_app() -> FastAPI:
    return app