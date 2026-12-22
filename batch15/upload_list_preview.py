"""Local draft rows for the Upload list preview."""
from collections import Counter
from contextlib import suppress
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import sys
from tempfile import NamedTemporaryFile

import slots
from local_paths import app_root, private_root


EXAMPLE=private_root()/"upload-list-preview"/"preview.json"
BASES=("Existing","Donor")
MAX_SAVE_BYTES=8*1024*1024
SAVE_SETS=private_root()
SAVED_LISTS=SAVE_SETS/"saved-lists"
PREPARED_SNAPSHOT="prepared-save-set.json"


class PreviewError(ValueError):
    pass


class _SaveSetRecoveryNeeded(PreviewError):
    pass


@dataclass(frozen=True)
class SaveDetails:
    mission: str = ""
    saved_at: str = ""


@dataclass(frozen=True)
class PreviewRow:
    slot: int
    file: Path
    basis: str
    title: str = ""
    mission: str = ""
    saved_at: str = ""
    fixture_item: dict | None = None
    digest: str = ""

    @property
    def file_label(self):
        return self.file.name

    @property
    def reference(self):
        return "Existing · Manual 14" if self.basis=="Existing" else "Donor reference"


def local_file(path):
    try:
        if path.is_file() and not path.is_symlink() and not path.is_junction():
            return path.resolve(strict=True)
    except OSError:
        pass
    raise PreviewError("Choose an available local file.")


def draft_row(slot,file,basis,title="",*,fixture_item=None):
    if type(slot) is not int or not 1<=slot<=15:
        raise PreviewError("Choose a manual slot from 1 to 15.")
    if basis not in BASES:
        raise PreviewError("Choose Existing or Donor for the reference.")
    if file is None:
        raise PreviewError("Browse for a local file first.")
    if not isinstance(title,str):
        raise PreviewError("The preview title must be text.")
    path=local_file(file)
    digest=hashlib.sha256(_archive_bytes(path)).hexdigest()
    details=save_details(path,fixture_item=fixture_item)
    if hashlib.sha256(_archive_bytes(path)).hexdigest()!=digest:
        raise PreviewError("The save changed while it was being read. Select it again.")
    return PreviewRow(slot,path,basis," ".join(title.split()),details.mission,details.saved_at,fixture_item,digest)


def _clean_mission(value):
    return " ".join(value.split()) if isinstance(value,str) and "\x00" not in value else ""


@lru_cache(maxsize=1)
def _mission_engine():
    engine=(app_root()/"save-library"/"engine").resolve()
    if not engine.is_dir():
        raise ImportError("Bundled mission catalog unavailable")
    sys.path.insert(0,str(engine))
    try:
        import featurelib
        import tasks
        import collectibles2
        import savetimes

        if not all(Path(module.__file__).resolve().is_relative_to(engine)
                   for module in (featurelib,tasks,collectibles2,savetimes)):
            raise ImportError("Unexpected mission parser location")
        return featurelib,tasks._titles(),collectibles2._save_time,savetimes
    finally:
        sys.path.remove(str(engine))


def _standalone_details(raw):
    try:
        lib,titles,save_time,times=_mission_engine()
        save=lib.Save(raw)
    except (Exception,SystemExit):
        return SaveDetails()
    try:
        stats=lib.Stats(save.text(lib.STATS))
        value=stats.row(lib.h("lastmissionname"),0,lib.h(lib.STORY))["value"]
        mission=_clean_mission(titles.get(value & 0xFFFFFFFF)) if type(value) is int else ""
    except (Exception,SystemExit):
        mission=""
    try:
        saved_at=times.iso(save_time(save)) or ""
    except (Exception,SystemExit):
        saved_at=""
    return SaveDetails(mission,saved_at)


def _adjacent_details(file):
    folder=file.parent/"sce_sys"
    sfo=folder/"param.sfo"
    try:
        if folder.is_symlink() or folder.is_junction() or sfo.is_symlink() or sfo.is_junction():
            return SaveDetails()
        if not sfo.is_file() or not 0<sfo.stat().st_size<=MAX_SAVE_BYTES:
            return SaveDetails()
    except (OSError,ValueError):
        return SaveDetails()
    try:
        mission=_clean_mission(slots.read_subtitle(sfo))
    except (OSError,ValueError):
        mission=""
    try:
        from batch import sfo_value
        *_,times=_mission_engine()
        saved_at=times.from_params(sfo_value(sfo.read_bytes(),"PARAMS")) or ""
    except (Exception,SystemExit):
        saved_at=""
    return SaveDetails(mission,saved_at)


def _fixture_details(raw,item):
    if not isinstance(item,dict):
        return SaveDetails()
    digest=item.get("sha256")
    if (not isinstance(digest,str) or not re.fullmatch(r"[a-fA-F0-9]{64}",digest)
            or hashlib.sha256(raw).hexdigest()!=digest.lower()):
        return SaveDetails()
    try:
        *_,times=_mission_engine()
        saved_at=times.checked(item.get("savedAt")) or ""
    except (Exception,SystemExit):
        saved_at=""
    return SaveDetails(_clean_mission(item.get("mission")),saved_at)


def save_details(file,*,fixture_item=None):
    """Read the mission and save time from verified local save metadata."""
    try:
        if not 4<=file.stat().st_size<=MAX_SAVE_BYTES:
            return SaveDetails()
        with file.open("rb") as stream:
            raw=stream.read(MAX_SAVE_BYTES+1)
    except OSError:
        return SaveDetails()
    if len(raw)>MAX_SAVE_BYTES or not raw.startswith(b"JSAV"):
        return SaveDetails()
    standalone=_standalone_details(raw)
    adjacent=_adjacent_details(file)
    fixture=_fixture_details(raw,fixture_item)
    return SaveDetails(standalone.mission or adjacent.mission or fixture.mission,
                       adjacent.saved_at or fixture.saved_at or standalone.saved_at)


def mission_for_file(file,*,fixture_item=None):
    return save_details(file,fixture_item=fixture_item).mission


def fixture_file(folder,value):
    if not isinstance(value,str) or not value.strip():
        raise PreviewError("The example needs a relative file path.")
    relative=PureWindowsPath(value)
    if (relative.drive or relative.root or not relative.parts or
            any(part==".." or ":" in part for part in relative.parts)):
        raise PreviewError("Example paths must stay inside the example folder.")
    path=folder
    for part in relative.parts:
        path=path/part
        if path.is_symlink() or path.is_junction():
            raise PreviewError("Linked example files are unavailable.")
    resolved=local_file(path)
    if not resolved.is_relative_to(folder):
        raise PreviewError("Example paths must stay inside the example folder.")
    return resolved


def load_example(path=None):
    path=EXAMPLE if path is None else path
    try:
        payload=json.loads(local_file(path).read_text(encoding="utf-8-sig"))
    except PreviewError:
        if not path.exists():
            raise PreviewError("No local example found. You can add preview rows from Browse.") from None
        raise
    except (OSError,ValueError,TypeError):
        raise PreviewError("The local example could not be read.") from None
    if not isinstance(payload,dict) or not isinstance(payload.get("items"),list):
        raise PreviewError("The local example does not contain a preview list.")
    owner=payload.get("owner","")
    donor=payload.get("donor","")
    if not isinstance(owner,str) or not isinstance(donor,str):
        raise PreviewError("The local example has invalid reference labels.")
    rows=[]
    folder=path.parent.resolve()
    for index,item in enumerate(payload["items"],1):
        try:
            if not isinstance(item,dict):
                raise PreviewError("Expected a preview item.")
            rows.append(draft_row(item.get("slot"),fixture_file(folder,item.get("file")),
                                  item.get("basis"),item.get("title",""),fixture_item=item))
        except PreviewError as exc:
            raise PreviewError(f"Example row {index}. {exc}") from None
    return " ".join(owner.split())," ".join(donor.split()),rows


def ordered_rows(rows):
    """Keep row IDs stable for edits and show slot conflicts together."""
    counts=Counter(row.slot for row in rows)
    files=Counter(os.path.normcase(str(row.file)) for row in rows)
    result=[]
    for index,row in sorted(enumerate(rows),key=lambda entry:entry[1].slot):
        duplicate=counts[row.slot]>1
        repeated=files[os.path.normcase(str(row.file))]>1
        condition=("Duplicate slot" if duplicate else "File reused" if repeated else "Preview only")
        result.append((index,row,condition))
    return result


def _archive_bytes(file):
    with local_file(file).open("rb") as stream:
        raw=stream.read(MAX_SAVE_BYTES+1)
    if not raw.startswith(b"JSAV") or len(raw)>MAX_SAVE_BYTES:
        raise PreviewError("Choose an opened local JSAV save.")
    return raw


def _list_item(row,file):
    return {"slot":row.slot,"file":str(file),"basis":row.basis,"label":row.title,
            "mission":row.mission,"savedAt":row.saved_at,"sha256":row.digest}


def _read_list(path):
    payload=json.loads(local_file(path).read_text(encoding="utf-8"))
    if not isinstance(payload,dict) or not isinstance(payload.get("items"),list):
        raise PreviewError("This local save list is unreadable.")
    return payload


def _list_path(root,name):
    return root/(hashlib.sha256(name.casefold().encode("utf-8")).hexdigest()+".json")


def saved_list_names(root=None):
    root=SAVED_LISTS if root is None else root
    names=[]
    for path in root.glob("*.json"):
        try:
            name=_read_list(path).get("name")
        except (OSError,ValueError):
            continue
        if isinstance(name,str) and name and _list_path(root,name)==path:
            names.append(name)
    return sorted(names,key=str.casefold)


def save_named_list(name,rows,*,root=None,replace=False):
    import save_archive

    root=SAVED_LISTS if root is None else root
    name=" ".join(name.split())
    if not name or len(name)>80:
        raise PreviewError("Enter a list name of 1 to 80 characters.")
    rows=tuple(rows)
    if not 1<=len(rows)<=15:
        raise PreviewError("A list needs 1 to 15 rows.")
    root.mkdir(parents=True,exist_ok=True)
    target=_list_path(root,name)
    if target.exists() and not replace:
        raise FileExistsError(name)
    items=[]
    for row in rows:
        if hashlib.sha256(_archive_bytes(row.file)).hexdigest()!=row.digest:
            raise PreviewError(f"Row {row.slot:02} changed. Add its file again before saving.")
        details={"mission":row.mission,"savedAt":row.saved_at,"sha256":row.digest}
        entry,_=save_archive.add_save(row.file,fixture_item=details,root=root/"files")
        if entry.digest!=row.digest:
            raise PreviewError(f"Row {row.slot:02} changed. Add its file again before saving.")
        items.append(_list_item(row,entry.file.relative_to(root.resolve()).as_posix()))
    with NamedTemporaryFile(mode="w",encoding="utf-8",dir=root,prefix=".list-",delete=False) as writer:
        stage=Path(writer.name)
        try:
            json.dump({"name":name,"items":items},writer,ensure_ascii=False,indent=2)
            writer.close()
            if replace:
                stage.replace(target)
            else:
                _move_archive_child(stage,target)
        finally:
            writer.close()
            stage.unlink(missing_ok=True)
    return target


def load_named_list(name,*,root=None):
    import save_archive

    root=SAVED_LISTS if root is None else root
    payload=_read_list(_list_path(root,name))
    pool={entry.digest:entry for entry in save_archive.list_saves(root/"files")}
    library={entry.digest:entry for entry in save_archive.list_saves()}
    rows=[]
    unavailable=[]
    for item in payload["items"]:
        if not isinstance(item,dict) or type(item.get("slot")) is not int or not 1<=item["slot"]<=15:
            raise PreviewError("This local save list has an invalid row.")
        digest=item.get("sha256")
        if not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest):
            raise PreviewError("This local save list has an invalid file ID.")
        for entry in (pool.get(digest),library.get(digest)):
            if entry is not None:
                try:
                    file=save_archive.checked_file(entry)
                except (OSError,PreviewError):
                    continue
                rows.append(_recall_row(item["slot"],file,digest,item))
                break
        else:
            unavailable.append(f"{item['slot']:02}")
    if unavailable:
        raise PreviewError(f"Unavailable saves in rows {', '.join(unavailable)}. The current list was kept.")
    if not rows:
        raise PreviewError("This local save list is empty.")
    return rows


def _recall_row(slot,file,digest,item):
    mission=_clean_mission(item.get("mission"))
    saved_at=item.get("savedAt")
    saved_at=saved_at if isinstance(saved_at,str) else ""
    basis=item.get("basis")
    basis=basis if basis in BASES else "Donor"
    label=_clean_mission(item.get("label"))
    return PreviewRow(slot,file,basis,label,mission,saved_at,
                      {"mission":mission,"savedAt":saved_at,"sha256":digest},digest)


def load_prepared_save_set(*,root=None):
    import save_archive

    root=SAVE_SETS if root is None else root
    final=root/"Save set"
    if not final.is_dir() or final.is_symlink() or final.is_junction():
        raise PreviewError("There is no current prepared save set.")
    try:
        snapshot={(item["slot"],item["sha256"]):item for item in
                  _read_list(root/PREPARED_SNAPSHOT)["items"] if isinstance(item,dict)}
    except (OSError,ValueError,TypeError,KeyError):
        snapshot={}
    library={entry.digest:entry for entry in save_archive.list_saves()}
    rows=[]
    for path in sorted(final.iterdir()):
        if not re.fullmatch(r"0[1-9]|1[0-5]",path.name):
            continue
        if not _is_archive_row(path):
            raise PreviewError(f"Could not read the file in prepared folder {path.name}.")
        file=local_file(next(path.iterdir()))
        slot=int(path.name)
        digest=hashlib.sha256(_archive_bytes(file)).hexdigest()
        item=snapshot.get((slot,digest))
        if item is None:
            known=library.get(digest)
            if known is not None:
                item={**known.fixture_item,"label":known.label}
            else:
                rows.append(draft_row(slot,file,"Donor"))
                continue
        rows.append(_recall_row(slot,file,digest,item))
    if not rows:
        raise PreviewError("There are no readable rows in the current prepared save set.")
    return rows


def _move_archive_child(child, target):
    if target.exists() or target.is_symlink() or target.is_junction():
        raise FileExistsError(target)
    child.rename(target)


def _is_archive_row(path):
    if not re.fullmatch(r"0[1-9]|1[0-5]",path.name):
        return False
    if not path.is_dir() or path.is_symlink() or path.is_junction():
        return False
    items=list(path.iterdir())
    if len(items)!=1:
        return False
    try:
        with local_file(items[0]).open("rb") as stream:
            return stream.read(4)==b"JSAV"
    except PreviewError:
        return False


def _publish_save_set(staging, final):
    moved=[]
    created_final=False
    try:
        if final.is_symlink() or final.is_junction() or (final.exists() and not final.is_dir()):
            raise PreviewError("Save set must be a local folder.")
        if not final.exists():
            final.mkdir()
            created_final=True
        existing=list(final.iterdir())
        prior_items=sorted(item for item in existing if _is_archive_row(item))
        new_items=sorted(staging.iterdir())
        occupied={item.name for item in existing if item not in prior_items}
        for item in new_items:
            if item.name in occupied:
                raise PreviewError(f"Folder {item.name} contains other files. Move it out of Save set and retry.")
        previous=staging.parent/"rollback"
        previous.mkdir()
        for item in prior_items:
            target=previous/item.name
            _move_archive_child(item,target)
            moved.append((item,target))
        for item in new_items:
            target=final/item.name
            _move_archive_child(item,target)
            moved.append((item,target))
        snapshot=staging.parent/PREPARED_SNAPSHOT
        current=final.parent/PREPARED_SNAPSHOT
        if current.exists() or current.is_symlink() or current.is_junction():
            saved=previous/PREPARED_SNAPSHOT
            _move_archive_child(current,saved)
            moved.append((current,saved))
        _move_archive_child(snapshot,current)
        moved.append((snapshot,current))
    except OSError as exc:
        rollback_failed=False
        for original,target in reversed(moved):
            try:
                _move_archive_child(target,original)
            except OSError:
                rollback_failed=True
        if rollback_failed:
            raise _SaveSetRecoveryNeeded(
                "Could not restore the folder automatically. Check Save set and .save-set-build."
            ) from exc
        with suppress(OSError):
            if created_final:
                final.rmdir()
        raise PreviewError(
            "Could not update Save set. Close any open save files or folders and retry."
        ) from exc


def prepare_save_set(rows, *, root=None, progress=None):
    ordered=ordered_rows(rows)
    if not ordered:
        raise PreviewError("Add at least one save to the list.")
    seen=set()
    for _,row,condition in ordered:
        if condition=="Duplicate slot":
            raise PreviewError(f"Number {row.slot:02} is used more than once.")
        if not row.digest:
            raise PreviewError(f"Select the file for row {row.slot:02} again.")
        if row.digest in seen:
            raise PreviewError(f"Row {row.slot:02} repeats an identical save.")
        seen.add(row.digest)

    root=SAVE_SETS if root is None else root
    try:
        root.mkdir(parents=True,exist_ok=True)
        root=root.resolve(strict=True)
    except OSError as exc:
        raise PreviewError("Cannot open the local save-set folder. Check its permissions.") from exc
    final=root/"Save set"
    working=root/".save-set-build"
    try:
        working.mkdir()
    except FileExistsError as exc:
        raise PreviewError("A build is already in progress. If it stopped, check .save-set-build.") from exc
    except OSError as exc:
        raise PreviewError("Cannot write to the local save-set folder. Check its permissions.") from exc
    preserve_working=False
    try:
        staging=working/"new"
        staging.mkdir()
        items=[]
        for index,row,_ in ordered:
            try:
                raw=_archive_bytes(row.file)
                if hashlib.sha256(raw).hexdigest()!=row.digest:
                    raise PreviewError("The source changed. Select the file again.")
                part=staging/f"{row.slot:02}"
                part.mkdir()
                copied=part/row.file.name
                with copied.open("xb") as stream:
                    stream.write(raw)
                with copied.open("rb") as stream:
                    if hashlib.file_digest(stream,"sha256").hexdigest()!=row.digest:
                        raise PreviewError("The copied bytes could not be verified.")
                items.append(_list_item(row,(Path(part.name)/copied.name).as_posix()))
            except (OSError,PreviewError) as exc:
                raise PreviewError(f"Row {row.slot:02} · {exc}") from exc
            if progress is not None:
                progress(index)
        (working/PREPARED_SNAPSHOT).write_text(json.dumps({"items":items},ensure_ascii=False),encoding="utf-8")
        _publish_save_set(staging,final)
    except _SaveSetRecoveryNeeded:
        preserve_working=True
        raise
    finally:
        if not preserve_working and working.resolve().parent==root and not working.is_symlink() and not working.is_junction():
            shutil.rmtree(working)
    return final
