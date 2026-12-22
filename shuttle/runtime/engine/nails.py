# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""The nail salon (Save Garage 1.56.0, Wardrobe and gear): Lucia's manicure (fingernails) and pedicure (toenails), read
from the save and changed the way the game's salon keeps them. Experimental: not tested on a PS5.

WHY THIS EXISTS (vpndetection and zpd3 on Discord, 8 Dec 2026: "Lucia's nails are all bought and already applied, I
can't take them off or pick a different set"). A game-written save keeps exactly ONE nail polish row per character at
slotid_wardrobe_fingernails 0x908CE235 (the manicure) and, where a pedicure was bought, one at slotid_wardrobe_toenails
0x6D815602, under the `wardrobe` container (list 1, Quantities 1), and the salon swaps that one row when a new polish is
bought (research_scratch/megasave/notes/inventory.md section 9: "exactly one applied hair, make-up and nail look"). A
save that never bought a manicure has NO row at the slot: natural, unpolished nails. "Add everything" in older versions
dropped every nail polish Save Garage knew into the slot (111 at 0x908CE235, 5 at 0x6D815602 on the development saves),
all owned and none applied, which is the state these players saw and which can stick the salon (items.salon_report's
'several' flag).

WHAT THIS DOES ({'lucia': {'manicure': id | 'none', 'pedicure': id | 'none'}, 'jason': {...}}, any kind left out)
  It only ever takes nail polish rows out, through the proven Remove path (items.remove, PS5-tested by the Remove
  button's testers): it never fabricates a row, a GUID or an EquippedFlags value, and it never writes the look records
  (the natural nail the game wears in a look stays, so Remove leaves natural nails). Per character and kind:
    a polish id (one the character owns at that slot) -> keep only that row, taking every other nail polish row at the
      slot out, so the save holds the one set the player wants and the salon is no longer stuck on many rows;
    'none' -> take every nail polish row at the slot out, back to natural, unpolished nails (the valid default a save
      that never bought a manicure holds).
  The nails on offer to pick are the ones the character ALREADY owns in this save (its rows): the catalogue has no
  game-written nail polish to add from (every nail polish Save Garage has seen was in an edited save: itemcatalog tags
  them all 'edited'), so a polish the character doesn't own can't be given here. Buy new ones at the salon in the game.

REFUSED (FeatureError, nothing written)
  bad_request; not_offered (a polish the character doesn't own at that slot, or a kind this version doesn't know);
  whatever items.remove raises (items_layout, verify_failed). A save whose inventory can't be read reports a per
  character 'problem' in read() and refuses in apply().

NOT TESTED ON A PS5. The equipped flag and the worn nail kit in the look records are left exactly as the game wrote
them; keeping one row matches a game-written save's one-row shape, and Remove matches a save with natural nails, but
whether the salon picks the kept polish up without a visit isn't confirmed. The option is labelled experimental and the
page tells the player to keep a backup.
"""
from collections import defaultdict

import featurelib as fl
import guns
import items
import money
import player as P

FEATURE = 'nails'
# the kind the player picks -> its wardrobe slot (items.SLOT_NAMES names them). Both are Lucia's in a game-written save;
# Jason has no nail polish rows, so his kinds read empty and a pick for him refuses not_offered (no rows to keep).
KINDS = {'manicure': 0x908ce235, 'pedicure': 0x6d815602}
LABEL = {'manicure': 'Fingernails', 'pedicure': 'Toenails'}
WHO = ('lucia', 'jason')


def _rows(v, slot):
    """One character's removable nail polish rows at a slot: main-list rows under the wardrobe the Remove path takes out
    (items._shop_kind), in the save's order. A row with rows under it, or not under the wardrobe, is never one."""
    return [r for r in v['rows'] if r['slot'] == slot and items._shop_kind(r, v) in ('nail_polish', 'toenail_polish')]


def _view(invs, who):
    return guns._view(invs[guns.NTH[who]], who)


# ---------------------------------------------------------------- read
def read(b):
    """{'feature', 'risk', 'characters': {who: {'key', 'name', 'problem', 'kinds': {kind: {'slot', 'applied', 'count',
    'rows': [{'id', 'name', 'applied'}]}}}}}. 'applied' is the id of the one row the game marks worn (EquippedFlags
    true), or None when no row is flagged (as in an "Add everything" save, where many are owned and none applied: the
    page must not show every option as applied). Read only."""
    out = {'feature': FEATURE, 'risk': 'experimental', 'characters': {}}
    try:
        _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        invs = None
    for who in WHO:
        c = {'key': who, 'name': P.NAME[who], 'problem': None, 'kinds': {}}
        out['characters'][who] = c
        if invs is None:
            c['problem'] = 'items_layout'
            continue
        try:
            st = items._State(invs[guns.NTH[who]], who)
        except fl.FeatureError as e:
            c['problem'] = str(e)
            continue
        v = st.view
        for kind, slot in KINDS.items():
            rows = _rows(v, slot)
            lst = []
            applied = None
            for r in rows:
                eq = st.eq.get(r['guid']) is True
                hx = '%08x' % r['item']
                lst.append({'id': hx, 'name': items._shop_name(r['item']) or None, 'applied': eq})
                if eq and applied is None:
                    applied = hx
            c['kinds'][kind] = {'slot': '%08x' % slot, 'applied': applied, 'count': len(rows), 'rows': lst}
    return out


# ---------------------------------------------------------------- the request
def _norm(b, edit):
    """[(who, kind, keep id or None for 'none')] from the edit, after checking each against what the save holds; raises
    bad_request / not_offered. Returns [] when nothing would change."""
    if not isinstance(edit, dict):
        raise fl.FeatureError('bad_request')
    try:
        _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError) as e:
        raise fl.FeatureError('items_layout', "the inventory can't be read (%r)" % e) from e
    out = []
    for who, v in edit.items():
        if who not in WHO or not isinstance(v, dict):
            raise fl.FeatureError('bad_request')
        try:
            view = _view(invs, who)
        except fl.FeatureError as e:
            raise fl.FeatureError('items_layout' if str(e) == 'guns_layout' else str(e)) from e
        for kind, pick in v.items():
            if kind not in KINDS:
                raise fl.FeatureError('bad_request')
            if pick is None:
                continue
            owned = {'%08x' % r['item'] for r in _rows(view, KINDS[kind])}
            if pick == 'none':
                out.append((who, kind, None))
                continue
            if not isinstance(pick, str):
                raise fl.FeatureError('bad_request')
            hx = pick[2:].lower() if pick[:2].lower() == '0x' else pick.lower()
            if len(hx) != 8 or any(ch not in '0123456789abcdef' for ch in hx):
                raise fl.FeatureError('bad_request')
            if hx not in owned:
                raise fl.FeatureError('not_offered', "%s isn't a nail polish %s owns in this save, so it can't be kept. "
                                      "Buy it at the salon in the game first." % (hx, P.NAME[who]))
            out.append((who, kind, hx))
    return out


# ---------------------------------------------------------------- apply
def apply(b, edit):
    """{'lucia': {'manicure': id | 'none', 'pedicure': id | 'none'}, 'jason': {...}} -> (bytes, log). Keeps the one nail
    polish picked (taking the others out) or takes them all out ('none'), through items.remove. See the docstring."""
    picks = _norm(b, edit)
    if not picks:
        return b, []
    # which nail polish hashes to take out, per character: every nail row at the slot but the one kept
    _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
    drop = defaultdict(set)                                   # who -> {item hex}
    summary = []                                             # (who, kind, keep or None, how many taken out)
    for who, kind, keep in picks:
        view = _view(invs, who)
        ids = ['%08x' % r['item'] for r in _rows(view, KINDS[kind])]
        gone = [h for h in ids if h != keep]
        if gone:
            drop[who].update(gone)
        summary.append((who, kind, keep, len(set(gone))))
    remove = [{'owner': who, 'item': h} for who in sorted(drop) for h in sorted(drop[who])]
    if not remove:
        return b, []
    out, rlog = items.remove(b, {'remove': remove})
    if out == b:
        return b, []
    for x in rlog:
        x.pop('bytes', None)
    log = []
    for who, kind, keep, n in summary:
        if not n:
            continue
        kept = items._shop_name(int(keep, 16)) if keep else None
        log.append({'what': FEATURE, 'feature': FEATURE, 'character': who, 'kind': kind,
                    'label': '%s (%s)' % (LABEL[kind], P.NAME[who]),
                    'to': kept or 'Natural (no polish)', 'kept': keep, 'removed': n, 'experimental': True})
    log += rlog
    if log:
        log[0]['bytes'] = len(out) - len(b)
    return out, log
