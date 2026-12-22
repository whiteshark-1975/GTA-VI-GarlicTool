"""Filesystem helpers for atomic stage promotion."""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

_NOWIN = 0x08000000 if os.name == "nt" else 0


def _hidden() -> dict:
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    return {"startupinfo": si, "creationflags": _NOWIN}


def freeze_tree(path: Path) -> None:
    """Lock original/ and decrypted/ — Windows read-only. edit/ stays writable."""
    path = Path(path)
    if not path.exists():
        return
    for p in path.rglob("*"):
        if not p.is_file():
            continue
        try:
            os.chmod(p, stat.S_IREAD)
        except OSError:
            pass
    if os.name == "nt":
        try:
            subprocess.run(
                ["attrib", "+R", "/S", "/D", str(path / "*")],
                capture_output=True,
                timeout=30,
                **_hidden(),
            )
        except Exception:
            pass


def thaw_tree(path: Path) -> None:
    """Only for the first write of original (download) or decrypted (decrypt)."""
    path = Path(path)
    if not path.exists():
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["attrib", "-R", "/S", "/D", str(path / "*")],
                capture_output=True,
                timeout=30,
                **_hidden(),
            )
        except Exception:
            pass
    for p in path.rglob("*"):
        if not p.is_file():
            continue
        try:
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
        except OSError:
            pass


def clear_dir(path: Path, *, keep_dir: bool = True) -> None:
    path = Path(path)
    if not path.exists():
        if keep_dir:
            path.mkdir(parents=True, exist_ok=True)
        return
    for child in path.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink(missing_ok=True)
    if keep_dir:
        path.mkdir(parents=True, exist_ok=True)


def copy_tree(src: Path, dst: Path) -> None:
    src, dst = Path(src), Path(dst)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def snapshot_dir(src: Path, dst: Path) -> None:
    """Immutable snapshot copy of src into dst (replace dst)."""
    copy_tree(src, dst)


def promote_staging(staging: Path, current: Path) -> None:
    staging, current = Path(staging), Path(current)
    if not staging.exists():
        raise FileNotFoundError(staging)
    backup = current.parent / f".bak_{current.name}"
    if backup.exists():
        shutil.rmtree(backup)
    if current.exists():
        current.rename(backup)
    try:
        staging.rename(current)
        if backup.exists():
            shutil.rmtree(backup)
    except Exception:
        if not current.exists() and backup.exists():
            backup.rename(current)
        raise


def dir_has_files(path: Path) -> bool:
    path = Path(path)
    if not path.is_dir():
        return False
    return any(p.is_file() for p in path.rglob("*"))


def list_sealed_images(folder: Path) -> list[Path]:
    """Every sdimg_* from a DT pull — full save, never one piece."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    images = []
    for p in sorted(folder.iterdir()):
        if not p.is_file() or p.stat().st_size < 1024:
            continue
        if p.name.startswith("sdimg_"):
            images.append(p)
    if images:
        return images
    # inbox / legacy: large sealed blobs without sdimg_ prefix
    for p in sorted(folder.iterdir()):
        if not p.is_file():
            continue
        name = p.name.lower()
        if name.endswith(".bin") and name.startswith("sce_"):
            continue
        if name.endswith(".json") or name.endswith(".tmp"):
            continue
        if p.stat().st_size >= 4096:
            images.append(p)
    return images