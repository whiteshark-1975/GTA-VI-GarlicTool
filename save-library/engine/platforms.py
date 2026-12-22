# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
#
# Parts of this file are adapted from ViceHex by spk-c (https://github.com/spk-c/ViceHex, engine/victory_save.py at
# commit deb0b26, GPL-3.0; ViceHex is a modified version of Save Garage): the checks on every entry of a profile zip
# (names that could leave the folder, device names, duplicates, encrypted or unknown packing, a file where a folder
# is), skipping the game settings containers and what a title-folder backup holds besides saves and storage, and
# replacing one story slot with every other entry kept and checked again. ViceHex's notice for that file reads:
# "Layout reference: Noamb15/gta6-ps5-to-victory (MIT), src/victory.rs, and VIctory xgamesave manifest format. No game
# files or codec are bundled." The slot files ("1", the Save Game Header, and "manifest") follow gta6-ps5-to-victory
# by Noamb15 (MIT, see xboxsave.py), and the folders and the import zip follow how VIctory (Marvisak/VIctory) and
# VIctory-NVIDIA (trustno1-coder/VIctory-NVIDIA), both GPL-3.0, keep and share saves, read as documentation only. The
# rest is Save Garage's own. See CREDITS.md.
"""Saves from other platforms: Xbox Series, VIctory and Whiplash. EXPERIMENTAL: NOT TESTED ON THOSE PLATFORMS YET.

All of them keep GTA VI's own story saves in the Xbox format: the ASAV container of xboxsave.py, version 2. This module
finds the saves in whatever a player has (one file, a slot folder, a profile zip, a backup), names the platform it
comes from, and writes an edited save back the way that platform takes it. Nothing here writes to a game's own folders:
every result is a new file the player puts in place.

VIctory and Whiplash are PC ports of the Xbox Series build. Both keep a title's saves as VIctory's XGameSave does:

  <data>/7952987A/saves/0009000000000001/00000000-0000-0000-0000-00007952987a/<container>~<hash>/v<N>/<blobs>
  <data>/7952987A/storage/...                     the title's persistent local storage

  <data>      VIctory: %LOCALAPPDATA%\\victory\\data (VICTORY_DATA_DIR or VICTORY_HOME move it); a Whiplash build
              keeps the same layout under its own data folder
  <container> SARC0000 ... SARC0014 the manual saves, SARC0015 the Autosave, Player the profile,
              SettingsProfileSettings the game's settings
  <hash>      the 64-bit FNV-1a of the container's exact name, 16 lower-case hex digits
  v<N>        a version: the highest one whose manifest reads is the container (the runtime removes the older ones)
  <blobs>     blob i is the file "i": for a story save "0" is the Save Game Data (the ASAV container, version 2) and
              "1" the Save Game Header (296 bytes made from it); "manifest" holds u32-length-prefixed strings: the
              container's name, its display name, then the blob names

VIctory's F1 menu (EXPORT SAVE / IMPORT SAVE) shares a save as a zip of saves/ and storage/ (without the settings
containers) in the Saves folder beside game_scarlett_master.exe. An import is put in place at the next start: the save
there is zipped first ("backup before import ..."), then saves/ is replaced whole (storage/ too when the zip has it;
the player's settings are kept). So an import zip must hold every save the player keeps: victory_import() writes the
player's profile zip back with only the chosen slot changed.

Whiplash builds are private and have no published import procedure. Save Garage gives a Whiplash save back in the form
it came: a title-folder backup (7952987A/...) as the same backup with one slot changed, to put in place of the old
folder with the game closed; a slot on its own as its slot folder, with a newer version, to put in place of the slot's
folder. A Whiplash build with VIctory's F1 > IMPORT SAVE takes the VIctory zip too.

An Xbox Series console keeps each slot as a connected-storage container named after it with the same two blobs. There
is no known way to copy a save to or from a retail console, so Xbox output is the two blobs in a zip, for when there is.
"""
import hashlib
import io
import json
import re
import stat
import struct
import time
import uuid
import zipfile
import zlib
from collections import OrderedDict

import encsave
import xboxsave as X

TITLE_ID = '7952987A'
USER = '0009000000000001'                          # the one player of VIctory's XGameSave (its XUID, as 16 hex digits)
SCID = '00000000-0000-0000-0000-00007952987a'      # GTA VI's service configuration
SAVES = 'saves/%s/%s/' % (USER, SCID)              # where the containers are, from the title folder
PARTS = ('saves', 'storage')
SETTINGS = 'SettingsProfileSettings'
STORY_RE = re.compile(r'SARC[0-9]{4}')
CONTAINER_RE = re.compile(r'(.+)~([0-9a-f]{16})')
VERSION_RE = re.compile(r'v([1-9][0-9]{0,15})')
PLATFORMS = ('ps5', 'xbox', 'victory', 'whiplash')
XBOX_FORMAT = ('victory', 'whiplash', 'xbox')      # the platforms that keep the Xbox format
PCPORT = 'pcport'                                  # a neutral PC port of the Xbox Series build: it keeps the same leaked
#     Xbox build's save, the ASAV container (version 2) in a VIctory-layout title folder (<data>/7952987A/saves/... and
#     storage/...), plain on disk. Save Garage opens and writes it the same way as the Xbox-format platforms above, so
#     'pcport' is offered as a source a player may say an Xbox-format save is from, and as an export target (a title
#     folder with one slot changed, or one slot's folder). It is never a platform inspect() picks on its own.
MAX_UPLOAD = 64 * 1024 * 1024                      # one upload: a file, or a zip of a profile or backup
MAX_UNPACKED = 96 * 1024 * 1024                    # what the entries of a zip that are read may unpack to, together
MAX_ENTRIES = 4096
MERGE_VERSION = 1000                               # a slot folder's version when the player's own isn't known
README = 'README - Save Garage.txt'
DEVICE_RE = re.compile(r'(?i)(CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³])')
# what a Mac's Archive Utility or Finder puts in a zip besides the files (1.57.0): the __MACOSX/ folder of AppleDouble
# "._name" files, and .DS_Store. They are left out of every zip, so they can't look like a second copy of a save.
MAC_JUNK = '__macosx'


class PlatformError(X.XboxSaveError):
    """code: for the page to translate (docs/API.md); detail: more, in English."""


# ---------------------------------------------------------------- VIctory's container folders and manifests
def fnv1a64(name):
    h = 0xcbf29ce484222325
    for b in name.encode('utf-8'):
        h = ((h ^ b) * 0x100000001b3) & 0xffffffffffffffff
    return h


def file_name(name):
    """A container's name as a folder name, as XGameSave makes it: letters, digits, - and _ stay, every other byte
    becomes %XX, cut to 100 characters."""
    return ''.join(chr(b) if chr(b).isascii() and (chr(b).isalnum() or chr(b) in '-_') else '%%%02X' % b
                   for b in name.encode('utf-8'))[:100]


def container_folder(name):
    """SARC0003 -> SARC0003~<FNV-1a 64 of the name>."""
    return '%s~%016x' % (file_name(name), fnv1a64(name))


def manifest(name, display, blobs):
    return b''.join(struct.pack('<I', len(s.encode('utf-8'))) + s.encode('utf-8') for s in [name, display] + list(blobs))


def parse_manifest(b):
    """[name, display, blob names...], or None when it doesn't read."""
    out, at = [], 0
    try:
        while at < len(b):
            n = struct.unpack_from('<I', b, at)[0]
            at += 4
            if n > 4096 or at + n > len(b):
                return None
            out.append(b[at:at + n].decode('utf-8'))
            at += n
    except (struct.error, UnicodeDecodeError):
        return None
    return out if len(out) >= 2 else None


def slot_files(asav):
    """The three files of a story save's version folder, from its Save Game Data (an Xbox container, version 2)."""
    h = X.parse_header(asav)
    X.check_story_header(h, len(asav))
    if h.version != X.XBOX or len(asav) != h.end:
        raise PlatformError('platform_not_xbox', 'a slot folder holds an Xbox container that ends where its header says')
    return {'0': bytes(asav), '1': X.save_game_header(asav), 'manifest': manifest(h.slot, h.slot, [X.BLOB_DATA, X.BLOB_HEADER])}


def read_version(files, folder_name=None):
    """A story slot from the files of one version folder ({'0': ..., '1': ..., 'manifest': ...}): (asav, header) once the
    manifest names it, its Save Game Header matches the data and the folder is the one its name gives."""
    names = parse_manifest(files.get('manifest') or b'')
    if not names:
        raise PlatformError('platform_bad_manifest', 'the manifest does not read')
    blobs = names[2:]
    if X.BLOB_DATA not in blobs:
        raise PlatformError('platform_bad_manifest', 'no Save Game Data blob')
    data = files.get(str(blobs.index(X.BLOB_DATA)))
    if data is None:
        raise PlatformError('platform_missing_blob', 'the Save Game Data file is missing')
    h = X.parse_header(data)
    X.check_story_header(h, len(data))
    if h.slot != names[0]:
        raise PlatformError('platform_slot_mismatch', 'the manifest names %r, the save %r' % (names[0], h.slot))
    if folder_name is not None and folder_name != container_folder(h.slot):
        raise PlatformError('platform_slot_mismatch', 'the folder %r is not the one of %s' % (folder_name, h.slot))
    if X.BLOB_HEADER in blobs:
        sgh = files.get(str(blobs.index(X.BLOB_HEADER)))
        if h.version == X.XBOX and len(data) == h.end and sgh != X.save_game_header(data):
            raise PlatformError('platform_header_mismatch', 'the Save Game Header does not go with the Save Game Data')
    return data, h


# ---------------------------------------------------------------- zips, read with care
def _bad_part(part):
    return (not part or part in ('.', '..') or part.endswith((' ', '.')) or DEVICE_RE.fullmatch(part.split('.')[0])
            or any(ord(c) < 32 or c in '\\:<>"|?*' for c in part))


def _bad_unicode_path(info):
    """Check Unicode Path names before zipfile can replace backslashes or cut them at a NUL."""
    extra = info.extra
    while len(extra) >= 4:
        tag, size = struct.unpack_from('<HH', extra)
        field, extra = extra[4:4 + size], extra[4 + size:]
        if tag == 0x7075 and len(field) > 5 and field[0] == 1:
            name = field[5:]
            if b'\\' in name or b'\0' in name:
                encoding = 'utf-8' if info.flag_bits & 0x800 else 'cp437'
                crc, = struct.unpack_from('<I', field, 1)
                if crc == zlib.crc32(info.orig_filename.encode(encoding)):
                    return True
    return False


def _mac_junk(parts):
    return any(p.lower() == MAC_JUNK for p in parts) or parts[-1].startswith('._') or parts[-1] == '.DS_Store'


def zip_members(data):
    """The members of a zip, checked: no name that could leave the folder or that Windows can't hold, no link, no
    encryption, stored or deflated only, at most MAX_ENTRIES, no name twice (in any case) and no file where a folder
    is. Returns (ZipFile, [(parts, ZipInfo)]); nothing is unpacked yet. 1.57.0: a backslash in a name is a folder
    separator, as zips made on Windows write them (until then such a zip was refused), and a Mac's __MACOSX/, ._ files
    and .DS_Store are left out."""
    if not 0 < len(data) <= MAX_UPLOAD:
        raise PlatformError('platform_too_big', '%d bytes' % len(data))
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        infos = z.infolist()
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, ValueError, EOFError) as e:
        # a zip that starts as one but has no end (its list of files comes last): a download that didn't finish
        if data[:4] == b'PK\x03\x04' and data.rfind(b'PK\x05\x06') < 0:
            raise PlatformError('file_partial', 'a zip cut short: %s' % str(e)[:100])
        raise PlatformError('platform_bad_zip', str(e)[:120])
    if len(infos) > MAX_ENTRIES:
        raise PlatformError('platform_bad_zip', '%d entries' % len(infos))
    out, seen, files = [], set(), set()
    for info in infos:
        if '\0' in info.orig_filename:
            raise PlatformError('platform_bad_zip', 'an entry Save Garage does not open: %r' % info.filename[:120])
        # Windows tools (an old Compress-Archive, some zip programs) write folder\file; zipfile turns that into folder/file
        # on Windows only, so it is done here for every system (is_dir() then sees a folder's trailing separator too)
        info.filename = name = info.filename.replace('\\', '/')
        parts = name.rstrip('/').split('/')
        if _mac_junk(parts):
            continue
        if (_bad_unicode_path(info)
                or name.startswith('/') or any(_bad_part(p) for p in parts)
                or stat.S_ISLNK(info.external_attr >> 16) or info.flag_bits & 1
                or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
            raise PlatformError('platform_bad_zip', 'an entry Save Garage does not open: %r' % name[:120])
        key = '/'.join(parts).casefold()
        if key in seen:
            raise PlatformError('platform_bad_zip', 'an entry twice: %r' % name[:120])
        seen.add(key)
        if not info.is_dir():
            files.add(key)
        out.append((parts, info))
    for parts, info in out:
        for i in range(1, len(parts)):
            if '/'.join(parts[:i]).casefold() in files:
                raise PlatformError('platform_bad_zip', 'a file where a folder is: %r' % info.filename[:120])
    return z, out


class _Reader:
    """Unpacks members on demand, with the total held to MAX_UNPACKED."""

    def __init__(self, z):
        self.z, self.total = z, 0

    def read(self, info):
        if info.is_dir():
            return b''
        self.total += info.file_size
        if self.total > MAX_UNPACKED or info.file_size > X.MAX_FILE + X.PS5_AUTOSAVE_SIZE:
            raise PlatformError('platform_too_big', 'the zip unpacks to more than %d bytes' % MAX_UNPACKED)
        try:
            return self.z.read(info)
        except (zipfile.BadZipFile, OSError, ValueError, EOFError, NotImplementedError, RuntimeError) as e:
            raise PlatformError('platform_bad_zip', str(e)[:120])


def _is_container_part(p):
    m = CONTAINER_RE.fullmatch(p)
    return bool(m) and m.group(2) == '%016x' % fnv1a64(_unescape(m.group(1)) or '')


def _unescape(s):
    try:
        return re.sub(r'%([0-9A-F]{2})', lambda m: chr(int(m.group(1), 16)), s)
    except ValueError:
        return None


def _profile_place(parts):
    """Where a member of a VIctory or Whiplash zip goes in the title folder: (wrapper parts, path parts from saves/ or
    storage/), or None when it isn't part of a save (a readme, crash logs). As VIctory's import takes them: saves/ or
    storage/ (in any case) with folders around them, or a zip that starts at the player's, the title's or a
    container's folder."""
    low = [p.lower() for p in parts]
    for i, p in enumerate(low[:4]):
        if p in PARTS:
            return parts[:i], [p] + list(parts[i + 1:])
    for i, p in enumerate(parts[:4]):
        if p.upper() == USER:
            return parts[:i], ['saves', USER] + list(parts[i + 1:])
        if p.lower() == SCID:
            return parts[:i], ['saves', USER, SCID] + list(parts[i + 1:])
        if _is_container_part(p):
            return parts[:i], ['saves', USER, SCID] + list(parts[i:])
    return None


def read_profile(z, members, reader=None):
    """A VIctory profile zip (F1 > EXPORT SAVE, a "backup before import" zip) or a title-folder backup (a zip of
    7952987A/, as a Whiplash or VIctory player may keep one): {'entries': OrderedDict(path -> bytes) from the title
    folder ('saves/...', 'storage/...'; folders end with '/'), 'wrapper': the folders around them ('7952987A/', or ''),
    'skipped': how many other entries were left unread}. All the members that are part of a save need one wrapper."""
    reader = reader or _Reader(z)
    entries, wrapper, skipped = OrderedDict(), None, 0
    placed_members, seen, files = [], set(), set()
    for parts, info in members:
        placed = _profile_place(parts)
        if placed is None:
            skipped += 1                               # a readme, or what a title folder holds besides saves (not unpacked)
            continue
        wrap, path = placed
        w = '/'.join(wrap) + '/' if wrap else ''
        if wrapper is None:
            wrapper = w
        elif w.casefold() != wrapper.casefold():
            raise PlatformError('platform_bad_zip', 'saves in two places in one zip')
        key = '/'.join(path)
        is_dir = info.is_dir()
        if key in PARTS and not is_dir:
            raise PlatformError('platform_bad_zip', 'a file named %s' % key)
        folded = key.casefold()
        if folded in seen:
            raise PlatformError('platform_bad_zip', 'two entries for one path: %r' % key[:120])
        seen.add(folded)
        if not is_dir:
            files.add(folded)
        placed_members.append((path, key + ('/' if is_dir else ''), info))
    # An abbreviated path can put a file where another member needs a folder.
    for path, key, info in placed_members:
        for i in range(1, len(path)):
            if '/'.join(path[:i]).casefold() in files:
                raise PlatformError('platform_bad_zip', 'a file where a folder is: %r' % key[:120])
        entries[key] = reader.read(info)
    if not any(k.startswith(SAVES) for k in entries):
        raise PlatformError('platform_no_saves', 'no saves/ folder of GTA VI in the zip')
    return {'entries': entries, 'wrapper': wrapper or '', 'skipped': skipped}


def profile_containers(entries):
    """{container folder: {'name', 'versions': {N: {file: bytes}}, 'highest'}} under SAVES."""
    out = {}
    for path, data in entries.items():
        if not path.startswith(SAVES) or path.endswith('/'):
            continue
        rest = path[len(SAVES):].split('/')
        if len(rest) != 3:
            continue
        folder, ver, fname = rest
        m, v = CONTAINER_RE.fullmatch(folder), VERSION_RE.fullmatch(ver)
        if not m or not v:
            continue
        c = out.setdefault(folder, {'name': _unescape(m.group(1)), 'versions': {}, 'highest': 0})
        n = int(v.group(1))
        c['versions'].setdefault(n, {})[fname] = data
        c['highest'] = max(c['highest'], n)
    return out


def current_version(c):
    """(N, files) of a container's newest version whose manifest reads, as XGameSave takes it, or (None, None)."""
    for n in sorted(c['versions'], reverse=True):
        files = c['versions'][n]
        if parse_manifest(files.get('manifest') or b''):
            return n, files
    return None, None


def profile_saves(profile):
    """The story saves of a profile: [{'slot', 'folder', 'version', 'header', 'asav', 'why'}], by slot."""
    saves = []
    for folder, c in sorted(profile_containers(profile['entries']).items()):
        if not STORY_RE.fullmatch(c['name'] or '') or folder != container_folder(c['name']):
            continue
        n, files = current_version(c)
        item = {'slot': c['name'], 'folder': folder, 'version': n, 'highest': c['highest'], 'header': None, 'asav': None, 'why': None}
        if n is None:
            item['why'] = 'platform_bad_manifest'
        else:
            try:
                item['asav'], item['header'] = read_version(files, folder)
            except X.XboxSaveError as e:
                item['why'] = e.code
        saves.append(item)
    return saves


def profile_summary(profile):
    names = [c['name'] for c in profile_containers(profile['entries']).values()]
    return {'player': 'Player' in names, 'settings': any((n or '').startswith(SETTINGS) for n in names),
            'storage': any(k.startswith('storage/') for k in profile['entries']), 'containers': len(names),
            'wrapper': profile['wrapper'], 'skipped': profile['skipped']}


# ---------------------------------------------------------------- what an upload is
# a decrypted save's name, with what a browser or a copy adds to it (1.57.1: SARC0000.download, "SARC0000 1",
# SARC0000_1_1, "memory (1).dat") and an extension (SARC0007.bin)
SLOT_NAME_RE = re.compile(r'(?:(SARC[0-9]{4})%s|(memory)%s\.dat%s)(?:\.[A-Za-z0-9]{1,12})?'
                          % (X.COPY_SUFFIX, X.COPY_SUFFIX, X.COPY_SUFFIX), re.I)


def _jsav_name(name):
    """The local-file name (SARC0001, memory.dat) a decrypted file's name gives, or None."""
    m = SLOT_NAME_RE.fullmatch((name or '').replace('\\', '/').rsplit('/', 1)[-1])
    return None if not m else 'memory.dat' if m.group(2) else _canon_save(m.group(1))


def _canon_save(name):
    """SARC0001 or memory.dat as the PS5 writes them, from the name in any case (sarc0001, MEMORY.DAT), or None."""
    n = str(name or '')
    if n.lower() == 'memory.dat':
        return 'memory.dat'
    return n.upper() if STORY_RE.fullmatch(n.upper()) else None


def _hint(text):
    """A platform a name or path speaks of, if any."""
    t = (text or '').lower()
    for word, platform in (('whiplash', 'whiplash'), ('victory', 'victory'), ('xbox', 'xbox'), ('save game data', 'xbox'),
                           ('ppsa', 'ps5'), ('sdimg_', 'ps5'), ('ps5', 'ps5')):
        if word in t:
            return platform
    return None


def _save_of_header(h, raw_len=None):
    d = X.describe(h, raw_len)
    return {'slot': h.slot, 'name': d['name'], 'title': h.title, 'time': h.time, 'percent': d['percent'],
            'autosave': d['autosave'], 'version': h.version, 'encrypted': d['encrypted'], 'supported': d['supported'],
            'why': d['why']}


def _platform_of_version(version, guess):
    if version == X.PS5:
        return 'ps5'
    return guess if guess in XBOX_FORMAT else 'xbox'


def _xbox_picks(default):
    """The platforms a player may say an Xbox-format save is from: the detected one first, then the other named ones,
    then PCPORT (a neutral PC port of the Xbox Series build, opened and written like a VIctory-layout save). The default
    inspect() picks stays unchanged; PCPORT is only ever an option the player chooses."""
    return [default] + [p for p in XBOX_FORMAT if p != default] + [PCPORT]


# 1.58.0 (Discord thread 1580834813580021770, Xbox): a player looking for an older save opened files of an Xbox download's
# folder (xbox-cloud/downloads/<time>, or a send's backup): numbered folders and files (containers/0001,
# containers/0015, atoms/0000.bin), and got "That file can't be opened here". What isn't a save there (a Save Game
# Header, a manifest.raw.json, a settings container, backup.json) now says what it is: xbox_download_part, whose card
# says the numbers are the cloud's containers, one per save slot, not backups of different times, and points to Restore
# an older save. Only a file (or zip) that would have been refused anyway, and only by the names Save Garage gives.
XBOX_KEPT_FILES = {'backup.json', 'container-index.json', 'title_metadata.json', 'workspace.json', 'manifest.raw.json',
                   'placed.json', 'sent.json', 'plan.json', 'journal.json'}
XBOX_KEPT_DIRS = {'containers', 'atoms', 'editable', 'before-upload', 'after-upload', 'xbox-cloud'}
_XBOX_KEPT_PART = re.compile(r'[0-9]{4}\.bin|[0-9]{4}-save game (data|header)|[0-9]{4}-sarc[0-9]{4},savedgame'
                             r'|[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{2}-[0-9]{2}-[0-9]{2}_[0-9]{6}')
XBOX_KEPT_WHY = {'xbox_header_blob_only', 'platform_json_only', 'xbox_not_a_save', 'platform_no_saves', 'xbox_not_story',
                 'file_web_page', 'xbox_unknown_version', 'xbox_unknown_flags'}


def xbox_kept_part(name, data=b''):
    """Whether name (a file's name, or a folder's path), or a zip's members, are what Save Garage writes in an Xbox
    download or backup folder."""
    paths = [str(name or '')]
    if data[:4] in (b'PK\x03\x04', b'PK\x05\x06'):
        try:
            paths += ['/'.join(p) for p, _ in zip_members(data)[1]]
        except (X.XboxSaveError, ValueError, OSError):
            pass
    for path in paths:
        parts = [p for p in path.replace('\\', '/').split('/') if p]
        if any(p.lower() in XBOX_KEPT_DIRS or _XBOX_KEPT_PART.fullmatch(p.lower()) for p in parts[:-1]):
            return True
        if parts and (parts[-1].lower() in XBOX_KEPT_FILES or _XBOX_KEPT_PART.fullmatch(parts[-1].lower())):
            return True
    return False


def inspect(name, data):
    """inspect_upload(name, data), and when what it says can't be opened is a part of an Xbox download or backup Save
    Garage made (xbox_kept_part, 1.58.0): why xbox_download_part, and 'whyBefore' the code it had."""
    out = inspect_upload(name, data)
    if not out['supported'] and out.get('why') in XBOX_KEPT_WHY and xbox_kept_part(name, bytes(data)):
        out['whyBefore'], out['why'] = out['why'], 'xbox_download_part'
    return out


def inspect_upload(name, data):
    """What an upload is, without the key values: {'kind', 'platform', 'platforms', 'saves': [...], ...}. kind: jsav
    (a decrypted PS5 save), asav (a container: PS5, or Xbox format), slayer (a GarlicSaves chives.dat), xbox-zip (Save
    Game Data and Save Game Header blobs), profile (a VIctory profile zip), backup (a title-folder backup), ps5-zip (a
    PS5 save folder zipped: Garlic Save Manager's decrypted export, or Save Garage's), files (a zip of save files), enc-zip
    (1.57.0: encrypted PS5 images and nothing else, why platform_encrypted, for Open an encrypted save), or unknown. A
    zip with no story save also says what it holds ('found', zip_found). platform: where it most likely comes from; platforms: where it could (the page lets the player say).
    Each save: {'id', 'slot', 'name', 'title', 'time', 'percent', 'autosave', 'version', 'encrypted', 'supported',
    'why'}. Never raises for a file it doesn't know: kind unknown, supported false, why the code."""
    data = bytes(data)
    out = {'kind': 'unknown', 'platform': None, 'platforms': [], 'saves': [], 'supported': False, 'why': None,
           'experimental': True, 'tested': False, 'size': len(data)}
    try:
        if len(data) > MAX_UPLOAD:
            raise PlatformError('platform_too_big', '%d bytes' % len(data))
        if data[:4] == b'PK\x03\x04' or data[:4] == b'PK\x05\x06':
            out.update(_inspect_zip(name, data))
        else:
            out.update(_inspect_file(name, data))
    except X.XboxSaveError as e:
        out.update(kind=out['kind'] if out['kind'] != 'unknown' else 'unknown', supported=False, why=e.code)
        return out
    for i, s in enumerate(out['saves']):
        s['id'] = i
    usable = [s for s in out['saves'] if s.get('supported')]
    out['supported'] = bool(usable)
    if not out['saves'] and not out['why']:
        out['why'] = 'platform_no_saves'
    elif out['saves'] and not usable and not out['why']:
        out['why'] = out['saves'][0].get('why') or 'platform_no_saves'
    return out


def _inspect_file(name, data):
    guess = _hint(name)
    base = (name or '').replace('\\', '/').rsplit('/', 1)[-1]
    if data[:4] == b'JSAV' and X.jsav_cut_short(data):
        raise PlatformError('file_partial', 'a JSAV that ends before its index says')
    if data[:4] == b'JSAV':
        n = _jsav_name(name)
        save = {'slot': X.AUTOSAVE_SLOT if n == 'memory.dat' else n, 'name': n, 'title': None, 'time': None, 'percent': None,
                'autosave': n == 'memory.dat', 'version': None, 'encrypted': False, 'supported': n is not None,
                'why': None if n else 'platform_jsav_name'}
        return {'kind': 'jsav', 'platform': 'ps5', 'platforms': ['ps5'], 'saves': [save]}
    if data[:4] == b'ASAV' and len(data) < X.HDR:
        raise PlatformError('file_partial', 'an ASAV header cut short: %d bytes' % len(data))
    if data[:4] == b'ASAV':
        h = X.parse_header(data)
        if base == X.BLOB_DATA:
            guess = 'xbox'
        elif base == '0' and guess not in XBOX_FORMAT:
            guess = 'victory'                          # a VIctory or Whiplash slot's data file
        platform = _platform_of_version(h.version, guess)
        return {'kind': 'asav', 'platform': platform, 'platforms': ['ps5'] if platform == 'ps5' else _xbox_picks(platform),
                'saves': [_cut_short(_save_of_header(h, len(data)))]}
    if data.startswith(b'SLAYER1\0'):
        inner = X.unwrap_slayer(data)
        if inner is None:
            raise PlatformError('xbox_not_a_save', 'a chives.dat without a save in it')
        h = X.parse_header(inner)
        return {'kind': 'slayer', 'platform': 'ps5', 'platforms': ['ps5'],
                'saves': [_cut_short(_save_of_header(h, len(inner)))]}
    if len(data) == X.SGH_SIZE and struct.unpack_from('<I', data, 0)[0] == X.SGH_VERSION:
        raise PlatformError('xbox_header_blob_only', 'the Save Game Header, not the save')
    if data[:1] == b'{' or data[:4] == b'\xef\xbb\xbf{':
        raise PlatformError('platform_json_only', 'save data as text, without the JSAV around it')
    # 1.57.1: what it is instead, by its contents (xboxsave.not_a_save): an encrypted PS5 save image goes to Open an
    # encrypted save, under the name its own name still gives (sdimg_SAVEDATASARC0001 (1) is sdimg_SAVEDATASARC0001)
    why = X.not_a_save(data, name)
    if why == 'file_ps5_image':
        image = encsave.loose_image(name)
        return {'kind': 'enc-image', 'platform': 'ps5', 'platforms': ['ps5'], 'saves': [], 'why': why,
                'images': [image] if image else []}
    raise PlatformError(why, 'not a GTA VI save Save Garage knows')


def _cut_short(save):
    """A single file's save the header says is longer than the file: a download that didn't finish (1.57.1)."""
    if save.get('why') == 'xbox_truncated':
        save['why'] = 'file_partial'
    return save


def _inspect_zip(name, data):
    z, members = zip_members(data)
    names = [p for p, _ in members]
    hint = _hint(name) or next((_hint('/'.join(p)) for p in names if _hint('/'.join(p))), None)
    if any(p[-1] == X.BLOB_DATA or p[-1].lower() == 'containers.index' for p, i in members if not i.is_dir()):
        got = _inspect_xbox_zip(z, members)
        if got['saves']:
            return got
    if any(_profile_place(p) for p, i in members if not i.is_dir()) and any(
            any(_is_container_part(x) for x in p) for p, i in members):
        profile = read_profile(z, members)
        backup = TITLE_ID.lower() in profile['wrapper'].lower()
        platform = hint if hint in ('victory', 'whiplash') else ('whiplash' if backup else 'victory')
        saves = []
        for s in profile_saves(profile):
            if s['header'] is not None:
                item = _save_of_header(s['header'], len(s['asav']))
                if s['header'].version != X.XBOX:
                    item.update(supported=False, why='platform_not_xbox')
            else:
                item = {'slot': s['slot'], 'name': X.name_for(s['slot']), 'title': None, 'time': None, 'percent': None,
                        'autosave': s['slot'] == X.AUTOSAVE_SLOT, 'version': None, 'encrypted': True, 'supported': False,
                        'why': s['why']}
            item['folder'] = s['folder']
            saves.append(item)
        return {'kind': 'backup' if backup else 'profile', 'platform': platform,
                'platforms': _xbox_picks(platform), 'saves': saves,
                'profile': profile_summary(profile)}
    if any(any(x.lower().startswith('sdimg_') for x in p[:-1]) for p in names):
        got = _inspect_ps5_zip(z, members)
        if got['saves']:
            return got
    got = _inspect_files_zip(z, members, hint)
    if got['saves']:
        return got
    # 1.57.0: a zip of the encrypted images as they come off the PS5 (sdimg_SAVEDATASARC0001, sdimg_sce_sdmemory): the
    # page hands it to Open an encrypted save, which decrypts them first (until then: "no GTA VI story save")
    images = sorted({encsave.canon_image(p[-1]) for p, i in members if not i.is_dir() and encsave.canon_image(p[-1])})
    if images:
        return {'kind': 'enc-zip', 'platform': 'ps5', 'platforms': ['ps5'], 'saves': [], 'why': 'platform_encrypted',
                'images': images}
    got['found'] = zip_found(members)
    return got


FOUND_NAMES = 12                                    # file names zip_found lists


def zip_found(members):
    """What a zip with no story save holds, for the page to say (1.57.0, minijar: "no story save files" said nothing
    more): {'files': how many files (a Mac's __MACOSX/ left out), 'names': the first FOUND_NAMES of their own names}."""
    files = ['/'.join(p) for p, i in members if not i.is_dir()]
    names = []
    for f in sorted(files, key=str.casefold):
        n = f.rsplit('/', 1)[-1]
        if n not in names:
            names.append(n)
    return {'files': len(files), 'names': names[:FOUND_NAMES]}


def _u16str(b, at):
    """A u32 count of UTF-16 code units, then the text, as Windows Gaming Services writes its strings."""
    n = struct.unpack_from('<I', b, at)[0]
    if n > 4096 or at + 4 + 2 * n > len(b):
        raise ValueError('a string runs past the end')
    return b[at + 4:at + 4 + 2 * n].decode('utf-16-le', 'replace'), at + 4 + 2 * n


def parse_wgs_index(b):
    """The containers of a Windows Gaming Services containers.index (version 14, as Xbox cloud save downloaders write
    the wgs/ folder): [(name, number, folder)], folder being the container's GUID as 32 upper-case hex digits."""
    version, count = struct.unpack_from('<II', b, 0)
    if count > MAX_ENTRIES:
        raise ValueError('%d containers' % count)
    _, at = _u16str(b, 8)                              # the package's display name
    _, at = _u16str(b, at)                             # the store package name
    at += 12                                           # when, and flags
    _, at = _u16str(b, at)                             # the store's id
    at += 8                                            # the quota
    out = []
    for _ in range(count):
        name, at = _u16str(b, at)
        _, at = _u16str(b, at)                         # display name
        _, at = _u16str(b, at)                         # etag
        number = b[at]
        guid = uuid.UUID(bytes_le=bytes(b[at + 5:at + 21]))
        at += 21 + 24                                  # then when, 0 and the size
        if at > len(b):
            raise ValueError('the index ends early')
        out.append((name, number, guid.hex.upper()))
    return out


def parse_wgs_container(b):
    """The blobs of a container.N: [(name, [file names])], each blob's file named by one of its two GUIDs."""
    version, count = struct.unpack_from('<II', b, 0)
    if count > 256 or 8 + count * 160 > len(b):
        raise ValueError('%d blobs' % count)
    out = []
    for i in range(count):
        at = 8 + 160 * i
        name = b[at:at + 128].decode('utf-16-le', 'replace').split('\0', 1)[0]
        g1 = uuid.UUID(bytes_le=bytes(b[at + 128:at + 144])).hex.upper()
        g2 = uuid.UUID(bytes_le=bytes(b[at + 144:at + 160])).hex.upper()
        out.append((name, [g1] + ([g2] if g2 != g1 else [])))
    return out


def _inspect_xbox_zip(z, members):
    """Xbox saves as the player has them: a SARCnnnn folder with Save Game Data (and Save Game Header), as Save Garage
    writes them and as Xbox cloud save downloaders give them back (their reconstructed/ folder), or the wgs/ folder of
    those downloaders (containers.index, container.N and blobs named by GUID). One save per slot and content."""
    reader, saves, seen = _Reader(z), [], set()

    def add(path, raw):
        try:
            h = X.parse_header(raw)
            item = _save_of_header(h, len(raw))
        except X.XboxSaveError as e:
            item = {'slot': None, 'name': None, 'title': None, 'supported': False, 'why': e.code}
        key = (item.get('slot'), hashlib.sha256(raw).hexdigest())
        if key in seen:
            return
        seen.add(key)
        item['path'] = path
        saves.append(item)

    for parts, info in members:
        if not info.is_dir() and parts[-1] == X.BLOB_DATA:
            add('/'.join(parts), reader.read(info))
    if not saves:
        files = {'/'.join(p).casefold(): (p, i) for p, i in members if not i.is_dir()}
        for parts, info in members:
            if info.is_dir() or parts[-1].lower() != 'containers.index':
                continue
            base = parts[:-1]
            try:
                containers = parse_wgs_index(reader.read(info))
            except (ValueError, struct.error, IndexError):
                continue
            for name, number, folder in containers:
                cname = name[:-len(',savedgame')] if name.lower().endswith(',savedgame') else name
                if not STORY_RE.fullmatch(cname):
                    continue
                cfile = files.get('/'.join(base + [folder, 'container.%d' % number]).casefold())
                if cfile is None:
                    continue
                try:
                    blobs = parse_wgs_container(reader.read(cfile[1]))
                except (ValueError, struct.error, IndexError):
                    continue
                for bname, guids in blobs:
                    if bname != X.BLOB_DATA:
                        continue
                    got = next((files[k] for k in ('/'.join(base + [folder, g]).casefold() for g in guids) if k in files), None)
                    if got is not None:
                        add('/'.join(got[0]), reader.read(got[1]))
    return {'kind': 'xbox-zip', 'platform': 'xbox', 'platforms': _xbox_picks('xbox'), 'saves': saves}


def _ps5_slots(z, members):
    """A PS5 save folder in a zip: {slot: {'jsav': info, 'asav': info, 'chives': info, 'sfo': info, 'backup': bool}}
    for sdimg_SAVEDATASARCnnnn/SARCnnnn and sdimg_sce_sdmemory/memory.dat (the PS5's sdimg_sce_bu_ copies only when
    a slot has no main copy)."""
    found = {}
    for parts, info in members:
        if info.is_dir() or len(parts) < 2:
            continue
        folder = next((p for p in reversed(parts[:-1]) if p.lower().startswith('sdimg_')), None)
        if folder is None:
            continue
        fname, canon = parts[-1], _canon_save(parts[-1])
        backup = folder.lower().startswith('sdimg_sce_bu')
        if canon == 'memory.dat' or (canon and folder.upper().endswith(canon)):
            key = canon
        elif fname.lower() in ('chives.dat', 'param.sfo'):
            key = None
        else:
            continue
        if key:
            slot = found.setdefault((key, backup), {'name': key, 'backup': backup, 'dir': parts[:-1]})
            slot['file'] = info
    # chives.dat and param.sfo next to each save file
    for parts, info in members:
        low = parts[-1].lower()
        if info.is_dir() or low not in ('chives.dat', 'param.sfo'):
            continue
        d = parts[:-2] if low == 'param.sfo' and len(parts) > 2 and parts[-2].lower() == 'sce_sys' else parts[:-1]
        for s in found.values():
            if s['dir'] == d:
                s['chives' if low == 'chives.dat' else 'sfo'] = info
    out = {}
    for (key, backup), s in sorted(found.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if key not in out or (out[key]['backup'] and not backup):
            out[key] = s
    return out


def _sfo_subtitle(b):
    """SUBTITLE of a param.sfo (the mission title the PS5 load menu shows), or None. No other field is read."""
    try:
        if b[:4] != b'\0PSF':
            return None
        keys, values, count = struct.unpack_from('<III', b, 8)
        for i in range(min(count, 64)):
            ko, fmt, length, _, vo = struct.unpack_from('<HHIII', b, 20 + 16 * i)
            end = b.index(b'\0', keys + ko)
            if b[keys + ko:end] == b'SUBTITLE':
                return b[values + vo:values + vo + length].split(b'\0', 1)[0].decode('utf-8', 'replace')
    except (struct.error, ValueError, IndexError):
        return None
    return None


def _inspect_ps5_zip(z, members):
    reader, saves = _Reader(z), []
    for key, s in _ps5_slots(z, members).items():
        raw = reader.read(s['file'])
        item = {'slot': X.AUTOSAVE_SLOT if key == 'memory.dat' else key, 'name': key, 'title': None, 'time': None,
                'percent': None, 'autosave': key == 'memory.dat', 'version': None, 'encrypted': False, 'supported': True,
                'why': None, 'path': s['file'].filename}
        if s.get('sfo'):
            item['title'] = _sfo_subtitle(reader.read(s['sfo']))
        if raw[:4] == b'ASAV':
            h = X.parse_header(raw)
            d = _save_of_header(h, len(raw))
            item.update({k: d[k] for k in ('time', 'percent', 'version', 'encrypted', 'supported', 'why')})
            item['title'] = item['title'] or h.title
            if h.version != X.PS5:
                item.update(supported=False, why='platform_not_ps5')
        elif raw[:4] != b'JSAV':
            item.update(supported=False, why='xbox_not_a_save')
        saves.append(item)
    return {'kind': 'ps5-zip', 'platform': 'ps5', 'platforms': ['ps5'], 'saves': saves}


def _inspect_files_zip(z, members, hint):
    reader, saves = _Reader(z), []
    for parts, info in members:
        if info.is_dir() or info.file_size < 16 or info.file_size > X.MAX_FILE + X.PS5_AUTOSAVE_SIZE:
            continue
        raw = reader.read(info)
        if raw[:4] not in (b'ASAV', b'JSAV', b'SLAY'):
            continue
        try:
            got = _inspect_file('/'.join(parts), raw)
        except X.XboxSaveError:
            continue
        for s in got['saves']:
            s['path'] = '/'.join(parts)
            s['kindInZip'] = got['kind']
            saves.append(s)
    platform = None
    if saves:
        versions = {s.get('version') for s in saves}
        platform = 'ps5' if versions <= {None, X.PS5} else (hint if hint in XBOX_FORMAT else 'xbox')
    return {'kind': 'files', 'platform': platform, 'platforms': ['ps5'] if platform == 'ps5' else _xbox_picks(platform), 'saves': saves}


# ---------------------------------------------------------------- one save out of an upload
def extract(name, data, save_id, keys):
    """One save of an upload, ready for the editor: {'jsav', 'name' (memory.dat or SARCnnnn), 'slot', 'title',
    'container' (the ASAV it came in, or None), 'platform', 'kind', 'profile' (for a profile or backup: the profile, to
    write back into)}. An encrypted save needs keys (xbox_keys_missing otherwise)."""
    info = inspect(name, data)
    saves = info['saves']
    if not isinstance(save_id, int) or not 0 <= save_id < len(saves):
        raise PlatformError('platform_no_such_save', 'save %r' % (save_id,))
    s = saves[save_id]
    if not s.get('supported'):
        raise PlatformError(s.get('why') or 'xbox_not_a_save', 'that save can\'t be opened')
    kind = info['kind']
    out = {'platform': info['platform'], 'platforms': info['platforms'], 'kind': kind, 'slot': s['slot'],
           'name': s['name'], 'title': s.get('title'), 'container': None, 'profile': None}
    if kind == 'jsav':
        raw = data
    elif kind in ('asav', 'slayer'):
        raw = X.unwrap_slayer(data) if kind == 'slayer' else data
    else:
        z, members = zip_members(data)
        reader = _Reader(z)
        if kind in ('profile', 'backup'):
            profile = read_profile(z, members, reader)
            found = next((p for p in profile_saves(profile) if p['folder'] == s.get('folder')), None)
            if found is None or found['asav'] is None:
                raise PlatformError('platform_no_such_save', 'the save is not in the zip any more')
            raw, out['profile'] = found['asav'], profile
        elif kind == 'ps5-zip':
            slot = _ps5_slots(z, members)[s['name']]
            raw = reader.read(slot['file'])
            if raw[:4] == b'JSAV' and slot.get('chives'):
                out['container'] = X.unwrap_slayer(reader.read(slot['chives']))
        else:
            info_by_path = {'/'.join(p): i for p, i in members}
            raw = reader.read(info_by_path[s['path']])
            if raw.startswith(b'SLAYER1\0'):
                raw = X.unwrap_slayer(raw)
    if raw[:4] == b'JSAV':
        X.check_jsav(raw)
        out['jsav'] = bytes(raw)
        return out
    jsav, h = X.decode(raw, keys)
    out['jsav'] = jsav
    out['container'] = bytes(raw[:h.end])
    out['title'] = out['title'] or h.title
    return out


# ---------------------------------------------------------------- writing a save for a platform
def retarget(head, slot):
    """A copy of a 0x170-byte ASAV header for another story slot: its name, number and Autosave mark, and the checksum
    over them. The title, time, list value and percentage stay."""
    if not STORY_RE.fullmatch(slot or ''):
        raise PlatformError('platform_bad_slot', 'slot %r' % (slot,))
    h = bytearray(head[:X.HDR])
    h[X.OFF_SLOT:X.OFF_AUTOSAVE] = slot.encode('ascii').ljust(X.OFF_AUTOSAVE - X.OFF_SLOT, b'\0')
    struct.pack_into('<I', h, X.OFF_AUTOSAVE, 0x10000 if slot == X.AUTOSAVE_SLOT else 0)
    struct.pack_into('<I', h, X.OFF_INDEX, int(slot[4:]))
    struct.pack_into('<I', h, X.OFF_CHECKSUM, X.header_checksum(h))
    return bytes(h)


def make_header(slot, title, when=None, percent=0.0, list_param=0, version=X.XBOX):
    """A story save's header made from nothing (for a decrypted save that came without its container and goes to a slot
    the destination doesn't have yet): the slot, the title, when and the percentage. The list value (0x154: the
    mission and progress the load menu shows) can't be worked out from the save, so it is 0 unless given."""
    h = bytearray(X.HDR)
    h[:4] = b'ASAV'
    struct.pack_into('<7I', h, 4, version, X.STORY_KIND, X.STORY_MODE, X.STORY_FLAGS, X.HDR, 0, 0)
    struct.pack_into('<Q', h, X.OFF_TIME, int(time.time() if when is None else when))
    t = (title or slot).encode('utf-16-le')[:254]
    h[X.OFF_TITLE:X.OFF_TITLE + len(t)] = t
    struct.pack_into('<I', h, X.OFF_LIST, list_param & 0xffffffff)
    struct.pack_into('<f', h, X.OFF_PERCENT, float(percent or 0.0))
    return retarget(bytes(h), slot)


def make_asav(jsav, keys, slot, version=X.XBOX, container=None, original=None, template=None, title=None, percent=None):
    """The container of jsav for slot, in version 1 (PS5) or 2 (Xbox format), with the best header there is:
    - the container the save came in: unchanged (jsav is original) and for the same slot, converted 1 to 1 (the
      game's own encrypted bytes kept); else jsav packed under its header, moved to slot when it is another one;
    - else template (the destination's own save in that slot), moved to slot;
    - else a header made with make_header (title, now, percent)."""
    if container is not None:
        h = X.parse_header(container)
        X.check_story_header(h, len(container))
        if h.slot == slot and original is not None and bytes(jsav) == bytes(original):
            # 1 to 1: the game's own encrypted bytes, under a header of the other version. original was decoded from
            # this container when it was opened, and every writer here decodes what it wrote once more.
            if h.version == version:
                return bytes(container[:h.end])
            head = bytearray(container[:X.HDR])
            struct.pack_into('<I', head, 4, version)
            return X._seal(head, container[X.HDR:h.end - X.TAG], X._need(keys))
        head = container[:X.HDR] if h.slot == slot else retarget(container, slot)
    elif template is not None:
        head = retarget(template, slot)
    else:
        head = make_header(slot, title, percent=percent, version=version)
    return X.encode(bytes(jsav), head, keys, version)


def newest(asav, jsav, keys, now=None):
    """1.52.0: an edited save for VIctory or Whiplash (Xbox format), dated now, never earlier than its own time + 1, so
    it is the newest save the game lists: Continue loads the newest (encsave.py), and the time a save keeps from the
    game's first write made an edited save older than any save made after it (presidentsdaughter, 6 Dec 2026: her
    edited Autosave kept the time of the save she opened, and the saves the game wrote after the import were from an
    older, unedited state). Only the time, the header checksum and the integrity trailer change; the encrypted save
    stays as it is. The result is decoded again and must give jsav back. An unchanged save isn't passed here: it goes
    back as the game wrote it."""
    h = X.parse_header(asav)
    X.check_story_header(h, len(asav))
    if h.version != X.XBOX or len(asav) != h.end:
        raise PlatformError('platform_not_xbox', 'version %d' % h.version)
    when = max(int(time.time() if now is None else now), h.time + 1)
    head = bytearray(asav[:X.HDR])
    struct.pack_into('<Q', head, X.OFF_TIME, when)
    out = X._seal(head, asav[X.HDR:h.end - X.TAG], X._need(keys))
    back, bh = X.decode(out, keys)
    if back != bytes(jsav) or (bh.version, bh.slot, bh.time, bh.title) != (X.XBOX, h.slot, when, h.title):
        raise PlatformError('xbox_verify_failed', 'the dated container does not give the save back')
    return out


def ps5_container(asav, jsav, keys, now=None):
    """The save file as a PS5 keeps it inside a save image (sdimg_...), for a tool that mounts the image on a jailbroken
    PS5 and replaces the file in it, such as Garlic Manager: the encrypted container, not the decrypted JSAV. asav is a
    PS5 container (make_asav with version X.PS5). It gets the current time, never an earlier one than its own, as
    Continue loads the newest save (encsave.py), and the Autosave is filled up to its fixed 2 MiB memory.dat. The result
    is decoded again and must give jsav back. Returns (bytes, summary)."""
    h = X.parse_header(asav)
    X.check_story_header(h, len(asav))
    if h.version != X.PS5:
        raise PlatformError('platform_not_ps5', 'version %d' % h.version)
    when = max(int(time.time() if now is None else now), h.time + 1)
    head = bytearray(asav[:X.HDR])
    struct.pack_into('<Q', head, X.OFF_TIME, when)
    out = X._seal(head, asav[X.HDR:h.end - X.TAG], X._need(keys))
    if h.slot == X.AUTOSAVE_SLOT:
        out = X.to_ps5_autosave_file(out)
    back, bh = X.decode(out, keys)
    if back != bytes(jsav) or (bh.version, bh.slot, bh.time) != (X.PS5, h.slot, when):
        raise PlatformError('xbox_verify_failed', 'the PS5 container does not give the save back')
    return out, {'how': 'container', 'time': when}


def _dirs_for(paths):
    out = set()
    for p in paths:
        parts = p.rstrip('/').split('/')
        for i in range(1, len(parts) + (1 if p.endswith('/') else 0)):
            out.add('/'.join(parts[:i]) + '/')
    return out


def write_zip(entries, readme=None):
    """A zip of entries (path -> bytes; a path ending in '/' is a folder), each folder listed, deflated, dated now."""
    paths = list(entries)
    names = sorted(_dirs_for(paths) | set(paths), key=lambda p: (p.rstrip('/').split('/'), not p.endswith('/')))
    when = time.localtime()[:6]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for n in names:
            zi = zipfile.ZipInfo(n, date_time=max(when, (1980, 1, 1, 0, 0, 0)))
            if n.endswith('/'):
                zi.external_attr = (0o40755 << 16) | 0x10
                z.writestr(zi, b'')
            else:
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o100644 << 16
                z.writestr(zi, entries[n])
        if readme:
            zi = zipfile.ZipInfo(README, date_time=max(when, (1980, 1, 1, 0, 0, 0)))
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, readme.replace('\n', '\r\n').encode('utf-8'))
    return buf.getvalue()


def _replace_slot(entries, asav, slot):
    """entries with the story slot's newest version holding asav (its blobs as that version's manifest names them), or
    a new container for the slot when the profile has none. Returns (entries, 'replaced' or 'added', version)."""
    out = OrderedDict(entries)
    folder = container_folder(slot)
    c = profile_containers(entries).get(folder)
    files = slot_files(asav)
    n, current = current_version(c) if c else (None, None)
    if n is None:
        base = SAVES + folder + '/v1/'
        for k, v in files.items():
            out[base + k] = v
        return out, 'added', 1
    names = parse_manifest(current['manifest'])
    base = SAVES + folder + '/v%d/' % n
    for i, blob in enumerate(names[2:]):
        if blob == X.BLOB_DATA:
            out[base + str(i)] = files['0']
        elif blob == X.BLOB_HEADER:
            out[base + str(i)] = files['1']
    if X.BLOB_HEADER not in names[2:]:
        raise PlatformError('platform_bad_manifest', 'the slot has no Save Game Header blob')
    return out, 'replaced', n


def _check_written(zbytes, slot, jsav, keys, expect=None, dropped=()):
    """Read a written zip back like any upload: the slot must give jsav back, and (expect: the entries it was made
    from) every other entry must be there unchanged."""
    z, members = zip_members(zbytes)
    profile = read_profile(z, members)
    found = [s for s in profile_saves(profile) if s['slot'] == slot]
    if len(found) != 1 or found[0]['asav'] is None:
        raise PlatformError('xbox_verify_failed', 'the zip does not hold the slot')
    back, _ = X.decode(found[0]['asav'], keys)
    if back != bytes(jsav):
        raise PlatformError('xbox_verify_failed', 'the slot in the zip does not give the save back')
    if expect is not None:                             # the files: folders hold nothing, and the writer lists them all
        got = {k: v for k, v in profile['entries'].items() if not k.endswith('/')}
        want = {k: v for k, v in expect.items() if not k.endswith('/')}
        changed = {k for k in want if want[k] != got.get(k)} - set(dropped)
        allowed = {k for k in got if k.startswith(SAVES + container_folder(slot) + '/')}
        if changed - allowed or (set(got) - set(want)) - allowed:
            raise PlatformError('xbox_verify_failed', 'the zip changed what it should keep')
    return profile


def _settings_path(path):
    return any(p.startswith(SETTINGS) for p in path.split('/'))


def victory_import(asav, slot, jsav, keys, profile=None, readme=None):
    """VIctory's F1 > IMPORT SAVE zip with this save in slot. With the player's profile (their F1 > EXPORT SAVE zip, a
    "backup before import" zip or a title-folder backup), every other container of saves/ is kept as it is, the
    Player profile with them, and only the slot changes; the game settings containers are left out, as VIctory's own
    export does (its import keeps the player's), and so is storage/ (an import without one keeps the player's).
    Without a profile the zip holds this one save, and the import replaces all of the player's saves with it.
    Returns (zip bytes, summary)."""
    if profile is not None:
        kept = OrderedDict((k, v) for k, v in profile['entries'].items() if k.startswith('saves/') and not _settings_path(k))
    else:
        kept = OrderedDict()
    entries, how, version = _replace_slot(kept, asav, slot)
    z = write_zip(entries, readme)
    _check_written(z, slot, jsav, keys, kept if profile is not None else None)
    others = sorted({s['slot'] for s in profile_saves({'entries': kept, 'wrapper': '', 'skipped': 0})} - {slot}) if profile else []
    return z, {'how': how, 'version': version, 'others': others,
               'player': any(k.startswith(SAVES + container_folder('Player') + '/') for k in entries),
               'withProfile': profile is not None}


def whiplash_backup(asav, slot, jsav, keys, profile, readme=None):
    """A Whiplash save written back into its backup: the same title-folder backup (or any profile zip, put under
    7952987A/) with only the slot changed, everything else of saves/ and storage/ kept, the settings containers too, to
    put in place of the old title folder with the game closed. Returns (zip bytes, summary)."""
    kept = OrderedDict(profile['entries'])
    wrapper = profile['wrapper'] if TITLE_ID.lower() in profile['wrapper'].lower() else TITLE_ID + '/'
    entries, how, version = _replace_slot(kept, asav, slot)
    z = write_zip(OrderedDict((wrapper + k, v) for k, v in entries.items()), readme)
    _check_written(z, slot, jsav, keys, kept)
    others = sorted({s['slot'] for s in profile_saves(profile)} - {slot})
    return z, {'how': how, 'version': version, 'others': others, 'wrapper': wrapper, 'whole': True,
               'storage': any(k.startswith('storage/') for k in kept)}


def folder_version(profile, slot):
    """The version a slot folder on its own gets: one above any the player's profile has for the slot, or
    MERGE_VERSION when the profile isn't known."""
    c = profile_containers(profile['entries']).get(container_folder(slot)) if profile is not None else None
    return c['highest'] + 1 if c else MERGE_VERSION


def slot_folder_zip(asav, slot, jsav, keys, profile=None, readme=None):
    """The slot's folder alone (7952987A/saves/.../SARCnnnn~hash/v<N>/), with folder_version's N: copied over the slot's
    folder, merged or replaced, it is the one the game reads. Returns (zip bytes, summary)."""
    folder = container_folder(slot)
    version = folder_version(profile, slot)
    entries = OrderedDict((TITLE_ID + '/' + SAVES + folder + '/v%d/' % version + k, v) for k, v in slot_files(asav).items())
    z = write_zip(entries, readme)
    _check_written(z, slot, jsav, keys)
    return z, {'how': 'folder', 'version': version, 'folder': TITLE_ID + '/' + SAVES + folder}


def xbox_zip(asav, slot, jsav, keys, readme=None):
    """The two blobs of an Xbox slot's connected-storage container: SARCnnnn/Save Game Data and SARCnnnn/Save Game
    Header. Returns (zip bytes, summary)."""
    files = slot_files(asav)
    z = write_zip(OrderedDict([('%s/%s' % (slot, X.BLOB_DATA), files['0']), ('%s/%s' % (slot, X.BLOB_HEADER), files['1'])]), readme)
    zz, members = zip_members(z)
    reader = _Reader(zz)
    got = {'/'.join(p): reader.read(i) for p, i in members if not i.is_dir()}
    data = got.get('%s/%s' % (slot, X.BLOB_DATA))
    if data is None or X.decode(data, keys)[0] != bytes(jsav) or got.get('%s/%s' % (slot, X.BLOB_HEADER)) != X.save_game_header(data):
        raise PlatformError('xbox_verify_failed', 'the zip does not give the save back')
    return z, {'how': 'blobs'}


def fit_slot(asav, keys, slot, expect=None):
    """1.52.0: someone else's story save (any platform's ASAV container, a PS5 Autosave file too) made to fit one of
    this player's Xbox slots, for the Xbox cloud transfer. What ties a save to its slot is in the ASAV header alone: the
    slot's name (0x128), its number (0x15C) and the Autosave mark (0x150), with the header checksum over them; the
    version becomes 2 (Xbox). The integrity trailer covers the header, so it is sealed again (with the game's own fixed
    key values, the same for every player: no account or console is part of it). The encrypted game data is kept
    byte for byte, so the save inside is exactly the one given; the title, time, list value and percentage stay. The
    "Save Game Header" blob is made from the result (xboxsave.save_game_header) and has no slot field of its own.
    expect: the JSAV the container must hold. The result is decoded again and must give the same save."""
    h = X.parse_header(asav)
    X.check_story_header(h, len(asav))
    keys = X._need(keys)
    before, _ = X.decode(asav, keys)
    if expect is not None and before != bytes(expect):
        raise PlatformError('xbox_container_mismatch', 'the container does not hold this save')
    head = bytearray(retarget(asav[:X.HDR], slot))
    struct.pack_into('<I', head, 4, X.XBOX)
    out = X._seal(head, asav[X.HDR:h.end - X.TAG], keys)
    after, ah = X.decode(out, keys)
    if after != before or (ah.slot, ah.version, ah.index) != (slot, X.XBOX, int(slot[4:])) or \
            (ah.autosave != 0) != (slot == X.AUTOSAVE_SLOT) or out[X.HDR:-X.TAG] != asav[X.HDR:h.end - X.TAG]:
        raise PlatformError('xbox_verify_failed', 'the container moved to %s does not give the same save' % slot)
    return out
