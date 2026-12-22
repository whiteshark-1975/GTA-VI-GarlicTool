"""SHA-256 directory and file manifests."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def directory_manifest(root: Path) -> dict:
    """Canonical sorted file list with size + sha256; directory_hash over that JSON."""
    root = Path(root)
    entries: list[dict] = []
    if root.is_dir():
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            # skip staging leftovers
            rel = path.relative_to(root).as_posix()
            if any(part.startswith(".") for part in Path(rel).parts):
                continue
            entries.append(
                {
                    "path": rel,
                    "size": path.stat().st_size,
                    "sha256": file_sha256(path),
                }
            )
    canonical = json.dumps(entries, separators=(",", ":"), ensure_ascii=False)
    return {
        "files": entries,
        "directory_hash": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "file_count": len(entries),
    }


def hashes_equal(a: dict | None, b: dict | None) -> bool:
    if not a or not b:
        return False
    return a.get("directory_hash") == b.get("directory_hash")