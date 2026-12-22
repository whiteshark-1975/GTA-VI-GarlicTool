"""Thin GarlicSaves worker client (curl multipart jobs). Whiteshark-branded UA."""
from __future__ import annotations

import json
import os
import shutil
import threading
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

from . import credentials
from .config import load_config

# The HTTP client label identifies the application, not the signed-in user.
USER_AGENT = "WhitesharkWSM GarlicWorker"
NOWIN = 0x08000000 if os.name == "nt" else 0
INSTALL_HEADER = "X-Installation-Id"
LAST_STATUS: dict | None = None
_last_reachable: bool | None = None
_progress_chimed = False


def reset_progress_chime() -> None:
    global _progress_chimed
    _progress_chimed = False


def chime_on_progress() -> None:
    """Once per decrypt run, when Garlic is actually working."""
    global _progress_chimed
    if _progress_chimed:
        return
    _progress_chimed = True
    chime_garlic_up()


def chime_garlic_up() -> None:
    """User-session notify — hidden python winsound is often silent."""
    if os.name != "nt":
        return

    def _play() -> None:
        windir = os.environ.get("WINDIR", r"C:\Windows")
        wavs = [
            str(Path(windir) / "Media" / "Windows Notify.wav"),
            str(Path(windir) / "Media" / "Alarm01.wav"),
        ]
        wav = next((p for p in wavs if Path(p).is_file()), "")
        wav_ps = wav.replace("'", "''")
        cmd = (
            f"$w='{wav_ps}';"
            "if(Test-Path $w){1..3|%{ (New-Object Media.SoundPlayer $w).PlaySync() }}"
            "else{ [console]::Beep(1000,250); [console]::Beep(1400,300); [console]::Beep(1000,250) }"
        )
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", cmd],
                timeout=20,
                capture_output=True,
                creationflags=NOWIN,
            )
        except Exception:
            try:
                import winsound

                winsound.PlaySound(wav, winsound.SND_FILENAME) if wav else winsound.MessageBeep()
            except Exception:
                pass

    threading.Thread(target=_play, name="wsm-chime", daemon=True).start()


def _note_reachable(reachable: bool, status: dict | None = None) -> None:
    global LAST_STATUS, _last_reachable
    if status is not None:
        LAST_STATUS = status
    _last_reachable = reachable


class GarlicError(RuntimeError):
    pass


class GarlicRefused(GarlicError):
    pass


class RateLimited(GarlicError):
    def __init__(self, retry_after: float = 60):
        super().__init__(f"rate limited; retry after {retry_after}s")
        self.retry_after = retry_after


def format_garlic_ui(err: BaseException | str) -> str:
    msg = str(err)
    if "524" in msg:
        return "Garlic timed out — retry in 1 min"
    if "429" in msg:
        return "Garlic busy — wait 1 min"
    if any(c in msg for c in ("502", "503", "520", "521", "522", "523", "525", "526")):
        return "Garlic down — retry in 1 min"
    if "504" in msg:
        return "Garlic slow — retry in 1 min"
    if is_transient(err):
        return "Garlic busy — retry in 1 min"
    if "error code" in msg.lower() or msg.startswith("HTTP "):
        return "Garlic request failed"
    return msg[:120]


def is_transient(err: BaseException | str) -> bool:
    msg = str(err)
    return any(
        n in msg
        for n in (
            "HTTP 429",
            "HTTP 502",
            "HTTP 503",
            "HTTP 504",
            "HTTP 520",
            "HTTP 521",
            "HTTP 522",
            "HTTP 523",
            "HTTP 524",
            "HTTP 525",
            "HTTP 526",
            "curl exit 28",
            "curl exit 7",
            "curl exit 52",
            "curl exit 56",
            "Garlic still down",
            "timed out",
            "error code: 524",
            "error code: 502",
        )
    )


def _find_curl() -> str:
    curl = shutil.which("curl")
    if curl:
        return curl
    if os.name == "nt":
        sys32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "curl.exe"
        if sys32.is_file():
            return str(sys32)
    raise GarlicError("curl not found")


class GarlicClient:
    def __init__(
        self,
        worker_key: str | None = None,
        install_id: str | None = None,
        server: str | None = None,
    ):
        creds = credentials.load_garlic_credentials()
        self.key = (worker_key if worker_key is not None else creds.get("worker_key") or "").strip()
        self.install_id = (
            install_id if install_id is not None else creds.get("install_id") or ""
        ).strip()
        cfg = load_config()
        self.server = (server or cfg.get("garlic", {}).get("server") or "https://garlicsaves.com").rstrip(
            "/"
        )
        self.curl = _find_curl()
        self.poll_timeout = 180
        self.send_timeout = 600
        self.job_timeout = 7200
        self.degraded_wait = None  # wait until Garlic is up — never fail a 502 blip

    def require_key(self) -> None:
        from . import garlic_mock

        if garlic_mock.enabled():
            return
        if not self.key:
            raise GarlicError("Garlic worker key not configured (Settings)")

    def _header_file(self, extra: list[str] | None = None) -> Path:
        lines = [
            f"User-Agent: {USER_AGENT}",
            f"X-Worker-Key: {self.key}",
        ]
        if self.install_id:
            lines.append(f"{INSTALL_HEADER}: {self.install_id}")
        for h in extra or []:
            lines.append(h)
        tmp = Path(tempfile.mkstemp(prefix="wsm_hdr_", suffix=".txt")[1])
        tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return tmp

    def _curl(self, args: list[str], timeout: float = 120) -> tuple[int, bytes, bytes]:
        hdr = self._header_file()
        try:
            cmd = [
                self.curl,
                "-sS",
                "-D",
                "-",
                "--max-time",
                str(int(timeout)),
                "-H",
                f"@{hdr}",
            ]
            if os.name == "nt":
                cmd.append("--ssl-revoke-best-effort")
            cmd += args
            r = subprocess.run(
                cmd,
                capture_output=True,
                timeout=timeout + 30,
                creationflags=NOWIN,
            )
            # split headers/body from -D - mixed with body on stdout when using -D -
            # We used -D - which writes headers to stdout before body... actually -D - dumps
            # response headers to stdout and body also to stdout. Better use -w and -o.
            return r.returncode, r.stdout or b"", r.stderr or b""
        finally:
            try:
                hdr.unlink(missing_ok=True)
            except OSError:
                pass

    def wait_until_up(self, on_wait=None, timeout: float | None = None) -> None:
        """Block until Garlic accepts jobs. Do not fail the WSM job on a 502 blip."""
        timeout = self.degraded_wait if timeout is None else timeout
        deadline = None if timeout is None else time.monotonic() + timeout
        wait = 60.0
        waited = False
        while True:
            p = self.probe()
            if p.get("reachable"):
                return
            msg = str(p.get("message") or "Garlic degraded")
            if "rejected the worker key" in msg:
                raise GarlicRefused(msg)
            if deadline is not None and time.monotonic() >= deadline:
                raise GarlicError("Garlic still down after waiting")
            waited = True
            if on_wait:
                on_wait({"status": "waiting", "message": "Garlic down — next poll in 1 min"})
            time.sleep(wait)

    def _cloud_call(self, fn, on_status=None):
        while True:
            try:
                self.wait_until_up(on_wait=on_status)
                return fn()
            except GarlicRefused:
                raise
            except GarlicError as e:
                if not is_transient(e):
                    raise
                if on_status:
                    on_status({"status": "waiting", "message": "Garlic hiccup — next poll in 1 min"})
                time.sleep(60)

    def _curl_json(
        self, args: list[str], timeout: float = 120, *, attempts: int = 3, cwd: str | None = None
    ) -> dict:
        retryable_http = {429, 502, 503, 504, 520, 521, 522, 523, 524, 525, 526}
        last_err = "Garlic request failed"
        delays = (0, 8, 20)[: max(1, attempts)]
        for delay in delays:
            if delay:
                time.sleep(delay)
            out_path = Path(tempfile.mkstemp(prefix="wsm_out_", suffix=".bin")[1])
            hdr_out = Path(tempfile.mkstemp(prefix="wsm_rh_", suffix=".txt")[1])
            hdr = self._header_file()
            try:
                cmd = [
                    self.curl,
                    "-sS",
                    "-D",
                    str(hdr_out),
                    "-o",
                    str(out_path),
                    "-w",
                    "%{http_code}",
                    "--max-time",
                    str(int(timeout)),
                    "-H",
                    f"@{hdr}",
                ]
                if os.name == "nt":
                    cmd.append("--ssl-revoke-best-effort")
                cmd += args
                r = subprocess.run(
                    cmd,
                    capture_output=True,
                    timeout=timeout + 30,
                    cwd=cwd,
                    creationflags=NOWIN,
                )
                code = (r.stdout or b"").decode("ascii", "replace").strip()
                body = out_path.read_bytes() if out_path.is_file() else b""
                status = int(code) if code.isdigit() else 0
                if r.returncode not in (0,):
                    last_err = f"curl exit {r.returncode}: {(r.stderr or b'').decode('utf-8', 'replace')[:300]}"
                    if r.returncode == 28:
                        continue
                    raise GarlicError(format_garlic_ui(last_err))
                if status == 429:
                    time.sleep(60)
                    last_err = f"HTTP {status}"
                    continue
                if status in (401, 403):
                    raise GarlicRefused(f"Garlic refused HTTP {status}")
                if status < 200 or status >= 300:
                    last_err = f"HTTP {status}"
                    if status in retryable_http:
                        continue
                    raise GarlicError(format_garlic_ui(last_err))
                if not body:
                    return {}
                return json.loads(body.decode("utf-8"))
            finally:
                for p in (out_path, hdr_out, hdr):
                    try:
                        p.unlink(missing_ok=True)
                    except OSError:
                        pass
        raise GarlicError(format_garlic_ui(last_err))

    def probe(self) -> dict:
        """Lightweight connectivity check. Does not log secrets."""
        self.require_key()
        t0 = time.time()
        try:
            # Authenticated POST with no file: 401/403 = bad key; any other HTTP answer means the key was accepted.
            try:
                self._curl_json(["-X", "POST", f"{self.server}/api/v1/jobs"], timeout=20, attempts=1)
            except GarlicRefused as e:
                out = {
                    "reachable": False,
                    "host": self.server,
                    "message": f"Garlic rejected the worker key ({e})",
                    "last_probe_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }
                _note_reachable(False, out)
                return out
            except GarlicError as e:
                msg = str(e)
                down = is_transient(e)
                if down:
                    out = {
                        "reachable": False,
                        "host": self.server,
                        "message": f"Garlic cloud unavailable ({msg[:80]})",
                        "last_probe_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    }
                    _note_reachable(False, out)
                    return out
                # 400/422 on empty POST still means the API is up and the key got through.
            out = {
                "reachable": True,
                "host": self.server,
                "message": "Garlic accepted the worker key",
                "last_probe_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "latency_ms": int((time.time() - t0) * 1000),
            }
            _note_reachable(True, out)
            return out
        except Exception as e:
            out = {
                "reachable": False,
                "host": self.server,
                "message": str(e)[:240],
                "last_probe_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            _note_reachable(False, out)
            return out

    def _submit(self, fields: dict, file_path: Path, filename: str) -> str:
        self.require_key()
        args = ["-X", "POST", f"{self.server}/api/v1/jobs"]
        for k, v in fields.items():
            args += ["--form-string", f"{k}={v}"]
        # @file — use absolute posix-ish path for curl on Windows
        fp = Path(file_path).resolve()
        # Windows curl -F treats `\` and `;` in an absolute path as separators — send a
        # relative name from the zip's folder (same as Shuttle).
        given, cwd = fp.name, str(fp.parent)
        if any(c in given for c in ';,"') or not given.isascii():
            given, cwd = fp.as_posix(), None
        args += ["-F", f"files=@{given};filename={filename};type=application/octet-stream"]
        j = self._curl_json(args, timeout=self.send_timeout, cwd=cwd)
        jid = j.get("job_id")
        if not jid:
            raise GarlicError(j.get("error") or "no job_id")
        return str(jid)

    def _wait(self, job_id: str, on_status=None) -> dict:
        deadline = time.monotonic() + self.job_timeout
        while time.monotonic() < deadline:
            try:
                j = self._curl_json([f"{self.server}/api/v1/jobs/{job_id}"], timeout=self.poll_timeout)
            except GarlicError as e:
                if is_transient(e):
                    if on_status:
                        on_status({"status": "waiting", "message": "Garlic poll 502 — holding job"})
                    time.sleep(15)
                    continue
                raise
            status = (j.get("status") or "").lower()
            if status in ("running", "processing", "working", "decrypting", "encrypting"):
                chime_on_progress()
            if on_status:
                on_status(j)
            if status in ("completed", "complete", "succeeded", "success", "done"):
                chime_on_progress()
                return j
            if status in ("failed", "error", "cancelled", "canceled"):
                raise GarlicError(j.get("error") or j.get("message") or f"job {status}")
            time.sleep(2)
        raise GarlicError("Garlic job timed out")

    def _download_result(self, job_id: str, out_path: Path) -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        retryable = {429, 502, 503, 504, 520, 521, 522, 523, 524, 525, 526}
        last_err = "result download failed"
        deadline = time.monotonic() + 1800
        delay = 5.0
        while time.monotonic() < deadline:
            try:
                out_path.unlink(missing_ok=True)
            except OSError:
                pass
            hdr = self._header_file()
            hdr_out = Path(tempfile.mkstemp(prefix="wsm_rh_", suffix=".txt")[1])
            try:
                cmd = [
                    self.curl,
                    "-sS",
                    "-D",
                    str(hdr_out),
                    "-o",
                    str(out_path),
                    "-w",
                    "%{http_code}",
                    "--max-time",
                    str(self.send_timeout),
                    "-H",
                    f"@{hdr}",
                ]
                if os.name == "nt":
                    cmd.append("--ssl-revoke-best-effort")
                cmd += [f"{self.server}/api/v1/jobs/{job_id}/result"]
                r = subprocess.run(cmd, capture_output=True, timeout=self.send_timeout + 60, creationflags=NOWIN)
                code = (r.stdout or b"").decode("ascii", "replace").strip()
                status = int(code) if code.isdigit() else 0
                if r.returncode == 0 and 200 <= status < 300:
                    return
                last_err = f"result HTTP {status} curl {r.returncode}"
                if status not in retryable and r.returncode == 0:
                    raise GarlicError(format_garlic_ui(last_err))
            finally:
                for p in (hdr, hdr_out):
                    try:
                        p.unlink(missing_ok=True)
                    except OSError:
                        pass
            time.sleep(delay)
            delay = min(delay * 1.4, 60.0)
        raise GarlicError(format_garlic_ui(last_err))

    def _extract_image_zip(self, zpath: Path, out_path: Path) -> Path:
        with zipfile.ZipFile(zpath) as zf:
            files = [i for i in zf.infolist() if not i.is_dir()]
            if len(files) != 1:
                raise GarlicError(f"unexpected result zip ({len(files)} files)")
            data = zf.read(files[0])
        if len(data) < 0x1000 or data[:2] == b"PK":
            raise GarlicError("result is not a save image")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(data)
        return out_path

    def decrypt(self, image_path: Path, out_dir: Path, platform: str = "ps5", on_status=None) -> Path:
        from . import garlic_mock

        image_path = Path(image_path)
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        if garlic_mock.enabled():
            if on_status:
                on_status({"status": "mock"})
            return garlic_mock.mock_decrypt_with_account(image_path, out_dir)

        def run() -> Path:
            jid = self._submit(
                {"operation": "decrypt", "include_sce_sys": "true", "platform": platform},
                image_path,
                image_path.name,
            )
            self._wait(jid, on_status)
            z = out_dir / f"{image_path.name}.zip"
            self._download_result(jid, z)
            try:
                with zipfile.ZipFile(z) as zf:
                    infos = zf.infolist()
                    if not infos:
                        raise GarlicError("empty decrypt zip")
                    for i in infos:
                        n = i.filename.replace("\\", "/")
                        if n.startswith("/") or ".." in n.split("/") or ":" in n:
                            raise GarlicError("unsafe archive path")
                    zf.extractall(out_dir)
                    top = infos[0].filename.split("/")[0]
                return out_dir / top
            finally:
                try:
                    z.unlink(missing_ok=True)
                except OSError:
                    pass

        return self._cloud_call(run, on_status)

    def encrypt(
        self,
        workspace_zip: Path,
        account_id_hex: str,
        out_path: Path,
        platform: str = "ps5",
        on_status=None,
    ) -> Path:
        from . import garlic_mock

        if garlic_mock.enabled():
            if on_status:
                on_status({"status": "mock"})
            return garlic_mock.mock_encrypt(Path(workspace_zip), account_id_hex, Path(out_path))

        def run() -> Path:
            jid = self._submit(
                {"operation": "encrypt", "account_id": account_id_hex, "platform": platform},
                Path(workspace_zip),
                "workspace.zip",
            )
            chime_on_progress()
            self._wait(jid, on_status)
            z = Path(str(out_path) + ".zip")
            self._download_result(jid, z)
            try:
                return self._extract_image_zip(z, Path(out_path))
            finally:
                try:
                    z.unlink(missing_ok=True)
                except OSError:
                    pass

        return self._cloud_call(run, on_status)

    def resign(
        self,
        image_path: Path,
        account_id_hex: str,
        out_path: Path,
        platform: str = "ps5",
        on_status=None,
    ) -> Path:
        from . import garlic_mock

        image_path = Path(image_path)
        if garlic_mock.enabled():
            if on_status:
                on_status({"status": "mock"})
            return garlic_mock.mock_resign(image_path, account_id_hex, Path(out_path))

        def run() -> Path:
            jid = self._submit(
                {"operation": "resign", "account_id": account_id_hex, "platform": platform},
                image_path,
                image_path.name,
            )
            self._wait(jid, on_status)
            z = Path(str(out_path) + ".zip")
            self._download_result(jid, z)
            try:
                return self._extract_image_zip(z, Path(out_path))
            finally:
                try:
                    z.unlink(missing_ok=True)
                except OSError:
                    pass

        return self._cloud_call(run, on_status)


def make_workspace_zip(edit_dir: Path, zip_path: Path) -> Path:
    """Zip Garlic workspace for encrypt.

    Finds the folder that contains sce_sys/param.sfo (handles decrypt nesting
    like edit/SARC0014/SARC0014/…) and zips that folder as the zip root.
    """
    edit_dir = Path(edit_dir)
    zip_path = Path(zip_path)
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    sfos = sorted(edit_dir.rglob("sce_sys/param.sfo"))
    if not sfos:
        sfos = sorted(edit_dir.rglob("param.sfo"))
    if sfos:
        # …/workspace/sce_sys/param.sfo → workspace
        workspace = sfos[0].parent.parent
        # Garlic wants the sealed folder name from chives (sdimg_SAVEDATA…), not a nested alias
        root_name = workspace.name
        chives = workspace / "chives.json"
        meta: dict = {}
        if chives.is_file():
            try:
                meta = json.loads(chives.read_text(encoding="utf-8"))
                enc = (meta.get("encrypted_name") or "").strip()
                sdir = (meta.get("save_directory") or "").strip()
                if enc.startswith("sdimg_"):
                    root_name = enc
                elif sdir:
                    root_name = f"sdimg_{sdir}" if not sdir.startswith("sdimg_") else sdir
                elif enc:
                    root_name = enc
            except Exception:
                meta = {}
        skip = {"chives.json", "chives.dat"}
        # Keep PFS files listed in chives ownership (incl. game .bak names).
        # Only drop agent backups: *.bak-pre-* / not in ownership.
        owned: set[str] = set()
        for row in meta.get("ownership") or []:
            pth = (row.get("path") or "").strip().replace("\\", "/")
            if pth:
                owned.add(pth)

        def _agent_backup(name: str, rel: str) -> bool:
            if ".bak-pre-" in name or name.endswith(".bak-pre-1010"):
                return True
            if name.endswith(".bak") and owned and rel not in owned:
                return True
            return False

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for path in sorted(workspace.rglob("*")):
                if not path.is_file():
                    continue
                if path.name in skip:
                    continue
                rel = path.relative_to(workspace).as_posix()
                if _agent_backup(path.name, rel):
                    continue
                arc = f"{root_name}/{rel}"
                zf.write(path, arc)
        return zip_path

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(edit_dir.rglob("*")):
            if not path.is_file():
                continue
            # No chives here — still keep game *.bak; drop only agent bak-pre-*
            if ".bak-pre-" in path.name:
                continue
            zf.write(path, path.relative_to(edit_dir).as_posix())
    return zip_path