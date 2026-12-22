"""Local save reuse. Pin the received originals separately from the editable library."""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import winpath


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def tree_hash(folder):
    files = sorted(p for p in folder.rglob('*') if p.is_file())
    return hashlib.sha256(json.dumps([(p.relative_to(folder).as_posix(), digest(p)) for p in files]).encode()).hexdigest()


def identity(lib, entry, owner, title):
    with closing(sqlite3.connect((lib / 'Transfer-Metadata/metadata.db').resolve().as_uri() + '?mode=ro', uri=True)) as db:
        records = db.execute(
            'SELECT s.last_modified_time,s.size,s.bu_size,s.format_type,u.account_id,d.actual_size,d.transfer_size,d.path '
            'FROM users_savedata_tbl s JOIN user_info_tbl u ON u.user_id=s.user_id '
            'JOIN dir_entry_info_tbl d ON d.id=? WHERE s.user_id=? AND s.title_id=?',
            (entry, int(owner, 16), title)).fetchall()
    if len(records) == 1 and records[0][0] and records[0][0] > 0 and records[0][4] and records[0][-1].strip('/').split('/')[-1] == title:
        return list(records[0])
    return None


def remember_download(sess, entry, owner, title):
    lib = sess / 'lib'
    stamp = identity(lib, entry, owner, title)
    if stamp:
        manifest = json.loads((lib / 'Transfer-Metadata' / str(entry) / 'manifest.json').read_text('utf-8'))
        (sess / 'orig/download.json').write_text(json.dumps({'version': 2, 'stamp': stamp, 'manifest': manifest}), 'utf-8')


def invalidate_group(sessions):
    """Forget earlier whole-download matches before sending, even for incomplete sessions."""
    for marker in sessions.glob('????????-??????/orig/download.json'):
        try:
            marker.unlink()
        except OSError:
            pass


def private_dir(path):
    if not path.is_dir():
        private_dir(path.parent)
        path.mkdir(mode=0o700, exist_ok=True)
    return path


def cache_scope(console, kind, *parts):
    # Older installations may have created these cache directories with the process umask.
    # Only change our cache tree, never the console or its parent directories.
    # On Windows the folder comes back in the extended form (winpath.long_path): the files under it are 220 characters
    # into the data folder (the re-signed cache's over 330), past MAX_PATH for most user names (1.57.0).
    root = console / kind
    target = root.joinpath('v2', *parts)
    path = console
    for part in target.relative_to(console).parts:
        path = path / part
        if os.name != 'posix' or path.is_symlink() or not path.is_dir():
            break
        try:
            if (path.stat().st_mode & 0o777) != 0o700:
                path.chmod(0o700)
        except OSError:
            break
    return winpath.long_path(target)


def account_key(account):
    return hashlib.sha256(account.encode()).hexdigest()


def index_key(account, plain):
    """64-hex cache index filename so Windows stays under MAX_PATH (unlike 129-char account_key + '-' + plain)."""
    return hashlib.sha256((account_key(account) + '-' + plain).encode()).hexdigest()


def prune_cache(root):
    # Evict the oldest files first. An incomplete entry becomes a cache miss.
    root = winpath.long_path(root)
    files = sorted((p for p in root.rglob('*') if p.is_file()),
                   key=lambda p: p.stat().st_mtime)
    total = sum(p.stat().st_size for p in files)
    for p in files:
        if total <= 512 * 1024 * 1024:
            break
        total -= p.stat().st_size
        p.unlink(missing_ok=True)
    for folder in sorted((p for p in root.rglob('*') if p.is_dir()), reverse=True):
        if not any(folder.iterdir()):
            folder.rmdir()


def reuse_entry(lib, entry, path):
    lib = Path(lib)
    parts = path.strip('/').split('/')
    if len(parts) != 5 or parts[:2] != ['user','home'] or parts[3] != 'savedata_prospero':
        return False
    owner, title = parts[2], parts[-1]
    if not re.fullmatch('[0-9a-fA-F]{8}', owner) or not re.fullmatch('PPSA[0-9]{5}', title):
        return False
    try:
        stamp = identity(lib, entry, owner, title)
    except (sqlite3.Error, OSError, ValueError):
        return False
    if not stamp:
        return False
    for marker in sorted(lib.parent.parent.glob('????????-??????/orig/download.json'), reverse=True):
        try:
            if (marker.parents[1] / 'uploaded').exists():
                continue
            snapshot = json.loads(marker.read_text('utf-8'))
            if snapshot.get('version') != 2 or snapshot['stamp'] != stamp:
                continue
            manifest = snapshot['manifest']
            rows = manifest[str(entry)]['files']
            names = {row['file'] for row in rows}
            if not names or len(names) != len(rows) or names != {p.name for p in marker.parent.glob('sdimg_*')}:
                continue
            with tempfile.TemporaryDirectory(dir=lib) as tmp:
                staged = Path(tmp) / title
                staged.mkdir()
                for row in rows:
                    name = row['file']
                    if not re.fullmatch(r'sdimg_[A-Za-z0-9_]+', name) or row['path'] != path.rstrip('/') + '/' + name:
                        break
                    cached = staged / name
                    shutil.copyfile(marker.parent / name, cached)
                    if cached.stat().st_size != row['size'] or digest(cached) != row['sha256']:
                        break
                else:
                    transfer = lib / 'Transfer-Metadata' / str(entry)
                    dest = lib / 'Saves' / owner / title
                    if dest.exists():
                        return False
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    transfer.mkdir(parents=True, exist_ok=True)
                    staged.rename(dest)
                    (transfer / 'manifest.json').write_text(json.dumps(manifest), 'utf-8')
                    return marker.parents[1].name
        except (ValueError, KeyError, OSError, TypeError):
            continue
    return False


def scope(console, owner, title, name):
    if (not re.fullmatch('[0-9a-fA-F]{8}', owner) or not re.fullmatch('PPSA[0-9]{5}', title)
            or not re.fullmatch(r'sdimg_(?:SAVEDATASARC[0-9]+|sce_sdmemory)', name)):
        raise ValueError('invalid cache scope')
    return cache_scope(console, 'slot-cache', account_key(owner), title, name)


def remember_pair(cache, image, folder, account):
    # PS5 Shuttle: no slot cache — always re-Garlic
    return
    cache = winpath.long_path(cache)
    if not (folder / 'chives.dat').is_file():
        return
    encrypted = digest(image)
    plain = tree_hash(folder)
    private_dir(cache)
    dest = cache / encrypted
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        valid = (dest / 'proof').is_file() and (dest / 'image').is_file() and (
            (dest / 'proof').read_text('ascii') == plain and (dest / 'dec').is_dir() and tree_hash(dest / 'dec') == plain
            and digest(dest / 'image') == encrypted)
        if not valid:
            work = Path(temp) / 'pair'
            work.mkdir()
            shutil.copytree(folder, work / 'dec')
            if os.name == 'posix':
                for directory, _, _ in os.walk(work):
                    os.chmod(directory, 0o700)
            shutil.copyfile(image, work / 'image')
            (work / 'proof').write_text(plain, 'ascii')
            if dest.exists():
                dest.rename(Path(temp) / 'stale')
            work.rename(dest)
        link = Path(temp) / 'index'
        link.write_text(encrypted, 'ascii')
        os.replace(link, cache / index_key(account, plain))
    if cache.parent.parent.parent.name == 'v2':
        prune_cache(cache.parent.parent.parent)


def cached_dec(cache, image, dest):
    # PS5 Shuttle: never reuse cached decrypt
    return False
    cache = winpath.long_path(cache)
    key = digest(image)
    folder = cache / key / 'dec'
    if not (folder / 'chives.dat').is_file() or not (folder.parent / 'proof').is_file() or dest.exists():
        return False
    if tree_hash(folder) != (folder.parent / 'proof').read_text('ascii'):
        return False
    dest.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staged = Path(tmp) / 'dec'
        shutil.copytree(folder, staged)
        staged.rename(dest)
    return True


def cached_image(cache, folder, account):
    # PS5 Shuttle: never reuse cached seal
    return None
    cache = winpath.long_path(cache)
    if not (folder / 'chives.dat').is_file():
        return None
    plain = tree_hash(folder)
    index = None
    for name in (index_key(account, plain), account_key(account) + '-' + plain):
        cand = cache / name
        try:
            if cand.is_file():
                index = cand
                break
        except OSError:
            continue
    if index is not None:
        key = index.read_text('ascii')
        if re.fullmatch('[0-9a-f]{64}', key):
            image = cache / key / 'image'
            proof = image.parent / 'proof'
            if image.is_file() and proof.is_file() and proof.read_text('ascii') == plain and digest(image) == key:
                return winpath.usual(image)     # in its usual form when that fits: it goes to a PS5 tool
    return None
