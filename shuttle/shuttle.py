#!/usr/bin/env python3
"""PS5 Shuttle — Whiteshark's app (pull / edit / Garlic / push).

Own tree only (no foreign tool dirs, no slot-cache):
  tools/ps5_shuttle/save/encrypted/  — sealed from pull
  tools/ps5_shuttle/save/decrypted/  — Garlic out; EDIT SARC0014 HERE
  tools/ps5_shuttle/runtime/         — engine + python
  tools/ps5_shuttle/data/            — pairing + garlic keys + DT sessions (engine)

  python shuttle.py init              # create save/ + wipe caches
  python shuttle.py serve | serve-bg
  python shuttle.py pull              # → save/encrypted + save/decrypted
  python shuttle.py encrypt           # edit decrypted → Garlic → PRE_XFER
  python shuttle.py upload            # after user opens DT
  python shuttle.py status | cancel | retry-decrypt | gui | sync

Phases: CRYPTO → PRE_XFER (ping DT) → UPLOADING → DONE
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import config as C

ROOT = Path(__file__).resolve().parent
PID_FILE = ROOT / ".engine.pid"
LOG_FILE = ROOT / ".engine.log"

# Windows: hide child console windows (no MS-DOS popups)
_NO_WINDOW = 0
if sys.platform == "win32":
    _NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def popen_hidden(cmd, **kwargs) -> subprocess.Popen:
    """Popen without a console window on Windows."""
    if sys.platform == "win32":
        kwargs.setdefault("creationflags", kwargs.get("creationflags", 0) | _NO_WINDOW)
    return subprocess.Popen(cmd, **kwargs)


def data_dir() -> Path:
    return Path(getattr(C, "DATA_DIR", None) or C.SG_DATA)


def save_dir() -> Path:
    return Path(getattr(C, "SAVE_DIR", None) or (ROOT / "save"))


def enc_dir() -> Path:
    return save_dir() / "encrypted"


def dec_dir() -> Path:
    return save_dir() / "decrypted"


def session_pointer() -> Path:
    return save_dir() / "SESSION"


def sessions_root() -> Path:
    return data_dir() / "consoles" / C.CONSOLE_ID / "sessions"


def console_dir() -> Path:
    return data_dir() / "consoles" / C.CONSOLE_ID


def wipe_caches() -> list[str]:
    """Delete engine reuse caches — no slot-cache / resigned-cache under our console."""
    removed: list[str] = []
    for name in ("slot-cache", "resigned-cache"):
        p = console_dir() / name
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
            removed.append(str(p))
        elif p.exists():
            p.unlink(missing_ok=True)
            removed.append(str(p))
    return removed


def latest_session() -> Path:
    dirs = [p for p in sessions_root().iterdir() if p.is_dir() and len(p.name) == 15]
    if not dirs:
        raise SystemExit(f"no sessions under {sessions_root()}")
    return sorted(dirs, key=lambda p: p.name)[-1]


def find_story(dec: Path) -> Path:
    """Prefer PREFER_INNER (SARC0014), else highest SARC#### folder that holds the file."""
    prefer = (getattr(C, "PREFER_INNER", "") or "").strip() or "SARC0014"
    cands: list[Path] = []
    if not dec.is_dir():
        raise SystemExit(f"no story SARC under {dec}")
    for folder in dec.iterdir():
        if not folder.is_dir() or not folder.name.startswith("sdimg_SAVEDATASARC"):
            continue
        inner = folder.name.replace("sdimg_SAVEDATA", "")
        f = folder / inner
        if f.is_file():
            cands.append(f)
    if not cands:
        raise SystemExit(f"no story SARC under {dec}")
    for f in cands:
        if f.name == prefer:
            return f
    return sorted(cands, key=lambda p: p.name)[-1]


def edit_path() -> Path:
    """Sole edit target: save/decrypted/sdimg_SAVEDATASARC0014/SARC0014 (Garlic tree)."""
    prefer = (getattr(C, "PREFER_INNER", "") or "").strip() or "SARC0014"
    nested = dec_dir() / f"sdimg_SAVEDATA{prefer}" / prefer
    if nested.is_file():
        return nested
    if dec_dir().is_dir():
        try:
            return find_story(dec_dir())
        except SystemExit:
            pass
    return nested


def engine_session() -> Path:
    """DT/Garlic session folder — pointed by save/SESSION, else latest."""
    ptr = session_pointer()
    if ptr.is_file():
        stamp = ptr.read_text("utf-8").strip()
        sess = sessions_root() / stamp
        if sess.is_dir() and (sess / "dec").is_dir():
            return sess
    return latest_session()


def session_story() -> Path:
    """Engine session decrypted story file (Garlic attach path)."""
    return find_story(engine_session() / "dec")


def session_of_edit(src: Path | None = None) -> Path:
    """Session used for Garlic. Prefer save/SESSION; fall back to path under sessions/."""
    if src is not None:
        try:
            resolved = src.resolve()
            if "sessions" in resolved.parts:
                sess = resolved.parents[2]
                if sess.parent.name == "sessions" and (sess / "dec").is_dir():
                    return sess
        except Exception:
            pass
    return engine_session()


def file_sha256(p: Path | bytes) -> str:
    if isinstance(p, (bytes, bytearray)):
        return hashlib.sha256(p).hexdigest()
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_baseline(src: Path) -> Path:
    """Unedited bytes for the same inner file — required so recover-slot is not a no-op."""
    cur = src.read_bytes()
    # 1) bak next to save/decrypted edit
    baks = sorted(src.parent.glob(src.name + ".*.bak"), key=lambda p: p.stat().st_mtime, reverse=True)
    baks += sorted(src.parent.glob(src.name + ".bak"), key=lambda p: p.stat().st_mtime, reverse=True)
    for b in baks:
        if b.is_file() and b.read_bytes() != cur:
            return b
    # 2) sealed pull copy in save/encrypted (same name) — only if different
    enc = enc_dir() / src.name
    # encrypted is sealed sdimg, not plain — skip as baseline
    # 3) engine session before-recovery / current session story if it differs
    sess = session_of_edit()
    story = find_story(sess / "dec")
    before = sess / "before-recovery" / story.parent.name
    if before.is_file() and before.read_bytes() != cur:
        return before
    before2 = sess / "before-recovery" / src.name
    if before2.is_file() and before2.read_bytes() != cur:
        return before2
    if story.is_file() and story.read_bytes() != cur:
        # session dec still has pre-edit (we edit only under save/) — use as baseline
        return story
    raise SystemExit(
        f"no baseline bak for {src.name} — recover would no-op (edit already in dec).\n"
        f"Make a .bak of the pre-edit file under save/decrypted/, or pull fresh then edit again."
    )


def open_edit_session(sess: Path) -> dict:
    """Force engine onto THIS session folder (never a newer empty pull by accident)."""
    ensure_console()
    name = sess.name
    print(f"OPEN session {name} (pinned — not 'whatever is open')")
    api("POST", "/api/open-history", {"session": name})
    st = api("GET", "/api/state")
    if not st.get("hasSession"):
        raise SystemExit(f"could not open session {name}")
    opened = Path(str(st.get("session") or ""))
    # open-history may resolve to the same stamp or a recovery child; stamp must match prefix
    if opened.name != name and name not in str(opened):
        # recovery copies live under source_snapshot/recoveries/hex — still OK if files match
        print(f"NOTE engine session path {opened}")
    return st


def lib_sdimg(sess: Path, slot_file: str) -> Path | None:
    """Newest sealed image for this slot (session lib/enc + recoveries)."""
    if not sess.is_dir():
        return None
    hits: list[Path] = []
    for folder in (sess / "lib" / "Saves", sess / "enc", sess / "orig"):
        if folder.is_dir():
            hits.extend(p for p in folder.rglob(slot_file) if p.is_file())
    rec = sess / "recoveries"
    if rec.is_dir():
        for copy in rec.iterdir():
            if not copy.is_dir():
                continue
            for folder in (copy / "lib" / "Saves", copy / "enc"):
                if folder.is_dir():
                    hits.extend(p for p in folder.rglob(slot_file) if p.is_file())
    if not hits:
        return None
    return sorted(hits, key=lambda p: p.stat().st_mtime, reverse=True)[0]


def resolve_open_session(st: dict | None, pinned: Path) -> Path:
    """Engine often returns session=None or '.'; use pinned pull / newest recovery."""
    raw = (st or {}).get("session")
    if raw and str(raw) not in (".", ""):
        p = Path(str(raw))
        if p.is_dir():
            return p
    rec = pinned / "recoveries"
    if rec.is_dir():
        copies = [p for p in rec.iterdir() if p.is_dir()]
        if copies:
            return sorted(copies, key=lambda p: p.stat().st_mtime, reverse=True)[0]
    return pinned


def mirror_session_to_save(sess: Path | None = None) -> Path:
    """Copy Garlic dec tree into save/encrypted + save/decrypted. Returns edit path."""
    sess = sess or latest_session()
    story = find_story(sess / "dec")
    prefer = story.name
    slot_name = story.parent.name  # sdimg_SAVEDATASARC0014
    enc_dir().mkdir(parents=True, exist_ok=True)
    dec_dir().mkdir(parents=True, exist_ok=True)

    # Full Garlic slot folder — not a bare SARC file
    dest_slot = dec_dir() / slot_name
    if dest_slot.exists():
        shutil.rmtree(dest_slot)
    shutil.copytree(story.parent, dest_slot)
    # Drop any leftover flat SARC / chives from older mirrors
    for junk in (prefer, "chives.dat", "chives.json", "sce_sys"):
        p = dec_dir() / junk
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        elif p.is_file():
            p.unlink(missing_ok=True)

    dest_dec = dest_slot / prefer

    sealed = None
    for cand in (sess / "orig" / slot_name, sess / "orig" / prefer):
        if cand.is_file():
            sealed = cand
            break
    if sealed is None:
        sealed = lib_sdimg(sess, prefer) or lib_sdimg(sess, slot_name)
    if sealed and sealed.is_file():
        shutil.copy2(sealed, enc_dir() / prefer)

    session_pointer().write_text(sess.name + "\n", "utf-8")
    wipe_caches()
    print(f"SAVE encrypted → {enc_dir() / prefer}")
    print(f"SAVE decrypted → {dest_dec}")
    print(f"SAVE SESSION   → {sess.name}")
    return dest_dec


def cmd_init() -> None:
    """Create save/{encrypted,decrypted}, wipe caches, seed from latest pull if any."""
    save_dir().mkdir(parents=True, exist_ok=True)
    enc_dir().mkdir(parents=True, exist_ok=True)
    dec_dir().mkdir(parents=True, exist_ok=True)
    (save_dir() / "README.txt").write_text(
        "PS5 Shuttle work surface (ours only)\n"
        "  encrypted/  — sealed image from pull\n"
        "  decrypted/  — Garlic dec tree (sdimg_SAVEDATASARC0014/…)\n"
        "  SESSION     — engine session stamp for encrypt/upload\n"
        "No slot-cache. No locks. No AppData. No Downloads SARC0000.\n",
        "utf-8",
    )
    removed = wipe_caches()
    print(f"init OK  {save_dir()}")
    for r in removed:
        print(f"wiped cache {r}")
    try:
        sess = latest_session()
        if (sess / "dec").is_dir():
            mirror_session_to_save(sess)
            print(f"EDIT {edit_path()}")
    except SystemExit:
        print("no session yet — run pull after serve")


def verify_encrypt_replaced(sess: Path, slot_file: str, before_sha: str) -> str:
    """Fail if sealed image still equals pre-encrypt (edit never packaged — supercar 0/3 class)."""
    # Always search from pull stamp root so recoveries/ are visible
    root = sess
    if sess.parent.name == "recoveries":
        root = sess.parent.parent
    img = lib_sdimg(root, slot_file) or lib_sdimg(sess, slot_file)
    if not img or not img.is_file():
        raise SystemExit(f"after encrypt: missing sealed image {slot_file} under {root}")
    after = file_sha256(img)
    print(f"VERIFY sealed {img} sha256={after}")
    if after == before_sha:
        raise SystemExit(
            "VERIFY FAIL — sealed SHA unchanged. Old pull image would be uploaded.\n"
            "Edited dec was NOT packaged. Aborting before upload."
        )
    print("VERIFY OK — sealed image differs from pre-encrypt (edit is packaged).")
    return after


def cmd_sync() -> None:
    """Refresh save/ from engine session (or report current edit)."""
    if not edit_path().is_file():
        mirror_session_to_save()
    p = edit_path()
    st = p.stat()
    print(f"EDIT {p}  ({st.st_size} bytes)  mtime {time.ctime(st.st_mtime)}")
    print(f"session {session_of_edit().name}  sha256 {file_sha256(p)}")
    print(f"encrypted {enc_dir() / p.name} exists={ (enc_dir() / p.name).is_file() }")


def api_base() -> str:
    return f"http://127.0.0.1:{C.ENGINE_PORT}"


def api(method: str, path: str, body=None, raw: bytes | None = None, ctype: str | None = None) -> dict:
    url = api_base() + path
    data = raw
    headers = {
        "Host": "127.0.0.1",
        "X-Whiteshark-Token": C.ENGINE_TOKEN,
    }
    if raw is not None:
        headers["Content-Type"] = ctype or "application/octet-stream"
    elif body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw_out = r.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        raise SystemExit(f"API {method} {path} → HTTP {e.code}: {detail}") from None
    except urllib.error.URLError as e:
        raise SystemExit(
            f"engine not reachable at {api_base()} ({e.reason}).\n"
            f"Run:  python shuttle.py serve\n"
            f"(Stop the other shuttle/engine process first.)"
        ) from None
    if not raw_out:
        return {}
    try:
        return json.loads(raw_out.decode("utf-8"))
    except json.JSONDecodeError:
        return {"_raw": raw_out[:200].decode("utf-8", "replace")}


def push_phase(st: dict | None = None, job: dict | None = None) -> str:
    """Human push phase for CLI / GUI / agent chat.

    CRYPTO     = file sent to Garlic (or backup) for encrypt — wait, no PS5 pick yet
    PRE_XFER   = crypto done — delete save + Data Transfer → pick Whiteshark
    UPLOADING  = PC is listening / sending
    """
    st = st or {}
    job = job if job is not None else (st.get("job") or {})
    kind = job.get("kind") or ""
    stage = (job.get("stage") or "").lower()
    status = job.get("status") or ""
    gh = st.get("garlicHealth") or {}
    if kind == "send-prep" and status == "running" and stage in ("encrypting", "decrypting", "preparing", ""):
        busy = ""
        if gh.get("state") == "busy":
            busy = f" (Garlic queue ~{gh.get('minutes') or '?'} min)"
        return f"CRYPTO — save sent for encrypt{busy}. Wait. Do NOT open Data Transfer yet."
    if kind == "send-prep" and (status == "done" or stage == "send_ready"):
        return "PRE_XFER — crypto done. Delete GTA save → Data Transfer → pick Whiteshark."
    if kind == "send-prep" and status == "error":
        err = job.get("error") or {}
        return f"CRYPTO FAIL — {err.get('code')} {err.get('detail')}"
    if kind == "upload" and status == "running":
        return f"UPLOADING — {stage or 'transfer'}. PS5 should see Whiteshark now."
    if kind == "upload" and status == "done":
        return "DONE — upload finished."
    if kind == "recover" and status == "running":
        return "ATTACH — writing edited SARC into the open session."
    return ""


def wait_job(kind: str | None = None, timeout: float = 900.0, on_accounts=None) -> dict:
    """Poll until job done.

    choose_account: if on_accounts is set, call it once when the account list is non-empty and POST the pick.
    If on_accounts is None (GUI), just wait — the UI POSTs /api/choose-account itself.
    """
    t0 = time.time()
    last = ""
    last_phase = ""
    asked = False
    while time.time() - t0 < timeout:
        st = api("GET", "/api/state")
        job = st.get("job") or {}
        stage = job.get("stage") or ""
        status = job.get("status") or "idle"
        line = f"{job.get('kind')} {status} {stage}"
        if line != last:
            print(" ", line)
            if job.get("needPower"):
                print("  >>> press PS5 power button briefly, then release <<<")
            if stage == "choose_account":
                print("  accounts:", job.get("accounts"))
            last = line
        phase = push_phase(st, job)
        if phase and phase != last_phase:
            print(" >>>", phase)
            last_phase = phase
        if stage == "choose_account" and on_accounts and not asked:
            accounts = job.get("accounts") or []
            if accounts:
                asked = True
                pick = on_accounts(accounts)
                if pick:
                    body = {"owner": pick} if isinstance(pick, str) else dict(pick)
                    api("POST", "/api/choose-account", body)
        if status == "done" and (kind is None or job.get("kind") == kind):
            if kind == "send-prep":
                print(" >>> PRE_XFER — crypto done. Delete GTA save → Data Transfer → pick Whiteshark.")
            return st
        if status == "error":
            err = job.get("error") or {}
            raise SystemExit(f"job failed: {err.get('code')} {err.get('detail')}")
        if status == "idle" and kind and job.get("kind") != kind:
            return st
        time.sleep(0.5)
    raise SystemExit("job timed out")


def ensure_console(st: dict | None = None) -> dict:
    """Pick last/known PS5 so pairing-*.bin is loaded. Returns fresh state."""
    st = st or api("GET", "/api/state")
    c = st.get("console") or {}
    if c.get("host") == C.PS5_HOST or c.get("hostId") == C.CONSOLE_ID:
        if st.get("paired"):
            return st
    # Prefer last console (restores pairing); fall back to hardcoded IP
    try:
        r = api("POST", "/api/console/last", {})
        if r.get("found"):
            st = r.get("state") or api("GET", "/api/state")
            if st.get("paired"):
                print("console:", (st.get("console") or {}).get("name"), "paired")
                return st
    except SystemExit:
        pass
    print("select console", C.PS5_HOST)
    st = api("POST", "/api/console", {"host": C.PS5_HOST})
    print("paired:", st.get("paired"), st.get("pairingStatus"))
    return st


def cmd_status() -> None:
    if not engine_listening():
        print(json.dumps({"engine": False}))
        return
    ensure_console()
    st = api("GET", "/api/state")
    out = job_snapshot()
    out["engine"] = True
    out["console"] = st.get("console")
    out["edit"] = str(edit_path())
    out["editExists"] = edit_path().is_file()
    slots = []
    for s in st.get("slots") or []:
        if str(s.get("inner", "")).startswith("SARC"):
            slots.append({"inner": s.get("inner"), "file": s.get("file"), "modified": s.get("modified")})
    out["slots"] = slots
    if out.get("error"):
        out["error"] = out["error"]
    print(json.dumps(out, ensure_ascii=False))


def engine_python() -> str:
    py = C.ENGINE_PYTHON
    if not Path(py).is_file():
        raise SystemExit(f"missing engine python: {py}")
    return py


def other_engine_on_data_port() -> bool:
    """True if something already answers on data/desktop/port.json (not our ENGINE_PORT)."""
    try:
        port = json.loads((data_dir() / "desktop" / "port.json").read_text("utf-8")).get("port")
        if not port or int(port) == int(C.ENGINE_PORT):
            return False
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/state", headers={"Host": "127.0.0.1"})
        urllib.request.urlopen(req, timeout=1).read()
        return True
    except Exception:
        return False


# old name kept for gui imports
desktop_sg_up = other_engine_on_data_port


def engine_env() -> dict:
    """Use the private Whiteshark engine, profile and local API."""
    env = os.environ.copy()
    env["WHITESHARK_PORT"] = str(C.ENGINE_PORT)
    env["WHITESHARK_TOKEN"] = C.ENGINE_TOKEN
    env["WHITESHARK_NO_BROWSER"] = "1"
    env["WHITESHARK_HOST"] = "127.0.0.1"
    env["WHITESHARK_DATA"] = str(data_dir())
    # PS5 Data Transfer client label
    env["DT_HOST_NAME"] = (getattr(C, "HOST_NAME", None) or "Whiteshark").strip() or "Whiteshark"
    return env


def cmd_serve() -> None:
    py = engine_python()
    if other_engine_on_data_port():
        raise SystemExit(
            "Another engine is already using data/desktop/port.json. Stop it, then:\n"
            "  python shuttle.py serve"
        )

    env = engine_env()
    boot = Path(__file__).resolve().parent / "engine_boot.py"
    log = open(LOG_FILE, "w", encoding="utf-8")
    p = popen_hidden(
        [py, "-u", str(boot), "--no-browser", "--port", str(C.ENGINE_PORT)],
        cwd=str(Path(__file__).resolve().parent),
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    PID_FILE.write_text(str(p.pid), "utf-8")
    print(f"engine pid {p.pid}  port {C.ENGINE_PORT}")
    print(f"data: {data_dir()}")
    print(f"log: {LOG_FILE}")
    for _ in range(60):
        time.sleep(0.5)
        try:
            api("GET", "/api/state")
            print("ready.")
            print("garlic install:", getattr(C, "INSTALL_ID", "?")[:8], "…")
            print("leave this window open, or run pull/push from another terminal.")
            print("Ctrl+C stops the engine.")
            p.wait()
            return
        except SystemExit as e:
            if p.poll() is not None:
                log.close()
                raise SystemExit(f"engine exited early; see {LOG_FILE}\n{e}") from None
            msg = str(e)
            if "not reachable" in msg or "HTTP" in msg:
                continue
            raise
    raise SystemExit(f"engine did not become ready; see {LOG_FILE}")


def _forbidden() -> set[str]:
    return {x.strip().lower() for x in (getattr(C, "FORBIDDEN_OWNERS", ()) or ()) if x}


def _refuse_forbidden(oid: str, what: str) -> None:
    o = (oid or "").strip().lower()
    if o and o in _forbidden():
        raise SystemExit(
            f"REFUSED {what}: {account_label(o)} ({o}) is a friend account — "
            f"only touch if Whiteshark asks in this message."
        )


def source_owner() -> str:
    o = (getattr(C, "SOURCE_OWNER", None) or getattr(C, "PREFER_OWNER", "") or C.DEFAULT_OWNER).strip().lower()
    _refuse_forbidden(o, "SOURCE_OWNER")
    return o


def dest_owner() -> str:
    o = (getattr(C, "DEST_OWNER", None) or source_owner()).strip().lower()
    _refuse_forbidden(o, "DEST_OWNER")
    return o


def account_label(oid: str) -> str:
    a = (getattr(C, "ACCOUNT_BY_ID", {}) or {}).get(oid) or {}
    return a.get("name") or oid


def upload_body(st: dict | None = None) -> dict:
    """Pass resign `to` when DEST_OWNER ≠ session user (explicit cross-account send).

    Default: same account, empty body. When the user sets DEST to another user on this
    PS5, send-prep/upload get {"to": dest} so Garlic resigns for that account.
    """
    st = st or api("GET", "/api/state")
    dest = dest_owner()
    own = str((st.get("user") or {}).get("id") or "").lower()
    if dest and own and dest != own:
        print(f"resign for upload: {account_label(own)} → {account_label(dest)} ({dest})")
        return {"to": dest}
    return {}


def pick_account_auto(accounts: list) -> dict | str | None:
    """Use only SOURCE_OWNER. Never fall back to the first account."""
    if not accounts:
        return None
    prefer = source_owner()
    names = [(a.get("name"), a.get("id") or a.get("owner")) for a in accounts]
    print("accounts available:", names, "prefer", prefer, account_label(prefer))
    if prefer:
        for a in accounts:
            aid = str(a.get("id") or a.get("owner") or "").lower()
            if aid == prefer:
                print("auto-pick source", a.get("name"), aid)
                return {"owner": a.get("id") or a.get("owner"), **({"title": a["title"]} if a.get("title") else {})}
    raise SystemExit(
        f"SOURCE_OWNER {account_label(prefer)} ({prefer}) not in account list {names} — no fallback account selected"
    )


def job_snapshot() -> dict:
    st = api("GET", "/api/state")
    job = st.get("job") or {}
    return {
        "kind": job.get("kind"),
        "status": job.get("status"),
        "stage": job.get("stage"),
        "needPower": bool(job.get("needPower")),
        "error": job.get("error"),
        "progress": job.get("progress"),
        "hasSession": bool(st.get("hasSession")),
        "session": st.get("session"),
        "paired": bool(st.get("paired")),
    }


def cmd_cancel() -> None:
    api("POST", "/api/cancel", {})
    print("cancel sent")
    print(json.dumps(job_snapshot()))


def engine_listening() -> bool:
    try:
        api("GET", "/api/state")
        return True
    except SystemExit:
        return False


def start_engine_process() -> subprocess.Popen:
    if other_engine_on_data_port():
        raise SystemExit("Another engine holds data/desktop/port.json — stop it first")
    py = engine_python()
    env = engine_env()
    boot = Path(__file__).resolve().parent / "engine_boot.py"
    log = open(LOG_FILE, "w", encoding="utf-8")
    p = popen_hidden(
        [py, "-u", str(boot), "--no-browser", "--port", str(C.ENGINE_PORT)],
        cwd=str(Path(__file__).resolve().parent),
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    PID_FILE.write_text(str(p.pid), "utf-8")
    for _ in range(90):
        time.sleep(0.4)
        if p.poll() is not None:
            raise SystemExit(f"engine exited early; see {LOG_FILE}")
        if engine_listening():
            ensure_console()
            print(f"ENGINE_READY port={C.ENGINE_PORT} pid={p.pid}")
            return p
    raise SystemExit(f"engine did not become ready; see {LOG_FILE}")


def cmd_serve_bg() -> None:
    if engine_listening():
        ensure_console()
        print("ENGINE_ALREADY_UP", json.dumps(job_snapshot()))
        return
    start_engine_process()
    print(json.dumps(job_snapshot()))


def cmd_retry_decrypt() -> None:
    """Unlock last downloaded images again — no PS5 power cycle."""
    ensure_console()
    snap = job_snapshot()
    if snap["status"] == "running":
        raise SystemExit(f"busy: {snap['kind']} / {snap['stage']} — cancel first")
    print("RETRY_DECRYPT (no power button)")
    try:
        api("POST", "/api/retry-decrypt", {})
    except SystemExit as e:
        raise SystemExit(f"retry-decrypt refused: {e}") from None
    wait_job("download")
    print("decrypt done; syncing")
    cmd_sync()
    print("DONE", edit_path())


def cmd_pull() -> None:
    st = ensure_console()
    if not st.get("paired"):
        raise SystemExit("not paired — run shuttle pair / Pair on PS5, then try again")
    snap = job_snapshot()
    if snap["status"] == "running":
        raise SystemExit(f"busy: {snap['kind']} / {snap['stage']} — cancel first")
    print("PULL — PS5 on home screen")
    print("POWER_WHEN_ASKED")
    api("POST", "/api/download", {"reuse": False})
    # announce power as soon as state says so
    t0 = time.time()
    while time.time() - t0 < 900:
        st = api("GET", "/api/state")
        job = st.get("job") or {}
        if job.get("needPower"):
            print(">>> POWER_NOW: press PS5 power briefly, then release <<<", flush=True)
            break
        if (job.get("status") or "") in ("done", "error", "idle") and job.get("stage") not in (None, "starting", "connecting"):
            break
        if job.get("stage") == "choose_account":
            break
        time.sleep(0.5)
    wait_job("download", on_accounts=pick_account_auto)
    wipe_caches()
    p = mirror_session_to_save()
    print("download done — work in save/decrypted only")
    print("DONE", p)


def pick_target_slot(st: dict) -> dict:
    slots = [s for s in (st.get("slots") or []) if str(s.get("inner", "")).startswith("SARC")]
    if not slots:
        raise SystemExit("no story slots in open download — run pull first")
    prefer = (getattr(C, "PREFER_INNER", "") or "").strip()
    if prefer:
        for s in slots:
            if s.get("inner") == prefer:
                return s
    return sorted(slots, key=lambda s: s.get("inner") or "")[-1]


def ensure_folder_open() -> dict:
    """Open the engine session pointed by save/SESSION."""
    return open_edit_session(session_of_edit())


def cmd_encrypt() -> None:
    """Seal save/decrypted/SARC0014 into the transfer image. Stops at PRE_XFER.

    Must re-seal for real: if session dec already holds the edit, recover is a no-op.
    We restore a baseline on the session story first, then attach from save/decrypted.
    """
    src = edit_path()
    if not src.is_file():
        raise SystemExit(f"missing {src} — run init / pull first")
    sess = session_of_edit()
    session_src = find_story(sess / "dec")
    data = src.read_bytes()
    edit_sha = file_sha256(data)
    print("PIN session", sess.resolve())
    print("EDIT", src.resolve())
    print(f"EDIT size={len(data)} sha256={edit_sha}")

    snap = job_snapshot()
    if snap.get("status") == "running":
        raise SystemExit(f"busy: {snap['kind']} / {snap['stage']} — cancel first")

    st = open_edit_session(sess)
    _refuse_forbidden(str((st.get("user") or {}).get("id") or ""), "encrypt")
    dest_owner()
    slot = pick_target_slot(st)
    sel = st.get("selectionId")
    if not sel:
        raise SystemExit("no selectionId")
    slot_file = slot["file"]
    user = st.get("user") or {}
    print(f"user {user.get('name')} ({user.get('id')})  dest {account_label(dest_owner())}")
    print(f"ATTACH {src.name} → {slot.get('inner')} / {slot_file}")

    opened = Path(str(st.get("session") or sess))
    orig_img = opened / "orig" / slot_file
    if not orig_img.is_file():
        alt = lib_sdimg(opened, slot_file)
        orig_img = alt if alt else orig_img
    if not orig_img.is_file():
        raise SystemExit(f"missing sealed orig image {slot_file} under {opened}")
    before_sha = file_sha256(orig_img)
    print(f"PRE  sealed {orig_img} sha256={before_sha}")

    baseline = find_baseline(src)
    base_bytes = baseline.read_bytes()
    if base_bytes == data:
        raise SystemExit(f"baseline equals edit ({baseline}) — cannot force re-seal")
    # Force mismatch on ENGINE session dec (Garlic compares that), not only save/
    session_src.write_bytes(base_bytes)
    print(f"BASELINE on session from {baseline} size={len(base_bytes)}")

    api(
        "POST",
        f"/api/recover-slot?file={slot_file}&source={src.name}&selectionId={sel}",
        raw=data,
    )
    wait_job("recover")

    st = api("GET", "/api/state")
    opened = resolve_open_session(st, sess)
    print(f"AFTER attach engine session {opened}")
    src.write_bytes(data)
    if session_src.parent.is_dir():
        session_src.write_bytes(data)

    body = upload_body(st)
    print(" >>> CRYPTO — sealing edited SARC…")
    api("POST", "/api/send-prep", body)
    wait_job("send-prep")

    st = api("GET", "/api/state")
    opened = resolve_open_session(st, sess)
    verify_encrypt_replaced(opened, slot_file, before_sha)

    # Mirror NEW seal into save/encrypted (never the old pull orig)
    sealed = lib_sdimg(sess, slot_file)
    if not sealed or not sealed.is_file():
        raise SystemExit("VERIFY path ok but sealed file missing for save/encrypted mirror")
    if file_sha256(sealed) == before_sha:
        raise SystemExit("REFUSE mirror — sealed still equals pre-encrypt")
    enc_dir().mkdir(parents=True, exist_ok=True)
    shutil.copy2(sealed, enc_dir() / src.name)
    print(f"SAVE encrypted ← {enc_dir() / src.name} sha256={file_sha256(sealed)}")
    wipe_caches()

    print(" >>> PRE_XFER — new seal ready. Open Data Transfer when ready, then: python shuttle.py upload")
    print(f"Ping: delete GTA for {account_label(dest_owner())} → Data Transfer → Whiteshark")


def cmd_upload() -> None:
    """UPLOADING only — call after PRE_XFER / user ready. No pull. No re-encrypt unless needed."""
    st = ensure_console()
    if not st.get("hasSession"):
        raise SystemExit("no open download")
    st = api("GET", "/api/state")
    _refuse_forbidden(str((st.get("user") or {}).get("id") or ""), "upload session")
    j = st.get("job") or {}
    if j.get("kind") == "upload" and j.get("status") == "running":
        print("upload already running", j.get("stage"), "— monitoring")
        wait_job("upload")
        print(" >>> DONE — upload finished.")
        return
    body = upload_body(st)
    print(" >>> UPLOADING — starting listen / send…")
    try:
        api("POST", "/api/upload", body)
    except SystemExit as e:
        if "409" in str(e) or "busy" in str(e).lower():
            print("engine busy — monitoring existing job")
        else:
            raise
    wait_job("upload")
    print(" >>> DONE — upload finished.")


def cmd_push() -> None:
    """encrypt → wait for Enter → upload (interactive)."""
    cmd_encrypt()
    print()
    input("Press Enter when the console is waiting for transfer… ")
    cmd_upload()


def cmd_gui() -> None:
    from gui import App

    App().mainloop()


def cmd_export() -> None:
    import export_pack as XP

    info = XP.export_all(open_folder=True)
    print("OUT", info["out_dir"])
    print("ZIP", info["zip"])
    print("SC", info["sc"])
    print("CLIPBOARD", info["clipboard"])
    print("--- discord ---")
    print(info["message"])


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    cmds = {
        "init": cmd_init,
        "sync": cmd_sync,
        "serve": cmd_serve,
        "serve-bg": cmd_serve_bg,
        "pull": cmd_pull,
        "encrypt": cmd_encrypt,
        "upload": cmd_upload,
        "push": cmd_push,
        "export": cmd_export,
        "status": cmd_status,
        "cancel": cmd_cancel,
        "retry-decrypt": cmd_retry_decrypt,
        "gui": cmd_gui,
    }
    cmd = sys.argv[1].lower()
    if cmd not in cmds:
        raise SystemExit(f"unknown command {cmd}\n\n{__doc__}")
    cmds[cmd]()


if __name__ == "__main__":
    main()
