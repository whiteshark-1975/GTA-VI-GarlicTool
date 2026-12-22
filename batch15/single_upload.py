"""Replace one manual save inside a separate, verified session copy."""
from pathlib import Path
import sqlite3

import batch as b
import quick as q
import shuttle_control
from local_paths import restore_file_location, store_file_location


def _choice(folder, slot):
    name = b.PREFIX+slot
    inner = folder/"dec"/name/slot
    sfo = folder/"dec"/name/"sce_sys/param.sfo"
    if not inner.is_file() or inner.stat().st_size <= 0 or not sfo.is_file():
        return None
    try:
        title = b.slots.read_subtitle(sfo).strip()
    except (OSError, ValueError):
        title = ""
    saved = ""
    row = {"file": name, "subtitle": title}
    try:
        saved = q._header_times(folder).get(name) or ""
    except Exception:
        saved = ""
    title = q._slot_title(folder, name, row)
    return dict(slot=slot, title=title, savedAt=saved)


def _session_users(folder):
    database = folder/"lib"/"Transfer-Metadata"/"metadata.db"
    b.require(b._local(database), "Download user list unavailable.")
    db = sqlite3.connect(database.as_uri()+"?mode=ro", uri=True)
    try:
        rows = db.execute(
            "select user_id,user_name,login_id,online_id,account_id from user_info_tbl order by user_id"
        ).fetchall()
    finally:
        db.close()
    users = []
    seen = set()
    for user_id, user_name, login_id, online_id, account_id in rows:
        if not isinstance(user_id, int) or not isinstance(account_id, int) or not account_id:
            continue
        owner = f"{user_id:08x}"
        if owner in seen:
            continue
        seen.add(owner)
        name = str(user_name or login_id or online_id or "").strip() or "PS5 user"
        users.append({"id": owner, "name": name})
    b.require(users, "Download user list unavailable.")
    return users


def targets(donor=False):
    folder = b.BASE if donor else q._inbox()
    if donor:
        owner, _, lib = q._identity(folder)
    else:
        owner, _, lib = q._download_identity(folder)
    names = {p.name for p in lib.glob("sdimg_*")}
    b.require(names == {p.name for p in (folder/"orig").glob("sdimg_*")},
              "Incomplete backup. Choose another session.")
    slots = [k for k in b.SLOTS if b.PREFIX+k in names]
    b.require(slots, "This download has no supported manual saves.")
    choices = [choice for slot in slots if (choice := _choice(folder, slot))]
    users = _session_users(folder)
    b.require(any(user["id"] == owner for user in users), "Download user is missing from this session.")
    profile = next(user["name"] for user in users if user["id"] == owner)
    return dict(stamp=folder.name, slots=slots, choices=choices, profile=profile, owner=owner, users=users)


def _session(stamp, slot):
    donor = stamp == b.BASE.name
    info = targets(donor)
    folder = b.BASE if donor else q._inbox()
    b.require(info["stamp"] == stamp == folder.name and slot in info["slots"],
              "The download or slot changed. Choose the destination again.")
    return folder


def _check(job):
    b.require(job.resolve().parent == (q.ROOT/"single-upload").resolve()
              and not (job/"send.lock").exists(), "Check transfer history before sending.")
    manifest = b._manifest(job)
    chosen = b._json_object(job/"input.json")
    slot = chosen["slot"]
    b.require(manifest.get("single") is True and list(manifest["selected"]) == [slot],
              "Wrong upload plan.")
    folder = _session(manifest["source"], slot)
    digest, title = manifest["selected"][slot]
    b.require(not q.workflow.changed(job, {slot: (restore_file_location({**chosen,"file":chosen["source"]}), title)}),
              "The input changed. Prepare it again.")
    prefix = "dec/"+b.PREFIX+slot+"/"
    allowed = {prefix+p for p in (slot, "chives.dat", "sce_sys/param.sfo")}
    before = b.snapshot(folder)
    after = manifest["files"]
    b.require(before.keys() == after.keys() and after[prefix+slot] == digest and
              all(before[k] == after[k] for k in before.keys()-allowed),
              "Session changed outside the selected slot. Prepare again.")
    return folder


@q._action
def prepare(progress, *, stamp, slot, source):
    source = Path(source).absolute()
    b.require(b._local(source) and 0 < source.stat().st_size <= 8388608,
              "Choose a decrypted story save up to 8 MiB.")
    with source.open("rb") as stream:
        b.require(stream.read(4) == b"JSAV", "Choose a decrypted JSAV story save.")
    folder = _session(stamp, slot)
    name = b.PREFIX+slot
    top = folder/"dec"/name
    if not (top/slot).is_file() and folder != b.BASE:
        q._open_slots(progress, stamp, [name], q._state())
    b.require(b.sha(top/slot) != b.sha(source), "This slot already contains that save.")
    title = b.read_title((top/"chives.dat").read_bytes()).strip() or slot
    job = b.prepare(folder, {slot: (source, title)}, progress, q.ROOT/"single-upload", single=True)
    location = store_file_location(source)
    location["source"] = location.pop("file")
    b._atomic_json(job/"input.json", dict(slot=slot, **location))
    _check(job)
    b.seal(job, b.Garlic(), progress)
    b.require(b.verified_cache(job), "Encrypted save failed verification.")
    _check(job)
    return job


@q._action
def send(progress, *, job, to=None):
    folder = _check(job)
    owner = (q._identity(folder) if folder == b.BASE else q._download_identity(folder))[0]
    users = {user["id"] for user in _session_users(folder)}
    dest = str(to or owner).lower()
    b.require(dest in users, "The selected upload user is not in this download.")
    b.require(b.verified_cache(job), "Encrypted file changed. Prepare again.")
    shuttle_control.preflight(progress)
    q._start(folder, progress)
    _check(job)
    b.upload(job, q.sh, progress, to=None if dest == str(owner).lower() else dest)
    return "Shuttle reported the session sent. Verify the saves on your PS5."
