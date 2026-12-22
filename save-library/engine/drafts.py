"""Unsaved edits kept across a restart (1.53.0, Discord, 6 Dec 2026: "Save edits does nothing", then the edits were gone
after closing Save Garage). The page sends each save's draft (what it wants the save to look like, before Save edits)
here a moment after each change, and asks for it again when the same save is open after a restart, an update restart
or a reload. One file a save under <DATA>/drafts/<key>.json, where the key is the save's draftKey: a hash of the slot's
file name and the bytes the draft is relative to (read_slot), so a draft only ever comes back for that very save, never
for another one or a newer download of it. Edits saved into the save are kept by the save itself; the page drops a
draft once nothing in it is left unsaved. Nothing here is a credential: a draft is the edit picks, and a key or token
name in it is left out anyway."""
import hashlib
import json
import os
import re
import time
from pathlib import Path

KEY = re.compile(r'[0-9a-f]{32}')
MAX_DRAFT = 1 << 20            # one save's draft, as JSON
MAX_FILES = 40                 # drafts kept at most (the newest)
MAX_TOTAL = 16 << 20           # bytes kept at most, all drafts together
MAX_AGE = 30 * 86400           # a draft not touched for 30 days goes
SECRETISH = re.compile(r'token|password|passwd|secret|cookie|auth|credential|apikey', re.I)


class DraftError(ValueError):
    pass


def key_for(name, data):
    """The draftKey of a save: its slot file name and the bytes its edits are made against."""
    return hashlib.sha256(name.encode('utf-8') + b'\0' + data).hexdigest()[:32]


def _clean(v, depth=0):
    """The draft as JSON data, without any key that names a credential."""
    if depth > 24:
        raise DraftError('draft too deep')
    if isinstance(v, dict):
        return {str(k): _clean(x, depth + 1) for k, x in v.items() if not SECRETISH.search(str(k))}
    if isinstance(v, list):
        return [_clean(x, depth + 1) for x in v]
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    raise DraftError('not JSON data')


class Store:
    def __init__(self, folder):
        self.dir = Path(folder)

    def _path(self, key):
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise DraftError('bad key')
        return self.dir / (key + '.json')

    def get(self, keys):
        """{key: record} for the keys that have a draft kept."""
        out = {}
        for key in keys:
            try:
                rec = json.loads(self._path(key).read_text('utf-8'))
            except (OSError, ValueError):
                continue
            if isinstance(rec, dict) and rec.get('key') == key and isinstance(rec.get('draft'), dict):
                out[key] = rec
        return out

    def put(self, key, file, draft, count=0, stunts=None, now=None):
        """Keep one save's draft (replacing the one kept for it), then prune."""
        path = self._path(key)
        if not isinstance(draft, dict):
            raise DraftError('draft must be an object')
        rec = {'v': 1, 'key': key, 'file': str(file or '')[:80], 'at': int(now if now is not None else time.time()),
               'count': int(count) if isinstance(count, int) and 0 <= count < 10 ** 7 else 0,
               'stunts': [str(s)[:80] for s in (stunts or [])[:2000]] if isinstance(stunts, list) else [],
               'draft': _clean(draft)}
        text = json.dumps(rec, ensure_ascii=False, separators=(',', ':'))
        if len(text.encode('utf-8')) > MAX_DRAFT:
            raise DraftError('draft too big')
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + '.tmp')
        tmp.write_text(text, 'utf-8')
        os.replace(tmp, path)
        self.prune(now, keep=key)
        return rec

    def drop(self, key):
        self._path(key).unlink(missing_ok=True)

    def prune(self, now=None, keep=None):
        """Old drafts go: older than MAX_AGE, then the oldest past MAX_FILES or MAX_TOTAL (never the one just kept)."""
        now = now if now is not None else time.time()
        try:
            files = [(p, p.stat()) for p in self.dir.glob('*.json')]
        except OSError:
            return
        for p in self.dir.glob('*.json.tmp'):
            try:
                if now - p.stat().st_mtime > 3600:
                    p.unlink()
            except OSError:
                pass
        alive = []
        for p, st in files:
            at = st.st_mtime
            try:
                at = json.loads(p.read_text('utf-8')).get('at', at)
            except (OSError, ValueError, AttributeError):
                pass
            if now - at > MAX_AGE and p.stem != keep:
                p.unlink(missing_ok=True)
            else:
                alive.append((at, st.st_size, p))
        alive.sort(key=lambda x: (x[2].stem == keep, x[0]), reverse=True)    # the one just kept first, then the newest
        total = 0
        for n, (_, size, p) in enumerate(alive):
            total += size
            if n and (n >= MAX_FILES or total > MAX_TOTAL):
                p.unlink(missing_ok=True)
