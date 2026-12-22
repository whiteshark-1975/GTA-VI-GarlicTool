"""Shuttle engine client — live PS5 DT pull/push with power-button prompts.

WSM keeps its own workflow/manifest. The DT crypto channel runs through the
local PS5 Shuttle engine (shuttle) on ENGINE_PORT.
"""
from __future__ import annotations

import json
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

Progress = Callable[[str, float | None], None]

# Defaults match shuttle/config.py
DEFAULT_PORT = 17283
DEFAULT_TOKEN = ""
from backend.paths import app_root
SHUTTLE_ROOT = app_root() / "shuttle"


class EngineError(Exception):
    pass


def _pull_orig_files(orig: Path) -> list[Path]:
    """All sealed sdimg files from a DT pull (full save — not one slot)."""
    orig = Path(orig)
    if not orig.is_dir():
        return []
    files: list[Path] = []
    for p in sorted(orig.iterdir()):
        if p.is_file() and p.name.startswith("sdimg_") and p.stat().st_size >= 1024:
            files.append(p)
    return files


def _load_shuttle_defaults() -> tuple[int, str, Path]:
    port = DEFAULT_PORT
    token = DEFAULT_TOKEN
    data = SHUTTLE_ROOT / "data"
    cfg_py = SHUTTLE_ROOT / "config.py"
    if cfg_py.is_file():
        try:
            ns: dict[str, Any] = {"__file__": str(cfg_py)}
            exec(compile(cfg_py.read_text(encoding="utf-8"), str(cfg_py), "exec"), ns)  # noqa: S102
            port = int(ns.get("ENGINE_PORT") or port)
            token = str(ns.get("ENGINE_TOKEN") or token)
            if ns.get("DATA_DIR"):
                data = Path(str(ns["DATA_DIR"]))
        except Exception:
            pass
    return port, token, data


class EngineClient:
    def __init__(self, port: int | None = None, token: str | None = None) -> None:
        dport, dtoken, data = _load_shuttle_defaults()
        self.port = port or dport
        self.token = token or dtoken
        if not self.token or self.token == "pick-a-token-at-least-32-chars":
            raise EngineError("Missing local engine token. Start the app to initialize its configuration.")
        self.data_dir = data
        self.base = f"http://127.0.0.1:{self.port}"

    def api(self, method: str, path: str, body: dict | None = None, timeout: float = 120.0) -> dict:
        url = self.base + path
        headers = {"Host": "127.0.0.1", "X-SaveGarage-Token": self.token}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")
            raise EngineError(f"engine {method} {path} → HTTP {e.code}: {detail}") from None
        except urllib.error.URLError as e:
            raise EngineError(
                f"Shuttle engine not reachable at {self.base} ({e.reason}). "
                "Run: python shuttle/shuttle.py serve-bg"
            ) from None
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return {"_raw": raw[:200].decode("utf-8", "replace")}

    def reachable(self) -> bool:
        try:
            self.api("GET", "/api/state", timeout=3)
            return True
        except EngineError:
            return False

    def ensure_console(self) -> dict:
        st = self.api("GET", "/api/state")
        if st.get("paired"):
            return st
        try:
            r = self.api("POST", "/api/console/last", {})
            st = r.get("state") or self.api("GET", "/api/state")
            if st.get("paired"):
                return st
        except EngineError:
            pass
        raise EngineError("engine not paired — open Pair in Shuttle / PS5 Data Transfer first")

    def wait_download(
        self,
        *,
        prefer_owner: str,
        prefer_titles: list[str] | None = None,
        progress: Progress | None = None,
        on_accounts: Callable[[list], str | dict | None] | None = None,
        timeout: float = 900.0,
    ) -> dict:
        """Run download job; auto-pick prefer_owner; surface POWER_NOW.

        on_accounts: optional hook — receive console account list (autofill registry),
        return owner id / pick dict to select. If None, pick prefer_owner.
        """

        def prog(msg: str, pct: float | None = None) -> None:
            if progress:
                progress(msg, pct)

        st = self.ensure_console()
        job = (st.get("job") or {})
        if job.get("status") == "running":
            raise EngineError(f"engine busy: {job.get('kind')} / {job.get('stage')}")

        prog("PULL — open Data Transfer on PS5, home screen", 0.05)
        self.api("POST", "/api/download", {"reuse": False})

        t0 = time.time()
        pull_since = t0 - 5.0
        asked = False
        power_said = False
        last_line = ""
        last_log_m = ""
        titles = [str(t).strip().upper() for t in (prefer_titles or []) if str(t).strip()]

        def try_finish_pull() -> bool:
            for since in (pull_since, None):
                try:
                    sess = self.find_pull_session(since=since)
                except EngineError:
                    continue
                if _pull_orig_files(sess / "orig"):
                    prog("DT download complete — sealed base on disk", 0.9)
                    return True
            return False

        while time.time() - t0 < timeout:
            st = self.api("GET", "/api/state")
            job = st.get("job") or {}
            stage = job.get("stage") or ""
            status = job.get("status") or "idle"
            kind = job.get("kind") or ""
            line = f"{kind} {status} {stage}"
            # Shuttle "decrypting" is its own post-process — not WSM download
            if line != last_line and not (kind == "download" and stage == "decrypting"):
                prog(line, None)
                last_line = line
            elif kind == "download" and stage == "decrypting" and line != last_line:
                prog("DT transfer done — Shuttle decrypt runs separately", 0.88)
                last_line = line
            if kind == "download" and status == "running" and try_finish_pull():
                return st
            if job.get("needPower") and not power_said:
                power_said = True
                prog(">>> POWER_NOW: press PS5 power briefly, then release <<<", 0.2)
            if stage == "choose_account" and not asked:
                accounts = job.get("accounts") or []
                if accounts:
                    asked = True
                    pick: str | dict | None = None
                    if on_accounts:
                        pick = on_accounts(accounts)
                    if pick is None:
                        pick = _pick_owner(accounts, prefer_owner, prefer_titles=titles)
                    elif isinstance(pick, str):
                        pick = _pick_owner(accounts, pick, prefer_titles=titles)
                    elif isinstance(pick, dict) and not pick.get("title") and titles:
                        pick = _pick_owner(accounts, str(pick.get("owner") or prefer_owner), prefer_titles=titles)
                    prog(f"auto-pick source → {pick}", 0.35)
                    body: dict[str, Any] = {"owner": pick["owner"]}
                    if pick.get("title"):
                        body["title"] = pick["title"]
                    self.api("POST", "/api/choose-account", body)
            if status == "done" and kind == "download":
                prog("download done — importing full save", 0.85)
                return st
            if status == "error":
                if try_finish_pull():
                    prog("DT files on disk — Shuttle post-process error ignored", 0.9)
                    return st
                err = job.get("error") or {}
                raise EngineError(f"download failed: {err.get('code')} {err.get('detail')}")
            time.sleep(0.5)
        if try_finish_pull():
            prog("DT files on disk — download complete", 0.9)
            return st
        raise EngineError("download timed out")

    def _recent_sessions(self, since: float | None = None) -> list[Path]:
        consoles = self.data_dir / "consoles"
        if not consoles.is_dir():
            raise EngineError(f"no engine consoles dir at {consoles}")
        sessions: list[Path] = []
        for p in consoles.rglob("sessions"):
            if p.is_dir():
                sessions.extend([c for c in p.iterdir() if c.is_dir()])
        if not sessions:
            raise EngineError("no engine sessions after pull")
        sessions.sort(key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
        if since is not None:
            sessions = [s for s in sessions if s.stat().st_mtime >= since]
        return sessions[:8]

    def find_pull_session(self, since: float | None = None) -> Path:
        for sess in self._recent_sessions(since):
            if _pull_orig_files(sess / "orig"):
                return sess
        raise EngineError("no DT session with save files found")

    def copy_pull_orig_to_dir(self, session_dir: Path, dest_dir: Path) -> int:
        files = _pull_orig_files(Path(session_dir) / "orig")
        if not files:
            raise EngineError("pull session has no sealed save files")
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        for p in files:
            shutil.copy2(p, dest_dir / p.name)
        return len(files)

    def whiteshark_session(self) -> Path:
        for sess in self._recent_sessions():
            saves = sess / "lib" / "Saves"
            if saves.is_dir() and any(p.is_dir() for p in saves.iterdir()) and _pull_orig_files(sess / "orig"):
                return sess
        return self.find_pull_session()

    def _wait_engine_job(self, kind: str, progress: Progress | None, timeout: float) -> dict:
        t0 = time.time()
        last = ""
        power_said = False
        while time.time() - t0 < timeout:
            st = self.api("GET", "/api/state")
            job = st.get("job") or {}
            line = f"{job.get('kind')} {job.get('status')} {job.get('stage')}"
            if line != last:
                if progress:
                    progress(line, None)
                last = line
            if job.get("needPower") and not power_said:
                power_said = True
                if progress:
                    progress("POWER: tap PS5 power, then release", 0.3)
            if job.get("kind") == kind and job.get("status") == "done":
                return st
            if job.get("status") == "error":
                err = job.get("error") or {}
                code = str(err.get("code") or "")
                detail = str(err.get("detail") or "")
                # All sealed images arrived; PS5 sometimes never sends the finish packet.
                if kind == "upload" and code == "upload_unconfirmed" and "of" in detail and "arrived" in detail:
                    parts = detail.split()
                    if len(parts) >= 3 and parts[0].isdigit() and parts[2].rstrip(";,").isdigit():
                        if parts[0] == parts[2].rstrip(";,"):
                            if progress:
                                progress(f"upload done (all {parts[0]} files on PS5)", 1.0)
                            return st
                raise EngineError(f"{kind} failed: {code} {detail}".strip())
            time.sleep(0.5)
        raise EngineError(f"{kind} timed out")

    def _import_package_files(self, sess: Path, package_dir: Path, progress: Progress | None) -> int:
        import sys

        vendor = SHUTTLE_ROOT / "runtime" / "vendor"
        if str(vendor) not in sys.path:
            sys.path.insert(0, str(vendor))
        from poc.dt_local_saves import import_save

        entry_txt = sess / "download-entry.txt"
        if not entry_txt.is_file():
            raise EngineError(f"no download-entry.txt in {sess}")
        entry_id = int(entry_txt.read_text(encoding="utf-8").strip())
        n = 0
        for img in sorted(Path(package_dir).iterdir()):
            if not img.is_file() or not img.name.startswith("sdimg_"):
                continue
            import_save(str(sess / "lib"), entry_id, img.name, str(img))
            n += 1
            if progress:
                progress(f"staged {img.name}", None)
        if not n:
            raise EngineError(f"no sealed images in {package_dir}")
        return n

    def import_package_into_session(self, package_dir: Path, progress: Progress | None = None) -> int:
        """Put WSM sealed sdimg_* into the open Shuttle lib so readyToUpload is true."""
        def prog(msg: str, pct: float | None = None) -> None:
            if progress:
                progress(msg, pct)

        package_dir = Path(package_dir)
        images = [
            p
            for p in sorted(package_dir.iterdir())
            if p.is_file() and p.name.startswith("sdimg_") and p.stat().st_size >= 1024
        ]
        if not images:
            raise EngineError(f"no sealed images in {package_dir}")
        st = self.ensure_console()
        sess = Path(str(st.get("session") or ""))
        if not sess.is_dir():
            sess = self.find_pull_session()
        lib_saves = sess / "lib" / "Saves"
        if not lib_saves.is_dir():
            raise EngineError(f"Shuttle session has no lib/Saves: {sess}")
        n = 0
        for img in images:
            hits = list(lib_saves.rglob(img.name))
            if not hits:
                raise EngineError(f"Shuttle lib has no slot {img.name}")
            dest = hits[0]
            shutil.copy2(img, dest)
            n += 1
            prog(f"staged {img.name} → Shuttle lib", None)
        name = sess.name
        try:
            self.api("POST", "/api/open-history", {"session": name})
        except EngineError:
            parent = sess.parent.name if sess.parent.name[:8].isdigit() else name
            self.api("POST", "/api/open-history", {"session": parent if "/" not in name else name})
        st = self.api("GET", "/api/state")
        if not st.get("readyToUpload"):
            raise EngineError("Shuttle still has nothing_to_upload after staging sealed images")
        return n

    def start_upload(
        self,
        progress: Progress | None = None,
        timeout: float = 900.0,
        package_dir: Path | None = None,
    ) -> dict:
        """Arm sealed sdimg_* into the WhiteShark DT session, then listen.

        No Save Garage UI. No restore dance. No forced IPv4.
        """
        def prog(msg: str, pct: float | None = None) -> None:
            if progress:
                progress(msg, pct)

        self.ensure_console()
        st = self.api("GET", "/api/state")
        job = st.get("job") or {}
        if job.get("kind") == "upload" and job.get("status") == "running":
            prog("listen already running — stay on Data Transfer", 0.2)
            return self._wait_engine_job("upload", progress, timeout)
        try:
            self.api("POST", "/api/cancel", {})
        except EngineError:
            pass

        if not package_dir:
            raise EngineError("Upload needs the sealed package — Encrypt first")
        package_dir = Path(package_dir)
        if not any(package_dir.glob("sdimg_*")):
            raise EngineError(f"sealed package empty: {package_dir}")

        sess = self.whiteshark_session()
        prog(f"session {sess.name}", 0.05)
        self.api("POST", "/api/open-history", {"session": sess.name})
        prog("import sealed package into DT lib", 0.1)
        self._import_package_files(sess, package_dir, progress)
        # Re-open so Shuttle marks slots modified vs orig → readyToUpload.
        prog("refresh session", 0.15)
        st = self.api("POST", "/api/open-history", {"session": sess.name})
        if not st.get("readyToUpload"):
            raise EngineError("uploader armed but Shuttle still nothing_to_upload")
        prog("LISTEN — Data Transfer", 0.2)
        self.api("POST", "/api/upload", {})
        return self._wait_engine_job("upload", progress, timeout)


def _pick_owner(accounts: list, prefer: str, *, prefer_titles: list[str] | None = None) -> dict:
    prefer = (prefer or "").strip().lower()
    names = [(a.get("name"), a.get("id") or a.get("owner"), a.get("title")) for a in accounts]
    matches: list[dict] = []
    if prefer:
        for a in accounts:
            aid = str(a.get("id") or a.get("owner") or "").lower()
            if aid == prefer:
                matches.append(a)
    if not matches:
        raise EngineError(f"SOURCE owner {prefer} not in account list {names}")

    def as_pick(a: dict) -> dict:
        return {
            "owner": a.get("id") or a.get("owner"),
            **({"title": a["title"]} if a.get("title") else {}),
        }

    for tid in prefer_titles or []:
        want = str(tid).strip().upper()
        if not want:
            continue
        for a in matches:
            if str(a.get("title") or "").strip().upper() == want:
                return as_pick(a)
    return as_pick(matches[0])


def resolve_console_owner(user: dict | None, fallback: str = "") -> str:
    if not user:
        return fallback
    return str(user.get("console_owner_id") or user.get("owner_id") or fallback).strip().lower()


def copy_sealed_to_dir(sealed: Path, dest_dir: Path, name: str | None = None) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    out = dest_dir / (name or sealed.name)
    shutil.copy2(sealed, out)
    return out
