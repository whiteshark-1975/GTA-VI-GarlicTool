# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Earlier clothing edits that aren't on the PS5 any more (1.52.0): whether the clothes an earlier edit gave Lucia or
Jason are in any save of a new download (GET /api/wardrobe-check). Nothing here writes a save.

WHY (Discord, scaryie, 6 Dec 2026, "wardrobe not loading in any saves")
  He used Unlock all clothing and added saved outfits on a "100%" save another player shared, sent it back, and the game
  showed none of it in any save, after downloading again four times. The save he sent us as "the one I used" was byte for
  byte the shared save as posted, with none of his edits (0 saved outfits, 408 of Lucia's 2,223 catalogue garments where
  Unlock all clothing leaves about 2,000). Save Garage itself showed the edits, because it showed its own edited copy.
  So the PS5 never had the edited save, or he loaded another one; nothing on the page said so. The usual causes: the
  send-back didn't finish, PS Plus auto-sync put the cloud copy back, the game's Continue loaded the Autosave, or another
  save (one from someone else) was put on the console after the edit.

HOW IT DECIDES
  The edits Save Garage saved for a save are kept with its download (app.py SAVED_EDITS, mod/<save>.edits.json), next
  to the edited copy (mod/<save>/) and the original (dec/<save>/). The newest earlier download of the same PS5 account
  whose saved edits gave at least MIN_GARMENTS catalogue garments (items.apply's 'add', clothing only: Unlock all
  clothing and single picks; given(): only those the edited copy owns and the original didn't) is the one checked. Each save of the new
  download is read as the PS5 sent it, and counts as holding those clothes when each character owns at least HELD of
  the garments added for it (the game can drop a few; a player can remove some with Remove owned clothing).
    'present':   the save that was edited holds them (nothing to say)
    'elsewhere': that save doesn't, another save of the download does (the clothes are there, in another slot)
    'missing':   no save of the download holds them
  Saved outfits aren't checked: their garments are mostly costume pieces that no save owns as items (outfits.py).

WHAT IT CAN'T SEE
  Edits made on another computer, or before a download whose folder was deleted; an original put back on purpose (the
  page says to ignore the warning then). It never says why the game hides clothes a save does hold.
"""
import guns
import items
import itemcatalog
import struct

import featurelib as fl
import money

MIN_GARMENTS = 5          # an earlier edit that added fewer garments isn't checked: too few to tell
HELD = 0.9                # the share of the added garments a save must own, per character, to count as holding them
CLOTHING = frozenset(e['id'] for e in itemcatalog.ITEMS if e['k'] == 'clothing')
WHO = tuple(k for k, _, _ in guns.CHARACTERS)


def added(edits):
    """{who: set of garment ids (int)} that a saved edit's 'items' added: catalogue clothing only."""
    out = {w: set() for w in WHO}
    choice = (edits or {}).get('items') if isinstance(edits, dict) else None
    adds = choice.get('add') if isinstance(choice, dict) else None
    for e in adds if isinstance(adds, list) else ():
        if not isinstance(e, dict) or e.get('owner') not in out or e.get('gun') is not None:
            continue
        try:
            h = items._hex(e.get('item'))
        except (ValueError, TypeError, AttributeError, fl.FeatureError):
            continue
        if '%08x' % h in CLOTHING:
            out[e['owner']].add(h)
    return out


def total(garments):
    return sum(len(v) for v in garments.values())


def _have(b):
    """{who: every item id the character has}, or None when save b's inventory can't be read."""
    try:
        _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
        return {who: items._State(invs[nth], who).have for who, _, nth in guns.CHARACTERS}
    except (fl.FeatureError, money.SaveError, struct.error, ValueError, KeyError, TypeError, IndexError):
        return None


def owned(b, garments):
    """{who: how many of garments[who] save b owns}, or None when its inventory can't be read."""
    have = _have(b)
    return None if have is None else {w: len((garments.get(w) or set()) & have[w]) for w in WHO}


def given(edits, before=None, after=None):
    """What an earlier edit gave, {who: garment ids}: the garments its saved edits asked for (added()) that the edited
    copy owns and the original didn't, when both copies can be read; else what it asked for. So a garment the save had
    already, or one the edit had no room for (money.ITEM_LIMIT), is never looked for."""
    asked = added(edits)
    old, new = (_have(before) if before else None), (_have(after) if after else None)
    if old is None or new is None:
        return asked
    return {w: {g for g in asked[w] if g in new[w] and g not in old[w]} for w in WHO}


def holds(counts, garments):
    """Whether a save's counts (owned()) hold at least HELD of what was added for each character."""
    if counts is None:
        return False
    return all(counts[w] >= HELD * len(garments[w]) for w in garments if garments[w])


def check(earlier, saves, incomplete=False):
    """earlier: {'file': the save that was edited, 'download': its download's name ("YYYYMMDD-HHMMSS"), 'garments':
    added()} or None; saves: [(file, bytes or a callable returning them)] of the new download. Returns {'status': None
    (nothing to check) | 'present' | 'elsewhere' | 'missing' | 'unchecked', 'file', 'download', 'garments' (how many were added),
    'holding': [files of the download holding them]}. Incomplete is true when there are skipped slots."""
    out = {'status': None, 'file': None, 'download': None, 'garments': 0, 'holding': []}
    if not earlier or total(earlier.get('garments') or {}) < MIN_GARMENTS:
        return out
    g = earlier['garments']
    out.update(file=earlier['file'], download=earlier['download'], garments=total(g))
    for file, data in saves:
        try:
            b = data() if callable(data) else data
        except OSError:
            incomplete = True
            continue
        counts = owned(b, g)
        if counts is None:
            incomplete = True
        elif holds(counts, g):
            out['holding'].append(file)
    out['status'] = ('present' if earlier['file'] in out['holding'] else 'elsewhere' if out['holding']
                     else 'unchecked' if incomplete else 'missing')
    return out
