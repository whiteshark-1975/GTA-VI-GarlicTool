# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Which GTA VI copies a PS5's transfer catalogue (Transfer-Metadata/metadata.db) has saves for, and where each copy is
from (GitHub issue #159).

A PS5 keeps one save folder per account and title ID: /user/home/<account>/savedata_prospero/<title>/. A player who
owns GTA VI from two PlayStation Store regions has two title IDs, so an account can have two GTA VI save folders, each
its own catalogue entry. A download, the edits and the send-back belong to one entry, so to one account and one title ID.

The title IDs: KNOWN (engine/app.py GTA_TITLES), plus any other PS5 title the catalogue itself names Grand Theft Auto VI
(app_info_tbl, an installed game). Where a copy is from is read from its content ID ("EP1004-PPSA01547_00-...", in the
catalogue's paths of the installed game): the first letter of a content ID is the store region. A title ID with no content
ID in the catalogue (the game isn't installed) falls back to SEEN, the content IDs seen on a real PS5; for any other the
region is None and the page shows the title ID only. Nothing here guesses a region.

Reads the catalogue only; any table or column a catalogue lacks (an older one, a test's) is passed over."""
import re
import sqlite3
from contextlib import closing
from pathlib import Path

KNOWN = ('PPSA01547', 'PPSA38500', 'PPSA29660')
# The store region of a content ID by its first letter. E is SIE Europe's store, which sells to Australia and New Zealand
# too, so two E copies can be a European and an Australian purchase: the page shows the title ID with the region.
REGIONS = {'U': 'americas', 'E': 'europe', 'J': 'japan', 'H': 'asia', 'K': 'korea'}
# Content IDs seen on a PS5, for a copy the catalogue has no content ID for. EP1004-PPSA01547_00-GRANDTHEFTAUTO00: the
# test PS5's catalogue (20261125). PPSA38500 and PPSA29660 have not been seen yet, so their region is not known.
SEEN = {'PPSA01547': 'EP1004-PPSA01547_00-GRANDTHEFTAUTO00'}

TITLE_RE = re.compile(r'PPSA[0-9]{5}')
CONTENT_RE = re.compile(r'(?<![A-Z0-9])([A-Z]{2}[0-9]{4})-(PPSA[0-9]{5})_[0-9]{2}-[A-Z0-9]{16}(?![A-Z0-9])')
SAVE_RE = re.compile(r'^/user/home/([0-9a-fA-F]{8})/savedata_prospero/(PPSA[0-9]{5})/?$')
NAME_RE = re.compile(r'^grand theft auto vi(?![a-z])')


def is_gta_name(name):
    """True for a game name that is GTA VI ("Grand Theft Auto VI", "Grand Theft Auto VI™"), not GTA V."""
    if not isinstance(name, str):
        return False
    return bool(NAME_RE.match(re.sub(r'\s+', ' ', re.sub(r'[™®©]', '', name)).strip().lower()))


def region_of(content_id):
    """The region key of a content ID ('europe', ...), or None when it isn't one of REGIONS."""
    return REGIONS.get(content_id[:1]) if isinstance(content_id, str) and CONTENT_RE.fullmatch(content_id) else None


def _rows(db, sql, args=()):
    try:
        return db.execute(sql, args).fetchall()
    except sqlite3.Error:                       # a table or column this catalogue doesn't have
        return []


def read(db):
    """What an open catalogue says about GTA VI: {'titles': [title IDs, KNOWN first], 'content': {title: content ID},
    'saved': {(owner, title): Unix time the PS5 last wrote that save folder}}."""
    titles = list(KNOWN)
    for title, name in _rows(db, 'SELECT title_id, title_name FROM app_info_tbl'):
        if isinstance(title, str) and TITLE_RE.fullmatch(title) and is_gta_name(name) and title not in titles:
            titles.append(title)
    content = {}
    for path, cid in _rows(db, 'SELECT path, content_id FROM dir_entry_info_tbl'):
        # the installed game's own folder first (/user/playgo/app/<content ID>/), then its patches and add-ons
        for text, rank in ((path, 0 if str(path).startswith('/user/playgo/app/') else 1), (cid, 1)):
            m = CONTENT_RE.search(text) if isinstance(text, str) else None
            if m and m.group(2) in titles and (m.group(2) not in content or rank == 0):
                content[m.group(2)] = m.group(0)
    for title, cid in SEEN.items():
        content.setdefault(title, cid)
    saved = {}
    for user, title, folder, when in _rows(db, 'SELECT user_id, title_id, path_to_title_id, last_modified_time FROM users_savedata_tbl'):
        name = folder if isinstance(folder, str) and TITLE_RE.fullmatch(folder) else title
        if isinstance(user, int) and name in titles and isinstance(when, int):
            saved[('%08x' % (user & 0xffffffff), name)] = when
    return {'titles': titles, 'content': content, 'saved': saved}


def read_file(meta):
    """read() for a catalogue file, opened read-only; the KNOWN titles alone when it can't be read."""
    try:
        with closing(sqlite3.connect(Path(meta).resolve().as_uri() + '?mode=ro', uri=True)) as db:
            return read(db)
    except (sqlite3.Error, OSError, ValueError):
        return {'titles': list(KNOWN), 'content': {}, 'saved': {}}


def copies(info, owners_titles):
    """For each (owner, title) of a download's GTA VI saves: {'title', 'region', 'contentId', 'savedAt' (Unix time or
    None)}, keyed by (owner, title)."""
    out = {}
    for owner, title in owners_titles:
        cid = info['content'].get(title)
        out[(owner, title)] = {'title': title, 'region': region_of(cid), 'contentId': cid,
                               'savedAt': info['saved'].get((owner.lower(), title))}
    return out


def save_entries(db, titles):
    """The catalogue's GTA VI save entries: [(entry ID, owner, title)] in entry order."""
    out = []
    for entry_id, path in _rows(db, 'SELECT id, path FROM dir_entry_info_tbl ORDER BY id'):
        m = SAVE_RE.match(path) if isinstance(path, str) else None
        if m and m.group(2) in titles:
            out.append((entry_id, m.group(1), m.group(2)))
    return out
