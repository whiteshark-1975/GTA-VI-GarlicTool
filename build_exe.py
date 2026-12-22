"""Build a folder with Whiteshark.exe and the bundled runtime. Users do not install Python."""
from __future__ import annotations

from tempfile import TemporaryDirectory
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO_SHUTTLE = ROOT / "shuttle"
PACKAGE = "GTA-VI-GarlicTool"
ZIP = ROOT / "release" / "GTA-VI-GarlicTool.zip"
PUBLIC_SAVE = Path("saves/999/SARC0001")

HIDDEN = [
    "batch", "connection", "handshake", "priority_status", "shuttle_control",
    "transfer_queue", "workflow", "quick", "single_upload", "slots", "matrix15",
    "garlic_status", "local_paths", "lifetime", "builder_ui_state",
    "upload_list_preview", "upload_list_transfer", "donor_generator",
    "save_archive", "save_history", "profile_backups",
    "backend", "backend.credentials", "backend.garlic_client",
    "backend.paths", "backend.config", "requests", "tkinter", "tkinter.ttk",
    "tkinter.filedialog", "tkinter.messagebox",
]


def copytree(src: Path, dest: Path, ignore=None):
    shutil.copytree(src, dest, ignore=ignore, dirs_exist_ok=False)


def ignore_runtime(directory, names):
    skipped = {"__pycache__", ".git", "private", "logs", "sessions", "save-archive",
               "saved-lists", "save set", "api_token.txt", ".env", "builder-draft.json"}
    return [n for n in names if n.casefold() in skipped or
            n.lower().endswith((".pyc", ".log", ".dpapi", ".jsav", ".sarc", ".bak")) or
            n.lower().startswith(("sarc0", "sdimg_")) or
            (Path(directory)/n).is_symlink() or (Path(directory)/n).is_junction()]


def shuttle_source() -> Path:
    if (REPO_SHUTTLE / "shuttle.py").is_file() and (REPO_SHUTTLE / "runtime" / "engine" / "app.py").is_file():
        return REPO_SHUTTLE
    raise SystemExit("Shuttle engine source was not found.")


def python_runtime() -> Path:
    candidate = REPO_SHUTTLE / "runtime" / "python"
    if (candidate / "python.exe").is_file():
        return candidate
    raise SystemExit("Bundled Shuttle Python is missing.")


def copy_public_save(output):
    source = ROOT / PUBLIC_SAVE
    if not source.is_file() or source.resolve() != source:
        raise SystemExit("Expected an ordinary file at saves/999/SARC0001.")
    target = output / PUBLIC_SAVE
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def assemble(built: Path, output: Path):
    shutil.copytree(built, output)

    copytree(ROOT / "backend", output / "backend", ignore=ignore_runtime)
    shutil.copy2(ROOT / "config.example.json", output / "config.example.json")
    shutil.copy2(ROOT / "games.json", output / "games.json")
    for name in ("LICENSE", "NOTICE", "CREDITS.md", "README.md"):
        src = ROOT / name
        if src.is_file():
            shutil.copy2(src, output / name)

    (output / "data").mkdir(exist_ok=True)
    copy_public_save(output)
    engine_src = ROOT / "save-library" / "engine"
    if not engine_src.is_dir():
        raise SystemExit("Missing save-library/engine inside the tool folder.")
    copytree(engine_src, output / "save-library" / "engine", ignore=ignore_runtime)

    source = shuttle_source()
    shuttle = output / "shuttle"
    shuttle.mkdir()
    shutil.copy2(source / "shuttle.py", shuttle / "shuttle.py")
    shutil.copy2(ROOT / "shuttle" / "engine_boot.py", shuttle / "engine_boot.py")
    shutil.copy2(ROOT / "shuttle" / "config.example.py", shuttle / "config.example.py")
    copytree(source / "runtime" / "engine", shuttle / "runtime" / "engine", ignore=ignore_runtime)
    vendor = source / "runtime" / "vendor"
    if vendor.is_dir():
        copytree(vendor, shuttle / "runtime" / "vendor", ignore=ignore_runtime)
    copytree(python_runtime(), shuttle / "runtime" / "python", ignore=ignore_runtime)
    (shuttle / "data").mkdir()
    (shuttle / "save").mkdir()
    (shuttle / "data" / "consoles").mkdir()
    for name in ("LICENSE", "NOTICE", "CREDITS.md"):
        src = ROOT / name
        if src.is_file():
            shutil.copy2(src, shuttle / "runtime" / "engine" / name)

    if not (shuttle / "runtime/python/python.exe").is_file():
        raise SystemExit("Bundled Shuttle Python is missing.")
    if not (output / "Whiteshark.exe").is_file():
        raise SystemExit("Whiteshark.exe was not built.")
    if not (output / "saves/999/SARC0001").is_file():
        raise SystemExit("The 999% save is missing from the package.")
    if not (output / "LICENSE").is_file() or not (output / "NOTICE").is_file():
        raise SystemExit("GPL license files are missing from the package.")


def zip_out(output, target):
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in output.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(output)
            parts = [part.casefold() for part in rel.parts]
            if (path.resolve() != path or "private" in parts or parts[0] == "data"
                    or parts in (["config.json"], ["shuttle", "config.py"])
                    or any(name in parts for name in ("saved-lists", "save-archive", "sessions", "save set"))
                    or any(name in parts for name in ("donors", "presets", "profile-backups"))
                    or parts[-1] in (".env", "api_token.txt", "builder-draft.json", "download-entry.txt")
                    or parts[-1].startswith((".env.", "config.json.", "config.py."))
                    or parts[-1].endswith((".dpapi", ".jsav", ".sarc", ".sfo", ".bak", ".db-wal", ".db-shm", ".db-journal"))
                    or (parts[-1].endswith(".db") and rel.as_posix() != "shuttle/runtime/vendor/poc/templates/single-save.db")
                    or (parts[-1].startswith(("sarc0", "sdimg_")) and rel != PUBLIC_SAVE)
                    or parts[:2] in (["shuttle","data"], ["shuttle","save"])
                    or (parts[0] == "saves" and rel != PUBLIC_SAVE)):
                raise SystemExit(f"Unexpected private file in package: {rel}")
            zf.write(path, PACKAGE / rel)
    with zipfile.ZipFile(target) as zf:
        if zf.testzip() is not None or (Path(PACKAGE)/PUBLIC_SAVE).as_posix() not in zf.namelist():
            raise SystemExit("Package verification failed.")


def build(stage):
    cmd = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
        "--name", "Whiteshark",
        "--distpath", str(stage / "dist"),
        "--workpath", str(stage / "work"),
        "--specpath", str(stage),
        "--paths", str(ROOT / "batch15"),
        "--paths", str(ROOT),
        "--additional-hooks-dir", str(ROOT / "build" / "hooks"),
    ]
    for name in HIDDEN:
        cmd.extend(["--hidden-import", name])
    cmd.append(str(ROOT / "batch15" / "Batch15.pyw"))
    subprocess.check_call(cmd, cwd=str(ROOT))
    output = stage / PACKAGE
    assemble(stage / "dist" / "Whiteshark", output)
    archive = stage / ZIP.name
    zip_out(output, archive)
    return archive


def main():
    # Keep all build writes away from installed copies and only replace a verified ZIP.
    ZIP.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix=".package-", dir=ZIP.parent) as tmp:
        archive = build(Path(tmp))
        archive.replace(ZIP)
    print("Zip", ZIP)


if __name__ == "__main__":
    main()
