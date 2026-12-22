"""Installation paths for private local GUI storage."""
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


def app_root():
    if getattr(sys,"frozen",False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def batch_root():
    return app_root()/"batch15"


def private_root():
    return batch_root()/"private"


def gui_preferences_root():
    return private_root()/"preferences"


def history_data_root(configured):
    configured=Path(configured)
    if configured.is_absolute():
        return configured
    return app_root()/"shuttle"/configured


def _check_writable_directory(folder):
    folder.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(prefix=".whiteshark-write-",dir=folder) as probe:
        probe.write(b"Storage check")
        probe.flush()


def _managed_storage_problem(folder,root):
    try:
        if not folder.is_relative_to(root) or not folder.resolve().is_relative_to(root):
            return "This location is outside the app folder. Use a folder inside the current installation."
        current=root
        for component in folder.relative_to(root).parts:
            current/=component
            if current.is_symlink() or current.is_junction():
                return "This path uses a linked folder. Use a regular folder inside the app."
    except (OSError,RuntimeError):
        return "The storage path could not be verified."
    return ""


def startup_storage_issues(history=None):
    """Create missing writable storage and report problems without touching existing files."""
    private=private_root()
    root=app_root()
    folders=(root,root/"shuttle",private,gui_preferences_root(),private/"save-archive",
             private/"profile-backups",private/"saved-lists")
    if history is not None:
        folders+=(history_data_root(history)/"consoles",)
    current_set=private/"Save set"
    if current_set.exists():
        folders+=current_set,
    issues={}
    for folder in dict.fromkeys(folders):
        if any(folder.is_relative_to(failed) for failed in issues):
            continue
        problem=_managed_storage_problem(folder,root)
        if problem:
            issues[folder]=problem
            continue
        try:
            _check_writable_directory(folder)
        except (FileExistsError,NotADirectoryError):
            issues[folder]="A file occupies the folder path."
        except PermissionError:
            issues[folder]="Windows denied write access."
        except OSError:
            issues[folder]="The folder could not be created or written to."
    return tuple(issues.items())


def store_animal_workspace_pointer(work,*,pointer=None):
    root=private_root()
    pointer=root/"animals15.txt" if pointer is None else pointer
    workspace=root/"animal-workspace"
    work=Path(work)
    if work.parent!=workspace or not work.is_dir() or _managed_storage_problem(work,app_root()):
        raise ValueError("The animal workspace must be local.")
    with NamedTemporaryFile(mode="w",encoding="utf-8",dir=pointer.parent,
                            prefix=".animals15-",delete=False) as handle:
        temporary=Path(handle.name)
        try:
            handle.write(f"animal-workspace/{work.name}\n")
            handle.close()
            temporary.replace(pointer)
        finally:
            handle.close()
            temporary.unlink(missing_ok=True)


def read_animal_workspace_pointer(pointer=None):
    root=private_root()
    pointer=root/"animals15.txt" if pointer is None else pointer
    recorded=Path(pointer.read_text(encoding="utf-8-sig").strip())
    if recorded.is_absolute():
        parents=tuple(part.casefold() for part in recorded.parts[-4:-1])
        if parents!=("batch15","private","animal-workspace"):
            raise ValueError("The saved animal workspace path is invalid.")
    elif recorded.anchor or len(recorded.parts)!=2 or recorded.parts[0]!="animal-workspace":
        raise ValueError("The saved animal workspace path is invalid.")
    if not recorded.name or recorded.name in (".","..") or ":" in recorded.name:
        raise ValueError("The saved animal workspace folder name is invalid.")
    work=root/"animal-workspace"/recorded.name
    if not work.is_dir() or _managed_storage_problem(work,app_root()):
        raise FileNotFoundError("The saved animal workspace is unavailable in this installation.")
    return work


def store_file_location(file):
    resolved=Path(file).resolve()
    root=app_root()
    if resolved.is_relative_to(root):
        return {"file":resolved.relative_to(root).as_posix(),"fileBase":"application"}
    return {"file":str(resolved)}


def restore_file_location(record):
    name=record.get("file")
    if not isinstance(name,str) or not name:
        raise ValueError("Missing draft file path.")
    path=Path(name)
    if "fileBase" not in record and path.is_absolute():
        return path
    if record.get("fileBase")!="application" or path.anchor or ".." in path.parts:
        raise ValueError("Invalid draft file path.")
    root=app_root()
    resolved=(root/path).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError("The draft file is outside the application folder.")
    return resolved
