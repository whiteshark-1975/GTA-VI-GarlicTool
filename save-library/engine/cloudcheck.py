# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Check my saves for cloud problems (1.51.0): what an older send-back may have left in the saves of a download, which a
PS Plus cloud copy then fails to download back with CE-100028-1 ("not enough free space").

WHAT A SEND-BACK BEFORE 1.49.0 OR 1.50.0 COULD LEAVE BEHIND, SLOT BY SLOT
  * unpacked (fixed in 1.49.0, encsave.roomy_chives): when an edited save didn't fit its template's file, GarlicSaves
    packed it uncompressed, about 3.2 times what the game writes (SARC0006: 597,872 bytes to 1,886,384). Such a slot
    keeps that shape until it is sent back again: its container stores the save uncompressed (the header's stored
    length about its decoded length, where the game's are about 0.31 of it).
  * extra room (1.49.0 shrinks it): a save file far bigger than the save packed needs, the zeros an unpacked save left.
    roomy_chives cuts it to its size on the next send-back, as far as the container allows.
  * allocation (fixed in 1.50.0, encsave.normalize_allocation, someasshole's finding): an image one SYSTEM_BLOCKS region
    bigger than its param.sfo declares. 1.50.0 makes param.sfo declare the image when it is the known pattern; any
    other mismatch is never guessed at and stays as it is.
  * oversized: an image bigger than the game's own for its kind (a manual save 8 MiB, the Autosave 20 MiB). Save
    Garage never changes an image's size; an oversized one came from somewhere else (another editor, or GarlicSaves
    before the size check), and only its param.sfo can be made to match it.
  A whole cloud copy is about the sum of its images: the Autosave (20 MiB) and up to 15 manual saves (8 MiB each), so
  about 140 MiB with all 15, plus the small Player and settings saves. A total within that isn't too big as a whole:
  what can go wrong is inside a slot, which the PS5 checks against what its param.sfo declares when it downloads.

WHAT IT CHANGES: nothing. check() reads the decrypted folders of a download (dec/<image>) and the encrypted images
(orig/<image>). The fix is app.py's job_repack: each flagged slot re-encrypted from its own decrypted folder, with the
save file unchanged, through the send-back's own steps (make_room, normalize_allocation), then sent back as usual.
"""
import os
import struct

import encsave
import xboxsave

BLOCK = encsave.PFS_BLOCK
NORMAL_BLOCKS = {'manual': 128, 'autosave': 320}         # 64 + 64 and 160 + 160, as the game writes them
FULL_SET_BYTES = (NORMAL_BLOCKS['autosave'] + 15 * NORMAL_BLOCKS['manual']) * BLOCK     # 20 + 15 x 8 MiB
UNPACKED_RATIO = 0.9          # stored / decoded: the game's are about 0.31, an unpacked save's 1.0
ROOM_FACTOR = 2               # a save file more than twice the size roomy_chives would give it


def kind_of(image):
    return 'autosave' if image == encsave.AUTOSAVE_IMAGE else 'manual'


def _container(top, inner):
    """The save container in top/chives.dat: {'file': the save file's length, 'end': the container's own end, 'stored',
    'decoded', 'packed': whether it is stored compressed, 'want': about the length roomy_chives gives the file (None for
    the Autosave's fixed 2 MiB file and for an unpacked save)}, or None when there is no container to read. A download's
    container holds its save file as it is, so a packed one's own end is what the save packs to: the room is worked out
    from it as encsave.slot_for does, without packing the save again (that takes seconds a slot)."""
    try:
        with open(os.path.join(top, 'chives.dat'), 'rb') as f:
            chives = f.read()
    except OSError:
        return None
    where = encsave._slayer_asav(chives)
    if where is None:
        return None
    start, size = where
    try:
        h = xboxsave.parse_header(chives[start:start + size])
    except (xboxsave.XboxSaveError, struct.error):
        return None
    if not h.decoded or not xboxsave.HDR < h.end <= size:
        return None
    packed = h.clear < h.decoded * UNPACKED_RATIO
    want = None
    if packed and inner != 'memory.dat':
        want = h.end + max(encsave.SLOT_SLACK, h.end // encsave.SLOT_MARGIN)
        want += -want % 16
    return {'file': size, 'end': h.end, 'stored': h.clear, 'decoded': h.decoded, 'packed': packed, 'want': want}


def _image_bytes(top, image_path):
    """The encrypted image's size: the downloaded file's, else what chives.json says it had."""
    if image_path:
        try:
            return os.path.getsize(image_path)
        except OSError:
            pass
    return encsave.image_size_of(top)


def check_slot(image, top, image_path=None):
    """One slot's findings: {'file', 'kind', 'imageBytes', 'normalBytes', 'declaredBytes', 'allocation', 'container',
    'problems': [{'code', 'fixable'}], 'flagged', 'fixable'}. Problem codes: unpacked, room, allocation_repair (the
    known pattern 1.50.0 repairs), allocation_mismatch (one it doesn't), oversized (bigger than the game's own image
    for its kind). A slot is fixable by a re-pack when every one of its problems is."""
    kind = kind_of(image)
    inner = encsave.inner_name(image)
    out = {'file': image, 'kind': kind, 'imageBytes': _image_bytes(top, image_path),
           'normalBytes': NORMAL_BLOCKS[kind] * BLOCK, 'declaredBytes': None, 'allocation': None, 'container': None,
           'problems': []}
    try:
        alloc = encsave.check_allocation(top)
    except encsave.EncSaveError as e:
        alloc = {'status': 'mismatch', 'why': e.detail}
    out['allocation'] = alloc['status']
    if 'savedata' in alloc:
        out['declaredBytes'] = (alloc['savedata'] + alloc['system']) * BLOCK
    problems = []
    c = _container(top, inner)
    out['container'] = c
    if c is not None:
        if not c['packed']:
            problems.append({'code': 'unpacked', 'fixable': True})
        elif c['want'] is not None and c['file'] > ROOM_FACTOR * c['want']:
            problems.append({'code': 'room', 'fixable': True})
    if alloc['status'] == 'repair':
        problems.append({'code': 'allocation_repair', 'fixable': True})
    elif alloc['status'] == 'mismatch':
        problems.append({'code': 'allocation_mismatch', 'fixable': False})
    img = out['imageBytes']
    if img is not None and img > out['normalBytes']:
        # an image bigger than the game's own: a re-pack never changes its size, it only makes param.sfo declare it
        # (allocation_repair, the one pattern a PS5 test showed fixed). One that declares its size already ('ok') has
        # nothing left for a re-pack to change, so it stays flagged and isn't offered one (PR #146; a PS Plus copy
        # re-packed on 1.52.0 still failed to download, with CE-107174-0 instead of CE-100028-1)
        problems.append({'code': 'oversized', 'fixable': alloc['status'] == 'repair'})
    out['problems'] = problems
    out['flagged'] = bool(problems)
    out['fixable'] = bool(problems) and all(p['fixable'] for p in problems)
    return out


def check(slots, orig_dir, lib_dir=None):
    """Every slot of a download: slots is [(image name, its decrypted folder, modified)], orig_dir the folder of the
    downloaded encrypted images. A slot already re-encrypted in this session (modified: edited, or re-packed) went
    through the 1.49.0 and 1.50.0 steps, so it is reported as such ('repacked') and not checked again, except for its
    size: an image in the transfer library bigger than the game's own stays flagged 'oversized' (not fixable), as a
    re-pack keeps an image's size. lib_dir, when given, is the title's folder in the transfer library, for those sizes
    and the size of everything the PS5 gets back. Returns
    {'slots', 'flagged', 'fixable', 'totalBytes', 'fullSetBytes'}."""
    rows = []
    for image, top, modified in slots:
        if modified:
            kind = kind_of(image)
            normal = NORMAL_BLOCKS[kind] * BLOCK
            size = None
            if lib_dir:
                try:
                    size = os.path.getsize(os.path.join(lib_dir, image))
                except OSError:
                    pass
            oversized = size is not None and size > normal
            problems = [{'code': 'oversized', 'fixable': False}] if oversized else []
            rows.append({'file': image, 'kind': kind, 'imageBytes': size, 'normalBytes': normal,
                         'repacked': True, 'problems': problems, 'flagged': oversized, 'fixable': False})
            continue
        row = check_slot(image, top, os.path.join(orig_dir, image) if orig_dir else None)
        row['repacked'] = False
        rows.append(row)
    total = None
    if lib_dir and os.path.isdir(lib_dir):
        total = sum(os.path.getsize(os.path.join(lib_dir, f)) for f in os.listdir(lib_dir)
                    if f.startswith('sdimg_') and os.path.isfile(os.path.join(lib_dir, f)))
    return {'slots': rows, 'flagged': sum(r['flagged'] for r in rows), 'fixable': sum(r['fixable'] for r in rows),
            'totalBytes': total, 'fullSetBytes': FULL_SET_BYTES}


def public(report):
    """The report for the page: per slot its file, kind, sizes and problem codes, nothing about the account."""
    keep = ('file', 'kind', 'imageBytes', 'normalBytes', 'declaredBytes', 'allocation', 'repacked', 'flagged', 'fixable')
    slots = []
    for r in report['slots']:
        x = {k: r.get(k) for k in keep}
        x['problems'] = [p['code'] for p in r['problems']]
        x['unfixable'] = [p['code'] for p in r['problems'] if not p['fixable']]
        c = r.get('container')
        x['saveFileBytes'] = c['file'] if c else None
        x['packedBytes'] = c['want'] if c else None
        slots.append(x)
    return dict(report, slots=slots)
