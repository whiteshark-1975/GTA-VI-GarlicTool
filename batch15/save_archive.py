"""Private library of copies of already opened local saves."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile, TemporaryDirectory

from local_paths import private_root
import upload_list_preview as preview


ROOT = private_root() / "save-archive"
_DIGEST = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Entry:
    digest: str
    file: Path
    mission: str
    saved_at: str
    owner: str
    slot: str
    session: str
    label: str = ""
    source: str = ""
    favorite: bool = False

    @property
    def source_name(self):
        return self.source or ("My saves" if self.session else "Local")

    @property
    def fixture_item(self):
        return {"sha256": self.digest, "mission": self.mission, "savedAt": self.saved_at}


def _read_entry(folder):
    if not _DIGEST.fullmatch(folder.name) or folder.is_symlink() or folder.is_junction():
        return None
    try:
        metadata = preview.local_file(folder / "entry.json")
        payload = json.loads(metadata.read_text(encoding="utf-8"))
        name, mission, saved_at, owner, slot, session = (
            payload[key] for key in ("file", "mission", "savedAt", "owner", "slot", "session")
        )
        if not all(isinstance(value, str) for value in (name, mission, saved_at, owner, slot, session)):
            return None
        if not name or Path(name).name != name or ":" in name or name in (".", "..", "entry.json"):
            return None
        file = preview.local_file(folder / name)
        if file.parent != folder.resolve():
            return None
        label = payload.get("label", "")
        source = payload.get("source", "")
        favorite = payload.get("favorite") is True
        return Entry(folder.name, file, mission, saved_at, owner, slot, session,
                     label if isinstance(label, str) else "",
                     source if isinstance(source, str) else "", favorite)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def list_saves(root=None):
    root = ROOT if root is None else root
    if not root.exists():
        return []
    entries = [entry for folder in root.iterdir() if (entry := _read_entry(folder)) is not None]

    def order(entry):
        try:
            return datetime.fromisoformat(entry.saved_at).timestamp()
        except (ValueError, OSError, OverflowError):
            return float("-inf")

    return sorted(entries, key=order, reverse=True)


def search_saves(entries, query, *, source=None, favorites_only=False):
    words = query.casefold().split()
    for entry in entries:
        if (source is not None and entry.source_name != source) or (favorites_only and not entry.favorite):
            continue
        fields = " ".join((entry.mission, entry.saved_at, entry.owner, entry.slot,
                           entry.session, entry.file.name, entry.label, entry.source_name)).casefold()
        if all(word in fields for word in words):
            yield entry


def update_preferences(entry, *, label=None, favorite=None):
    folder = entry.file.parent
    current = _read_entry(folder)
    if current is None or current.digest != entry.digest or current.file != entry.file:
        raise preview.PreviewError("This library entry is unavailable.")
    metadata = folder / "entry.json"
    payload = json.loads(metadata.read_text(encoding="utf-8"))
    if label is not None:
        payload["label"] = " ".join(label.split())
    if favorite is not None:
        payload["favorite"] = favorite
    with NamedTemporaryFile(mode="w", encoding="utf-8", prefix=".entry-", dir=folder, delete=False) as writer:
        temporary = Path(writer.name)
        try:
            json.dump(payload, writer, ensure_ascii=False)
            writer.close()
            temporary.replace(metadata)
        finally:
            writer.close()
            temporary.unlink(missing_ok=True)
    return _read_entry(folder)


def _save_bytes(file):
    if not 4 <= file.stat().st_size <= preview.MAX_SAVE_BYTES:
        raise preview.PreviewError("Choose an opened local JSAV save.")
    with file.open("rb") as stream:
        raw = stream.read(preview.MAX_SAVE_BYTES + 1)
    if not raw.startswith(b"JSAV") or len(raw) > preview.MAX_SAVE_BYTES:
        raise preview.PreviewError("Choose an opened local JSAV save.")
    return raw


def checked_file(entry):
    file = preview.local_file(entry.file)
    if hashlib.sha256(_save_bytes(file)).hexdigest() != entry.digest:
        raise preview.PreviewError("This library copy has changed. Choose another save.")
    return file


def add_save(file, *, owner="", slot="", session="", fixture_item=None, root=None):
    root = ROOT if root is None else root
    file = preview.local_file(file)
    raw = _save_bytes(file)
    digest = hashlib.sha256(raw).hexdigest()
    folder = root / digest
    existing = _read_entry(folder)
    if existing is not None:
        checked_file(existing)
        return existing, False
    details = preview.save_details(file, fixture_item=fixture_item)
    if hashlib.sha256(_save_bytes(file)).hexdigest() != digest:
        raise preview.PreviewError("The source changed while it was being copied. Try again.")
    root.mkdir(parents=True, exist_ok=True)
    name = file.name if file.name.lower() != "entry.json" else "Save.jsav"
    payload = {"file": name, "mission": details.mission, "savedAt": details.saved_at,
               "owner": owner, "slot": slot, "session": session}
    with TemporaryDirectory(prefix=".staging-", dir=root) as temporary:
        staging = Path(temporary) / digest
        staging.mkdir()
        (staging / name).write_bytes(raw)
        (staging / "entry.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        try:
            staging.rename(folder)
        except OSError:
            existing = _read_entry(folder)
            if existing is None:
                raise
            checked_file(existing)
            return existing, False
    return Entry(digest, (folder / name).resolve(), details.mission, details.saved_at,
                 owner, slot, session), True
