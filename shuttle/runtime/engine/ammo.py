# Save Garage - Copyright (C) 2026 Save Garage contributors - GNU GPL v3; see LICENSE.
"""Add missing ordinary ammo types for Lucia and Jason, built the way the game writes a character's ammo rows
(Save Garage feature module, shown on the Ammo tab).

WHERE AMMO LIVES (inventory section d3f59a5e, Lucia's inventory 0 and Jason's inventory 1)
  Every ordinary ammo type a character carries is one main-list row at slotid_ammo under the character's own
  `character` row (list 5, slotid_character_0 or _1): ItemIds ammo_<type>, Quantities the round count, EquippedFlags
  false. A character who hasn't picked up or bought an ammo type has no row for it.

WHAT IS OFFERED (STANDARD and SPECIAL below)
  The ten ordinary ammo types whose full loads are known (savedit.AMMO_FULL): pistol, revolver, SMG, assault rifle,
  shotgun, sniper rifle, tactical rifle, machine gun, minigun and small game rifle. Grenades, sticky bombs, Molotovs and
  Flash Grenades are added together with their weapons by guns.py (adding their ammo alone leaves an ammo-only state no
  game save shows).
  1.55.0 (dev_scratch/findings/vehicles-weapons.md item 2): five special types, SPECIAL, each at the most rounds a
  game-written row holds of it, or where none does, the most other consoles' saves hold. Their full loads aren't
  known, so the Ammo tab still edits them up to savedit.AMMO_MAX. Game-written rows: RPG ammo 5 (8 rows), speargun ammo
  10 (11 rows), flare gun ammo 5 (1 row; other saves hold up to 6); no game-written save holds grenade launcher ammo or
  a Coil Shocker charge, and other consoles' saves hold up to 12 of each (20 and 18 rows at 12). Every such row in every
  save on this machine is one main-list row under the character's root at slotid_ammo, not equipped, as the ordinary
  types are. Experimental, not tested on a PS5.
  1.57.0 (Discord request): the non-lethal ammo chapter 5 missions hand out, NONLETHAL (savedit.AMMO_NONLETHAL): Rubber
  Pistol Ammo 100, Rubber Assault Rifle Ammo 300, Sniper Rifle Non-Lethal Ammo 80, each the most the item catalogue
  lets slotid_ammo hold of it. No save of the owner's holds one; the only save on this machine that does is another
  console's (the mega save, read only), with each for both characters at exactly those amounts, one main-list row under
  the character's root at slotid_ammo, not equipped: the shape of every ammo row, so they are written the same way.
  Whether the game lets a gun load them outside those missions isn't known, so they are only added when picked one by
  one: 'all' (Add all missing) leaves them out. Experimental, not tested on a PS5.

WHAT IT CHANGES (the inventory section only: no stat, no money, no existing row)
  For each chosen ammo type the character doesn't carry yet, appends one main-list row under the character's
  row at slotid_ammo holding a full load (savedit.AMMO_FULL[kind]; a special type SPECIAL[kind]), not equipped, registered in Items as (row << 4) | 1,
  with a GUID of the console's (items.py's way: the console's high 32 bits, counting up from the highest GUID of that
  console). Types the character already carries are left alone, so applying the same edit again changes nothing. The
  section's text is edited in place column by column, never re-serialised.

CHECKED BEFORE AND AFTER (refused with FeatureError, nothing written)
  inventory_damaged (guns._view's rules), ammo_layout (the inventory isn't shaped as guns._view needs, or a standard
  ammo row isn't one main-list row under the character's row holding at least 1), item_limit (Items would pass
  money.item_cap), not_offered (not one of STANDARD or SPECIAL), bad_request, guid_overflow, verify_failed (the inventory isn't
  the old one plus exactly those new rows).

RISK: experimental. Not tested on a PS5 yet.
"""
import featurelib as fl
import guns
import items
import money
import savedit

FEATURE = 'missing_ammo'
SEC = money.SEC_INV
J = money.joaat
M32 = fl.M32
Q = money.K_QTY
SLOT_AMMO = guns.AMMO_SLOT
CHARACTERS, NTH, NAME = guns.CHARACTERS, guns.NTH, guns.NAME
ITEM_LIMIT, ITEM_MAX, ITEM_HEADROOM = money.ITEM_LIMIT, money.ITEM_MAX, money.ITEM_HEADROOM

# The ten ordinary ammo types with known full loads, in savedit.AMMO_TYPES order.
STANDARD = tuple(t for t in savedit.AMMO_TYPES if t in savedit.AMMO_FULL)
# 1.55.0: special types and the rounds each is added with (WHAT IS OFFERED); their full loads aren't known
SPECIAL = {'launched_grenade': 12, 'special_flare': 5, 'special_stun': 12, 'launched_rpg': 5, 'speargun': 10}
# 1.57.0: non-lethal ammo at its full load (WHAT IS OFFERED); never part of 'all'
NONLETHAL = dict(savedit.AMMO_NONLETHAL)
AMOUNT = dict({t: savedit.AMMO_FULL[t] for t in STANDARD}, **SPECIAL, **NONLETHAL)
ORDER = [savedit.AMMO_HASH[t] for t in STANDARD + tuple(SPECIAL) + tuple(NONLETHAL)]
ALL = [h for h in ORDER if savedit.AMMO_ITEMS[h] not in NONLETHAL]      # what 'all' adds
BY_HASH = {savedit.AMMO_HASH[t]: t for t in AMOUNT}
FULL = {h: AMOUNT[t] for h, t in BY_HASH.items()}             # what a type is added with
LABEL = {h: savedit.AMMO_LABELS[t] for h, t in BY_HASH.items()}
ITEM_NAME = {h: 'ammo_launched_spear' if t == 'speargun' else 'ammo_' + t for h, t in BY_HASH.items()}


class _State:
    """One character's inventory, checked with guns._view's rules, and its existing ordinary ammo rows."""

    def __init__(self, inv, who):
        try:
            self.view = guns._view(inv, who)
        except fl.FeatureError as e:
            raise fl.FeatureError('ammo_layout' if str(e) == 'guns_layout' else str(e)) from e
        qty = guns._column(inv[money.K_MAIN][Q], False)
        self.rows = {}                                           # item -> {'pos', 'guid', 'qty'}
        for r in self.view['rows']:
            if r['item'] not in FULL or r['slot'] != SLOT_AMMO:
                continue
            if r['list'] != 1 or r['parent_guid'] != self.view['root'] or r['item'] in self.rows or qty[r['pos']] < 1:
                raise fl.FeatureError('ammo_layout')
            self.rows[r['item']] = {'pos': r['pos'], 'guid': r['guid'], 'qty': qty[r['pos']]}


# ---------------------------------------------------------------- read
def read(b):
    """Ordinary and special ammo types each character doesn't carry yet (GET /api/slot's 'missingAmmo'), with what each is
    added with ('full': the full load, or for a special type the most a save holds; 'special' true for those;
    'nonLethal' true for the non-lethal types, which 'all' leaves out), and the inventory's Items count and free slots
    under money.item_cap."""
    t = fl.Save(b).text(SEC)
    try:
        _, invs = guns._inventories(t)
    except (fl.FeatureError, ValueError, KeyError, TypeError):
        invs = None
    chars = []
    for who, name, nth in CHARACTERS:
        c = {'key': who, 'name': name, 'problem': None, 'items': None, 'itemsFree': None, 'missing': []}
        try:
            if invs is None:
                raise fl.FeatureError('ammo_layout')
            st = _State(invs[nth], who)
        except fl.FeatureError as e:
            c['problem'] = str(e)
            chars.append(c)
            continue
        c['items'] = len(st.view['items'])
        c['itemsFree'] = money.item_cap(c['items'], ITEM_MAX, ITEM_HEADROOM) - c['items']
        for h in ORDER:
            kind = BY_HASH[h]
            if h not in st.rows:
                c['missing'].append({'id': fl.hexid(h), 'type': kind, 'name': ITEM_NAME[h],
                                     'label': LABEL[h], 'full': FULL[h], 'special': kind in SPECIAL,
                                     'nonLethal': kind in NONLETHAL})
        chars.append(c)
    return {'feature': FEATURE, 'characters': chars, 'itemLimit': ITEM_LIMIT, 'itemMax': ITEM_MAX, 'itemSeen': money.ITEM_SEEN,
            'itemHeadroom': ITEM_HEADROOM, 'risk': 'experimental'}


# ---------------------------------------------------------------- apply
def _choice(choice):
    """{who: [items, in ORDER]} from {'lucia': [ids (8 hex digits)] | 'all', 'jason': ...}. 'all' is every type but the
    non-lethal ones (NONLETHAL), which are added only when picked by id."""
    if not isinstance(choice, dict) or set(choice) - set(NTH):
        raise fl.FeatureError('bad_request')
    out = {}
    for who in NTH:
        want = choice.get(who)
        if want is None:
            continue
        if want == 'all':
            out[who] = list(ALL)
            continue
        if not isinstance(want, list):
            raise fl.FeatureError('bad_request')
        ids = {items._hex(x) for x in want}                     # bad_request for anything but 8 hex digits
        if ids - set(FULL):
            raise fl.FeatureError('not_offered')
        out[who] = [h for h in ORDER if h in ids]
    return out


class _NewRows:
    """The rows a character gets, in the form items._layout takes: one main-list ammo row per missing type."""

    def __init__(self, st, add):
        self.rows = [{'list': 1, 'item': h, 'slot': SLOT_AMMO, 'parent': ('old', st.view['root']), 'qty': FULL[h],
                      'eq': False, 'extra': {}} for h in add]


def _guids(invs):
    """Next GUID of the console, as items.apply does: sp_player's high 32 bits, low 32 bits counting up above every
    GUID of that console in any inventory, skipping any value already in use."""
    high, used, low = items._console(invs)
    at = [low]

    def next_guid():
        while True:
            at[0] += 1
            if at[0] > M32:
                raise fl.FeatureError('guid_overflow')
            u = (high << 32) | at[0]
            if u not in used:
                used.add(u)
                return items._signed(u)
    return next_guid


def apply(b, choice):
    """choice: {'lucia': [ammo ids] | 'all', 'jason': [...] | 'all'} -> (new bytes, log). Each chosen ordinary ammo type
    a character doesn't carry yet is added under the character's row at a full load; types already carried are skipped."""
    want = _choice(choice)
    if not any(want.values()):
        return b, []
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = guns._inventories(t)
    plans = {}
    for who, wanted in want.items():
        st = _State(invs[NTH[who]], who)                         # a damaged inventory or another layout: refused, nothing written
        add = [h for h in wanted if h not in st.rows]
        if add:
            if money.item_over(len(st.view['items']), len(add), ITEM_MAX, ITEM_HEADROOM, who):
                raise fl.FeatureError('item_limit', money.item_detail(who, len(st.view['items']), len(add), ITEM_MAX, ITEM_HEADROOM))
            plans[who] = (st, add)
    if not plans:
        return b, []
    laid, t1 = {}, t
    try:
        next_guid = _guids(invs)
        for who in sorted(plans, key=lambda w: NTH[w]):          # Lucia's GUIDs first, then Jason's
            st, add = plans[who]
            laid[who] = items._layout(_NewRows(st, add), invs[NTH[who]], next_guid)
        for who in sorted(laid, key=lambda w: -NTH[w]):          # Jason's inventory comes later in the text: it goes first
            values, new_parents, new_items, _ = laid[who]
            t1 = items._edit(t1, NTH[who], invs[NTH[who]], values, new_parents, new_items, [])
    except fl.FeatureError as e:
        raise fl.FeatureError('ammo_layout' if str(e) == 'items_layout' else str(e)) from e
    top1, invs1 = guns._inventories(t1)
    if len(invs1) != len(invs) or {k: v for k, v in top1.items() if k != guns.K_INVS} != {k: v for k, v in top.items() if k != guns.K_INVS}:
        raise fl.FeatureError('verify_failed')
    log = []
    for i, (a, z) in enumerate(zip(invs, invs1)):
        who = next((w for w in plans if NTH[w] == i), None)
        if who is None:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        st, add = plans[who]
        values, new_parents, new_items, _ = laid[who]
        items._verify(a, z, who, values, new_parents, new_items, [], None)
        after = _State(z, who)
        for h in add:
            if h not in after.rows or after.rows[h]['qty'] != FULL[h]:
                raise fl.FeatureError('verify_failed')
        n_items = len(st.view['items'])
        for h in add:
            log.append({'what': 'missing_ammo', 'label': '%s (%s)' % (LABEL[h], NAME[who]), 'from': 0, 'to': FULL[h],
                        'character': who, 'type': BY_HASH[h], 'item': fl.hexid(h), 'items': [n_items, n_items + len(add)]})
    s.set_text(SEC, t1)
    return s.build(), log
