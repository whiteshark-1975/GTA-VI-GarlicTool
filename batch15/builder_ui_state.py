"""Read-only evidence and safety messages for the save-set builder."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from local_paths import private_root, restore_file_location, store_file_location


WORKING_LIST=private_root()/"builder-draft.json"


@dataclass(frozen=True)
class DownloadEvidence:
    stamp: str
    owner: str
    label: str


def last_download_evidence():
    import quick

    pointer=private_root()/"last-download.txt"
    try:
        stamp=pointer.read_text(encoding="utf-8").strip()
        if not re.fullmatch(r"[0-9]{8}-[0-9]{6}",stamp):
            return None
        folder=quick.b.session_root()/stamp
        owner,_,_,label=quick._download_profile_record(folder)
        if pointer.read_text(encoding="utf-8").strip()==stamp:
            return DownloadEvidence(stamp,owner,label)
    except (Exception,SystemExit):
        return None
    return None


def destination_problem(download,selected_owner):
    if download is None:
        return "Last download could not be verified. Check My saves."
    if not selected_owner:
        return "Upload destination is unavailable. Return to Upload and check the selected profile."
    return ""


def send_confirmation(download,rows,destination=None):
    slots=", ".join(f"{row.slot:02}" for row in sorted(rows,key=lambda row:row.slot))
    target=str(destination or "").strip() or "Unavailable"
    return (f"Destination  {target}\n"
            f"Source download  {download.stamp}\n"
            f"Selected manual slots  {slots}\n\n"
            "This sends a full session and can replace newer PS5 progress. Continue?")


def operation_error(exc):
    import quick

    if isinstance(exc,FileNotFoundError):
        return "A required local file is missing."
    if isinstance(exc,PermissionError):
        return "A local file could not be opened. Check permissions."
    if isinstance(exc,TimeoutError):
        return "Shuttle did not respond in time."
    if isinstance(exc,SystemExit):
        return quick.action_error(exc)
    if isinstance(exc,quick.b.Blocked):
        return str(exc)
    return "Shuttle stopped before it could confirm completion."


def save_working_list(rows,*,name="",dirty=False,path=None):
    import save_archive
    import upload_list_preview as preview

    path=WORKING_LIST if path is None else path
    if not rows:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    items=[]
    for row in rows:
        location=store_file_location(row.file)
        if location.get("fileBase")!="application":
            if hashlib.sha256(preview._archive_bytes(row.file)).hexdigest()!=row.digest:
                raise preview.PreviewError(f"Draft row {row.slot:02} changed before it could be saved.")
            entry,_=save_archive.add_save(row.file,fixture_item=row.fixture_item)
            if entry.digest!=row.digest:
                raise preview.PreviewError(f"Draft row {row.slot:02} changed before it could be saved.")
            location=store_file_location(entry.file)
        items.append({**preview._list_item(row,row.file),**location})
    payload={"name":name,"dirty":dirty,"items":items}
    with NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,prefix=".builder-draft-",delete=False) as handle:
        temporary=Path(handle.name)
        try:
            json.dump(payload,handle,ensure_ascii=False)
            handle.close()
            temporary.replace(path)
        finally:
            handle.close()
            temporary.unlink(missing_ok=True)


def load_working_list(*,path=None):
    import save_archive
    import upload_list_preview as preview

    path=WORKING_LIST if path is None else path
    if not path.exists():
        return [],"",False
    payload=preview._read_list(path)
    available={}
    rows=[]
    for item in payload["items"]:
        if not isinstance(item,dict) or type(item.get("slot")) is not int or not 1<=item["slot"]<=15:
            raise preview.PreviewError("The previous working list has an invalid row.")
        name=item.get("file")
        digest=item.get("sha256")
        if not isinstance(name,str) or not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest):
            raise preview.PreviewError("The previous working list has an invalid source.")
        if digest not in available:
            try:
                file=preview.local_file(restore_file_location(item))
                if hashlib.sha256(preview._archive_bytes(file)).hexdigest()==digest:
                    available[digest]=file
            except (OSError,ValueError):
                pass
        if digest not in available:
            entry=next((entry for entry in save_archive.list_saves() if entry.digest==digest),None)
            if entry is None:
                raise preview.PreviewError(f"Previous draft row {item['slot']:02} needs its original file.")
            available[digest]=save_archive.checked_file(entry)
        rows.append(preview._recall_row(item["slot"],available[digest],digest,item))
    name=payload.get("name")
    return rows,(name if isinstance(name,str) else ""),payload.get("dirty") is True
