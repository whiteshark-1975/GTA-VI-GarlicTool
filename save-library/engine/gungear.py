# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""What a save holds for each gun, item by item, with a Remove per item and "Reset to the standard kit" (1.56.0, GitHub
#199, louieuser on Xbox; Save Garage feature module, the Wardrobe and gear section's Weapon parts; EXPERIMENTAL, not
tested on a console).

WHY
  "Give everything for a weapon" (Weapon parts, a gun picked, Add all in this category) could leave a gun the game
  crashed on, and the page had no way back: an item once added was never listed again ("Everything in this category is
  already in the inventory"). This lists what the save holds under each gun a character owns (its kits, and under each
  kit its parts, camos and finishes, with what is fitted) so a player can take items out one by one, or put the gun
  back to its standard kit in one go.

WHAT THE GAME WRITES (the owner's game-written saves on the development machine, 23 distinct inventories, about 900
  gun rows; read only, nothing kept)
  * A gun row has 0 to 3 kits under it, exactly one equipped when it has any.
  * Under a kit, every slot that holds rows has exactly ONE row fitted (EquippedFlags true): never none, never two. A
    slot holds 1 to 5 rows (the others owned, not fitted). An unequipped kit keeps its own parts fitted.
  * The camo slot (06ff21b4) holds one row, fitted (20 times out of 20).
  * At most 34 parts under one kit, at most 20 slots.
  What 1.55.0's Add all in this category wrote for one gun (the M16 carbine, the owner's 20261206-175125 save) is far
  outside that: 210 rows under the standard kit, 126 of them camos in the camo slot with none fitted (the 122 any-gun
  camos of 1.55.0 among them: the page's Add all left them out of Add everything, but not out of one gun's Add all),
  up to 13 rows in one slot, 17 slots with nothing fitted, and 9 kits on the gun. Which of these the game trips on
  isn't known (no console test yet), so read() marks each gun that holds a shape the game never writes ('odd') and both
  the Remove and the Reset here go back to what the game writes. The Guns tab's Everything (guns.py, extra parts)
  left about 150 slots per character with nothing fitted too; both now fit one part per slot (items.py, guns.py: ONE
  FITTED PER SLOT).

WHAT IT CHANGES (inventory section d3f59a5e, Lucia's inventory 0 and Jason's inventory 1 only; main-list rows under
  the gun's row only: the gun row, its place in OwnedWeaponsHistory, the compendium and the unlock lists are never
  touched). A character can hold two rows of one gun; each is its own gun here (_gun_rows, _gun_key).
  * Remove one item: the rows of that item (a kit under the gun, or a part, camo or finish under the gun's standard
    kit), with any rows under them. When the row taken out was fitted, another row of that slot is fitted in its place,
    the standard kit's own (factory) part first, so the slot keeps one fitted row as the game keeps it; a kit in use
    taken out puts the standard kit in use.
  * Reset to the standard kit: every kit but the standard kit goes (with its parts), except a kit the game recorded as
    found (its award id is in that character's AwardIds: a reward or ex-con weapon picked up, or a story weapon given,
    guns.py STANDOUT WEAPONS), which stays, not in use; under the standard kit every row that isn't one of the gun's
    factory parts goes (and a factory part's second row); the standard kit and its factory parts are put in use.
  Rows are cut out of the text the game wrote (items._drop_edit: every kept token stays byte for byte); Items is
  renumbered; a ParentGuids entry left with nothing under it goes, with every ParentIndices above it moved down; the
  EquippedFlags turned on or off are the only values changed. The result is checked value by value against the old
  inventory with exactly those changes (items._drop_verify), and the rest of the save is checked unchanged.

NEVER REMOVED (read() marks each with the reason; a pick of one is refused, not_offered, and nothing is written)
  * the gun itself, and its standard kit ('standard_kit'): a part, camo or finish needs it to go under;
  * the standard kit's factory parts ('factory'): Reset puts them back in use;
  * a kit the game recorded as found ('award'): taking the row out would leave the award, so the game wouldn't give it
    again;
  * the kit in use on a gun with no standard kit ('no_standard_kit'), and a gun's last kit ('last_kit');
  * a part under a kit other than the standard kit ('with_kit'): it goes with its kit.
  Reset isn't offered for a gun the catalogue has no standard kit for, or whose standard kit the save doesn't hold
  ('no_standard_kit'); it is 'done' when it would change nothing.

PUT BACK IN USE (1.56.0; notrockstargames on Discord, 8 Dec 2026: "lost all my gold camos")
  No 1.55.0 gun edit takes out or unfits a part, camo or finish a character holds (checked on the owner's game-written
  saves: the Guns tab's Everything, Every finish, the extra parts and Add all for every gun leave every old row and its
  flag as it was; guns.check_kept refuses an edit that loses a row). Legendary and Standout weapons do put the reward
  kit in use on its gun, as picking one up in the game does (guns.py LEGENDARY WEAPONS EQUIPPED: written not in use, it
  didn't show), so the kit that was in use stops being used: on the owner's A6as save, Legendary for all took 27 guns
  per character off their standard kit, and with it the parts fitted under it (the gold platings are attachments under
  the standard kit, slots such as cb1baf9f and 3dad1679). Nothing is lost; 'use' puts a kit back in use (every other kit
  of the gun not), or fits a part (every other row of its slot under that kit not fitted).

RISK: experimental. Nothing removed here has been tested in the game yet; the shapes it leaves are the ones the game
writes. Until 1.56.0 a removed weapon variant kept its unlock state (owned, 15); since 1.57.0 a variant no inventory
holds any more goes back to the state of one nobody owns (weaponunlocks.after_removal; zymdog's Kalinga .50).
"""
import copy
import re
from collections import defaultdict

import featurelib as fl
import guns
import items
import money
import weaponawards
import weaponunlocks

FEATURE = 'gungear'
SEC = money.SEC_INV
M32 = fl.M32
NTH, NAME, CHARACTERS = guns.NTH, guns.NAME, guns.CHARACTERS
F = money.K_FLAG
CAMO_SLOT = 0x06ff21b4
# what the game itself writes for one gun (WHAT THE GAME WRITES): past these read() marks the gun 'odd'
GAME_MAX_KITS, GAME_MAX_PARTS, GAME_MAX_PER_SLOT = items.GAME_MAX_KITS, items.GAME_MAX_PARTS, items.GAME_MAX_PER_SLOT   # 3, 34, 5


def _name(h):
    """An item's name for the page (display only): the catalogue's game text or the game's text (items._gun_name, which
    knows any item), else its internal name, else its hash."""
    n = items._gun_name(h)
    return _INTERNAL.get(h, n) if n == '0x%08X' % h else n


def _internal():
    import itemnames
    return {money.joaat(n): n for n in itemnames.ITEM_NAMES}


_INTERNAL = _internal()


def _gun_rows(st, w):
    """Every weapons-list row of weapon w the character holds, in the order of the list: a character can hold two rows
    of one gun (Jason's Duke 556 in the owner's A6as save, both at slotid_owned_weapons_0), each with its own kits."""
    return sorted((r for r in st.view['rows'] if r['list'] == 3 and r['item'] == w), key=lambda r: r['pos'])


def _gun_key(w, i):
    """The page's name for the i-th row of weapon w: its 8 hex digits, then '#2', '#3', ... for further rows."""
    return fl.hexid(w) + ('#%d' % (i + 1) if i else '')


def _parse_gun(x):
    """(weapon hash, row index) from _gun_key's form; FeatureError bad_request otherwise."""
    if not isinstance(x, str) or not re.fullmatch(r'(?:0x)?[0-9a-fA-F]{8}(?:#[1-9][0-9]?)?', x):
        raise fl.FeatureError('bad_request')
    h, _, n = x.partition('#')
    return items._hex(h), (int(n) - 1 if n else 0)


def _kind(h):
    e = items.ITEMS.get(h) or {}
    return e.get('k') if e.get('k') in items.PART_KINDS else 'part'


def _award_kits(inv):
    """The kits this character's AwardIds say the game gave (a found or story weapon): {kit hash}."""
    aw = guns._award_ids(inv, missing_ok=True)
    have = set(aw[0]) if aw else set()
    return {k for k, (award, _, _) in weaponawards.AWARDS.items() if award in have}


class _Gun:
    """One gun of one character as items._State reads it: its row, kits, the standard kit and the rows under them."""

    def __init__(self, st, w, awards, row):
        self.st, self.w = st, w
        self.row = row
        self.kits = sorted((k for k in st.kids[self.row['guid']] if k['list'] == 1), key=lambda r: r['pos'])
        rec = items.GUNS.get(w) or {}
        self.std_item = int(rec['kit'], 16) if rec.get('kit') else None
        self.factory = {int(p, 16): int(s, 16) for p, s in rec.get('p', [])}
        self.std = next((k for k in self.kits if k['item'] == self.std_item), None)
        self.award = {k['guid'] for k in self.kits if k['item'] in awards and k is not self.std}
        self._factory = None

    def kids(self, guid):
        return sorted(self.st.kids[guid], key=lambda r: (r['list'], r['pos']))

    def tree(self, r):
        """r and every row under it."""
        out, todo = [], [r]
        while todo:
            x = todo.pop()
            out.append(x)
            todo += self.st.kids[x['guid']]
        return out

    def factory_rows(self):
        """The first row of each factory part under the standard kit: {guid}."""
        if self._factory is None:
            seen, self._factory = set(), set()
            for c in self.kids(self.std['guid']) if self.std else ():
                if c['item'] in self.factory and c['item'] not in seen:
                    seen.add(c['item'])
                    self._factory.add(c['guid'])
        return self._factory

    def why_not_kit(self, k):
        if k is self.std:
            return 'standard_kit'
        if k['guid'] in self.award:
            return 'award'
        if len(self.kits) == 1:
            return 'last_kit'
        if self.st.eq.get(k['guid']) is True and self.std is None:
            return 'no_standard_kit'
        return None

    def why_not_part(self, k, c):
        if k is not self.std:
            return 'with_kit'
        if c['guid'] in self.factory_rows():
            return 'factory'
        return None


def _plan(gun, removes, reset, uses=()):
    """(drop: {guid: row}, flags: {guid: new EquippedFlags}) for one gun: removes and uses are [(kit or None, item)],
    reset a bool. FeatureError not_offered for a pick that can't be taken out (NEVER REMOVED), or put in use when it is
    taken out in the same edit."""
    st = gun.st
    eq = dict((r['guid'], st.eq.get(r['guid'])) for k in gun.kits for r in gun.tree(k))
    drop, touched = {}, set()                            # touched: kit guids whose rows changed (each slot refitted)
    in_use_gone = False

    def take(r):
        nonlocal in_use_gone
        for x in gun.tree(r):
            drop[x['guid']] = x
        if r['parent_guid'] == gun.row['guid'] and eq.get(r['guid']) is True:
            in_use_gone = True
        touched.add(r['parent_guid'])
    label = items._what(gun.w)
    if reset:
        if gun.std is None:
            raise fl.FeatureError('not_offered', "%s: no standard kit to reset to" % label)
        for k in gun.kits:
            if k is not gun.std and k['guid'] not in gun.award:
                take(k)
        keep = gun.factory_rows()
        for c in gun.kids(gun.std['guid']):
            if c['guid'] not in keep:
                take(c)
        touched.add(gun.std['guid'])
    for kit, item in removes:
        if kit is None:
            rows = [k for k in gun.kits if k['item'] == item]
            if not rows:
                continue                                 # not there (any more): nothing to do, as a remove of what's gone
            for k in rows:
                why = gun.why_not_kit(k)
                if why and not (reset and k['guid'] in drop):
                    raise fl.FeatureError('not_offered', "%s on %s can't be removed (%s)" % (items._what(item), label, why))
                take(k)
            if len(drop) and all(k['guid'] in drop for k in gun.kits):
                raise fl.FeatureError('not_offered', "%s would be left with no kit" % label)
        else:
            ks = [k for k in gun.kits if k['item'] == kit]
            for k in ks:
                for c in gun.kids(k['guid']):
                    if c['item'] != item or c['guid'] in drop:
                        continue
                    why = gun.why_not_part(k, c)
                    if why:
                        raise fl.FeatureError('not_offered', "%s on %s can't be removed (%s)" % (items._what(item), label, why))
                    take(c)
    flags = {}
    kept_kits = [k for k in gun.kits if k['guid'] not in drop]
    if reset or in_use_gone:                             # the standard kit in use, every other kit not
        if gun.std is not None:
            for k in kept_kits:
                flags[k['guid']] = k is gun.std
    if reset:
        for g in gun.factory_rows():
            flags[g] = True
    # PUT BACK IN USE: a kit put in use (every other kit not), or a part fitted (every other row of its slot under that
    # kit not), after the removals and the reset, so a pick here wins
    for kit, item in uses:
        if kit is None:
            rows = [k for k in kept_kits if k['item'] == item]
            if not rows and any(k['item'] == item for k in gun.kits):
                raise fl.FeatureError('not_offered', "%s on %s is taken out in this edit, so it can't be put in use" % (items._what(item), label))
            for k in kept_kits if rows else ():
                flags[k['guid']] = k is rows[0]
            continue
        for k in (k for k in kept_kits if k['item'] == kit):
            kids = [c for c in gun.kids(k['guid']) if c['guid'] not in drop]
            cand = [c for c in kids if c['item'] == item]
            if not cand:
                if any(c['item'] == item for c in gun.kids(k['guid'])):
                    raise fl.FeatureError('not_offered', "%s on %s is taken out in this edit, so it can't be fitted" % (items._what(item), label))
                continue
            for c in kids:
                if c['slot'] == cand[0]['slot']:
                    flags[c['guid']] = c is cand[0]
            touched.add(k['guid'])
    # ONE FITTED PER SLOT: under each kit whose rows changed, a slot with rows and none fitted gets one (the standard
    # kit's factory part first, then the first row), and a slot with two fitted keeps the first
    for kg in touched:
        if kg in drop or kg == gun.row['guid']:
            continue
        per = defaultdict(list)
        for c in gun.kids(kg):
            if c['guid'] not in drop:
                per[c['slot']].append(c)
        for slot, rows in per.items():
            on = [c for c in rows if flags.get(c['guid'], eq.get(c['guid'])) is True]
            if len(on) == 1:
                continue
            pick = on[0] if on else next((c for c in rows if c['item'] in gun.factory and gun.factory[c['item']] == slot), rows[0])
            for c in rows:
                flags[c['guid']] = c is pick
    flags = {g: v for g, v in flags.items() if g not in drop and eq.get(g) is not v}
    return drop, flags


def _odd(gun):
    """The shapes this gun holds that no game-written save has (WHAT THE GAME WRITES), as codes for the page."""
    st, out = gun.st, set()
    if len(gun.kits) > GAME_MAX_KITS:
        out.add('many_kits')
    if sum(1 for k in gun.kits if st.eq.get(k['guid']) is True) > 1:
        out.add('two_kits_in_use')
    for k in gun.kits:
        kids = gun.kids(k['guid'])
        if len(kids) > GAME_MAX_PARTS:
            out.add('many_parts')
        per = defaultdict(list)
        for c in kids:
            per[c['slot']].append(st.eq.get(c['guid']) is True)
        for slot, fl_ in per.items():
            n = sum(fl_)
            if n == 0:
                out.add('nothing_fitted')
            elif n > 1:
                out.add('two_fitted')
            if slot == CAMO_SLOT and len(fl_) > 1:
                out.add('many_camos')
            elif len(fl_) > GAME_MAX_PER_SLOT:
                out.add('many_in_slot')
    return sorted(out)


def _states(b):
    """{who: (inventory, items._State, award kits)} or {who: problem code}, and the parsed inventories."""
    t = fl.Save(b).text(SEC)
    top, invs = guns._inventories(t)
    out = {}
    for who, _, nth in CHARACTERS:
        try:
            st = items._State(invs[nth], who)
            out[who] = (invs[nth], st, _award_kits(invs[nth]))
        except (fl.FeatureError, money.SaveError, KeyError, TypeError, IndexError, ValueError) as e:
            out[who] = str(e) if isinstance(e, fl.FeatureError) else 'items_layout'
    return t, top, invs, out


def read(b):
    """What each character holds under each gun, for the page: {who: {'guns': {gun key: {...}}}} or {who: {'problem'}};
    the key is the gun's hex, with '#2', '#3', ... for a second or third row of one gun (_gun_key).
    Per gun: 'weapon' (its hex), 'row' (0, 1, ...), 'standard' (the standard kit's hex or None), 'kits' [{'item',
    'name', 'equipped', 'standard', 'award', 'remove' (None, or why it can't be removed), 'parts' [{'item', 'name',
    'slot', 'kind', 'equipped', 'factory', 'remove'}]}], 'reset' {'ok', 'why', 'rows' (rows Reset takes out), 'flags' (rows it puts in or out of use)} and 'odd'
    (_odd). Guns with no kit row are left out. Read only."""
    try:
        _, _, _, states = _states(b)
    except (fl.FeatureError, money.SaveError, KeyError, TypeError, IndexError, ValueError):
        return {w: {'problem': 'items_layout'} for w, _, _ in CHARACTERS}
    out = {}
    for who, _, _ in CHARACTERS:
        s = states[who]
        if isinstance(s, str):
            out[who] = {'problem': s}
            continue
        inv, st, awards = s
        gl = {}
        for w, i, row in ((w, i, row) for w in sorted(st.guns) for i, row in enumerate(_gun_rows(st, w))):
            gun = _Gun(st, w, awards, row)
            if not gun.kits:
                continue
            factory = gun.factory_rows()
            kits = []
            for k in gun.kits:
                parts = []
                for c in gun.kids(k['guid']):
                    parts.append({'item': fl.hexid(c['item']), 'name': _name(c['item']), 'slot': fl.hexid(c['slot']),
                                  'kind': 'camo' if c['slot'] == CAMO_SLOT else _kind(c['item']),
                                  'equipped': st.eq.get(c['guid']) is True,
                                  'factory': c['guid'] in factory, 'remove': gun.why_not_part(k, c)})
                kits.append({'item': fl.hexid(k['item']), 'name': _name(k['item']), 'equipped': st.eq.get(k['guid']) is True,
                             'standard': k is gun.std, 'award': k['guid'] in gun.award, 'remove': gun.why_not_kit(k),
                             'parts': parts})
            if gun.std is None:
                reset = {'ok': False, 'why': 'no_standard_kit', 'rows': 0, 'flags': 0}
            else:
                drop, flags = _plan(gun, [], True)
                reset = {'ok': bool(drop or flags), 'why': None if drop or flags else 'done', 'rows': len(drop), 'flags': len(flags)}
            gl[_gun_key(w, i)] = {'weapon': fl.hexid(w), 'row': i, 'standard': fl.hexid(gun.std_item) if gun.std_item else None, 'kits': kits, 'reset': reset,
                               'odd': _odd(gun)}
        out[who] = {'guns': gl}
    return out


def _choice(choice):
    """{who: {gun: {'reset': bool, 'remove': [(kit or None, item)], 'use': [...]}}} from {'remove': [{'owner', 'gun',
    'item', 'kit'?}], 'use': [the same], 'reset': [{'owner', 'gun'}]}."""
    if not isinstance(choice, dict) or set(choice) - {'remove', 'reset', 'use'}:
        raise fl.FeatureError('bad_request')
    if not all(isinstance(choice.get(k) or [], list) for k in ('remove', 'reset', 'use')):
        raise fl.FeatureError('bad_request')
    out = defaultdict(lambda: defaultdict(lambda: {'reset': False, 'remove': [], 'use': []}))
    for e in choice.get('reset') or []:
        if not isinstance(e, dict) or set(e) != {'owner', 'gun'} or e['owner'] not in NTH:
            raise fl.FeatureError('bad_request')
        out[e['owner']][_parse_gun(e['gun'])]['reset'] = True
    for key in ('remove', 'use'):
        for e in choice.get(key) or []:
            if not isinstance(e, dict) or not {'owner', 'gun', 'item'} <= set(e) or set(e) - {'owner', 'gun', 'item', 'kit'} \
                    or e['owner'] not in NTH:
                raise fl.FeatureError('bad_request')
            kit = items._hex(e['kit']) if e.get('kit') is not None else None
            pick = (kit, items._hex(e['item']))
            g = out[e['owner']][_parse_gun(e['gun'])]
            if pick not in g[key]:
                g[key].append(pick)
    return out


def _flag_edit(t, nth, flags_by_pos, old_flags):
    """Turn the main list's EquippedFlags at the given positions to the given values in the nth inventory's text."""
    for pos, v in sorted(flags_by_pos.items()):
        t = money._set(t, guns._flag_span(t, nth), pos, 'true' if old_flags[pos] else 'false', 'true' if v else 'false')
    return t


def apply(b, choice):
    """choice: {'remove': [{'owner': 'lucia' | 'jason', 'gun': hex, 'item': hex, 'kit': hex (a part's kit; left out for
    a kit)}], 'use': [the same: put in use or fitted], 'reset': [{'owner', 'gun'}]} -> (new bytes, log). An item no longer there is skipped; a gun the character
    doesn't have is refused (gun_not_owned); NEVER REMOVED picks are refused (not_offered)."""
    want = _choice(choice)
    if not want:
        return b, []
    s = fl.Save(b)
    t, top, invs, states = _states(b)
    plans = {}
    for who, per_gun in want.items():
        st_ = states[who]
        if isinstance(st_, str):
            raise fl.FeatureError(st_)
        inv, st, awards = st_
        drop, flags, done, kits = {}, {}, {'reset': 0, 'removed': 0, 'used': 0, 'guns': []}, set()
        for (w, i), g in per_gun.items():
            rows = _gun_rows(st, w)
            if i >= len(rows):
                raise fl.FeatureError('gun_not_owned', '%s (%s)' % (items._what(w), NAME[who]))
            gun = _Gun(st, w, awards, rows[i])
            d, f = _plan(gun, g['remove'], g['reset'], g['use'])
            kits |= {k['guid'] for k in gun.kits}
            if d or f:
                drop.update(d)
                flags.update(f)
                if w not in done['guns']:
                    done['guns'].append(w)
                done['reset'] += 1 if g['reset'] else 0
                done['removed'] += len(d)
                done['used'] += len(g['use'])
        if drop or flags:
            if any(r['list'] != 1 for r in drop.values()):
                raise fl.FeatureError('items_layout')
            plans[who] = (inv, st, drop, flags, done, kits)
    if not plans:
        return b, []
    t2 = t
    expected = {}
    for who in sorted(plans, key=lambda w: -NTH[w]):             # Jason's inventory comes later in the text: it goes first
        inv, st, drop, flags, _, kits = plans[who]
        nth = NTH[who]
        old_flags = items._column(inv[money.K_MAIN][F])
        by_pos = {st.view['by_guid'][g]['pos']: v for g, v in flags.items()}
        if any(st.view['by_guid'][g]['list'] != 1 for g in flags):
            raise fl.FeatureError('items_layout')
        t2 = _flag_edit(t2, nth, by_pos, old_flags)
        flagged = copy.deepcopy(inv)                             # the old inventory with only the flags changed
        nf = list(old_flags)
        for pos, v in by_pos.items():
            nf[pos] = v
        if isinstance(flagged[money.K_MAIN][F], list):
            flagged[money.K_MAIN][F] = nf
        else:
            flagged[money.K_MAIN][F]['$data'] = nf
        pos = {r['pos'] for r in drop.values()}
        dropped = set(drop)
        parents = st.view['parents']
        still = {r['parent'] for r in st.view['rows'] if r['guid'] not in dropped}
        if any(r['parent_guid'] in dropped for r in st.view['rows'] if r['guid'] not in dropped):
            raise fl.FeatureError('verify_failed')                # a kept row under a removed one: never written
        parent_drop = {i for i in range(len(parents)) if i not in still}
        if any(parents[i] not in dropped and parents[i] not in kits for i in parent_drop):
            raise fl.FeatureError('items_layout')                # only a removed row's entry, or a kit's left empty, may go
        drop_map = {1: pos} if pos else {}
        if drop_map:
            t2 = items._drop_edit(t2, nth, flagged, drop_map, parent_drop)
        expected[who] = (flagged, drop_map, parent_drop)
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != guns.K_INVS} != {k: v for k, v in top.items() if k != guns.K_INVS}:
        raise fl.FeatureError('verify_failed')
    log = []
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        flagged, drop_map, parent_drop = expected[who]
        items._drop_verify(flagged, z, who, drop_map, parent_drop)
        inv, st, drop, flags, done, _ = plans[who]
        n_old = len(items._column(a[money.K_ITEMS]))
        names = sorted({items._gun_name(w) for w in done['guns']}, key=str.lower)
        if done['reset']:
            log.append({'what': 'items', 'label': 'Guns reset to the standard kit (%s)' % NAME[who], 'from': '',
                        'to': done['reset'], 'character': who, 'step': 'gun_reset', 'names': names})
        if done['used']:
            log.append({'what': 'items', 'label': 'Gun items put back in use (%s)' % NAME[who], 'from': '',
                        'to': done['used'], 'character': who, 'step': 'gun_use', 'names': names})
        if drop:
            log.append({'what': 'items', 'label': 'Gun items removed (%s)' % NAME[who], 'from': '', 'to': len(drop),
                        'character': who, 'step': 'gun_items', 'removed': len(drop), 'refitted': len(flags),
                        'guns': [fl.hexid(w) for w in sorted(done['guns'])], 'names': names,
                        'rows': len(drop), 'items': [n_old, n_old - len(drop)]})
    s.set_text(SEC, t2)
    out = s.build()
    # 1.57.0 (zymdog, Discord: the Kalinga .50 still crashed after Reset): a weapon variant taken out here that no
    # inventory holds any more stops being marked owned in the unlock lists (weaponunlocks.py A VARIANT NOBODY HOLDS ANY
    # MORE), so Remove and Reset take out what Add all wrote for it there too
    out, ulog = weaponunlocks.after_removal(out)
    log += ulog
    log[0]['bytes'] = len(out) - len(b)
    return out, log
