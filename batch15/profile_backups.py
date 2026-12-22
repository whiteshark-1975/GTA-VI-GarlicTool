"""Keep one original manual slot per verified PS5 account, independently of history."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile
from threading import Lock
from zipfile import BadZipFile, ZipFile

from local_paths import private_root


ROOT=private_root()/"profile-backups"
ACCOUNT=re.compile(r"[0-9a-f]{16}")
MANUAL=re.compile(r"sdimg_SAVEDATASARC[0-9]{4}")
DIGEST=re.compile(r"[0-9a-f]{64}")
STORAGE_LOCK=Lock()


class BackupError(ValueError):
    pass


@dataclass(frozen=True)
class Backup:
    owner: str
    date: datetime
    slot: str
    digest: str
    size: int

    @property
    def label(self):
        return f"Manual {int(self.slot[-4:])+1}"


def _directory(root, *, create=False):
    if any(path.is_symlink() or path.is_junction() for path in (root,*root.parents)):
        raise BackupError("Profile backups must use a regular local folder.")
    if create:
        root.mkdir(parents=True,exist_ok=True)
    return root


def _read_metadata(path):
    if not _regular_file(path):
        raise BackupError("The profile backup is unavailable.")
    try:
        with ZipFile(path) as archive:
            if archive.getinfo("entry.json").file_size > 8192:
                raise ValueError
            data=json.loads(archive.read("entry.json"))
            slot=data["slot"]
            size=data["size"]
            if (not MANUAL.fullmatch(slot) or not DIGEST.fullmatch(data["sha256"])
                    or not isinstance(data["owner"],str) or not data["owner"]
                    or type(size) is not int or size<=0
                    or archive.namelist()!=[slot,"entry.json"] or archive.getinfo(slot).file_size!=size):
                raise ValueError
            return Backup(data["owner"],datetime.fromisoformat(data["downloaded"]),slot,data["sha256"],size)
    except (OSError,BadZipFile,KeyError,ValueError,TypeError) as exc:
        raise BackupError("The profile backup could not be read.") from exc


def list_backups(root=None):
    root=_directory(ROOT if root is None else root)
    paths=sorted(path for path in root.glob("*.zip") if ACCOUNT.fullmatch(path.stem))
    entries=[]
    unreadable=0
    for path in paths:
        try:
            entries.append(_read_metadata(path))
        except BackupError:
            unreadable+=1
    return sorted(entries,key=lambda entry:(entry.owner.casefold(),entry.date)),unreadable


def _trusted_original(session,slot):
    import quick

    folder=session.folder
    console=folder.parent.parent
    if (not MANUAL.fullmatch(slot) or slot not in (session.slots or ())
            or folder.name!=session.date.strftime("%Y%m%d-%H%M%S")
            or not all(quick.b._local(path,True) for path in (folder,folder.parent,console,console.parent))):
        raise BackupError("Select a manual save from a verified local download.")
    try:
        _,account,_,owner=quick._download_profile_record(folder,historical_console=console.name)
        if account!=session.account or owner!=session.owner:
            raise ValueError
        orig=folder/"orig"
        hashes_path,sizes_path=orig/"hashes.json",orig/"sizes.json"
        manifest_path=folder/"lib"/"Transfer-Metadata"/"manifest.json"
        if not quick.b._local(orig,True) or not all(quick.b._local(path) for path in
                                                    (hashes_path,sizes_path,manifest_path)):
            raise ValueError
        entry=str(int((folder/"download-entry.txt").read_text(encoding="utf-8")))
        rows=json.loads(manifest_path.read_text(encoding="utf-8"))[entry]["files"]
        hashes=json.loads(hashes_path.read_text(encoding="utf-8"))
        sizes=json.loads(sizes_path.read_text(encoding="utf-8"))
        names={row["file"] for row in rows}
        if (len(rows)!=len(names) or slot not in names or names!=hashes.keys() or names!=sizes.keys()
                or not all(re.fullmatch(r"(?:sdimg_[A-Za-z0-9_]+|sce_bu_[A-Za-z0-9_.-]+\.bin)",name)
                           and quick.b._local(orig/name) and (orig/name).stat().st_size==int(sizes[name])>0
                           for name in names)
                or not DIGEST.fullmatch(hashes[slot])):
            raise ValueError
        return orig/slot,Backup(owner,session.date,slot,hashes[slot],int(sizes[slot]))
    except (quick.b.Blocked,OSError,KeyError,ValueError,TypeError,sqlite3.Error,SystemExit) as exc:
        raise BackupError("The original manual save could not be verified.") from exc


def _copy_digest(source,target=None):
    digest=hashlib.sha256()
    for block in iter(lambda:source.read(1024*1024),b""):
        digest.update(block)
        if target is not None:
            target.write(block)
    return digest.hexdigest()


def _regular_file(path):
    return path.is_file() and not path.is_symlink() and not path.is_junction()


def keep_backup(session,slot,*,replace=False,root=None):
    """Publish a verified archive atomically. Automatic calls never replace a file."""
    if not session.account or not ACCOUNT.fullmatch(session.account):
        raise BackupError("The download's PS5 profile could not be verified.")
    root=_directory(ROOT if root is None else root)
    destination=root/f"{session.account}.zip"
    if os.path.lexists(destination) and not replace:
        return False
    if replace and not _regular_file(destination):
        raise BackupError("There is no saved profile backup to replace.")
    previous=destination.stat() if replace else None
    source,backup=_trusted_original(session,slot)
    _directory(root,create=True)
    data={"owner":backup.owner,"downloaded":backup.date.isoformat(),"slot":slot,
          "sha256":backup.digest,"size":backup.size}
    with NamedTemporaryFile(dir=root,prefix=".profile-",delete=False) as stage:
        staging=Path(stage.name)
    try:
        with ZipFile(staging,"w") as archive,source.open("rb") as reader:
            with archive.open(slot,"w",force_zip64=True) as writer:
                if _copy_digest(reader,writer)!=backup.digest:
                    raise BackupError("The manual save differs from the original download.")
            archive.writestr("entry.json",json.dumps(data,ensure_ascii=False))
        if _read_metadata(staging)!=backup:
            raise BackupError("The staged profile backup could not be verified.")
        with ZipFile(staging) as archive,archive.open(slot) as reader:
            if _copy_digest(reader)!=backup.digest:
                raise BackupError("The staged profile backup differs from the original download.")
        with STORAGE_LOCK:
            if replace:
                if not _regular_file(destination) or destination.stat()!=previous:
                    raise BackupError("The profile backup changed. Review it before replacing it.")
                staging.replace(destination)
            else:
                try:
                    if os.name=="nt":
                        staging.rename(destination)
                    else:
                        os.link(staging,destination)
                except FileExistsError:
                    return False
        return True
    finally:
        staging.unlink(missing_ok=True)


def seed_backups(sessions,cancel,*,account=None,root=None):
    """Choose the oldest eligible download, then its first manual slot in slot order."""
    completed=set()
    failures=set()
    for session in sorted(sessions,key=lambda item:(item.date,item.folder)):
        if cancel.is_set():
            break
        candidate=session.account
        if candidate is None or candidate in completed or (account is not None and account!=candidate):
            continue
        slot=next((slot for slot in (session.slots or ()) if MANUAL.fullmatch(slot)),None)
        if slot is not None:
            try:
                keep_backup(session,slot,root=root)
            except (BackupError,OSError,BadZipFile):
                failures.add(candidate)
            else:
                completed.add(candidate)
    return bool(failures-completed)


def has_backup(session):
    return bool(session.account and ACCOUNT.fullmatch(session.account)
                and _regular_file(ROOT/f"{session.account}.zip"))
