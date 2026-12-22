# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""A save slot's own name and note (1.58.0, GitHub #306, FloyyMP: every manual save shows the game's mission title, so
two saves of the same mission look alike). Kept only in Save Garage on this computer, in <DATA>/slot-notes.json, never
written into the save: the game's load menu keeps showing the mission name.

Which save a note belongs to (its key, a hash of the slot's identity, so the file holds no account or console ID):

- a save of a PS5 download: the PS5 (its console ID, the download's folder consoles/<hostId>/), the PS5 user whose saves
  they are (the download's lib/Saves/<user> folder) and the slot (SARC0000 to SARC0014, memory.dat for the Autosave).
  So Manual save 2 keeps its name in every later download of that account, as it keeps its place in the game's load
  menu, and the same slot of another account or another PS5 never shows it. A download whose user can't be told (two
  accounts and no download-entry.txt) keys its notes to that download alone;
- a save of the Xbox cloud transfer: the Xbox account (its xuid) and the slot;
- a file opened on its own (a decrypted file, an Xbox, VIctory or Whiplash save, a save edited on this computer): that
  kept file (its decrypted-edits/<id> folder) and the slot, so a file from somewhere else never takes a PS5 save's
  note. A save of a download opened as a file (Open a save on this computer, before a PS5 is chosen) keeps its
  download's key (slot-note.txt in its folder), so its note follows it.

Plain text only: control characters become spaces, runs of white space one space, a name is cut to NAME_MAX characters
and a note to NOTE_MAX. A name and a note both empty remove the entry."""
import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path

KEY = re.compile(r'[0-9a-f]{32}')
NAME_MAX = 40
NOTE_MAX = 200
MAX_NOTES = 1000               # entries kept at most (the newest)
FILE = 'slot-notes.json'
KEY_FILE = 'slot-note.txt'     # in a file's decrypted-edits/<id> folder: the key of the download save it came from
SCOPES = ('ps5', 'ps5-download', 'xbox', 'file')
_CONTROL = re.compile(r'[\x00-\x1f\x7f-\x9f\u2028\u2029\u200e\u200f\u202a-\u202e\u2066-\u2069]+')


class NoteError(ValueError):
    pass


def slot_name(slot):
    """SARC0001 or memory.dat from a slot's file or inner name (sdimg_SAVEDATASARC0001, sdimg_sce_sdmemory), else None."""
    s = str(slot or '')
    if s in ('sdimg_sce_sdmemory', 'memory.dat'):
        return 'memory.dat'
    m = re.fullmatch(r'(?:sdimg_SAVEDATA)?(SARC[0-9]{4})', s)
    return m.group(1) if m else None


def key_for(scope, owner, slot):
    """A note's key: scope (SCOPES), owner (the console and user, the xuid, the file's id) and the slot. None when any is
    missing or not one of these."""
    name = slot_name(slot)
    owner = str(owner or '').strip().lower()
    if scope not in SCOPES or not owner or not name:
        return None
    return hashlib.sha256(('%s|%s|%s' % (scope, owner, name)).encode('utf-8')).hexdigest()[:32]


def clean(text, limit):
    """text as one line of plain text, at most limit characters."""
    if text is None:
        return ''
    if not isinstance(text, str):
        raise NoteError('not text')
    return ' '.join(_CONTROL.sub(' ', text).split())[:limit].strip()


class Store:
    """The notes, one small JSON file: {"v": 1, "notes": {key: {"name", "note", "at"}}}. Read again only when it changed
    on disk; written whole (a temporary file, then replaced)."""

    def __init__(self, folder):
        self.path = Path(folder) / FILE
        self.lock = threading.Lock()
        self._seen = None
        self._notes = {}

    def _load(self):
        try:
            st = self.path.stat()
            seen = (st.st_mtime_ns, st.st_size)
        except OSError:
            self._seen, self._notes = None, {}
            return self._notes
        if seen != self._seen:
            notes = {}
            try:
                doc = json.loads(self.path.read_text('utf-8'))
                for k, rec in (doc.get('notes') or {}).items():
                    if KEY.fullmatch(str(k)) and isinstance(rec, dict):
                        name, note = clean(rec.get('name') if isinstance(rec.get('name'), str) else '', NAME_MAX), \
                            clean(rec.get('note') if isinstance(rec.get('note'), str) else '', NOTE_MAX)
                        if name or note:
                            at = rec.get('at')
                            notes[k] = {'name': name, 'note': note, 'at': at if isinstance(at, int) else 0}
            except (OSError, ValueError, AttributeError):
                notes = {}
            self._seen, self._notes = seen, notes
        return self._notes

    def get(self, key):
        """{'name', 'note'} kept for key, or None."""
        if not isinstance(key, str) or not KEY.fullmatch(key):
            return None
        with self.lock:
            rec = self._load().get(key)
        return {'name': rec['name'], 'note': rec['note']} if rec else None

    def all(self):
        with self.lock:
            return {k: {'name': r['name'], 'note': r['note']} for k, r in self._load().items()}

    def put(self, key, name, note, now=None):
        """Keep key's name and note (plain text, cut to their limits); both empty: remove it. Returns what is kept, or
        None when nothing is."""
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise NoteError('bad key')
        name, note = clean(name, NAME_MAX), clean(note, NOTE_MAX)
        with self.lock:
            notes = dict(self._load())
            if name or note:
                notes[key] = {'name': name, 'note': note, 'at': int(now if now is not None else time.time())}
                if len(notes) > MAX_NOTES:          # the oldest go, never the one just kept
                    for k, _ in sorted(notes.items(), key=lambda kv: (kv[0] == key, kv[1]['at']))[:len(notes) - MAX_NOTES]:
                        del notes[k]
            elif key in notes:
                del notes[key]
            else:
                return None
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + '.tmp')
            tmp.write_text(json.dumps({'v': 1, 'notes': notes}, ensure_ascii=False, separators=(',', ':')), 'utf-8')
            os.replace(tmp, self.path)
            self._seen = None
            self._load()
        return {'name': name, 'note': note} if name or note else None


def read_key_file(folder):
    """The download save's key a file opened from it keeps (KEY_FILE), or None."""
    try:
        key = (Path(folder) / KEY_FILE).read_text('ascii').strip()
    except (OSError, UnicodeError):
        return None
    return key if KEY.fullmatch(key) else None


def write_key_file(folder, key):
    if isinstance(key, str) and KEY.fullmatch(key):
        try:
            (Path(folder) / KEY_FILE).write_text(key, 'ascii')
        except OSError:                          # the note stays with the download; the file goes without it
            pass
