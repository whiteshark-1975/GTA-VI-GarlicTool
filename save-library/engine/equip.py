# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Equip or unequip one wardrobe item by its hash (Save Garage feature module, the Wardrobe and gear section's
"Equip item by hash" part, experimental).

WHAT "EQUIPPED" IS IN THE SAVE (verified for the armour vest only; see docs/outfit-notes.md)
  The game records a worn garment twice, in two sections:
    1. EquippedFlags true on the garment's row in the character's wardrobe list (inventory section d3f59a5e, list 4),
       at the garment's own slot (slotid_wardrobe_*);
    2. the garment among the IncludedKits of the SavedOutfits record the character has on (PlayerAppearance section
       9653b39d, the record whose $key is the entry's ActiveOutfitSlot): {KitName: garment, StateName: state}.
  player.py's "Wear the vest" writes exactly these two marks, and 34 game-written saves agree on them for the vest.
  For any other garment this module writes the same two marks, but that is an inference: no game-written save in the
  research set holds a worn glove, bag or mask, and StateName is not always BASE (0x44e21c90): shoes 0x1e2f0834 and
  one top 0xcb0c56d7 are seen. So a slot is 'verified' only when a game-written save shows it worn (VERIFIED_SLOTS);
  any other slot is refused ('unverified_slot') unless the request acknowledges it, and the preview says so.
  Tested on a PS5 once (2 Dec 2026): Jason's sports gloves d63d6549, put on this way, didn't show. Again on 4 Dec 2026
  (owner, End of the Road): Jason wore the Senator mask 19755ec5 when the save loaded, but after the game saved and
  loaded again the mask was gone, while his hair, stats and saved outfits stayed. The game likely takes masks (and some
  face items) off on a save and load, so the page says so: add the outfit with the mask to a car trunk, or wear it
  from the wardrobe. Still experimental.

WHAT IT CHANGES (per character, only what the plan lists)
  equip:   the item's wardrobe row gets EquippedFlags true; any other wardrobe row at the same slot loses it; the item's
           kit is appended to the active outfit's IncludedKits (BASE state) and any other kit whose catalogue slot is
           the same slot is removed from them. Kits the catalogue doesn't know (costume pieces) are never removed.
  unequip: the item's rows get EquippedFlags false and its kit leaves the active outfit's IncludedKits.
  A missing item is added to the wardrobe first through items.apply (catalogue items only, for the characters the
  catalogue names), when the request says so; otherwise 'not_owned'.
  Nothing else is touched: the two sections are edited in their own text (never re-serialised), re-parsed and compared
  with the planned change; the same edit again changes nothing.

REFUSED (FeatureError, nothing written)
  bad_hash (not 1 to 0xFFFFFFFF), unknown_item (not in the catalogue: manual hashes are never written), not_compatible
  (the character can't have it), hides_outfit (HIDES: a piece a PS5 showed hiding a whole outfit, equip only), not_owned, unverified_slot, kept_elsewhere (in this save the game keeps what is worn
  at that slot outside the outfit's kits: a wardrobe row at the slot is flagged worn but its item isn't among the active
  kits, as Lucia's hat and glasses are, held in the entry's $0xcabbe057 head props, which this never writes),
  same_slot (two items to equip at one slot in one edit), equip_layout (a section isn't laid out as above, the active
  outfit can't be found, or it is one of the 11 saved-outfit slots and has no name), bad_request, verify_failed, and
  items.apply's refusals when it has to add the item.
  takeOffKept (the Outfit editor's "Take off"; tested on the owner's PS5 on 5 Dec 2026): an unequip of an item that is
  itself worn at a slot kept elsewhere (its row flagged worn, its kit not in the outfit) is let through, and writes only
  that row's EquippedFlags false. $0xcabbe057 is left as the game wrote it. On the PS5, Lucia's also-worn Octagonal
  Shades (f41cffd6) came off and stayed off after the game saved and loaded again; a hat is not tested yet. An equip is
  never let through this way.

WHEN THE CHARACTER WEARS A SAVED OUTFIT
  ActiveOutfitSlot is usually one of the game's own 20 slots, but the game also wears a saved outfit directly: Jason's
  ActiveOutfitSlot is his saved outfit e251a9c6 (named) in a player's game-written SARC0005, and the Outfit editor's
  notes say the same of Lucia's "Crime Wave". 1.48.0 refused every lookup and edit then with equip_layout, so the Outfit
  editor's add by hash (which asks this module how a garment is worn) and Equip item by hash both said "nothing can be
  equipped" (stoney9228, .pedro22.). The two marks are the same in that case, so the kit goes into that saved outfit's
  IncludedKits (the outfit keeps its name, and so its place in the wardrobe list; outfits.py accepts a named record
  with any kits, or none) and inspect() says so ('wornOutfit': {'slot', 'saved': True}), as does the log line. A saved
  outfit worn without a name (a record outfits.py refuses) is still equip_layout.
  The StateName evidence is read from `evidence` (the save before the rest of the same patch) when given, so another
  part of the patch (an outfit written with an unverified state) can't become evidence for this one.
"""
import json
import re

import featurelib as fl
import garmentdata
import garmentnames
import itemnames
import items
import jsonedit as je
import money
import outfitdata as D
import player as P
import wearstates

FEATURE = 'equip'
LOOKS, K_OUTFITS, K_ACTIVE, K_SAVED, K_KITS, K_KIT, K_STATE = P.LOOKS, P.K_OUTFITS, P.K_ACTIVE, P.K_SAVED, P.K_KITS, P.K_KIT, P.K_KIT_STATE
K_LABEL = '$0xce95106e'                                         # a SavedOutfits record's WardrobeName
BASE = P.KIT_BASE
WHO = ('lucia', 'jason')
OUTFIT_SLOTS = frozenset(int(x, 16) for x in D.OUTFIT_SLOTS)  # the 11 saved-outfit slots (never the outfit being worn here)
_JTAG = re.compile(r'^(?:0x)?([0-9a-fA-F]{1,8})$')

# slot hash -> its slotid_ name: the game's names the app knows, plus the gloves slot, whose name isn't in the game
# text lists but is the joaat of 'slotid_wardrobe_gloves' (f5da1b9e): both catalogue gloves sit at exactly that hash
EXTRA_SLOTS = ('slotid_wardrobe_gloves',)
SLOT_NAME = {fl.joaat(n): n for n in tuple(itemnames.SLOT_NAMES) + EXTRA_SLOTS}
# garment names found by hashing the game's naming pattern (joaat(name) == the item hash: a 32-bit match), for items the
# catalogue has no name for
EXTRA_NAMES = {fl.joaat(n): n for n in ('garment_s01_glovessports_fr1_001_001', 'garment_s01_glovessports_mr1_001_002')}
# garments whose slot the catalogue doesn't give but whose name does, used ONLY as StateName evidence (never to remove a
# kit): the chemical gloves of the bundled "Jumpsuit" outfits (game-written records, worn on a PS5 as a saved outfit)
NAMED_SLOT = {fl.joaat('garment_s01_gloveschemical_fr1_000_001'): fl.joaat('slotid_wardrobe_gloves'),
              fl.joaat('garment_s01_gloveschemical_mr1_000_001'): fl.joaat('slotid_wardrobe_gloves')}
# StateName words: joaat(word) == the StateName hash (docs/outfit-notes.md; the last seven found by marczukmichal, issue #104)
# The last four (1.50.0) are joaat-checked names from a wardrobe research package: var_002, state_002 and up_helmet are
# states bundled outfits of Jason's already use, var_007 isn't seen in any record here
STATE_WORDS = ('base', 'down', 'raised', 'open', 'hooddown', 'hatcapbackwards', 'var_001', 'var_003',
               'tucked_short_tshirt', 'tucked_long_tshirt', 'holster_right_alt', 'no_belt',
               'tucked_mid_tshirt', 'hoodup', 'gloves_alt', 'var_002', 'state_002', 'var_007', 'up_helmet')
STATES = {fl.joaat(w): w for w in STATE_WORDS}
# garments a PS5 showed hiding a whole saved outfit for that character (the game leaves an outfit out when any one piece
# is one it rejects). Lucia: the owner's PS5, 2-3 Dec 2026 (research_scratch/leonida/notes/garments-ps5.md, issue #104);
# Jason: marczukmichal's PS5 (issue #104), where the same gloves put on through this module didn't show either. The worn
# outfit is an outfit record too, so these are never equipped ('hides_outfit'), and the Outfit editor never writes them.
HIDES = {'lucia': {0x39fc8baa: 'the vest Armor Torso Military 000 002', 0xe54125f5: 'work boots'},
         'jason': {0xd63d6549: 'sports gloves'}}
# slots a game-written save shows worn, with what shows it (nothing else is verified)
VERIFIED_SLOTS = {P.VEST_SLOT: 'the armour vest: worn in 3 game-written saves, both marks, 34 saves agree'}
# state names a catalogue slot's kits have in the bundled outfits (the evidence for StateName, not a rule)
# STATES_SEEN_BY: the same per character, which is what state_for reads: a slot's states are the body's, so Jason's
# tactical pants at another state (Bird in the Hand, 1.47.0) say nothing about Lucia's garments at that slot
STATES_SEEN, STATES_SEEN_BY = {}, {}
for _o in D.OUTFITS:
    if _o.get('story'):                 # the game's own looks (1.53.0): their states are the Outfit editor's evidence only
        continue
    for _g, _s in _o['kits']:
        _e = items.ITEMS.get(int(_g, 16))
        _sl = int(_e['s'], 16) if _e else NAMED_SLOT.get(int(_g, 16))
        if _sl:
            STATES_SEEN.setdefault(_sl, {}).setdefault(_s, 0)
            STATES_SEEN[_sl][_s] += 1
            _by = STATES_SEEN_BY.setdefault(_o['who'], {}).setdefault(_sl, {})
            _by[_s] = _by.get(_s, 0) + 1


def parse_hash(x):
    """'0xD63D6549', 'd63d6549' or an int -> int in 1..0xFFFFFFFF, else bad_hash."""
    if isinstance(x, bool):
        raise fl.FeatureError('bad_hash')
    if isinstance(x, int):
        v = x
    elif isinstance(x, str):
        m = _JTAG.match(x.strip())
        if not m:
            raise fl.FeatureError('bad_hash')
        v = int(m.group(1), 16)
    else:
        raise fl.FeatureError('bad_hash')
    if not 1 <= v <= 0xffffffff:
        raise fl.FeatureError('bad_hash')
    return v


def resolve(h):
    """What the app knows of a hash (no save needed): catalogue entry, its slot and the slot's name, category, who may
    have it, tags, and whether the slot is verified. {'known': False} for a hash outside the catalogue (and the vests).
    'label' and 'labelParts' are the readable name (garmentnames, display only: nothing here decides on them)."""
    vest = next((w for w in WHO if P.VEST[w] == h), None)
    shown = {'label': garmentnames.label(h), 'labelParts': garmentnames.parts(h)}
    e = items.ITEMS.get(h)
    if vest:
        return {'hash': '%08x' % h, 'known': True, 'name': 'Armour vest', 'kind': 'vest', 'cat': 'armour', 'slot': '%08x' % P.VEST_SLOT,
                'slotName': SLOT_NAME.get(P.VEST_SLOT), 'who': [vest], 'tags': [], 'verified': True,
                'evidence': VERIFIED_SLOTS[P.VEST_SLOT], 'statesSeen': {}, 'label': 'Armour vest', 'labelParts': ['Armour vest', None, None, None, 'game']}
    if not e or e['k'] != 'clothing':
        return {'hash': '%08x' % h, 'known': False, 'who': [], 'verified': False, **shown}
    slot = int(e['s'], 16)
    return {'hash': '%08x' % h, 'known': True, 'name': e.get('t') or e.get('n') or EXTRA_NAMES.get(h) or '%08x' % h, 'kind': e['k'], 'cat': e['cat'],
            'slot': e['s'], 'slotName': SLOT_NAME.get(slot), 'who': [w for w in WHO if items.WHO_CODE[w] in e['c']], 'tags': e.get('tg', []),
            'verified': slot in VERIFIED_SLOTS, 'evidence': VERIFIED_SLOTS.get(slot),
            'statesSeen': dict(STATES_SEEN.get(slot, {})), **shown}


# ---------------------------------------------------------------- reading the two sections
def _wardrobes(inv_txt):
    """{who: (index in PlayerInventories, [(item, slot, flag)] of its wardrobe list)}, equip_layout when unreadable."""
    try:
        invs = json.loads(inv_txt)[fl.CODE][fl.key(money.SEC_INV)][P.K_INVENTORIES]
    except (KeyError, ValueError, TypeError):
        raise fl.FeatureError('equip_layout')
    out = {}
    for nth, inv in enumerate(invs):
        iid = inv.get(P.K_INVENTORY_ID) if isinstance(inv, dict) else None
        who = next((w for w, i in P.INVENTORY_ID.items() if isinstance(iid, int) and iid & fl.M32 == i), None)
        if who is None:
            continue
        w = inv.get(P.K_WARDROBE)
        if not isinstance(w, dict):
            raise fl.FeatureError('equip_layout')
        its, sl, fg = (money._data(w.get(k)) for k in (money.K_ITEM, money.K_SLOT, money.K_FLAG))
        if not (len(its) == len(sl) == len(fg)) or not all(isinstance(f, bool) for f in fg):
            raise fl.FeatureError('equip_layout')
        out[who] = (nth, [(i & fl.M32, s & fl.M32, f) for i, s, f in zip(its, sl, fg)])
    return out


# 1.53.0 (speed): the wardrobes of an inventory text seen a moment ago (the Outfit editor's check reads them for each
# character, in each of its steps); each caller gets lists of its own (apply changes them)
_wardrobes = fl.TextMemo(_wardrobes, copy=lambda out: {w: (n, list(rows)) for w, (n, rows) in out.items()})


def worn_slot(t, who):
    """The slot (int) of the outfit `who` has on (its ActiveOutfitSlot), or None when it can't be read."""
    try:
        e = next(x for x in json.loads(t)[fl.CODE][fl.key(LOOKS)][K_OUTFITS] if x.get('$key') == '0x%08x' % P.OUTFIT_KEY[who])
        return int(e[K_ACTIVE]['$data'], 16)
    except (StopIteration, KeyError, ValueError, TypeError):
        return None


def _active(t, who):
    """The kits of the outfit `who` has on: ((start, end) of the IncludedKits array, [(kit hash, (start, end))]).
    equip_layout when the entry, the active outfit or its kits can't be located exactly, or the outfit is a saved one
    without a name."""
    try:
        s, _ = fl.walk(t, fl.CODE, fl.key(LOOKS), K_OUTFITS)
        for es, _ in fl.elements(t, s):
            m = P._spans(t, es)
            if '$key' not in m or P._hash_of(t, m['$key']) != P.OUTFIT_KEY[who]:
                continue
            active = P._hash_of(t, m[K_ACTIVE])
            recs = [r for r in (P._spans(t, rs) for rs, _ in fl.elements(t, m[K_SAVED][0]))
                    if '$key' in r and P._hash_of(t, r['$key']) == active]
            if active is None or len(recs) != 1 or K_KITS not in recs[0] or t[recs[0][K_KITS][0]] != ord('['):
                raise fl.FeatureError('equip_layout')
            if active in OUTFIT_SLOTS and (K_LABEL not in recs[0] or not P._hash_of(t, recs[0][K_LABEL])):
                raise fl.FeatureError('equip_layout')               # a saved outfit worn: it must keep its name (WHEN ... SAVED OUTFIT)
            ks = recs[0][K_KITS]
            kits = []
            for es2, ee2 in fl.elements(t, ks[0]):
                km = P._spans(t, es2)
                kh = P._hash_of(t, km[K_KIT]) if K_KIT in km else None
                if kh is None:
                    raise fl.FeatureError('equip_layout')
                kits.append((kh, (es2, ee2)))
            return ks, kits
    except (fl.FeatureError, KeyError, ValueError, IndexError, TypeError) as e:
        raise fl.FeatureError('equip_layout') from e
    raise fl.FeatureError('equip_layout')


def _slot_of_kit(h):
    """The wardrobe slot of an outfit kit (a catalogue garment or a vest), else None."""
    if any(P.VEST[w] == h for w in WHO):
        return P.VEST_SLOT
    e = items.ITEMS.get(h)
    return int(e['s'], 16) if e and e['k'] == 'clothing' else None


def _row_slots(rows):
    """{item: slot} from a character's wardrobe rows: the game's own record of each garment's slot, which beats the
    catalogue (some worn kits, a hat for one, aren't in it)."""
    out = {}
    for i, sl, _ in rows:
        out.setdefault(i, sl)
    return out


def _kit_slot(k, rowmap):
    return rowmap.get(k) or _slot_of_kit(k)


def _records_by_key(t):
    """{entry $key: [(kit, state)] of every SavedOutfits record of that entry} in the section text, in order."""
    doc = json.loads(t)
    out = {}
    for e in doc[fl.CODE][fl.key(LOOKS)][K_OUTFITS]:
        got = out.setdefault(e.get('$key'), [])
        for r in e.get(K_SAVED, []):
            for k in r.get(K_KITS, []):
                try:
                    got.append((int(k[K_KIT]['$data'], 16), int(k[K_STATE]['$data'], 16)))
                except (KeyError, TypeError, ValueError):
                    pass
    return out


# 1.53.0 (speed): one read of the records a text (state_for asks for them once a garment)
_records_by_key = fl.TextMemo(_records_by_key)


def _records(t, who):
    """[(kit, state)] of every SavedOutfits record of `who` in the section text (all 31), for the state evidence."""
    return list(_records_by_key(t).get('0x%08x' % P.OUTFIT_KEY[who], ()))


# ---------------------------------------------------------------- kinds of garment the game never wears in BASE (1.53.0)
# A PS5 (owner, 6 Dec 2026, Save Garage 1.53.0 test round): Jason's "All-black tryhard" (Tryhard and modded) held the
# Hoxxoh Hoodie dab21d5b (garment_s01_hoodiepullover_mr1_010_001) in BASE, and the game left the whole outfit out of
# Saved Outfits, while his other new outfit in the same save (same cargos and boots, no hoodie) was listed. Every
# pullover hoodie in the game's own outfit definitions (wearstates: 14 of Jason's, 8 of Lucia's) and in every
# game-written save on hand is worn hood down (9ed83011) or hood up (a03cdd16), never BASE: BASE came from state_for's
# slot rule (every garment seen at the tops slot is BASE), which is right for a T-shirt and wrong for a hoodie. So
# state_for no longer answers BASE for a garment whose kind (the word after garment_s01_ in its internal name) the game's
# outfit definitions wear at least KIND_MIN times and never in BASE; kind_states gives the states they do use, which the
# Outfit editor accepts for such a garment.
KIND_MIN = 3
_KINDS = {}


def garment_kind(h):
    """The kind word of a garment's internal name (hoodiepullover in garment_s01_hoodiepullover_mr1_010_001), or None."""
    e = items.ITEMS.get(h) or {}
    n = e.get('n') or (garmentdata.FOUND.get('%08x' % h) or [None])[0] or ''
    m = re.match(r'garment_s01_([a-z]+)_(?:fr1|mr1)_\d', n)
    return m.group(1) if m else None


def kind_states(who, h):
    """(StateName, ...) the game's own outfit definitions (wearstates, every kind of evidence) give garments of h's kind
    for this character, most used first, when they wear that kind at least KIND_MIN times; () otherwise."""
    if who not in _KINDS:
        acc = {}
        for g, (_k, sts) in wearstates.GAME.get(who, {}).items():
            kd = garment_kind(g)
            if kd:
                c = acc.setdefault(kd, {})
                for st in sts:
                    c[st] = c.get(st, 0) + 1
        _KINDS[who] = {kd: tuple(sorted(c, key=lambda st: (-c[st], st))) for kd, c in acc.items() if sum(c.values()) >= KIND_MIN}
    kd = garment_kind(h)
    return _KINDS[who].get(kd, ()) if kd else ()


def no_base(who, h):
    """Whether the game never wears garments of h's kind in BASE (kind_states, KIND_MIN): a pullover hoodie."""
    sts = kind_states(who, h)
    return bool(sts) and BASE not in sts


def state_for(t, who, h, slot, rowmap):
    """(StateName to write, why). The game's own state for this very garment when any of the character's records holds
    it (one state only); else BASE when every state seen at this slot (this character's bundled outfits and this save) is BASE or
    none is seen; else None: the slot's garments use other states (shoes, some tops), so BASE would be a guess."""
    recs = _records(t, who)
    mine = {st for k, st in recs if k == h}
    if len(mine) == 1:
        return mine.pop(), 'the state this garment has in another of the character\'s outfits'
    if len(mine) > 1:
        return None, 'this garment has more than one state in the save'
    seen = {st for k, st in recs if _kit_slot(k, rowmap) == slot} | {int(x, 16) for x in STATES_SEEN_BY.get(who, {}).get(slot, {})}
    if seen <= {BASE} and no_base(who, h):
        return None, 'the game wears this kind of garment only in other states (%s)' % garment_kind(h)
    if seen <= {BASE}:
        return BASE, 'BASE: every garment seen at this slot uses it' if seen else 'BASE: no garment at this slot was ever seen worn (a guess)'
    return None, 'garments at this slot use states other than BASE'


# ---------------------------------------------------------------- inspect / preview
def inspect(b, who, hash_in, evidence=None):
    """The page's lookup for one character and one hash, nothing written: resolve() plus, for this save, whether the
    character has the item ('owned', its wardrobe rows), whether it is worn ('equipped': the row flag, 'inOutfit': the
    kit), 'keptElsewhere' (a row at this slot is flagged worn but its item isn't among the active kits: the game keeps
    that slot elsewhere in this save, $0xcabbe057 for head props; equip refuses it), 'status' (worn | owned | not_owned |
    half, half meaning one mark only where the slot isn't kept elsewhere), 'compatible', 'wornOutfit' (the slot of the
    outfit worn, and 'saved' when it is one of the 11 saved outfits, which an equip then changes), and 'conflicts': what an equip
    would take off (other worn rows at the slot, other catalogue kits at the slot in the active outfit). The StateName
    evidence comes from `evidence` (PlayerAppearance text) when given, else from this save."""
    if who not in WHO:
        raise fl.FeatureError('bad_request')
    h = parse_hash(hash_in)
    r = resolve(h)
    r['character'] = who
    r['compatible'] = who in r['who']
    s = fl.Save(b)
    wd = _wardrobes(s.text(money.SEC_INV)).get(who)
    if wd is None:
        raise fl.FeatureError('equip_layout')
    rows = [(i, sl, f) for (i, sl, f) in wd[1] if i == h]
    own = int(r['slot'], 16) if r.get('slot') else None
    r['wearable'] = any(sl == own for _, sl, _ in rows)            # a wardrobe row at the item's own slot (a locker copy isn't)
    lt = s.text(LOOKS)
    ks, kits = _active(lt, who)
    worn = worn_slot(lt, who)
    r['wornOutfit'] = {'slot': '%08x' % worn, 'saved': worn in OUTFIT_SLOTS}     # a saved outfit worn: the kit goes into it
    r['owned'] = bool(rows)
    r['inOutfit'] = any(k == h for k, _ in kits)
    rows = [x for x in rows if x[1] == own]                          # only the wardrobe row counts as worn or not
    r['equipped'] = any(f for _, _, f in rows)
    slot = int(r['slot'], 16) if r.get('slot') else None
    in_kits = {k for k, _ in kits}
    r['keptElsewhere'] = slot is not None and r['kind'] != 'vest' and any(f and sl == slot and i not in in_kits for i, sl, f in wd[1])
    r['status'] = ('worn' if r['equipped'] and (r['inOutfit'] or r['keptElsewhere']) else 'half' if r['equipped'] or r['inOutfit']
                   else 'owned' if rows else 'not_owned')
    rowmap = _row_slots(wd[1])
    r['conflicts'] = {'rows': ['%08x' % i for i, sl, f in wd[1] if f and sl == slot and i != h] if slot else [],
                      'kits': ['%08x' % k for k, _ in kits if k != h and slot is not None and _kit_slot(k, rowmap) == slot]}
    r['kitsKept'] = ['%08x' % k for k, _ in kits if _kit_slot(k, rowmap) is None]  # slot unknown: never removed
    st, why = state_for(evidence or s.text(LOOKS), who, h, slot, rowmap) if slot is not None else (None, 'no slot')
    r['state'], r['stateWhy'] = ('%08x' % st if st is not None else None), why
    return r


def _items_path(nth, idx):
    return [fl.CODE, fl.key(money.SEC_INV), P.K_INVENTORIES, nth, P.K_WARDROBE, money.K_FLAG, idx]


def _plan(b, who, h, equip, ack, evidence=None, kept=False):
    """inspect() for one item of the edit, after its refusals (unknown_item, not_compatible, hides_outfit (equip only:
    taking such a piece off is fine), kept_elsewhere, unverified_slot). `kept` lets an unequip take off a row the game
    keeps outside the active outfit (inspect's keptElsewhere): the Outfit editor's "Take off" asks for exactly that. It
    is lifted only for an unequip of the also-worn item itself (its wardrobe row flagged worn, its kit not in the outfit),
    so the only thing written is that row's flag: never for an equip, nor for another item at a slot kept elsewhere."""
    r = inspect(b, who, h, evidence)
    if not r['known']:
        raise fl.FeatureError('unknown_item')
    if not r['compatible']:
        raise fl.FeatureError('not_compatible')
    if equip and h in HIDES.get(who, {}):
        raise fl.FeatureError('hides_outfit')
    if r['keptElsewhere'] and not (kept and not equip and r['equipped'] and not r['inOutfit']):
        raise fl.FeatureError('kept_elsewhere')
    if equip and not r['verified'] and not ack:
        raise fl.FeatureError('unverified_slot')
    return r


def preview(b, edit, evidence=None):
    """What apply(b, edit) would do, as lines for the page, nothing written; the refusals are apply's."""
    out, log = apply(b, edit, evidence)
    return log


def _norm(edit):
    """edit {who: {'equip': [hash], 'unequip': [hash], 'addIfMissing': bool, 'acknowledgeUnverified': bool,
    'takeOffKept': bool}} -> checked."""
    if not isinstance(edit, dict) or set(edit) - set(WHO):
        raise fl.FeatureError('bad_request')
    out = {}
    for who in WHO:
        c = edit.get(who)
        if c is None:
            continue
        if not isinstance(c, dict) or set(c) - {'equip', 'unequip', 'addIfMissing', 'acknowledgeUnverified', 'takeOffKept'}:
            raise fl.FeatureError('bad_request')
        for k in ('addIfMissing', 'acknowledgeUnverified', 'takeOffKept'):
            if not isinstance(c.get(k, False), bool):
                raise fl.FeatureError('bad_request')
        lists = {}
        for k in ('equip', 'unequip'):
            v = c.get(k, [])
            if not isinstance(v, list) or len(v) > 8:
                raise fl.FeatureError('bad_request')
            lists[k] = [parse_hash(x) for x in v]
        if set(lists['equip']) & set(lists['unequip']) or len(set(lists['equip'])) != len(lists['equip']):
            raise fl.FeatureError('bad_request')
        slots = [resolve(h).get('slot') for h in lists['equip']]
        if len({x for x in slots if x}) != len([x for x in slots if x]):
            raise fl.FeatureError('same_slot')                   # the second would take the first off again
        out[who] = {**lists, 'add': c.get('addIfMissing', False), 'ack': c.get('acknowledgeUnverified', False),
                    'kept': c.get('takeOffKept', False)}
    return out


def apply(b, edit, evidence=None):
    """-> (new bytes, log). Equips and unequips as the module docstring says. A second run changes nothing. `evidence`:
    the save the StateName evidence is read from (savedit passes the save before the patch's outfit parts), else b."""
    edit = _norm(edit)
    ev_t = fl.Save(evidence).text(LOOKS) if evidence is not None else fl.Save(b).text(LOOKS)
    log = []
    # 0. validate everything against the original save before writing anything
    need, vest = {}, {}
    for who, c in edit.items():
        for h in c['equip']:
            r = _plan(b, who, h, True, c['ack'], ev_t)
            if not r['owned']:
                if not c['add']:
                    raise fl.FeatureError('not_owned')
                if r['kind'] == 'vest':
                    raise fl.FeatureError('no_vest')                 # a vest isn't a catalogue item: it can't be added here
                need.setdefault(who, []).append('%08x' % h)
            elif not r['wearable']:
                raise fl.FeatureError('no_wardrobe_row')
            if r['kind'] != 'vest' and r['owned'] and r['state'] is None:
                raise fl.FeatureError('unknown_state')
        for h in c['unequip']:
            r = _plan(b, who, h, False, True, ev_t, c['kept'])
            if r['kind'] == 'vest':
                raise fl.FeatureError('unverified_slot')             # taking the vest off is not something a game-written save shows
        vest[who] = any(resolve(h)['kind'] == 'vest' for h in c['equip'])
    if any(vest.values()):
        # the vest is player.py's 'wear the vest' (it seeds the armour record, flags only its wardrobe row): verified, not re-done here
        b, vlog = P.apply(b, {w: {'wearVest': True} for w, v in vest.items() if v})
        log += vlog
        for who in edit:
            edit[who]['equip'] = [h for h in edit[who]['equip'] if resolve(h)['kind'] != 'vest']
    if need:                                                      # a missing item goes into the wardrobe first
        b, ilog = items.apply(b, {'add': [{'owner': w, 'item': i} for w in WHO for i in need.get(w, [])]})
        log += ilog
    s = fl.Save(b)
    lt, it = s.text(LOOKS), s.text(money.SEC_INV)
    lt0, it0 = lt, it
    wds = _wardrobes(it)
    removed = {}
    for who, c in edit.items():
        nth, rows = wds[who]
        rowmap = _row_slots(rows)
        for h in c['equip'] + c['unequip']:
            on = h in c['equip']
            slot = int(resolve(h)['slot'], 16)
            ks, kits = _active(lt, who)
            want_rows = {i for i, (ih, sl, f) in enumerate(rows) if ih == h and sl == slot}      # the wardrobe row only
            if on:
                drop = {i for i, (ih, sl, f) in enumerate(rows) if sl == slot and ih != h and f}
            else:
                drop = set()
            did = False
            for i in sorted(want_rows | drop):
                new = i in want_rows and on
                if rows[i][2] != new:
                    it = je.put(it, _items_path(nth, i), b'true' if new else b'false')
                    rows[i] = (rows[i][0], rows[i][1], new)
                    did = True
            gone = [k for k, _ in kits if (k == h and not on) or (on and k != h and _kit_slot(k, rowmap) == slot)]
            removed.setdefault(who, set()).update(gone)
            have = any(k == h for k, _ in kits)
            if gone or (on and not have):
                keep = [lt[a:z] for k, (a, z) in kits if k not in gone]
                if on and not have:
                    st, _why = state_for(ev_t, who, h, slot, rowmap)
                    if st is None:
                        raise fl.FeatureError('unknown_state')
                    keep.append(b'{"%s":{"$data":"0x%08x"},"%s":{"$data":"0x%08x"}}' % (K_KIT.encode(), h, K_STATE.encode(), st))
                lt = lt[:ks[0]] + b'[' + b','.join(keep) + b']' + lt[ks[1]:]
                did = True
            r = resolve(h)
            if not did:
                continue
            saved = worn_slot(lt, who) in OUTFIT_SLOTS and bool(gone or (on and not have))   # the saved outfit worn changed
            log.append({'what': 'equip', 'label': 'Garment %s (%s%s): %s' % ('put on' if on else 'taken off', P.NAME[who],
                                                                       ', in the saved outfit worn' if saved else '', r.get('name') or '%08x' % h),
                        'from': 'worn' if not on else 'off', 'to': 'worn' if on else 'off', 'character': who, 'hash': '%08x' % h,
                        'slot': r.get('slotName') or r.get('slot'), 'verified': r['verified'], 'savedOutfit': saved,
                        'replaced': ['%08x' % k for k in gone if k != h]})
    if lt == lt0 and it == it0:
        return b, log
    _verify(lt0, lt, it0, it, edit, removed)
    s.set_text(LOOKS, lt)
    s.set_text(money.SEC_INV, it)
    return s.build(), log


def _verify(lt0, lt, it0, it, edit, removed):
    """Both sections still parse, and differ from the old ones only in the planned places: the same row counts and
    columns, flags only on the planned rows, and the active outfit's kits as planned."""
    try:
        a, z = json.loads(lt0), json.loads(lt)
        ia, iz = json.loads(it0), json.loads(it)
    except ValueError as e:
        raise fl.FeatureError('verify_failed') from e
    ka, kz = _kitsjson(a), _kitsjson(z)
    for who in WHO:
        c = edit.get(who)
        old, new = ka[who], kz[who]
        if c is None:
            if old != new:
                raise fl.FeatureError('verify_failed')
            continue
        touched = set(c['equip']) | set(c['unequip'])
        gone = removed.get(who, set())
        # every kit that is neither named nor planned to go (a same-slot conflict) survives, in order
        if [k for k in old if k[0] not in touched and k[0] not in gone] != [k for k in new if k[0] not in touched]:
            raise fl.FeatureError('verify_failed')
        if any(h not in [k[0] for k in new] for h in c['equip']) or any(h in [k[0] for k in new] for h in c['unequip']):
            raise fl.FeatureError('verify_failed')
    # everything outside the two arrays is identical: blank the arrays out and compare
    for doc in (a, z):
        _blank(doc)
    for doc in (ia, iz):
        for inv in doc[fl.CODE][fl.key(money.SEC_INV)][P.K_INVENTORIES]:
            if isinstance(inv, dict) and isinstance(inv.get(P.K_WARDROBE), dict):
                inv[P.K_WARDROBE][money.K_FLAG] = None
    if a != z or ia != iz:
        raise fl.FeatureError('verify_failed')
    ra, rz = _flags(json.loads(it0)), _flags(json.loads(it))
    for who in WHO:
        c = edit.get(who) or {}
        touched = set(c.get('equip', [])) | set(c.get('unequip', []))
        slots = {int(resolve(h)['slot'], 16) for h in c.get('equip', [])}
        for (i, sl, _), (i2, sl2, _) in zip(ra[who], rz[who]):
            if (i, sl) != (i2, sl2):
                raise fl.FeatureError('verify_failed')
        for (i, sl, f), (_, _, f2) in zip(ra[who], rz[who]):
            if f != f2 and i not in touched and sl not in slots:
                raise fl.FeatureError('verify_failed')


def _kitsjson(doc):
    """{who: [(kit, state)] of its active outfit}"""
    out = {}
    entries = doc[fl.CODE][fl.key(LOOKS)][K_OUTFITS]
    for who in WHO:
        e = next((x for x in entries if x['$key'] == '0x%08x' % P.OUTFIT_KEY[who]), None)
        rec = e and next((r for r in e[K_SAVED] if r['$key'] == e[K_ACTIVE]['$data']), None)
        if rec is None:
            raise fl.FeatureError('equip_layout')                   # an entry or its active outfit is missing
        out[who] = [(int(k[K_KIT]['$data'], 16), k[K_STATE]['$data']) for k in rec[K_KITS]]
    return out


def _blank(doc):
    for e in doc[fl.CODE][fl.key(LOOKS)][K_OUTFITS]:
        if e.get('$key') in ['0x%08x' % P.OUTFIT_KEY[w] for w in WHO]:
            act = e[K_ACTIVE]['$data']
            for r in e[K_SAVED]:
                if r['$key'] == act:
                    r[K_KITS] = None


def _flags(doc):
    out = {}
    for inv in doc[fl.CODE][fl.key(money.SEC_INV)][P.K_INVENTORIES]:
        iid = inv.get(P.K_INVENTORY_ID) if isinstance(inv, dict) else None
        who = next((w for w, i in P.INVENTORY_ID.items() if isinstance(iid, int) and iid & fl.M32 == i), None)
        if who:
            w = inv[P.K_WARDROBE]
            its, sl, fg = (money._data(w.get(k)) for k in (money.K_ITEM, money.K_SLOT, money.K_FLAG))
            out[who] = [(i & fl.M32, s & fl.M32, f) for i, s, f in zip(its, sl, fg)]
    return out
