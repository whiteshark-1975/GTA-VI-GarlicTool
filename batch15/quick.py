"""Private Shuttle operations. Only explicit actions contact the PS5."""
import functools
import json
from pathlib import Path
import re
import shutil
import sqlite3
import threading
import time
from datetime import datetime, timezone
from uuid import uuid4

import batch as b
import connection
from local_paths import gui_preferences_root
import workflow

sh = connection.sh
ROOT = b.HERE / "private"
MOSES = ROOT / "moses"
CHOICE = ROOT / "download-choice.json"
PREFERENCES = gui_preferences_root()
DOWNLOAD_PROFILE = PREFERENCES/"download-profile.json"
SLOT_PREFERENCES = PREFERENCES/"slot-preferences"
INBOX_UNREADABLE = "The local inbox could not be read. Refresh or download the save again."
INBOX_MISMATCH = "The active Shuttle session does not match the inbox download. Reopen the original download."
SLOT = b.PREFIX + "SARC0013"
IMAGES = {SLOT, b.PREFIX+"Player", b.PREFIX+"SettingsProfileSettings", "sdimg_sce_sdmemory"}


class DownloadAccountPick:
    """One local confirmation for the currently displayed PS5 user list."""
    def __init__(self):
        self.ready=threading.Event()
        self.selection=None

    def confirm(self,account):
        if self.ready.is_set():
            return False
        self.selection=(account["id"],account["title"])
        self.ready.set()
        return True


def _stamp(value):
    b.require(re.fullmatch(r"[0-9]{8}-[0-9]{6}", value), "Invalid session date.")
    return value


def _pointer(path):
    return _stamp(path.read_text(encoding="utf-8").strip())


def _write(path, text):
    temp = path.with_name(uuid4().hex+".tmp")
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)


def _identity(folder):
    b.require(b._local(folder, True), "Missing session folder.")
    owner, account, lib = b.profile(folder)
    b.require(owner not in sh._forbidden() and (not b.CONSOLE or sh.C.CONSOLE_ID == b.CONSOLE),
              "Check the download profile and console.")
    return owner, account, lib


def _download_profile_record(folder,*,historical_console=None):
    """Read the actual owner from the selected local backup's metadata."""
    b.require(b._local(folder, True), "Missing session folder.")
    lib = folder/"lib"
    entry_file=folder/"download-entry.txt"
    metadata=lib/"Transfer-Metadata"
    database=metadata/"metadata.db"
    if historical_console is not None:
        b.require(re.fullmatch(r"[0-9A-F]{12}",historical_console)
                  and folder.parent.name=="sessions" and folder.parent.parent.name==historical_console
                  and b._local(lib,True) and b._local(metadata,True)
                  and b._local(entry_file) and b._local(database),"Local download metadata unavailable.")
    entry=int(entry_file.read_text().strip())
    db=sqlite3.connect(database.as_uri()+"?mode=ro",uri=True)
    try:
        rows = db.execute("select path from dir_entry_info_tbl where id=?", (entry,)).fetchall()
        b.require(len(rows) == 1 and isinstance(rows[0][0], str), "Missing or ambiguous session entry")
        parts = rows[0][0].strip("/").split("/")
        b.require(len(parts) >= 4 and parts[-1] == b.GAME and re.fullmatch("[0-9a-f]{8}", parts[2]),
                  "Wrong game or console profile")
        owner = parts[2]
        accounts = [((v % 2**64).to_bytes(8, "little").hex(), name) for i, v, name in db.execute(
            "select user_id,account_id,online_id from user_info_tbl") if f"{i:08x}" == owner]
        b.require(len(accounts) == 1 and int(accounts[0][0], 16), "Missing download profile")
        account,name=accounts[0]
    finally:
        db.close()
    b.require(owner not in sh._forbidden() and
              (historical_console is not None or not b.CONSOLE or sh.C.CONSOLE_ID==b.CONSOLE),
              "Check the download profile and console.")
    label=str(name or "").strip() or "PS5 user"
    return owner,account,lib/"Saves"/owner/b.GAME,label


def _download_identity(folder):
    return _download_profile_record(folder)[:3]


def _inbox_profile(folder):
    owner,account,lib,label=_download_profile_record(folder)
    console=b.CONSOLE or b.configured_console()
    b.require(re.fullmatch(r"[0-9A-F]{12}",console or "") and sh.C.CONSOLE_ID==console,
              "The inbox download's console could not be verified.")
    return (console,b.GAME,owner,account),label,lib


def remembered_choice():
    try:
        data = json.loads(CHOICE.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def preferred_download():
    """Read only a new explicit preference. The legacy file may reflect an incidental save."""
    try:
        prefs=json.loads(DOWNLOAD_PROFILE.read_text(encoding="utf-8"))
    except (OSError,ValueError,TypeError):
        return None
    if not isinstance(prefs,dict):
        return None
    console,owner,title=(prefs.get(key) for key in ("console","owner","title"))
    if (not isinstance(console,str) or not re.fullmatch(r"[0-9A-F]{12}",console)
            or not isinstance(owner,str) or not re.fullmatch(r"[0-9a-f]{8}",owner)
            or title!=b.GAME or not isinstance(prefs.get("name"),str)):
        return None
    return prefs


def remember_download_profile(console,account):
    b.require(b.CONSOLE==console and re.fullmatch(r"[0-9A-F]{12}",console),
              "PS5 changed. The download profile preference was kept.")
    DOWNLOAD_PROFILE.parent.mkdir(parents=True,exist_ok=True)
    _write(DOWNLOAD_PROFILE,json.dumps(dict(console=console,owner=account["id"],title=account["title"],
                                            name=account["name"]),indent=2)+"\n")


def _slot_preferences_path(scope):
    console,title,owner,account=scope
    b.require(re.fullmatch(r"[0-9A-F]{12}",console) and title==b.GAME
              and re.fullmatch(r"[0-9a-f]{8}",owner) and re.fullmatch(r"[0-9a-f]{16}",account),
              "The save owner could not be verified.")
    return SLOT_PREFERENCES/console/title/(owner+"-"+account+".json")


def _playable_slot_name(name):
    return isinstance(name,str) and (name=="sdimg_sce_sdmemory" or
                                     re.fullmatch(r"sdimg_SAVEDATASARC[0-9]{4}",name) is not None)


def remembered_slots(scope):
    try:
        names=json.loads(_slot_preferences_path(scope).read_text(encoding="utf-8"))
    except (OSError,ValueError):
        return []
    return [name for name in names if _playable_slot_name(name)] if isinstance(names,list) else []


def verify_inbox_profile(expected_stamp,expected_scope):
    folder=_inbox()
    b.require(folder.name==expected_stamp,"The inbox changed. Reopen the slot picker.")
    scope,_,_=_inbox_profile(folder)
    b.require(scope==expected_scope and _inbox()==folder,"The inbox profile changed. Reopen the slot picker.")


def remember_slots(files,*,expected_stamp,expected_scope):
    verify_inbox_profile(expected_stamp,expected_scope)
    path=_slot_preferences_path(expected_scope)
    path.parent.mkdir(parents=True,exist_ok=True)
    _write(path,json.dumps(list(dict.fromkeys(name for name in files if _playable_slot_name(name))))+"\n")


def _header_times(folder):
    times = {}
    try:
        entry = (folder/"download-entry.txt").read_text(encoding="utf-8").strip()
        meta = folder/"lib"/"Transfer-Metadata"
        rows = None
        for path in (meta/entry/"manifest.json", meta/"manifest.json"):
            if path.is_file():
                data = json.loads(path.read_text(encoding="utf-8"))
                rows = (data.get(entry) or {}).get("files")
                if isinstance(rows, list):
                    break
        for row in rows or []:
            if not isinstance(row, dict) or not isinstance(row.get("file"), str):
                continue
            try:
                header = bytes.fromhex(row.get("header") or "")
            except ValueError:
                continue
            if len(header) != 1304 or struct_magic(header) != 0x35504647:
                continue
            stamp = int.from_bytes(header[0xD0:0xD8], "little")
            if 1577836800 <= stamp < 4102444800:
                times[row["file"]] = datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (OSError, ValueError, TypeError, AttributeError):
        return times
    return times


def struct_magic(header):
    return int.from_bytes(header[:4], "little")


def _slot_title(folder, name, row):
    title = ""
    sfo = folder/"dec"/name/"sce_sys/param.sfo"
    if sfo.is_file():
        try:
            title = b.slots.read_subtitle(sfo).strip()
        except (OSError, ValueError):
            title = ""
    if not title:
        title = str(row.get("subtitle") or "").strip()
    if name == "sdimg_sce_sdmemory":
        title = title.removeprefix("(Autosave)").strip()
    return title


def game_accounts(raw):
    found = []
    seen = set()
    for account in raw or []:
        if not isinstance(account, dict) or account.get("title") != b.GAME:
            continue
        owner = str(account.get("id") or "").lower()
        if not re.fullmatch(r"[0-9a-f]{8}", owner) or owner in seen:
            continue
        seen.add(owner)
        found.append({"id": owner, "name": str(account.get("name") or "").strip() or "User",
                      "title": b.GAME})
    return found


def _single(folder):
    owner, account, lib = _identity(folder)
    b.require({p.name for p in lib.iterdir()} == IMAGES and
              {p.name for p in (folder/"orig").glob("sdimg_*")} == IMAGES,
              "Moses requires a standalone SARC0013 session.")
    for name in IMAGES:
        b.require(b.sha(lib/name) == b.sha(folder/"orig"/name), "Original image mismatch.")
    d = folder/"dec"/SLOT
    b.require((d/"SARC0013").stat().st_size > 0, "SARC0013 is empty.")
    b.check_sfo((d/"sce_sys/param.sfo").read_bytes(), "SARC0013", account)
    return owner


def _session_rows(folder):
    """List playable images from the backup, even when a subtitle isn't cached."""
    rows = []
    for image in sorted((folder/"orig").glob("sdimg_*")):
        if not image.is_file():
            continue
        key = image.name.removeprefix(b.PREFIX)
        if re.fullmatch(r"SARC[0-9]{4}", key):
            kind, filename = f"Manual save {int(key[4:])+1}", key
        elif image.name == "sdimg_sce_sdmemory":
            kind, filename = "Autosave", "memory.dat"
        else:
            continue
        sfo = folder/"dec"/image.name/"sce_sys/param.sfo"
        title = ""
        if sfo.is_file():
            title = b.slots.read_subtitle(sfo).strip()
            if kind == "Autosave":
                title = title.removeprefix("(Autosave)").strip()
        rows.append((kind, title or "Title unavailable", filename))
    return rows


def _preview_id(folder):
    return folder.name + "-" + b.sha(MOSES/(folder.name+".sha256"))


def _checkpoint():
    stamp = _pointer(MOSES/"latest.txt")
    folder = MOSES/stamp
    rows = (MOSES/(stamp+".sha256")).read_text(encoding="utf-8-sig").splitlines()
    expected = {}
    for row in rows:
        digest, name = row.split("  ", 1)
        expected[name.replace(chr(92), "/")] = digest.lower()
    b.require(len(rows) == len(expected) and b._source_snapshot(folder) == expected,
              "Moses archive changed. No transfer.")
    _single(folder)
    return folder


def _copy(source, dest):
    files = b._source_snapshot(source)
    temp = dest.with_name(".copy-"+uuid4().hex)
    temp.mkdir()
    for part in b.slots._SESSION_DIRS:
        shutil.copytree(source/part, temp/part, ignore=b.slots._reject_links)
    shutil.copy2(source/"download-entry.txt", temp/"download-entry.txt")
    b.require(b._source_snapshot(temp) == files, "Session copy mismatch.")
    temp.rename(dest)
    return files


def _inbox():
    return sh.sessions_root()/_pointer(ROOT/"last-download.txt")


def _batch():
    ready = workflow.restore()
    b.require(ready and len(ready[2]) == 15 and b.verified_cache(ready[0]),
              "Prepare and encrypt all 15 saves first.")
    job, _, plan = ready
    b.require(not (job/"send.lock").exists(), "Already attempted. Prepare a new batch.")
    return job, plan


def _batch_id(job):
    return f"{job.name}:{b.sha(job / 'plan.json')}:{b.sha(job / 'sealed.json')}"


def download_identity():
    prefs=preferred_download()
    return (b.CONSOLE or b.configured_console(),b.GAME,
            (prefs["console"],prefs["owner"],prefs["title"]) if prefs else None)


def load_moses():
    """Open the verified personal session locally. Never fall back to a test batch."""
    folder = _checkpoint()
    rows = _session_rows(folder)
    b.require(rows, "No playable saves in the Moses archive.")
    date = datetime.strptime(folder.name,"%Y%m%d-%H%M%S").strftime("%d %b %Y, %H:%M")
    pending = (ROOT/("pending-moses-"+folder.name)).exists()
    label = f"Moses · {len(rows)} saves · {date}"
    if pending:
        label += " · Previous transfer unconfirmed"
    return dict(moses=label, moses_rows=rows, moses_id=_preview_id(folder), can_restore=not pending)


def pending_session(*,strict=False):
    pending=sh.api("GET","/api/pending-decrypt").get("pending")
    if not pending:
        return None
    stamp=_stamp(pending["date"])
    try:
        _download_identity(sh.sessions_root()/stamp)
    except (Exception, SystemExit):
        if strict:
            raise
        return None
    return stamp


def _session_slots(s, stamp):
    snapshot=s.get("snapshot") or {}
    b.require(stamp and snapshot.get("date")==stamp and not snapshot.get("recovery")
              and (s.get("console") or {}).get("hostId")==b.CONSOLE
              and not s.get("localEdit") and s.get("backupReady") and s.get("selectionId")
              and s.get("title")==b.GAME and (s.get("user") or {}).get("id"),
              "Select the original download again.")
    slots={r["file"]:r for r in s["slots"] if r["file"]=="sdimg_sce_sdmemory" or
           re.fullmatch(r"sdimg_SAVEDATASARC[0-9]{4}",r["file"])}
    b.require(slots and len(slots)==len(s["slots"]), "Unexpected or duplicate save slots.")
    return slots


def summary():
    preference=preferred_download()
    info = dict(batch="No unsent batch ready", download="No download in this inbox",
                can_keep=False, can_send=False,
                preferred_download=(preference if preference and
                                    preference["console"]==(b.CONSOLE or b.configured_console()) else None),
                remembered_slots=[])
    try:
        job, _ = _batch()
        info.update(batch="15 verified · "+job.name, can_send=True, batch_id=_batch_id(job))
    except Exception:
        pass
    folder=None
    try:
        folder=_inbox()
    except FileNotFoundError:
        try:
            if any(path.is_dir() for path in sh.sessions_root().iterdir()):
                info["download"]="Downloads exist on disk, but no current inbox session is selected."
        except FileNotFoundError:
            pass
        except OSError:
            info["download"]=INBOX_UNREADABLE
    except (Exception,SystemExit):
        info["download"]=INBOX_UNREADABLE
        return info

    if folder is not None:
        try:
            scope,label,lib=_inbox_profile(folder)
            info["download"]=f"{folder.name} · Saved locally"
        except (Exception,SystemExit):
            info["download"]=INBOX_UNREADABLE
            return info
        try:
            count=len(list(lib.glob(b.PREFIX+"SARC*")))
            if count==1 and folder.name>_pointer(MOSES/"latest.txt"):
                _single(folder)
                info["can_keep"]=True
        except (Exception,SystemExit):
            pass

    try:
        if not sh.engine_listening():
            if folder is not None:
                info["download"]=f"{folder.name} · Saved locally · Shuttle unavailable for slot selection."
            return info
    except (Exception,SystemExit):
        info["download"]=INBOX_UNREADABLE
        return info
    try:
        stamp=pending_session(strict=True)
    except (Exception,SystemExit):
        if folder is None:
            info["download"]=INBOX_UNREADABLE
        stamp=None
    if stamp and (folder is None or stamp>=folder.name):
        info.update(can_retry=True,pending_stamp=stamp,download=f"{stamp} · Downloaded · Decryption pending")
        return info
    if folder is None:
        return info

    try:
        state=_state()
    except (Exception,SystemExit):
        info["download"]=f"{folder.name} · Saved locally · Shuttle status unavailable. Refresh to see slots."
        return info
    try:
        slots=_session_slots(state,folder.name)
        b.require(state["user"]["id"]==scope[2] and _inbox()==folder,INBOX_MISMATCH)
    except (Exception,SystemExit):
        info["download"]=INBOX_MISMATCH
        return info
    ready=[name for name,row in slots.items() if not row.get("decrypt")]
    titles={}
    times=_header_times(folder)
    for name,row in slots.items():
        title=_slot_title(folder,name,row)
        if title:
            titles[name]=title
        saved=row.get("savedAt")
        if isinstance(saved,str) and saved:
            times[name]=saved
    info.update(session_stamp=folder.name,session_scope=scope,session_owner=label,
                session_selection=state["selectionId"],available_slots=list(slots),ready_slots=ready,
                slot_titles=titles,slot_times=times,remembered_slots=remembered_slots(scope),
                download=f"{folder.name} · {len(ready)}/{len(slots)} slots ready")
    return info


def action_error(exc):
    """Report only allowlisted categories, never raw response bodies or user data."""
    if not isinstance(exc, SystemExit):
        return type(exc).__name__
    reason = str(exc.code).strip()
    if reason.startswith("API "):
        status = re.search(r" HTTP ([1-5][0-9]{2})(?=:|$)", reason.partition("\n")[0])
        return "Shuttle request failed" + (f" (HTTP {status[1]})" if status else "")
    for prefix, message in (
        ("engine not reachable", "Local Shuttle service unreachable"),
        ("engine exited early", "Local Shuttle service stopped during startup"),
        ("engine did not become ready", "Local Shuttle startup timed out"),
        ("Another engine holds", "Another local Shuttle instance is active"),
        ("missing engine python", "Local Shuttle runtime missing"),
        ("no sessions under", "No local sessions found"),
        ("no story SARC", "No story save found in the selected session"),
        ("could not open session", "Local session could not be opened"),
        ("job timed out", "Shuttle job timed out"),
        ("job failed", "Shuttle reported a failed job"),
        ("SOURCE_OWNER ", "The selected source profile is unavailable"),
        ("REFUSED ", "Shuttle declined the operation"),
    ):
        if reason.startswith(prefix):
            return message
    return "Shuttle stopped without a recognized reason"


def _action(fn):
    @functools.wraps(fn)
    def run(progress, **kwargs):
        # Windows releases the file lock if the UI exits unexpectedly.
        import msvcrt
        try:
            ROOT.mkdir(parents=True, exist_ok=True)
            handle = (ROOT/"quick.lock").open("a+b")
        except OSError:
            raise b.Blocked("Cannot open the local workspace. Check write access to batch15/private.") from None
        with handle as lock:
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise b.Blocked("Another transfer window is busy.") from None
            try:
                return fn(progress, **kwargs)
            except b.Blocked:
                raise
            except (SystemExit, Exception) as exc:
                raise b.Blocked(f"{action_error(exc)} · Check Shuttle history before retrying.") from None
    return run


@_action
def keep(progress):
    folder = _inbox()
    progress("Checking the new personal save…")
    _single(folder)
    b.require(folder.name > _checkpoint().name, "Already saved or older than Moses.")
    files = _copy(folder, MOSES/folder.name)
    _write(MOSES/(folder.name+".sha256"), "".join(f"{h}  {k}\n" for k,h in files.items()))
    _single(MOSES/folder.name)
    _write(MOSES/"latest.txt", folder.name)
    return "Moses saved · "+folder.name+" · Earlier versions kept."


def _state():
    return sh.api("GET", "/api/state")


def _start_download(progress):
    connection.require_download_ready(progress)
    state = _state()
    connection.idle(state)
    sent = (state.get("snapshot") or {}).get("sent") is True
    b.require(not state.get("readyToUpload") and (sent or not any(x.get("modified") for x in state.get("slots", []))),
              "Finish the open Shuttle edits first.")


def _start(source, progress):
    owner = (_identity(source) if source == b.BASE else _download_identity(source))[0]
    connection.require_ready(source, progress)
    state = _state()
    connection.idle(state)
    sent = (state.get("snapshot") or {}).get("sent") is True
    b.require(not state.get("readyToUpload") and (sent or not any(x.get("modified") for x in state.get("slots", []))),
              "Finish the open Shuttle edits first.")
    return owner


def _wait_account_pick(accounts, job_id, picker):
    while True:
        confirmed=picker.ready.wait(0.5)
        s = _state()
        j = s.get("job") or {}
        b.require(j.get("kind")=="download" and j.get("id")==job_id, "Shuttle job changed. Check history.")
        if j.get("status")!="running":
            raise b.Blocked(b.transfer_failure(j)+" Check history before retrying.")
        b.require(j.get("stage")=="choose_account", "The PS5 user list changed. Download again.")
        if confirmed:
            owner,title=picker.selection
            match=[account for account in game_accounts(j.get("accounts"))
                   if (account["id"],account["title"])==(owner,title)]
            b.require(any((a["id"],a["title"])==(owner,title) for a in accounts) and len(match)==1,
                      "The selected PS5 profile is no longer available. Download again.")
            return match[0]


def choose_download_profile(accounts,console,switch_user,job_id,progress):
    preference=preferred_download()
    preferred=None
    if preference and preference["console"]==console:
        preferred=next((account for account in accounts
                        if (account["id"],account["title"])==(preference["owner"],preference["title"])),None)
    if preferred is not None and not switch_user:
        return preferred
    had_preference=preference is not None or DOWNLOAD_PROFILE.exists()
    if not had_preference and len(accounts)==1:
        return accounts[0]
    picker=DownloadAccountPick()
    progress(("download_accounts",accounts,picker,had_preference and preferred is None))
    return _wait_account_pick(accounts,job_id,picker)


def _wait(kind, body, owner, progress, *, retry=False, pick_user=False, switch_user=True):
    endpoint="retry-decrypt" if retry else kind
    job_id = b.job_id(sh.api("POST", "/api/"+endpoint, body)["job"])
    chosen = False
    selected_profile=None
    console=b.CONSOLE
    # Shuttle owns pre-power retries and its queue limit. Follow the same download ID.
    deadline = None if kind=="download" else time.monotonic()+1200
    last = None
    reported = False
    while deadline is None or time.monotonic() < deadline:
        s = _state()
        j = s.get("job") or {}
        b.require(j.get("kind")==kind and j.get("id")==job_id, "Shuttle job changed. Check history.")
        if (kind=="download" and j.get("status")=="running" and j.get("stage")=="reading_list"
                and not j.get("needPower") and last!=b.LIST_WAIT):
            reported = False
            last = b.LIST_WAIT
            progress(last)
        receipt = b.transfer_receipt(j)
        if receipt and not reported and not retry and j.get("stage") not in ("downloading","decrypting","listing_slots","ready"):
            progress(b.RECEIPT)
            reported = True
        if j.get("status")=="done":
            b.require(not pick_user or chosen, "The PS5 user list was not fetched. Download stopped.")
            if selected_profile is not None:
                returned_user=s.get("user") or {}
                b.require((returned_user.get("id"),s.get("title"))==(selected_profile["id"],selected_profile["title"]),
                          "The returned PS5 profile differs from your selection. Inbox unchanged.")
            return s
        stage = j.get("stage") or "starting"
        if j.get("status")!="running":
            raise b.Blocked(b.transfer_failure(j)+" Check history before retrying.")
        if pick_user and not chosen and stage in ("downloading","decrypting","listing_slots","ready"):
            raise b.Blocked("The PS5 user list was not fetched. Download stopped.")
        if stage=="choose_account" and not chosen:
            if pick_user:
                accounts = game_accounts(j.get("accounts"))
                b.require(kind=="download" and accounts, "No GTA VI save user was found.")
                b.require(re.fullmatch(r"[0-9A-F]{12}",console or "") and
                          (s.get("console") or {}).get("hostId")==console,
                          "PS5 changed. No profile was selected.")
                selected_profile=choose_download_profile(accounts,console,switch_user,job_id,progress)
                current=_state()
                job=current.get("job") or {}
                b.require((current.get("console") or {}).get("hostId")==console and
                          job.get("kind")==kind and job.get("id")==job_id and
                          job.get("status")=="running" and job.get("stage")=="choose_account",
                          "PS5 or Shuttle job changed. No profile was selected.")
                b.require(any((account["id"],account["title"])==(selected_profile["id"],selected_profile["title"])
                              for account in game_accounts(job.get("accounts"))),
                          "The selected PS5 profile is no longer available. Download again.")
                sh.api("POST", "/api/choose-account", {"owner":selected_profile["id"],"title":selected_profile["title"]})
                try:
                    remember_download_profile(console,selected_profile)
                    preference_saved=True
                except OSError:
                    preference_saved=False
                progress(("download_selected",selected_profile,preference_saved))
            else:
                matches = [a for a in j.get("accounts") or [] if str(a.get("id")).lower()==owner and a.get("title")==b.GAME]
                b.require(kind=="download" and len(matches)==1, "Could not identify the download user and GTA VI.")
                sh.api("POST", "/api/choose-account", {"owner":owner,"title":b.GAME})
            chosen = True
        msg = "Briefly press the PS5 power button now." if j.get("needPower") else {
            "waiting_console":"Open Data Transfer on your PS5.",
            **(b.DOWNLOAD_STAGES if kind=="download" else {}),
            "key_queue_wait":"Shuttle is waiting for Garlic. No need to resubmit.",
            "key_retry":"Waiting before the next connection attempt.",
            "key_rate_wait":"Garlic has requested a pause."
        }.get(stage,stage.replace("_"," ").capitalize())
        if msg != last:
            progress(msg)
            last = msg
        time.sleep(1)
    raise b.Blocked("Transfer status unknown. Check Shuttle history.")


def _session_names(folder):
    """The first local download has no prior session folder."""
    try:
        return {p.name for p in folder.iterdir()}
    except FileNotFoundError:
        return set()


@_action
def download(progress, expected_identity=None, switch_user=True):
    if expected_identity is not None:
        b.require(download_identity() == expected_identity, "Download profile changed. Review it before starting.")
    _start_download(progress)
    existing = _session_names(sh.sessions_root())
    progress("Reading PS5 user list…")
    b.require(_state().get("supportsSlotSelection"), "Restart the updated Shuttle engine before downloading.")
    s = _wait("download", {"reuse":False,"deferSlots":True}, None, progress, pick_user=True,switch_user=switch_user)
    stamp = _stamp(s["snapshot"]["date"])
    b.require(stamp not in existing,"Check new download and profile.")
    message=_finish_download(s,stamp,s["user"]["id"],progress)
    prefs=preferred_download()
    if not prefs or (prefs["console"],prefs["owner"])!=(b.CONSOLE,s["user"]["id"]):
        message+=" Profile preference could not be saved."
    return message


@_action
def retry_decrypt(progress, expected_stamp):
    state=_state()
    connection.idle(state)
    b.require((state.get("console") or {}).get("hostId")==b.CONSOLE and not state.get("readyToUpload")
              and not any(x.get("modified") for x in state.get("slots",[])), "Check console or open edits first.")
    b.require(expected_stamp and expected_stamp==pending_session() and
              (not (ROOT/"last-download.txt").exists() or expected_stamp>=_pointer(ROOT/"last-download.txt")),
              "Pending session changed. Refresh before retrying.")
    owner=_download_identity(sh.sessions_root()/expected_stamp)[0]
    progress("Retrying decryption of downloaded files · No PS5 connection needed")
    b.require(state.get("supportsSlotSelection"), "Restart the updated Shuttle engine before opening.")
    s=_wait("download",{"deferSlots":True,"expectedStamp":expected_stamp},owner,progress,retry=True)
    b.require(s["snapshot"]["date"]==expected_stamp,"Unexpected session. Inbox unchanged.")
    return _finish_download(s,expected_stamp,owner,progress)


def _finish_download(s,stamp,owner,progress):
    folder = sh.sessions_root()/stamp
    b.require(s["user"]["id"]==owner and s["title"]==b.GAME
              and s.get("backupReady"), "Check new download and profile.")
    actual_owner,account,_=_download_identity(folder)
    b.require(actual_owner==owner,"Check new download and profile.")
    slots=_session_slots(s,stamp)
    _write(ROOT/"last-download.txt", stamp)
    message=f"Downloaded {len(slots)} slots · Choose which to open."
    if any(re.fullmatch(r"sdimg_SAVEDATASARC[0-9]{4}",name) for name in slots):
        from profile_backups import BackupError, seed_backups
        from save_history import read_history

        progress("Checking the local profile backup…")
        cancel=threading.Event()
        try:
            if seed_backups(read_history(cancel),cancel,account=account):
                message+=" A local profile backup could not be verified."
        except (BackupError,OSError):
            message+=" The local profile backup could not be checked."
    return message


@_action
def open_selected(progress, expected_stamp, files,expected_scope,expected_selection):
    verify_inbox_profile(expected_stamp,expected_scope)
    state=_state()
    b.require((state.get("user") or {}).get("id")==expected_scope[2]
              and state.get("selectionId")==expected_selection,"Inbox selection changed. Refresh first.")
    return _open_slots(progress,expected_stamp,files,state)


def _open_slots(progress,stamp,files,s):
    connection.idle(s)
    slots=_session_slots(s,stamp)
    b.require(files and len(files)==len(set(files)) and set(files)<=slots.keys(), "Review slot selection.")
    b.require(not s.get("readyToUpload") and not any(r.get("modified") for r in slots.values()),
              "Finish the open edits first.")
    selection=s["selectionId"]
    for index,name in enumerate(files,1):
        inner="memory.dat" if name=="sdimg_sce_sdmemory" else name.removeprefix(b.PREFIX)
        label="Autosave" if inner=="memory.dat" else inner
        started=time.monotonic()
        submitted=False
        last=None
        while True:
            connection.idle(s)
            b.require(s.get("selectionId")==selection and (s.get("snapshot") or {}).get("date")==stamp,
                      "Download selection changed.")
            row=next((x for x in s["slots"] if x["file"]==name),None)
            b.require(row is not None,f"{label} unavailable. Original download kept.")
            phase=row.get("decrypt")
            if not phase:
                path=sh.sessions_root()/stamp/"dec"/name/inner
                b.require(path.is_file() and path.stat().st_size>0,f"{label} file missing. Check download.")
                progress(f"{index}/{len(files)} · {label} ready")
                break
            if not submitted and phase in ("waiting","failed"):
                progress(f"Downloaded · Opening {label} only" if len(files)==1 else f"Opening {index}/{len(files)} · {label}")
                sh.api("POST","/api/decrypt-slot",{"selectionId":selection,"file":name,"retry":phase=="failed"})
                submitted=True
            else:
                submitted=True
                b.require(phase!="failed",f"{label} decryption failed. Download kept. Select the slot to retry.")
                elapsed=int(time.monotonic()-started)
                b.require(elapsed<1500,f"{label} still pending. Download kept. Check Shuttle before retrying.")
                status="Queued" if phase in ("queued","waiting") else "Decrypting"
                message=f"{index}/{len(files)} · {label} · {status} · {elapsed//60}:{elapsed%60:02d} elapsed"
                if last!=message:
                    progress(message)
                    last=message
            time.sleep(1)
            s=_state()
    return f"{label if len(files)==1 else str(len(files))+' slots'} ready · {stamp}"


@_action
def restore(progress, expected_id):
    progress("Verifying the standalone Moses archive…")
    source = _checkpoint()
    b.require(expected_id == _preview_id(source), "Moses changed. Review the refreshed session before sending.")
    owner = _start(source, progress)
    lock = ROOT/("pending-moses-"+source.name)
    b.require(not lock.exists(), "Previous send unconfirmed. Check Shuttle history first.")
    dest = sh.sessions_root()/datetime.now().strftime("%Y%m%d-%H%M%S")
    _copy(source, dest)
    sh.api("POST","/api/open-history",{"session":dest.name})
    s = _state()
    b.require(s["snapshot"]["date"]==dest.name and s["user"]["id"]==owner and s["title"]==b.GAME
              and s["backupReady"] and not s.get("localEdit"), "Shuttle opened a different session.")
    _wait("restore", {"selectionId":s["selectionId"]}, owner, progress)
    b.require(_single(dest)==owner, "Copy profile changed.")
    s = _state()
    target = b.confirm_destination(s,dest,owner,{})
    shown = {p.name for p in (source/"orig").glob("sdimg_*")
             if p.name.startswith(b.PREFIX+"SARC") or p.name=="sdimg_sce_sdmemory"}
    b.require(s["backupReady"] and {x["file"] for x in s["slots"]} == shown,
              "Shuttle's save list differs from the Moses preview.")
    with lock.open("x") as f:
        f.write(dest.name)
    s = _wait("upload",target,owner,progress)
    b.require(s["snapshot"]["date"]==dest.name and s["snapshot"]["sent"] and s["user"]["id"]==owner,
              "Send unconfirmed. Check Shuttle history.")
    lock.rename(ROOT/("moses-sent-"+dest.name))
    return "Moses uploaded · Load Manual save 14. Check remaining slots on PS5."


@_action
def send(progress, expected_id=None):
    progress("Checking all 15 prepared saves…")
    job, plan = _batch()
    if expected_id is not None:
        b.require(_batch_id(job) == expected_id, "The prepared batch changed. Review it before sending.")
    _start(job/"session", progress)
    workflow.send(job,plan,connection,progress)
    return "15 saves uploaded · Check Load Game on PS5."
