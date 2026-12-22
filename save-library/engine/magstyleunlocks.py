# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Magazine styles in the stores (Save Garage 1.57.0; collectibles2 MAGAZINE STYLES; EXPERIMENTAL, not tested on a PS5).

THE REPORT
  kzrentv (Discord feature requests, PS5, Save Garage 1.56.0): DISCOVERED STYLES read 70 / 70 after the Completion tab's
  magazine styles pick, but the styles never showed in the salon, and scanning the magazines again did nothing.

WHAT THE GAME WRITES WHEN A STYLE MAGAZINE IS SCANNED (93 distinct decrypted saves on the development machine, read
with python3 -I, nothing copied; the scan scripts stay outside the repository)
  1. The collectible entry, uniquelook<group><NNN> in UniqueCollectibles: (scan time, 5). Two game-written saves have
     real scans: saves/SARC0001 (six, each with its own time: hairstylemale003 and 005, tattoo007, 008, 015 and 017)
     and saves/SARC0002 (one, tattoo002). Every other save has none, or all 39 on one shared stamp (a bulk edit).
  2. The style's item in the unlock lists (CodeSaveBlocks 6df5d2cf / 7f587594, weaponunlocks.py): state 0 -> 15, the
     state the game gives anything it hands out (weaponunlocks GARMENTS). Nothing goes in the inventory: the style is
     then sold at the store, not given (no row of the items below in either save).
       * Hair. Jason's barber pool has exactly 7 styles and Lucia's exactly 7 that are at 0 in every save without a
         scan, the four 100% saves and the bulk-edited saves with all 39 keys found included (VIC, the mega save,
         saves/SARC0000 (2)): the 7 hairstylemale and the 7 hairstylefemale magazines. SARC0001's two hairstylemale
         scans have two of Jason's 7 at 15 (Green & Red Shards Buzz Cut 5ff9f58b, Light Blonde Wavy Spikes 8b49eecc),
         and no other save has any of the 14 at 14 or 15.
       * Make-up. Of the 69 make-up items (slot d1845892), 18 are in the lists; 10 are unlocked as the story goes and
         exactly 8 are at 0 in every save, the 100% ones included: the 8 makeup magazines (Lucia's). No save has a
         make-up magazine scanned, so these 8 rest on the count, the slot and the lock, not on a scan seen.
       * Tattoos. SARC0002's one scan (tattoo002) has one of Jason's tattoos (d443bae2) at 15 and one of Lucia's
         (44ad5a70) at 14; SARC0001's four tattoo scans have 7 of Jason's and 6 or 7 of Lucia's. All are parlour tattoos
         with no name in the English text, locked in every other save. But about 80 parlour tattoos are locked that
         way, the count per magazine isn't fixed (2 for one, about 14 for four), and no data file of the game pairs a
         magazine with its tattoos (the 39 keys are only in the story master script's hash table and in the photo
         collectible placement files). So the tattoos are NOT written: TATTOOS_KNOWN keeps the pairs seen, read only, for dev_scratch/research/magstyles.md.
  3. The game does not work the unlock out from the entry: in every bulk-edited save with all 39 keys found, the 14
     hairstyles and the 8 make-up looks are still at 0. That is the 1.56.0 bug: the pick wrote the entries (so the
     checklist reads 70 / 70 and a scan counts as done already), but never the unlock, so the salon shows nothing and
     a scan can't give it any more.

WHICH ITEM EACH MAGAZINE GIVES isn't known for hair and make-up either (SARC0001 shows which two items its two Jason
scans gave, not which scan gave which). So a group's items are unlocked only once every magazine of the group is found:
then every one of them has been scanned, and the game would hold all of the group's items unlocked.

WHAT IT CHANGES (unlock(b, groups)): for each group of GROUP_ITEMS whose keys are all found (stateFlags 5 or 7), every
item whose state lacks the unlocked bit (2) gets state | 15 (0 -> 15, as the game writes it). Nothing is added, moved or
lowered; an item already unlocked is left as it is, so applying it again changes nothing. Checked as weaponunlocks
checks its edit: every changed list parses to the original with exactly those states changed, every other section byte
for byte the same, and reading back finds each item unlocked.
REFUSED: unlock_layout (the lists aren't as the game writes them, or one of the 22 items isn't listed: every save here
lists all 22), verify_failed.
"""
import json
from collections import defaultdict

import challenges
import featurelib as fl
import weaponunlocks as W

UNLOCKED_BIT = 2
OWNED = 15
# magazine group (collectibles2.MAGSTYLE_GROUPS) -> (character, the store items its magazines unlock)
GROUP_ITEMS = {
    'hairstylemale': ('jason', (0x684bd597, 0x5ff9f58b, 0x8b49eecc, 0x30d31103, 0x6a8a0aab, 0x55ea8b7b, 0x317da28b)),
    'hairstylefemale': ('lucia', (0x69d7cbbd, 0x27cb6724, 0x254bc70b, 0xcdb118a2, 0xacbf2958, 0x61adddbe, 0xbd5de29f)),
    'makeup': ('lucia', (0xa0e11195, 0x6b2b262a, 0x6b9e2714, 0x7da64b20, 0xd7286217, 0x034eba97, 0xc45dd88e, 0x23a9fb35)),
}
GROUPS_NOT_WRITTEN = ('tattoo',)
# tattoos seen unlocked by real scans (read only, research): save -> (keys scanned, items 0 -> 14/15)
TATTOOS_KNOWN = {
    'SARC0002': (('tattoo002',), (0xd443bae2, 0x44ad5a70)),
    'SARC0001': (('tattoo007', 'tattoo008', 'tattoo015', 'tattoo017'),
                 (0x10dd7bdb, 0xf95b8c2f, 0x8da6a7f3, 0x83faae71, 0xce36d9c4, 0x216ded8c, 0x69a2f0d6,
                  0x3a811293, 0x7f7d4848, 0xd74b5511, 0x651074d4, 0x555b89ff, 0x4971d02c, 0xbf2b17c7)),
}
LABEL = 'Magazine styles unlocked in the stores'


def _new(old):
    return old if old & UNLOCKED_BIT else old | OWNED


def status(s, complete):
    """{group: {'character', 'items', 'unlocked', 'locked': [hex], 'complete'}} for the written groups. s: fl.Save;
    complete: {group: every magazine of it found}. Raises FeatureError('unlock_layout')."""
    found, _ = W._lists(s)
    out = {}
    for g, (who, ids) in GROUP_ITEMS.items():
        if any(k not in found for k in ids):
            raise fl.FeatureError('unlock_layout')
        locked = [k for k in ids if not found[k][2] & UNLOCKED_BIT]
        out[g] = {'character': who, 'items': len(ids), 'unlocked': len(ids) - len(locked),
                  'locked': [fl.hexid(k) for k in locked], 'complete': bool(complete.get(g))}
    return out


def unlock(b, groups):
    """Unlock the items of each group named in groups (complete groups only: the caller checks the keys). ->
    (new bytes, log). Nothing to do: (b, [])."""
    s = fl.Save(b)
    found, lists = W._lists(s)
    todo = {}
    for g in groups:
        for k in GROUP_ITEMS[g][1]:
            if k not in found:
                raise fl.FeatureError('unlock_layout')
            n, pos, old = found[k]
            if _new(old) != old:
                todo[k] = (n, pos, old, _new(old), g)
    if not todo:
        return b, []
    per = defaultdict(list)
    for k, (n, pos, old, new, _) in todo.items():
        per[n].append((pos, old, new))
    expect = {}
    for n, edits in per.items():                    # each list's states joined again, so a token may change width
        txt = s.secs[n]
        span, toks = lists[n]
        if span is None:
            raise fl.FeatureError('verify_failed')
        toks = list(toks)
        doc = json.loads(txt)
        data = doc[fl.CODE][fl.key(s.ents[n][0])][W.K_STATES]['$data']
        for pos, old, new in edits:
            if toks[pos] != b'%d' % old or data[pos] != old:
                raise fl.FeatureError('verify_failed')
            toks[pos], data[pos] = b'%d' % new, new
        s.secs[n] = txt[:span[0]] + b','.join(toks) + txt[span[1]:]
        expect[n] = doc
    out = s.build()
    challenges._verify(b, out, expect)
    found2, _ = W._lists(fl.Save(out))
    if any(found2.get(k, (None, None, 0))[2] != new for k, (_, _, _, new, _) in todo.items()):
        raise fl.FeatureError('verify_failed')
    by_group = defaultdict(list)
    for k, v in todo.items():
        by_group[v[4]].append(k)
    return out, [{'what': 'magazine_styles_unlocked', 'experimental': True, 'label': LABEL, 'from': '', 'to': len(todo),
                  'groups': {g: [fl.hexid(k) for k in ks] for g, ks in sorted(by_group.items())},
                  'states': {fl.hexid(k): list(v[2:4]) for k, v in todo.items()}}]
