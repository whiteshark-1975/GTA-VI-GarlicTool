# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""When a PS5 save was last written: each save's savedAt, so the page can show it (docs/API.md, "savedAt").

The PS5 keeps one "last saved" time per save, and two copies of it reach Save Garage:
- in the save's own param.sfo, read from the decrypted copy: PARAMS, a 1024-byte value, holds it at 0x68 as a 64-bit
  Unix time in whole seconds. It is the save's modification time (the PS5 SDK's SceSaveDataParam.mtime), the time the
  PS5's own list of saved data shows;
- in the header the PS5 sends before each file of a download (GFP5, kept as "header" in the entry's manifest.json): the
  file's modification time, a 64-bit Unix time at 0xD0. It is the same second.
On 83 saves of 10 downloads both agree, the Autosave is always the newest, and a save Save Garage edited and sent back
keeps its time: the PS5 writes it back with the time in the header it is sent with.

param.sfo comes first. The header stands in when a save's param.sfo can't give a time, and gives one to a save left out
of the download as unreadable (it needs no decrypt). Anything that can't be read or lies outside 2020 to 2099 is unknown:
None, never an error.
"""
import calendar
import datetime
import json
import re
import struct
from pathlib import Path

PARAMS_MTIME = 0x68                                     # in param.sfo's PARAMS
HEADER_SIZE, HEADER_MAGIC, HEADER_MTIME = 1304, 0x35504647, 0xD0   # the GFP5 header: "GFP5", the file's mtime
EARLIEST, LATEST = 1577836800, 4102444800               # 2020-01-01 and 2100-01-01, UTC: anything else is no save time
ISO = '%Y-%m-%dT%H:%M:%SZ'
ISO_RE = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z')


def iso(t):
    """A Unix time in whole seconds as ISO 8601 in UTC ("2026-11-27T14:02:34Z"), or None when it isn't one between 2020
    and 2099."""
    if isinstance(t, bool) or not isinstance(t, int) or not EARLIEST <= t < LATEST:
        return None
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime(ISO)


def checked(value):
    """value when it is a savedAt as iso() writes it (kept on disk and read back), else None."""
    if not isinstance(value, str) or not ISO_RE.fullmatch(value):
        return None
    try:
        t = calendar.timegm(datetime.datetime.strptime(value, ISO).timetuple())
    except ValueError:                                  # 2026-02-30 and the like
        return None
    return value if iso(t) == value else None


def from_params(params):
    """The save time in param.sfo's PARAMS value (bytes, as app.sfo_fields gives it), or None."""
    if not isinstance(params, (bytes, bytearray)) or len(params) < PARAMS_MTIME + 8:
        return None
    return iso(struct.unpack_from('<Q', params, PARAMS_MTIME)[0])


def from_header(header):
    """The file's modification time in a GFP5 header (hex, as manifest.json keeps it), or None."""
    try:
        h = bytes.fromhex(header)
    except (TypeError, ValueError):
        return None
    if len(h) != HEADER_SIZE or struct.unpack_from('<I', h)[0] != HEADER_MAGIC:
        return None
    return iso(struct.unpack_from('<Q', h, HEADER_MTIME)[0])


def header_times(lib, entry_id):
    """{file name: savedAt or None} from the headers of a download's entry: its own manifest.json, else the library's.
    {} when neither can be read."""
    entry_id = str(entry_id)
    if not re.fullmatch(r'[0-9]{1,10}', entry_id):      # an entry ID is a number (it names a folder here)
        return {}
    meta = Path(lib) / 'Transfer-Metadata'
    for path in (meta / entry_id / 'manifest.json', meta / 'manifest.json'):
        try:
            rows = json.loads(path.read_text('utf-8'))[entry_id]['files']
            return {r['file']: from_header(r.get('header')) for r in rows if isinstance(r, dict) and isinstance(r.get('file'), str)}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return {}


def fill_from_headers(slots, lib, entry_id):
    """Give each slot (a dict with 'file') that has no savedAt yet its header's time, where the download has one."""
    if not any(s.get('savedAt') is None for s in slots):
        return
    times = header_times(lib, entry_id)
    for s in slots:
        if s.get('savedAt') is None:
            s['savedAt'] = times.get(s['file'])
