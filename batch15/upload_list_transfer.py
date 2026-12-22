"""Add Save set slots to a downloaded session, encrypt them, and send."""
from datetime import datetime
import json
from pathlib import Path
import shutil
import sys

import batch as b
import donor_generator
import slots

def save_set_folder():
    return b.HERE / "private" / "Save set"


def jobs_folder():
    return b.HERE / "private" / "upload-list-jobs"


def slot_key(number):
    b.require(type(number) is int and 1 <= number <= 15, "Choose a manual slot from 1 to 15.")
    return f"SARC{number - 1:04d}"


def save_set_rows(folder=None, titles=None):
    folder = save_set_folder() if folder is None else folder
    rows = []
    b.require(folder.is_dir(), "Save set folder is missing.")
    titles = titles or {}
    for part in sorted(p for p in folder.iterdir() if p.is_dir() and p.name.isdigit()):
        files = [p for p in part.iterdir() if p.is_file()]
        b.require(len(files) == 1, "Each Save set folder needs one save.")
        number = int(part.name)
        title = titles.get(number) or files[0].stem
        rows.append((number, slot_key(number), files[0], title))
    b.require(rows, "Save set is empty.")
    return rows


def preview_titles(rows):
    titles = {}
    for row in rows:
        title = (row.title or row.mission or row.file.stem).strip()
        titles[row.slot] = title or row.file.stem
    return titles


def last_download():
    stamp = (b.HERE / "private" / "last-download.txt").read_text(encoding="utf-8").strip()
    b.require(b.re.fullmatch(r"[0-9]{8}-[0-9]{6}", stamp), "No downloaded session.")
    session = b.session_root() / stamp
    b.require(session.is_dir(), "Downloaded session is missing.")
    return session


def add_folders(session, donor, rows=None, account=None):
    b.require(donor is not None and Path(donor).is_dir(), "Generated donors are missing.")
    donor = Path(donor)
    rows = save_set_rows() if rows is None else rows
    owner, source_account, lib = b.source_session_profile(session)
    account = source_account if account is None else account
    for number, key, source, title in rows:
        raw = source.read_bytes()
        b.require(raw.startswith(b"JSAV") and 0 < len(raw) <= 8 * 1024 * 1024, "Invalid save for " + key)
        top = session / "dec" / (b.PREFIX + key)
        if top.exists():
            shutil.rmtree(top)
        shutil.copytree(donor / "dec" / (b.PREFIX + key), top, copy_function=shutil.copyfile)
        inner = top / key
        inner.write_bytes(raw)
        sfo = top / "sce_sys" / "param.sfo"
        sfo.write_bytes(slots._with_subtitle(sfo.read_bytes(), title))
        chives = top / "chives.dat"
        payload, _, _ = b._engine().roomy_chives(chives.read_bytes(), raw, key)
        b.require(b._header(payload)[2].slot == key, "Wrong internal slot " + key)
        chives.write_bytes(b.with_title(payload, title))
        b.check_sfo(sfo.read_bytes(), key, account)
        name = b.PREFIX + key
        original = donor / "orig" / name
        b.require(original.is_file(), "Donor image missing for " + key)
        if not (session / "orig" / name).is_file():
            shutil.copyfile(original, session / "orig" / name)
        if not (lib / name).is_file():
            shutil.copyfile(original, lib / name)
        b.require(inner.read_bytes() == raw and slots.read_subtitle(sfo) == title, "Rename failed for " + key)
    keep = {b.PREFIX + key for _, key, _, _ in rows}
    _drop_unselected(session, lib, keep)
    _refresh_outer(session)
    return rows


def _drop_unselected(session, lib, keep):
    for folder in (session / "orig", lib, session / "dec"):
        if not folder.is_dir():
            continue
        for path in list(folder.iterdir()):
            name = path.name
            if name.startswith(b.PREFIX + "SARC") and name not in keep:
                if path.is_dir():
                    shutil.rmtree(path)
                elif path.is_file():
                    path.unlink()


def _manifest_entry(session):
    entry = int((session / "download-entry.txt").read_text(encoding="utf-8").strip())
    path = session / "lib" / "Transfer-Metadata" / str(entry) / "manifest.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    metadata = document.get(str(entry)) or document
    return entry, {"files": list(metadata["files"]), "final_header": metadata["final_header"]}


def _refresh_outer(session):
    orig = session / "orig"
    images = sorted(p for p in orig.iterdir() if p.is_file() and p.name.startswith("sdimg_"))
    hashes = {p.name: b.sha(p) for p in images}
    sizes = {p.name: p.stat().st_size for p in images}
    (orig / "hashes.json").write_text(json.dumps(hashes), encoding="utf-8")
    (orig / "sizes.json").write_text(json.dumps(sizes), encoding="utf-8")
    sys.path.insert(0, str(b.SHUTTLE / "runtime" / "vendor"))
    from poc import dt_metadata as dt
    entry, metadata = _manifest_entry(session)
    rows = {row["file"]: row for row in metadata["files"]}
    template = next((row for row in metadata["files"] if str(row.get("file", "")).startswith(b.PREFIX + "SARC")),
                    metadata["files"][0])
    owner, _, lib = b.source_session_profile(session)
    kept = []
    for image in images:
        live = lib / image.name
        current = dict(rows.get(image.name) or {})
        if not current:
            header = bytearray.fromhex(template["header"])
            path = f"/user/home/{owner}/savedata_prospero/{b.GAME}/{image.name}"
            encoded = path.encode()
            header[276:1300] = b"\0" * 1024
            header[276:276 + len(encoded)] = encoded
            current = {"path": path, "file": image.name, "header": header.hex()}
        source = live if live.is_file() else image
        current["file"] = image.name
        current["size"] = source.stat().st_size
        current["sha256"] = b.sha(source)
        kept.append(current)
    metadata["files"] = kept
    dt.persist_manifest_entry(session / "lib", entry, metadata)


def prepare(progress=print, titles=None, to=None):
    source = last_download()
    job = jobs_folder() / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    job.mkdir(parents=True)
    session = job / "session"
    shutil.copytree(source, session, copy_function=shutil.copyfile)
    progress("Copied downloaded session")
    owner, _, _ = b.source_session_profile(session)
    target = donor_generator.selected_target(session, to or owner)
    rows = save_set_rows(titles=titles)
    donor = job / "donors"
    donor_generator.generate_for_target(session, target["id"], [number for number, _, _, _ in rows],
                                        donor, progress=progress)
    rows = add_folders(session, donor=donor, rows=rows, account=target["account"])
    progress("Added " + str(len(rows)) + " donor folders and renamed the saves")
    plan = {key: (b.sha(session / "dec" / (b.PREFIX + key) / key), title) for _, key, _, title in rows}
    manifest = {"source": source.name, "selected": plan, "files": b.snapshot(session), "upload_list": True,
                "to": target["id"], "account": target["account"]}
    (job / "plan.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return job, rows


def encrypt(job, progress=print):
    manifest = json.loads((job / "plan.json").read_bytes())
    plan = manifest["selected"]
    session = job / "session"
    owner, source_account, lib = b.source_session_profile(session)
    account = manifest.get("account") or source_account
    client = b.Garlic()
    packages = job / "verified"
    packages.mkdir(exist_ok=True)
    done = {}
    for i, (key, (digest, title)) in enumerate(plan.items(), 1):
        top = session / "dec" / (b.PREFIX + key)
        size = b.check_sfo((top / "sce_sys" / "param.sfo").read_bytes(), key, account)
        progress(f"{i}/{len(plan)}   Garlic encrypting {key}")
        data = client.seal(top, account, size)
        image = packages / top.name
        image.write_bytes(data)
        raw, sfo, container = client.reopen(top, data)
        header = b._header(container)[2]
        b.require(header.title == title and header.slot == key, "Returned game title or slot mismatch for " + key)
        b.require(b.hashlib.sha256(raw).hexdigest() == digest, "Save did not round-trip for " + key)
        shutil.copyfile(image, lib / top.name)
        done[top.name] = b.sha(image)
        progress(f"{i}/{len(plan)}   Verified {key}")
    _refresh_outer(session)
    (job / "sealed.json").write_text(json.dumps(done, indent=2), encoding="utf-8")
    manifest["files"] = b.snapshot(session)
    (job / "plan.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return done


def send(job, progress=print):
    import connection
    from datetime import datetime as dtnow

    b.require(not (job / "send.lock").exists(), "Transfer already attempted. Check the console.")
    done = json.loads((job / "sealed.json").read_bytes())
    session = job / "session"
    owner, account, lib = b.source_session_profile(session)
    plan = json.loads((job / "plan.json").read_bytes())
    target = str(plan.get("to") or owner).lower()
    connection.require_ready(session, progress)
    sh = connection.sh
    if not sh.engine_listening():
        progress("Starting Shuttle")
        sh.start_engine_process()
    state = sh.ensure_console()
    b.require(state.get("paired") and state.get("console", {}).get("hostId") == b.CONSOLE, "Check Shuttle pairing")
    b.require((state.get("job") or {}).get("status") != "running" and not state.get("localEdit"), "Shuttle busy")
    progress("Installing a separate Shuttle history copy")
    stash = sh.sessions_root()
    stamp = dtnow.now().strftime("%Y%m%d-%H%M%S")
    dest = stash / stamp
    temp = stash / (".upload-list-" + job.name + "-" + stamp)
    shutil.copytree(session, temp, copy_function=shutil.copyfile)
    temp.rename(dest)
    sh.api("POST", "/api/open-history", {"session": stamp})
    b.require(b.source_session_profile(dest)[:2] == (owner, account), "Transfer profile changed. Send stopped.")
    state = sh.api("GET", "/api/state")
    b.require(state.get("backupReady") is True, "Shuttle rejected the backup. No upload started.")
    actual = {s["file"] for s in state.get("slots", []) if s.get("modified")}
    b.require(actual == set(done), "Shuttle slot mismatch. No upload started.")
    with (job / "send.lock").open("x", encoding="utf-8") as handle:
        handle.write(stamp)
    progress("Starting one PS5 transfer. Follow the console prompts.")
    started = b.job_id(sh.api("POST", "/api/upload", {"to": target})["job"])
    reported = False
    deadline = b.time.monotonic() + 1200
    while b.time.monotonic() < deadline:
        state = sh.api("GET", "/api/state")
        current = state.get("job") or {}
        b.require(current.get("kind") == "upload" and current.get("id") == started, "Upload status uncertain")
        if not reported and b.transfer_receipt(current):
            progress(b.RECEIPT)
            reported = True
        if current.get("status") == "done":
            progress("Transfer completed.")
            return stamp
        if current.get("status") != "running":
            raise b.Blocked(b.transfer_failure(current) + " Check the console.")
        progress("Press the console power button briefly" if current.get("needPower") else
                 "PS5 transfer · " + str(current.get("stage", "Waiting")))
        b.time.sleep(2)
    raise b.Blocked("Transfer status uncertain. Check the console. No automatic retry.")
