"""List, compare and export local saves without modifying the source session."""
from tempfile import NamedTemporaryFile
from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import re

from local_paths import history_data_root
import quick


@dataclass(frozen=True)
class Session:
    folder: Path
    date: datetime
    owner: str
    slots: tuple[str,...] | None
    previous: "Session | None"
    account: str | None = None


def _entries(folder):
    try:
        return tuple(folder.iterdir())
    except FileNotFoundError:
        return ()


def _slot_names(folder):
    originals=folder/"orig"
    if not quick.b._local(originals,True):
        return None
    try:
        entries=[file for file in originals.iterdir() if quick._playable_slot_name(file.name)]
        if not entries or any(not quick.b._local(file) for file in entries):
            return None
        return tuple(sorted((file.name for file in entries),
                            key=lambda name:(name=="sdimg_sce_sdmemory",name)))
    except OSError:
        return None


def _read_console_sessions(console_folder,cancel):
    root=console_folder/"sessions"
    if not quick.b._local(root,True):
        return []
    records=[]
    previous={}
    for folder in sorted(_entries(root),key=lambda path:path.name):
        if cancel.is_set():
            return []
        if not re.fullmatch(r"[0-9]{8}-[0-9]{6}",folder.name) or not quick.b._local(folder,True):
            continue
        try:
            date=datetime.strptime(folder.name,"%Y%m%d-%H%M%S")
        except ValueError:
            continue
        try:
            _,account,_,owner=quick._download_profile_record(folder,historical_console=console_folder.name)
        except (Exception,SystemExit):
            # The unknown owner may be the previous download for any profile on this console.
            previous.clear()
            records.append(Session(folder,date,"Owner unavailable",None,None))
            continue
        record=Session(folder,date,owner,_slot_names(folder),previous.get(account),account)
        records.append(record)
        previous[account]=record
    return records


def read_history(cancel):
    root=history_data_root(quick.sh.data_dir())/"consoles"
    entries=[]
    if root.is_symlink() or root.is_junction():
        return entries
    for folder in _entries(root):
        if cancel.is_set():
            return []
        if re.fullmatch(r"[0-9A-F]{12}",folder.name) and quick.b._local(folder,True):
            entries.extend(_read_console_sessions(folder,cancel))
    return sorted(entries,key=lambda session:session.date,reverse=True)


def _local_slot_file(session,name,filename):
    dec=session.folder/"dec"
    slot=dec/name
    file=slot/filename
    try:
        if quick.b._local(dec,True) and quick.b._local(slot,True) and quick.b._local(file) and file.stat().st_size>0:
            return file
    except OSError:
        pass
    return None


def opened_slot_file(session, index):
    names=session.slots or ()
    if not 0 <= index < len(names):
        return None
    name=names[index]
    filename="memory.dat" if name=="sdimg_sce_sdmemory" else name.removeprefix(quick.b.PREFIX)
    return _local_slot_file(session,name,filename)


def export_copy(source, destination, session_folder):
    if destination.resolve().is_relative_to(session_folder.resolve()):
        raise ValueError("Choose a folder outside the download session so the copy survives cleanup.")
    data=source.read_bytes()
    if not data:
        raise ValueError("The selected save is empty.")
    with NamedTemporaryFile(dir=destination.parent,delete=False) as staging:
        temporary=Path(staging.name)
    try:
        temporary.write_bytes(data)
        if temporary.read_bytes()!=data:
            raise OSError("The copy did not match the selected save.")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def _file_signature(handle):
    stat=os.fstat(handle.fileno())
    return stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns


def _compare_files(current,previous,cancel):
    try:
        with current.open("rb") as left,previous.open("rb") as right:
            before=_file_signature(left),_file_signature(right)
            if not before[0][2] or not before[1][2]:
                return "Unknown"
            different=before[0][2]!=before[1][2]
            while not different and not cancel.is_set():
                block=left.read(256*1024)
                different=block!=right.read(256*1024)
                if not block:
                    break
            if not cancel.is_set() and before==(_file_signature(left),_file_signature(right)):
                return "Changed" if different else "Identical"
    except OSError:
        pass
    return "Unknown"


def _slot_subtitle(session,name):
    dec=session.folder/"dec"
    slot=dec/name
    sfo=slot/"sce_sys"/"param.sfo"
    if not (quick.b._local(dec,True) and quick.b._local(slot,True)
            and quick.b._local(sfo.parent,True) and quick.b._local(sfo)):
        return ""
    try:
        return quick._slot_title(session.folder,name,{})
    except (Exception,SystemExit):
        return ""


def compare_slots(session,cancel):
    rows=[]
    previous=session.previous
    for name in session.slots or ():
        if cancel.is_set():
            break
        if name=="sdimg_sce_sdmemory":
            label,filename="Autosave","memory.dat"
        else:
            filename=name.removeprefix(quick.b.PREFIX)
            label=f"Manual {int(filename[4:])+1} · {filename}"
        current=_local_slot_file(session,name,filename)
        comparison="Unknown"
        if current is not None and previous is not None and previous.slots:
            if name not in previous.slots:
                comparison="New"
            else:
                old=_local_slot_file(previous,name,filename)
                if old is not None:
                    comparison=_compare_files(current,old,cancel)
        title=_slot_subtitle(session,name) or "Title unavailable"
        rows.append((label,title,"Ready" if current is not None else "Unavailable",comparison))
    return rows
