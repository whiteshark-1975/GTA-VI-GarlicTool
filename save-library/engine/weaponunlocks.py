# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Make weapon variants a character owns equippable, and garments a character owns visible: their state in the save's
unlock lists (Save Garage feature module, used by items.apply, guns.apply and the Wardrobe and gear section's "Make
added weapon variants equippable").

THE BUG (1.44.0 and earlier)
  A weapon variant (an edition, character or reward kit such as "Donnie's H&L .38") added by Save Garage got its
  inventory row under the gun, so the game listed it under Progress > Weapons > Variants, but the weapon locker
  wouldn't equip it. Necrul (on Discord, 3 Dec 2026) compared his saves: the rows were right, but in the unlock list
  (CodeSaveBlocks section 6df5d2cf, UnlockItemPackedDataArray) the state of the two variants he had added was still 0.
  He changed both from 0 to 15, the state his own variants had, and both became equippable on his PS5. That 0 -> 15
  is what this module writes. PS5-confirmed by Necrul for those two variants (d6587a06 "Donnie's H&L .38" and
  520e3438 "DWNPLY's K17"), for Lucia and Jason.

THE UNLOCK LISTS (what the owner's game-written saves prove; dev_scratch/variant_unlock_states.py, 22 different saves
from dev_scratch/testdata, backups/*/decrypted-original, research_scratch/leonida and research_scratch/timestamps)
  * Four CodeSaveBlocks sections, each an UnlockItemHashArray (int_array of ids, $0xc17a88eb), an
    UnlockItemPackedDataArray (char_array, one state per id, $0xd681b464) and a BlockIndex ($0x56585b94): 6df5d2cf
    (BlockIndex 0, 1,611 to 1,666 ids), 7f587594 (BlockIndex 1, 1,444 to 1,481), 038b7dfc and 84ca8078 (2 and 3,
    always empty).
  * They are split by id, not by character: no id is in both lists in any save, each id appears once, and the items
    Lucia owns and the items Jason owns are in both lists. So there is one state per id for the whole save (the
    research note saying 6df5d2cf is Lucia's and 7f587594 Jason's is wrong). Which list an id goes in can't be worked
    out from the id (bit 15 of it agrees for 97% of ids only), and the game puts new ids in the middle of a list, not
    at the end.
  * A weapon variant (a weapon kit that isn't a gun's base kit) the characters own has state 15, every time: 16
    variants, 250 times in the 22 saves, none at another state and none missing from the lists. A variant nobody owns
    is at 0 (1,960 times), 1 (12 times: the two bonus editions, before they were collected) or 14 (17 times: one
    unnamed kit, fa12e791), never 15. So the state follows ownership exactly: Donnie's H&L .38 is 0 in the 4 saves
    without it and 15 in the 18 that have it.
  * Other kinds don't follow ownership, so they are left alone: base kits are 14 whether owned or not (262 owned at
    14, 79 at 15, one owned at 0), guns are 14 in the shops' lists whether owned or not and 15 or 6 for some the story
    gives (an owned speargun at 0), the few weapon parts in the lists are at 0 even when owned (36 times; most parts
    aren't listed), camos are 0, 14 or 15 without anyone owning them (one owned camo at 14, another owned and in
    neither list), and metal finishes are in neither list at all.
  * The states are bit flags (0, 1, 2, 5, 6, 9, 11, 13, 14, 15, 18, 30 are seen; a cheat is unlocked by bit 2,
    challenges.py), so an owned variant gets state | 15: 0 and 1 become 15, and any higher bit stays as it is.
  Third-party edited saves (weak evidence only) hold exactly this bug: 132 owned variants at 0 next to 202 at 15.

GARMENTS (1.45.0 and earlier)
  A garment Save Garage adds gets its wardrobe row only. Where the garment's id is in an unlock list at state 0, the
  game doesn't show it: a player's 13 watches with a wardrobe row and state 0 (added by an editor) were missing on a
  PS5, and after earlier edits and 1.44.1's "add every garment" 138 owned garments of that save were at 0, which
  1.44.1 and 1.45.0 leave as they are. What the saves show (one player's saves and an unrelated game-written save, story 97 %):
  * In the game-written save no owned garment is at 0: 89 of its 219 owned garments are listed, at 14 (7), 15 (81)
    and 31 (1); the other 130 are in neither list. Garments nobody owns are at 0, 2, 14 or 15 there. So an owned
    garment is often unlisted (nothing to do: the game decides where an id goes), but never listed at 0.
  * The game itself writes 0 -> 15 when it hands out a garment: the basketball reward (100 hoops) moved tank top,
    shorts and sneakers of both characters 0 -> 15 between two saves of the same player.
  * The same 0 -> 15 written for those 138 garments: the game loaded and wrote the save on a PS5 again and kept all
    138 as they were (129 at 15), except 9 it moved on to 14 itself (5 of them watches), as it did with 7 other
    garments and a piercing that were at 15; nothing else in the lists changed.
  * Checked on merge (pull request #100, Flailes) against the owner's saves: in every played save the owned garments
    that are listed are at 14, 15 or 30, never 0, while unowned ones are at 0 or 15. The game's autosave of an edit that
    gave each character every garment (rows only; research_scratch/leonida saves-2326) has 168 owned garments at 0
    and 177 at 1: the game keeps the state an edit leaves rather than correcting it, so Save Garage has to write it.
    Whether those 168 showed in the wardrobe wasn't recorded; the contributor's 13 watches at 0 didn't.
  So an owned garment (the catalogue's clothing, a row of it anywhere in a character's inventory) at state 0 becomes 15,
  as the game hands one out. Other states of garments are left alone (14 and 31 are owned states the game writes, and
  no owned garment at 1 or 2 has been seen), and a garment in neither list stays unlisted.

WHAT IT CHANGES
  apply(b): for every weapon variant either character owns (VARIANT_KITS: a row of the kit anywhere in Lucia's or
  Jason's inventory) whose state isn't 15 yet, the state becomes state | 15; for every garment either character owns
  (GARMENTS) at state 0, the state becomes 15. Only those state tokens are rewritten in the lists' text; nothing is
  added, moved or lowered. A variant in neither list is left alone (the game decides where an id goes and its owned
  variants are always listed), and named in the log as unlisted; a garment in neither list is left alone silently.
  Checked after: every changed section parses to the original with exactly those states changed, every other section
  is byte for byte the same (challenges._verify), and reading the save again finds nothing left to raise; applying
  it again changes nothing. items.apply and guns.apply call it after their own edit, so a variant they add (and any
  added earlier) is equippable straight away, and a garment items.apply adds is shown; the Wardrobe and gear section
  offers it on its own for saves edited by an older version (savedit edit 'fixVariants', which raises the garments
  too).

A VARIANT NOBODY HOLDS ANY MORE (1.57.0; zymdog on Discord, 10 Dec 2026: the game still crashed with the Fairview
  Kalinga .50 after Reset to the standard kit)
  Add all for one gun (Weapon parts) gave the Kalinga .50 its Convict and Black Eagle Import kits, and this module put
  both at 15, as every owned variant is. gungear.py's Remove and Reset took the kit rows out again, but the states
  stayed at 15: a variant marked owned with no row of it anywhere, which the game-written saves never hold (10 saves,
  all 21 inventories each: 914 variants nobody holds at 0, and only fa12e791, the unnamed kit the game itself moves
  between 14 and 15, otherwise). Whether that is what the game trips on isn't known. Now a weapon variant at state 15
  (bits 0 to 3 set) that no inventory of the save holds a row of goes back to state & ~15 (0 from 15), as an unowned
  one is: after gungear.apply, after every items and guns edit (after_edit), and with "Make added weapon variants
  equippable" (status 'stale': how many) for a save an earlier version left so. fa12e791 is left alone, and so is
  every variant when an inventory can't be read.

REFUSED (FeatureError): unlock_layout (a section naming either key doesn't hold both once at the top of its payload,
as an int_array and a char_array of the same length; an id twice; a state that isn't 0-255), verify_failed.
A save with no unlock lists, or no inventory Save Garage can read, has nothing to raise.

RISK: PS5-confirmed by Necrul for the 0 -> 15 of two variants; the state the game itself gives every owned variant.
Garments: the 0 -> 15 the game writes when it hands one out, kept by the game for 138 garments on a PS5 (see GARMENTS).
"""
import json
from collections import defaultdict

import challenges
import featurelib as fl
import guns
import itemcatalog
import money

FEATURE = 'variant_unlock'
OWNED = 15                                                      # the state of every variant the characters own
K_IDS, K_STATES = challenges.K_UNLOCK_IDS, challenges.K_UNLOCK_STATES     # c17a88eb, d681b464
_KEYS = challenges._UNLOCK_KEYS
# the variants Necrul added and saw equippable on his PS5 after this module's 0 -> 15 (THE BUG): Donnie's H&L .38 and
# DWNPLY's K17; the page marks them tested where it offers weapon variants (the Guns tab's Character and edition weapons)
PS5_CONFIRMED = frozenset({0xd6587a06, 0x520e3438})
LABEL = 'Weapon variants made equippable'
GARMENT_LABEL = 'Owned garments shown in the wardrobe'
# weapon kits that aren't a gun's base kit: editions, bonus, character, reward and shop kits (the catalogue's
# weapon_kit items without 'b'); this covers every kit gunvariants.VARIANTS, NAMED_VARIANTS and the gun recipes add
VARIANT_KITS = frozenset(int(e['id'], 16) for e in itemcatalog.ITEMS if e['k'] == 'weapon_kit' and not e.get('b'))
# garments: the catalogue's clothing (the wardrobe list's items, not the game's own piercings); owned ones at state 0
# are hidden in the wardrobe (see GARMENTS)
GARMENTS = frozenset(int(e['id'], 16) for e in itemcatalog.ITEMS if e['k'] == 'clothing')
# a variant the game itself puts at 14 or 15 while nobody holds it (A VARIANT NOBODY HOLDS ANY MORE): never lowered
GAME_UNHELD = frozenset({0xfa12e791})
STALE_LABEL = 'Weapon variants no longer held, no longer marked owned'


def _lists(s):
    """Every unlock list of save s: ({id: (section index, position, state)}, {section index: (span of the states'
    "$data" inside or None, [state tokens])}). Raises FeatureError('unlock_layout')."""
    found, lists = {}, {}
    try:
        for n, (e, t) in enumerate(zip(s.ents, s.secs)):
            if not any(k in t for k in _KEYS):
                continue
            if any(t.count(k) != 1 for k in _KEYS):
                raise fl.FeatureError('unlock_layout')
            mem = {k: a for k, a, _ in fl.members(t, fl.walk(t, fl.CODE, fl.key(e[0]))[0])}
            _, ids = challenges._typed(t, mem[K_IDS], 'int_array')
            span, states = challenges._typed(t, mem[K_STATES], 'char_array')
            if len(ids) != len(states):
                raise fl.FeatureError('unlock_layout')
            for i, tok in enumerate(ids):
                if not challenges._INT.fullmatch(tok) or not -0x80000000 <= int(tok) <= fl.M32:
                    raise fl.FeatureError('unlock_layout')
                u = int(tok) & fl.M32
                if u in found or not challenges._BYTE.fullmatch(states[i]) or int(states[i]) > 255:
                    raise fl.FeatureError('unlock_layout')
                found[u] = (n, i, int(states[i]))
            lists[n] = (span, states)
    except (fl.FeatureError, KeyError, ValueError, IndexError, TypeError):
        raise fl.FeatureError('unlock_layout')
    return found, lists


def owned(s):
    """{variant kit or garment id: (characters who own it)}: a row of it anywhere in a character's inventory. A
    character whose inventory Save Garage can't read counts for nothing."""
    out = defaultdict(list)
    try:
        _, invs = guns._inventories(s.text(money.SEC_INV))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {}
    for who, _, nth in guns.CHARACTERS:
        try:
            rows = guns._view(invs[nth], who)['rows']
        except (fl.FeatureError, IndexError, KeyError, TypeError):
            continue
        for k in sorted({r['item'] for r in rows} & (VARIANT_KITS | GARMENTS)):
            out[k].append(who)
    return {k: tuple(v) for k, v in out.items()}


def held(s):
    """Every item id a row of any inventory of the save holds (all 21, not only Lucia's and Jason's: a stash or a car
    may hold a kit), or None when an inventory can't be read."""
    try:
        _, invs = guns._inventories(s.text(money.SEC_INV))
        out = set()
        for inv in invs:
            for L in guns.LISTS:
                if not isinstance(inv, dict) or L not in inv:
                    continue
                col = inv[L][money.K_ITEM]
                vals = col if isinstance(col, list) else col.get('$data', [])
                out |= {int(v) & fl.M32 for v in vals}
        return out
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        return None


def _stale(found, s, have):
    """{variant id: (section index, position, old, new)}: the variants at state 15 nobody holds a row of any more, back
    to state & ~15 (A VARIANT NOBODY HOLDS ANY MORE)."""
    cand = [k for k, (_, _, v) in found.items() if k in VARIANT_KITS and k not in GAME_UNHELD and k not in have
            and v & OWNED == OWNED]
    if not cand:
        return {}
    rows = held(s)
    if rows is None:
        return {}
    return {k: found[k][:2] + (found[k][2], found[k][2] & ~OWNED) for k in cand if k not in rows}


def _plan(s):
    """(owned variants and garments, {id: (section index, position, old, new)} to raise or, for a variant nobody holds
    any more, to lower (_stale), [unlisted variant ids], lists)."""
    have = owned(s)
    if not have:                                    # nothing to raise: only a variant nobody holds may need lowering
        try:
            found, lists = _lists(s)
        except fl.FeatureError:
            return have, {}, [], {}
        stale = _stale(found, s, have)
        return have, stale, [], lists if stale else {}
    found, lists = _lists(s)
    todo, unlisted = {}, []
    for k in sorted(have):
        if k not in found:
            if k in VARIANT_KITS:                   # an unlisted garment is normal (see GARMENTS)
                unlisted.append(k)
            continue
        n, pos, old = found[k]
        new = old | OWNED if k in VARIANT_KITS else (OWNED if old == 0 else old)
        if new != old:
            todo[k] = (n, pos, old, new)
    todo.update(_stale(found, s, have))
    return have, todo, unlisted, lists


def status(b):
    """What the Wardrobe and gear section shows: {'count': owned variants not yet equippable, 'ids': [hex], 'owned':
    owned variants, 'unlisted': owned variants in neither list, 'garments': owned garments hidden at state 0,
    'problem': None or a refusal code}. Read only."""
    empty = {'count': 0, 'ids': [], 'owned': 0, 'unlisted': 0, 'garments': 0, 'stale': 0, 'staleIds': []}
    try:
        s = fl.Save(b)
        have, todo, unlisted, _ = _plan(s)
    except fl.FeatureError as e:
        return dict(empty, problem=str(e))
    except (money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return dict(empty, problem='unlock_layout')
    variants = [k for k in todo if k in VARIANT_KITS and todo[k][3] > todo[k][2]]
    stale = [k for k in todo if k in VARIANT_KITS and todo[k][3] < todo[k][2]]
    return {'count': len(variants), 'ids': [fl.hexid(k) for k in variants],
            'owned': sum(1 for k in have if k in VARIANT_KITS), 'unlisted': len(unlisted),
            'garments': len(todo) - len(variants) - len(stale), 'stale': len(stale), 'staleIds': [fl.hexid(k) for k in stale],
            'problem': None}


def apply(b, choice=True):
    """choice: true (or {'variants': 'owned'}) -> (new bytes, log). Every weapon variant a character owns gets
    state | 15 in the unlock lists, and every garment a character owns at state 0 gets 15; nothing else changes, and
    applying it again changes nothing."""
    if choice is not True and choice != {'variants': 'owned'}:
        raise fl.FeatureError('bad_request')
    return _apply(b)


def _apply(b, only_unheld=False):
    """apply(b), or with only_unheld only the variants nobody holds any more lowered (after_removal)."""
    s = fl.Save(b)
    have, todo, unlisted, lists = _plan(s)
    if only_unheld:
        todo = {k: v for k, v in todo.items() if k in VARIANT_KITS and v[3] < v[2]}
    if not todo:
        return b, []
    per = defaultdict(list)
    for k, (n, pos, old, new) in todo.items():
        per[n].append((pos, old, new))
    expect = {}                                     # section index -> the parsed section it must become
    for n, edits in per.items():                    # each list's states joined again, so a token may change width
        txt = s.secs[n]
        span, toks = lists[n]
        if span is None:
            raise fl.FeatureError('verify_failed')
        toks = list(toks)
        doc = json.loads(txt)
        data = doc[fl.CODE][fl.key(s.ents[n][0])][K_STATES]['$data']
        for pos, old, new in edits:
            if toks[pos] != b'%d' % old or data[pos] != old:
                raise fl.FeatureError('verify_failed')
            toks[pos], data[pos] = b'%d' % new, new
        s.secs[n] = txt[:span[0]] + b','.join(toks) + txt[span[1]:]
        expect[n] = doc
    out = s.build()
    challenges._verify(b, out, expect)
    s2 = fl.Save(out)                               # read back: each one at its new state, nothing left to raise
    found2, _ = _lists(s2)
    _, todo2, _, _ = _plan(s2)
    if only_unheld:
        todo2 = {k: v for k, v in todo2.items() if k in VARIANT_KITS and v[3] < v[2]}
    if todo2 or any(found2.get(k, (None, None, None))[2] != new for k, (_, _, _, new) in todo.items()):
        raise fl.FeatureError('verify_failed')
    log = []
    for label, part in ((LABEL, [k for k in todo if k in VARIANT_KITS and todo[k][3] > todo[k][2]]),
                        (GARMENT_LABEL, [k for k in todo if k not in VARIANT_KITS]),
                        (STALE_LABEL, [k for k in todo if k in VARIANT_KITS and todo[k][3] < todo[k][2]])):
        if part:
            log.append({'what': 'items', 'step': FEATURE if label != STALE_LABEL else 'variant_unheld', 'label': label,
                        'from': '', 'to': len(part), 'ids': [fl.hexid(k) for k in part],
                        'states': {fl.hexid(k): list(todo[k][2:]) for k in part},
                        'owners': {fl.hexid(k): list(have.get(k, ())) for k in part}})
    log[0]['unlisted'] = [fl.hexid(k) for k in unlisted]
    log[0]['bytes'] = len(out) - len(b)
    return out, log


def after_removal(b):
    """For gungear.apply (1.57.0): every weapon variant nobody holds a row of any more back from state 15 (A VARIANT
    NOBODY HOLDS ANY MORE), nothing else; (b, []) when the save's unlock lists aren't as expected."""
    try:
        return _apply(b, only_unheld=True)
    except fl.FeatureError as e:
        if str(e) != 'unlock_layout':
            raise
        return b, []


def after_edit(b):
    """apply(b) for items.apply and guns.apply: (new bytes, log), or (b, []) when the save's unlock lists aren't as
    expected (the inventory edit stands as it was, and the Wardrobe and gear section reports the problem)."""
    try:
        return apply(b)
    except fl.FeatureError as e:
        if str(e) != 'unlock_layout':
            raise
        return b, []
