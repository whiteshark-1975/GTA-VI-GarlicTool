# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Phone contacts (Save Garage feature module, the World tab): put a contact the story took off the phones back on
them, or add a contact this save doesn't have yet. Experimental, not tested on a PS5.

WHERE IT LIVES
  ScriptCellphoneSim (ScriptSaveBlock 24d043f2 / 96f1a1c3 / 45a134ec):
    SimStateSaveData 30aa3b16: one row per phone, SimId dba48883 = simidjason 87435872, simidlucia 1786051b,
      simidnate 26a2b782 (all three in every save).
    ContactSaveData 3c6eac0e: [{ContactId d9cd190c (joaat of the contact's lower-case name as a signed int: wyman,
      karim, kenton, cal ...), TargetSimIds 6c35465f ([{"$data":"0x<sim>"}], the phones that have the contact),
      IsSuggestedContact 26ca8c5c}].
  Section e576e2f2 (CodeSaveBlock): b75e2e50 [{$key "0x%08x", flags 67d26872 (0/1), owner 8c060170}], sorted by key.
  owner 2 rows are contacts (35 of 84 in the owner's last save), owner 1 rows are other things. A contact's row is
  written with flags 1 and turns to 0 later (as a "new" mark would).

WHAT THE GAME DOES (the owner's playthrough, backups 20261124 SARC0000 -> SARC0005, and 151 saves overall)
  * A new contact is appended at the end of ContactSaveData (30 -> 59 -> 79 -> 84 rows); rows never move and are never
    removed. Most are written with IsSuggestedContact false.
  * A contact the story takes away keeps its row with TargetSimIds emptied (Andrea, Felipe, Nicole, Bailey, the Fleeca
    bank manager: 100 to 143 saves show them with no phone). A phone is also added to an existing row in place
    (873c07c8: [Nate] -> [Nate, Lucia]).
  * The e576e2f2 row of a contact is inserted at its sorted place with flags 1 and owner 2, in the same interval as
    the contact or later; for some contacts there is never one.

WHAT IT WRITES ({'restore': [contact ids], 'add': [contact ids]}, ids as 8 hex digits)
  restore: a contact whose row is there with no phone gets the phones game-written saves show it on (CONTACTS), in
    place; nothing else in its row changes.
  add: a contact this save has no row for gets one at the end of ContactSaveData, {ContactId, TargetSimIds,
    IsSuggestedContact false} in the save's own key order, and, when game-written saves give it one, an e576e2f2 row
    {$key, flags 1, owner 2} at its sorted place.
  Only contacts in CONTACTS: names that resolve and that game-written saves show on the same phones (Noah, Rosebud and
  Sap, whose phone differs from save to save, and Scarlet Sun, seen in two saves only, are left out). Jason and Lucia themselves
  are never offered. The read-back checks both lists and that every other byte and section is unchanged.

RISK: experimental, not tested on a PS5. A contact the story took away may be gone for a reason, and one added early may
call about something that hasn't started yet, or the game may take it off again when it loads the save.
"""
import json

import featurelib as fl
import heistprep

FEATURE = 'contacts'
SEC = 0x96f1a1c3                                   # ScriptCellphoneSim
SEC_E = 0xe576e2f2                                 # the contact and place list
SCRIPT, INNER = '$0x24d043f2', '$0x45a134ec'
K_SIMS, K_CONTACTS = '$0x30aa3b16', '$0x3c6eac0e'
K_SIMID = '$0xdba48883'
K_CID, K_TARGETS, K_SUGGESTED = '$0xd9cd190c', '$0x6c35465f', '$0x26ca8c5c'
K_E = '$0xb75e2e50'
K_EKEY, K_FLAGS, K_OWNER = '$key', '$0x67d26872', '$0x8c060170'
SIMS = {'j': 0x87435872, 'l': 0x1786051b, 'n': 0x26a2b782}
PHONE = {0x87435872: 'jason', 0x1786051b: 'lucia', 0x26a2b782: 'nate'}
# contact id: (name, phones in the order game-written saves list them, e576e2f2 row in game-written saves). From 151
# distinct decrypted saves (saves/SARC0009, edited by another tool, left out), 7 Dec 2026.
CONTACTS = {
    0x86199a43: ('Andrea', 'jl', True), 0x7deb89e3: ('Andres', 'jl', True), 0x3389fae9: ('Andy', 'lj', False),
    0x961db1f5: ('Annabelle', 'lj', False), 0x2068e5a2: ('Baelux', 'lj', True), 0x6f1bac7b: ('Bailey', 'l', False),
    0x518c336e: ('Beau Carson', 'jl', False), 0x6daf447e: ('Billy', 'jl', False), 0xe72af09f: ('Boobie', 'lj', True),
    0x2913c629: ('Brian', 'jl', True), 0x90f35b2f: ('Busybody neighbour', 'j', False), 0xf7550e55: ('Cal', 'jl', True),
    0x71075c50: ('Cesar Navarro', 'jl', False), 0x3207d50c: ('Chester Fuller', 'jl', False), 0xc0ba40ae: ('Dardan', 'jl', True),
    0x715d2c95: ('Donnie', 'j', True), 0xfdae3c8a: ('Dook', 'lj', False), 0x1fef187b: ('Drequan', 'jl', True),
    0x7031448e: ('Dunk', 'lj', True), 0xfe9b1ce8: ('Felipe', 'jl', False), 0xf2280a84: ('Fleeca bank manager', 'j', False),
    0x95087e36: ('Floyd Martin', 'jl', False), 0x5e956827: ('Freddie', 'jl', False), 0x0f450ed3: ('Giorgio', 'jl', True),
    0x5adb2543: ('Gun store clerk', 'j', False), 0xcf27ffc6: ('Gustavo Herrera', 'jl', False), 0xdfa7f6e3: ('Joey', 'j', False),
    0xdb158746: ('Karim', 'lj', True), 0x1a9a4962: ('Kat', 'jl', True), 0x77619651: ('Kenton', 'j', True),
    0x246b6400: ('Kirk', 'jl', False), 0x2b393413: ('Linda', 'jl', True), 0x95fb24e0: ('Liz', 'lj', False),
    0x4dc02cf9: ('Lucretia Law Group', 'lj', False), 0x03a885e6: ('Mandy', 'j', False), 0xb9c89aac: ('Mattia', 'jl', True),
    0x0c5b75fb: ('Nate', 'l', True), 0xd3d89735: ('Nicole', 'jl', False), 0x7e6cb4b2: ('Petra Navarro', 'jl', False),
    0xc43a13c2: ('RB Shaw', 'lj', True), 0x24fb352a: ('Raina', 'n', True), 0xc71dbe0e: ('Randy', 'lj', True),
    0x8576521b: ('Raul', 'lj', True), 0x4840ca37: ('Roxy', 'jl', True), 0xdbb4d5e2: ('Santino', 'jl', False),
    0x6953fe3c: ('Smoke shop clerk', 'lj', False), 0xf41887f3: ('Sparky', 'jl', False), 0x909572cc: ('Tyrone', 'lj', True),
    0x58197a18: ('Valentina', 'lj', True), 0xe71c90bb: ('Vicki', 'lj', True), 0x82e5b023: ('Wade Howard', 'jl', False),
    0x01d27a98: ('Wyman', 'jl', True), 0x3ef528fe: ('Yolanda', 'l', False),
}


def _s32(x):
    x &= fl.M32
    return x - (1 << 32) if x & 0x80000000 else x


def _int(t, vs, ve):
    tok = t[vs:ve]
    if not tok or not tok.lstrip(b'-').isdigit():
        raise fl.FeatureError('layout_changed')
    return int(tok)


def _contacts(t):
    """(list start, [(contact id u32, [sims], suggested, (start, end), targets array start, [keys])], {sim ids})."""
    inner_s, _ = fl.walk(t, SCRIPT, fl.key(SEC), INNER)
    lst, _ = fl.member(t, inner_s, K_CONTACTS)
    out = []
    for s, e in fl.elements(t, lst):
        m = fl.members(t, s)
        keys = [k for k, _, _ in m]
        if sorted(keys) != sorted((K_CID, K_TARGETS, K_SUGGESTED)):
            raise fl.FeatureError('layout_changed')
        v = {k: (vs, ve) for k, vs, ve in m}
        sims = [heistprep._id(t, a) for a, _ in fl.elements(t, v[K_TARGETS][0])]
        sug = t[v[K_SUGGESTED][0]:v[K_SUGGESTED][1]]
        if sug not in (b'true', b'false'):
            raise fl.FeatureError('layout_changed')
        out.append((_int(t, *v[K_CID]) & fl.M32, sims, sug == b'true', (s, e), v[K_TARGETS][0], keys))
    sims_s, _ = fl.member(t, inner_s, K_SIMS)
    phones = set()
    for s, _ in fl.elements(t, sims_s):
        phones.add(heistprep._id(t, fl.member(t, s, K_SIMID)[0]))
    return lst, out, phones


def _e_rows(t):
    """(list start, [(key u32, flags, owner, (start, end), [keys])])."""
    lst, _ = fl.walk(t, fl.CODE, fl.key(SEC_E), K_E)
    out = []
    for s, e in fl.elements(t, lst):
        m = fl.members(t, s)
        keys = [k for k, _, _ in m]
        if sorted(keys) != sorted((K_EKEY, K_FLAGS, K_OWNER)):
            raise fl.FeatureError('layout_changed')
        v = {k: (vs, ve) for k, vs, ve in m}
        tok = t[v[K_EKEY][0]:v[K_EKEY][1]]
        if len(tok) != 12 or tok[:3] != b'"0x':
            raise fl.FeatureError('layout_changed')
        out.append((int(tok[3:-1], 16), _int(t, *v[K_FLAGS]), _int(t, *v[K_OWNER]), (s, e), keys))
    return lst, out


def _phones(code):
    return [SIMS[c] for c in code]


def read(b):
    """The phone contacts of this save (GET /api/world's 'contacts'): 'restore' (contacts with no phone that can be put
    back) and 'add' (contacts this save has no row for), each with its name and phones."""
    s = fl.Save(b)
    try:
        _, rows, phones = _contacts(s.text(SEC))
        _, erows = _e_rows(s.text(SEC_E))
    except (fl.money.SaveError, ValueError, KeyError, IndexError):
        return {'feature': FEATURE, 'restore': [], 'add': [], 'problem': 'layout_changed', 'risk': 'experimental'}
    have = {r[0]: r for r in rows}
    restore, add = [], []
    for cid, (name, code, _) in sorted(CONTACTS.items(), key=lambda x: x[1][0]):
        ph = _phones(code)
        x = {'id': fl.hexid(cid), 'name': name, 'phones': [PHONE[p] for p in ph]}
        if not set(ph) <= phones:
            continue
        if cid in have:
            if not have[cid][1]:
                restore.append(x)
        else:
            add.append(x)
    return {'feature': FEATURE, 'contacts': len(rows), 'onPhones': sum(1 for r in rows if r[1]), 'restore': restore,
            'add': add, 'listRows': len(erows), 'risk': 'experimental'}


def _ids(v):
    if v is None:
        return []
    if not isinstance(v, list) or any(not isinstance(x, str) for x in v):
        raise fl.FeatureError('bad_request')
    try:
        out = [int(x, 16) for x in v]
    except ValueError:
        raise fl.FeatureError('bad_request') from None
    if len(set(out)) != len(out):
        raise fl.FeatureError('bad_request')
    return out


def _targets(code):
    return b'[' + b','.join(b'{"$data":"0x%08x"}' % p for p in _phones(code)) + b']'


def apply(b, choice):
    """choice: {'restore': [ids], 'add': [ids]}. -> (new bytes, log). Refusals: bad_request, unknown_contact (detail:
    the id), contact_not_offered (detail: the id), layout_changed, verify_failed."""
    if not isinstance(choice, dict) or set(choice) - {'restore', 'add'}:
        raise fl.FeatureError('bad_request')
    restore, add = _ids(choice.get('restore')), _ids(choice.get('add'))
    if set(restore) & set(add):
        raise fl.FeatureError('bad_request')
    for cid in restore + add:
        if cid not in CONTACTS:
            raise fl.FeatureError('unknown_contact', detail=fl.hexid(cid))
    if not restore and not add:
        return b, []
    s = fl.Save(b)
    t0, e0 = s.text(SEC), s.text(SEC_E)
    lst, rows, phones = _contacts(t0)
    have = {r[0]: r for r in rows}
    offered = read(b)
    ok_restore = {int(x['id'], 16) for x in offered['restore']}
    ok_add = {int(x['id'], 16) for x in offered['add']}
    for cid in restore:
        if cid not in ok_restore:
            raise fl.FeatureError('contact_not_offered', detail=fl.hexid(cid))
    for cid in add:
        if cid not in ok_add:
            raise fl.FeatureError('contact_not_offered', detail=fl.hexid(cid))
    orders = {tuple(r[5]) for r in rows}
    if len(orders) != 1:
        raise fl.FeatureError('layout_changed')
    keys = list(orders.pop())
    log = []
    # ContactSaveData: the new rows at the end first (after every restored row), then the restores from the end back
    t = t0
    if add:
        recs = []
        for cid in add:
            vals = {K_CID: b'%d' % _s32(cid), K_TARGETS: _targets(CONTACTS[cid][1]), K_SUGGESTED: b'false'}
            recs.append(b'{' + b','.join(b'"%s":%s' % (k.encode(), vals[k]) for k in keys) + b'}')
        end = rows[-1][3][1] if rows else lst + 1
        t = t[:end] + (b',' if rows else b'') + b','.join(recs) + t[end:]
    for cid in sorted(restore, key=lambda c: -have[c][4]):
        a = have[cid][4]
        z = fl.value_end(t, a)
        if t[a:z] != b'[]':
            raise fl.FeatureError('layout_changed')
        t = t[:a] + _targets(CONTACTS[cid][1]) + t[z:]
    # e576e2f2: a row for each added contact that has one in game-written saves, at its sorted place
    e = e0
    elst, erows = _e_rows(e0)
    ekeys = [r[0] for r in erows]
    if ekeys != sorted(ekeys) or len(set(ekeys)) != len(ekeys):
        raise fl.FeatureError('layout_changed')
    eorders = {tuple(r[4]) for r in erows}
    if len(eorders) > 1:
        raise fl.FeatureError('layout_changed')
    ekorder = list(eorders.pop()) if eorders else [K_EKEY, K_FLAGS, K_OWNER]
    new_e = sorted(c for c in add if CONTACTS[c][2] and c not in set(ekeys))
    for cid in reversed(new_e):                    # from the highest key down, so the earlier spans hold
        ev = {K_EKEY: b'"0x%08x"' % cid, K_FLAGS: b'1', K_OWNER: b'2'}
        rec = b'{' + b','.join(b'"%s":%s' % (k.encode(), ev[k]) for k in ekorder) + b'}'
        at = sum(1 for k in ekeys if k < cid)
        if not erows:
            e = e[:elst + 1] + rec + e[elst + 1:]
        elif at < len(erows):
            p = erows[at][3][0]
            e = e[:p] + rec + b',' + e[p:]
        else:
            p = erows[-1][3][1]
            e = e[:p] + b',' + rec + e[p:]
    # read back
    _, rows2, _ = _contacts(t)
    want = [(r[0], _phones(CONTACTS[r[0]][1]) if r[0] in restore else r[1], r[2]) for r in rows] \
        + [(c, _phones(CONTACTS[c][1]), False) for c in add]
    if [(r[0], r[1], r[2]) for r in rows2] != want or any(r[5] != keys for r in rows2):
        raise fl.FeatureError('verify_failed')
    _, erows2 = _e_rows(e)
    ewant = sorted([(r[0], r[1], r[2]) for r in erows] + [(c, 1, 2) for c in new_e])
    if [(r[0], r[1], r[2]) for r in erows2] != ewant:
        raise fl.FeatureError('verify_failed')
    d0, d1 = json.loads(t0), json.loads(t)
    d0[SCRIPT][fl.key(SEC)][INNER].pop(K_CONTACTS), d1[SCRIPT][fl.key(SEC)][INNER].pop(K_CONTACTS)
    f0, f1 = json.loads(e0), json.loads(e)
    f0[fl.CODE][fl.key(SEC_E)].pop(K_E), f1[fl.CODE][fl.key(SEC_E)].pop(K_E)
    if d0 != d1 or f0 != f1:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t)
    s.set_text(SEC_E, e)
    out = s.build()
    orig, s2 = fl.Save(b), fl.Save(out)
    if [x[0] for x in s2.ents] != [x[0] for x in orig.ents]:
        raise fl.FeatureError('verify_failed')
    i1, i2 = orig.index(SEC), orig.index(SEC_E)
    for i, (x, y) in enumerate(zip(orig.secs, s2.secs)):
        if (y != t) if i == i1 else (y != e) if i == i2 else (x != y):
            raise fl.FeatureError('verify_failed')
    for cid in restore:
        log.append({'what': 'contact', 'label': 'Phone contact: ' + CONTACTS[cid][0], 'from': 'no phone',
                    'to': ', '.join(PHONE[p].capitalize() for p in _phones(CONTACTS[cid][1])), 'contact': fl.hexid(cid)})
    for cid in add:
        log.append({'what': 'contact', 'label': 'Phone contact: ' + CONTACTS[cid][0], 'from': 'not in this save',
                    'to': ', '.join(PHONE[p].capitalize() for p in _phones(CONTACTS[cid][1])), 'contact': fl.hexid(cid)})
    return out, log
