# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Fix the inventory: repair a character's inventory that breaks one of the game's rules in a way that is provably safe
to undo, and say what is wrong when it isn't (Save Garage feature module, the Wardrobe and gear section's "Fix the
inventory"). EXPERIMENTAL.

WHY
  Every part that adds or removes inventory rows (guns.py, items.py, consumables.py, ammo.py, garage.py) first checks
  the four rules guns._view keeps, and leaves a character whose inventory breaks one alone ("This character's inventory
  already breaks a rule the game keeps, such as an item listed twice, so it is left alone to keep it safe";
  inventory_damaged). None of the 89 game-written and Save Garage-edited saves on hand breaks one (4 Dec 2026): the
  saves that do were edited by other tools. Without a way out, Wardrobe and gear (and the guns, consumables, ammo and
  garage parts) stay closed for that character for good.

THE RULES (guns._view) AND WHAT IS DONE ABOUT EACH
  In one character's inventory (section d3f59a5e, Inventories[0] Lucia, [1] Jason), rows are the five lists' columns
  (main, vehicles, weapons, wardrobe, character), Items lists each row once as (position << 4) | list, and a row's
  ParentIndex points into ParentGuids, a list of row GUIDs that have rows under them.
  * duplicate_rows (repaired): two or more rows of one list that are the same in every column, GUID included: the row
    was written twice. The first (the lowest position, the one the game wrote) is kept and the later copies are taken
    out of every column of that list. Their Items entries go and the later positions of that list are numbered down,
    as removing a car does in garage.py. Nothing points at a row by its position except Items, and a child points at
    its parent's GUID, which the kept row still has, so nothing is lost.
  * items_listed_twice (repaired): an Items entry that is in Items more often than its row is (the same row listed
    twice). The first is kept in its place, the later copies go; the order of the rest stays.
  * parent_dangling (repaired when the evidence settles it, 1.52.0): rows whose ParentIndex is outside ParentGuids, or
    at a GUID no row has. The rows that point at one such index had one parent, and the parent is found from what the
    game always does (204 game-written inventories, 6 Dec 2026): every wardrobe-list row sits under the wardrobe
    container (135,212 of 135,212), every weapons-list row under the weapon container (5,641 of 5,641), and every row
    at a car part's slot, slotid_vmod_<model>_base_<suffix>, under a car of that model (10,015 of 10,015).
    - (a) Re-parented when that names one container the save has (for a car: exactly one car of that model, with
      nothing under it yet): the rows point at its ParentGuids entry, the dangling entry is set to its GUID when the
      index is inside ParentGuids, or its GUID is added at the end. Rows of the group the rules don't name (a car's
      trunk row) go with the others.
    - (b) Taken out when the container is gone from the save (no car of that model, or no rule names one): only rows of
      the main list, none of them a story item (itemcatalog) or a parent of other rows, and only when the index is
      outside ParentGuids (so no entry is left with nothing under it). Their Items entries go and the later positions
      are numbered down, as for a copied row.
    - Otherwise (two containers named, two cars of the model, a weapon or garment whose container is gone) nothing
      is guessed and read() says it can't be repaired.
    The first save seen with it (a player's, 1.52.0): 56 of Lucia's main-list rows at the two indices just past the end
    of ParentGuids, the trunk, wear and mod rows of a Gauntlet Hellfire and a Tempesta whose car rows and ParentGuids
    entries another tool had taken out (the two cars' GUIDs are gaps in that tool's numbering, and no such car is in
    either list). Taken out.
  * guid_twice (explained, not repaired): two rows that differ but share a GUID. Which one the game means can't be told.
  * parents_twice: a GUID listed twice in ParentGuids; children may point at either index.
  * items_missing: a row that Items doesn't list; items_unknown: an Items entry with no row behind it.
  * parent_unused: a ParentGuids entry with nothing under it.
  Those four aren't repaired: each needs a guess about what the tool that wrote it meant. read() names them.

WHAT IT CHANGES ({'characters': ['lucia' | 'jason', ...]})
  Only that character's inventory, in the section's own text: the copied rows' and taken-out orphans' tokens are
  removed from each column of their list, Items is written again with those entries gone and the positions numbered
  down, a re-parented row's ParentIndex token and ParentGuids are written again as planned, every other token stays
  the bytes the game wrote (a copied row has its original's parent). Applying it to an inventory that keeps the rules
  changes nothing.

CHECKED (FeatureError, nothing written)
  not_repairable: the inventory also breaks a rule that isn't repaired here (read() says which), or the repair alone
  doesn't make it keep all four rules. inventory_ok: nothing to repair for a character that was asked for.
  items_layout: the inventory isn't laid out as guns._view expects. bad_request. verify_failed: after the splice the
  inventory must equal the old one with exactly the planned rows and Items entries gone and the planned parent indices
  and ParentGuids (worked out from the parsed values, independently of the splice), every other row must be the same in
  every column and in its order, it must keep all four rules (guns._view), and every other byte of the save must be as
  it was.

UNDO: the save Save Garage downloaded is kept (Earlier downloads), so the repair can be taken back by restoring it.
RISK: experimental. The repaired cases are what an exact copy of a row or an Items entry looks like, and rows left
behind by a container another tool took out; no damaged save has been repaired and loaded on a PS5 yet. Taking out a
gone car's parts loses nothing the game shows (the car itself is already gone).
"""
import copy
import json
from collections import Counter

import featurelib as fl
import guns
import money

FEATURE = 'invrepair'
SEC = money.SEC_INV
NTH = {'lucia': 0, 'jason': 1}
NAME = {'lucia': 'Lucia', 'jason': 'Jason'}
LISTS = guns.LISTS
G, P = guns.G, guns.P
FIXED = ('duplicate_rows', 'items_listed_twice', 'parent_dangling')
UNFIXED = ('guid_twice', 'parents_twice', 'items_missing', 'items_unknown', 'parent_unused')
# the <suffix> of a car part's slot, slotid_vmod_<model>_base_<suffix>: garagemods.MODS's slots, the wear, tracker and
# kit slots garage.py writes, and the other slot names of the game's vehicle data (gta6-hash-database)
VMOD_SUFFIXES = (
    'aerial_mounts', 'aerials', 'body_kit', 'bonnet', 'bonnet_catches', 'boost', 'brakediscs', 'bullbars', 'bumper_f',
    'bumper_f_canards', 'bumper_r', 'diffuser', 'engine', 'exhaust', 'exhaust_vfx', 'grill', 'induction', 'intakes',
    'interior_rollcage', 'interior_shifter_head', 'kits',
    'light_tint_front', 'lights_roof', 'livery', 'manufacturer_paint', 'manufacturer_paint_type',
    'manufacturer_window_tints', 'paynspray_paint', 'plaques', 'plate_base', 'plate_front_rear', 'plate_position',
    'respray_chs_frame', 'respray_eng_exh_tips', 'respray_ext_bedliner', 'respray_ext_bonnet', 'respray_ext_bumper_f',
    'respray_ext_bumper_r',
    'respray_ext_mirrors', 'respray_ext_roof', 'respray_ext_roof_colour', 'respray_ext_spoiler_body',
    'respray_ext_trim1', 'respray_int_stitching', 'respray_wheel_brake_caliper', 'restoration_bumper_f',
    'restoration_bumper_r', 'restoration_chassis', 'restoration_trim', 'rims', 'roof', 'roof_accessories',
    'roof_attachments', 'roof_scoops', 'roof_spoiler', 'seats', 'sidesteps', 'skidplate', 'skirt_splitter', 'skirts',
    'snorkel', 'splitter', 'spoiler', 'steering', 'towing', 'tracker', 'transmission', 'truckbed_accessories',
    'tyre_presets', 'tyres_sidewall_sticker', 'wear_bodywork', 'wear_engine', 'wear_exhaust', 'wear_interior',
    'wear_tires', 'wear_wheels', 'wheel_rim_size', 'wing_mirrors', 'wings',
)
_VMOD = _STORY = None
BUSY = (None,)                                    # a container named but not free to take the rows


def _values(x):
    return x if isinstance(x, list) else (x or {}).get('$data', [])


def _rows(inv):
    """[{list, pos, guid, parent, key}] of every row, key being all its column values (in the list's column order).
    items_layout when the lists aren't columns of equal length."""
    rows = []
    for li, L in enumerate(LISTS, 1):
        obj = inv.get(L) if isinstance(inv, dict) else None
        if not isinstance(obj, dict) or any(k not in obj for k in (G, P, guns.I, guns.S)):
            raise fl.FeatureError('items_layout')
        cols = [(k, _values(v)) for k, v in obj.items()]
        if any(not isinstance(v, list) for _, v in cols) or len({len(v) for _, v in cols}) != 1:
            raise fl.FeatureError('items_layout')
        n = len(cols[0][1])
        cg, cp = _values(obj[G]), _values(obj[P])
        ci, cs = ([x & fl.M32 if isinstance(x, int) else x for x in _values(obj.get(k))] for k in (guns.I, guns.S))
        for i in range(n):
            rows.append({'list': li, 'pos': i, 'guid': cg[i], 'parent': cp[i], 'item': ci[i], 'slot': cs[i],
                         'key': tuple(json.dumps(v[i], sort_keys=True) for _, v in cols)})
    return rows


def _vmod_slots():
    """{slot hash: vehicle item hash}: slotid_vmod_<model>_base_<suffix>, the slots a car's parts are held at under the
    car (garage.py), for every model the Garage knows and every suffix in VMOD_SUFFIXES."""
    global _VMOD
    if _VMOD is None:
        import garage
        J = money.joaat
        _VMOD = {}
        for m in garage.MODELS.values():
            if m.get('name'):
                for suf in VMOD_SUFFIXES:
                    _VMOD.setdefault(J('slotid_vmod_%s_base_%s' % (m['name'], suf)), m['item'] & fl.M32)
    return _VMOD


def _story_items():
    global _STORY
    if _STORY is None:
        import itemcatalog
        _STORY = frozenset(int(e['id'], 16) for e in itemcatalog.ITEMS if 'story' in e.get('tg', ()))
    return _STORY


def _orphans(kept, parents, dangling):
    """The plan for rows whose ParentIndex dangles, one group per dangling index (the rows that shared a parent):
    {'remove': {list: {pos}}, 'reparent': {(list, pos): new index}, 'parents': new ParentGuids or None, 'ok': bool,
    'removed': n, 'reparented': n}. See the module docstring (parent_dangling) for the rules."""
    J = money.joaat
    by = lambda li, item, slot: [r for r in kept if r['list'] == li and r['item'] == item and r['slot'] == slot]
    wardrobe, weapons = by(1, J('wardrobe'), J('slotid_wardrobe')), by(1, guns.CONTAINER, guns.CONTAINER_SLOT)
    vmod = _vmod_slots()
    has_kids = set(parents)
    story = _story_items()
    groups = {}
    for r in dangling:
        groups.setdefault(r['parent'], []).append(r)
    plan = {'remove': {}, 'reparent': {}, 'parents': None, 'ok': True, 'removed': 0, 'reparented': 0}
    new_parents, claimed = list(parents), set()
    for idx in sorted(groups):
        rows = groups[idx]
        inside = 0 <= idx < len(parents)                  # a ParentGuids entry at a GUID no row has
        kinds = set()                                     # the containers the rows' list or slot name
        for r in rows:
            if r['list'] == 4:
                kinds.add(('wardrobe', tuple(c['guid'] for c in wardrobe)))
            elif r['list'] == 3:
                kinds.add(('weapons', tuple(c['guid'] for c in weapons)))
            elif r['list'] == 1 and r['slot'] in vmod:
                cars = [c['guid'] for c in kept if c['list'] == 2 and c['item'] == vmod[r['slot']]]
                # a car that already has rows under it has its own parts: putting a second set there would be a guess
                kinds.add(('car', vmod[r['slot']], tuple(cars) if not has_kids.intersection(cars) else BUSY))
        if len(kinds) > 1:                               # rows of one parent naming two containers: can't tell
            plan['ok'] = False
            continue
        targets = next(iter(kinds))[-1] if kinds else ()
        if len(targets) == 1 and targets != BUSY:        # (a) the one container the game keeps these rows under
            g = targets[0]
            if g in claimed:                              # two parents' rows to one container: one of them is a guess
                plan['ok'] = False
                continue
            claimed.add(g)
            if g in new_parents:
                if inside:                                # the dangling entry would be left with nothing under it
                    plan['ok'] = False
                    continue
                to = new_parents.index(g)
            elif inside:
                new_parents[idx] = g
                to = idx
            else:
                new_parents.append(g)
                to = len(new_parents) - 1
            for r in rows:
                plan['reparent'][(r['list'], r['pos'])] = to
            plan['reparented'] += len(rows)
            continue
        if targets:                                       # two cars of the model it could be, or one with its own parts
            plan['ok'] = False
            continue
        # (b) the container is gone from the save: take the rows out, only if nothing is lost with them
        if inside or any(r['list'] != 1 or r['guid'] in has_kids or r['item'] in story for r in rows):
            plan['ok'] = False
            continue
        for r in rows:
            plan['remove'].setdefault(r['list'], set()).add(r['pos'])
        plan['removed'] += len(rows)
    if new_parents != parents:
        plan['parents'] = new_parents
    return plan


def diagnose(inv):
    """{'problems': {code: count}, 'drop': {list: {positions}}, 'items': new Items list or None, 'parent': {(list, pos):
    new ParentIndex}, 'parents': new ParentGuids or None, 'orphans': {'removed': n, 'reparented': n}, 'fixable': bool}
    for one character's inventory (see the docstring). 'items' is None when no Items entry changes."""
    rows = _rows(inv)
    items = _values(inv.get(money.K_ITEMS))
    parents = _values(inv.get(money.K_PARENTS))
    if not all(isinstance(x, int) and not isinstance(x, bool) for x in items + parents):
        raise fl.FeatureError('items_layout')
    probs = Counter()
    # exact copies of a row (same list, every column): later ones dropped
    first, dups = {}, {}
    for r in rows:
        k = (r['list'], r['key'])
        if k in first:
            dups.setdefault(r['list'], set()).add(r['pos'])
            probs['duplicate_rows'] += 1
        else:
            first[k] = r
    kept = [r for r in rows if r['pos'] not in dups.get(r['list'], ())]
    # a GUID on two rows that differ
    gc = Counter(r['guid'] for r in kept)
    probs['guid_twice'] = sum(1 for n in gc.values() if n > 1)
    probs['parents_twice'] = len(parents) - len(set(parents))
    # a parent index outside ParentGuids or at a GUID no row has: re-parented or taken out (_orphans)
    known = {r['guid'] for r in kept}
    dangling = [r for r in kept if not 0 <= r['parent'] < len(parents) or parents[r['parent']] not in known]
    probs['parent_dangling'] = len(dangling)
    plan = _orphans(kept, parents, dangling) if dangling else {'remove': {}, 'reparent': {}, 'parents': None, 'ok': True,
                                                               'removed': 0, 'reparented': 0}
    drop = {li: dups.get(li, set()) | plan['remove'].get(li, set()) for li in set(dups) | set(plan['remove'])}
    # Items: later copies of an entry dropped, the dropped rows' entries dropped, positions numbered down
    exists = {(r['pos'] << 4) | r['list'] for r in rows}
    want = Counter((r['pos'] << 4) | r['list'] for r in kept)

    def new_pos(li, p):
        return p - sum(1 for x in drop.get(li, ()) if x < p)

    seen, new_items = Counter(), []
    for it in items:
        li, pos = it & 0xf, it >> 4
        if it not in exists:
            probs['items_unknown'] += 1
            new_items.append(it)
            continue
        if pos in dups.get(li, ()):
            continue                                   # the entry of a dropped copy of a row
        seen[it] += 1
        if seen[it] > want[it]:
            probs['items_listed_twice'] += 1
            continue
        if pos in plan['remove'].get(li, ()):
            continue                                   # the entry of an orphan row taken out
        new_items.append((new_pos(li, pos) << 4) | li)
    probs['items_missing'] = sum(max(0, n - seen[it]) for it, n in want.items())
    # ParentGuids entries with nothing under them, after the plan (none can be left by it: see _orphans)
    final_parents = plan['parents'] or parents
    used = {plan['reparent'].get((r['list'], r['pos']), r['parent']) for r in kept
            if r['pos'] not in plan['remove'].get(r['list'], ())}
    probs['parent_unused'] = 0 if dangling and not plan['ok'] else sum(1 for i in range(len(final_parents)) if i not in used)
    probs = {k: n for k, n in probs.items() if n}
    return {'problems': probs, 'drop': drop, 'items': new_items if new_items != items else None,
            'parent': plan['reparent'], 'parents': plan['parents'],
            'orphans': {'removed': plan['removed'], 'reparented': plan['reparented']},
            'fixable': bool(probs) and not any(k in probs for k in UNFIXED) and plan['ok']}


def _inventories(t):
    try:
        return guns._inventories(t)[1]
    except (fl.FeatureError, ValueError, KeyError, TypeError) as e:
        raise fl.FeatureError('items_layout') from e


# ---------------------------------------------------------------- read
def read(b):
    """Per character: 'state' 'ok' (keeps the rules), 'repairable' (only rules this repairs are broken), 'damaged'
    (others too) or 'layout' (can't be read); 'problems' {code: count}; and 'changes' {rows, items, orphans, reparented}:
    the copied rows, the repeated Items entries and the rows whose container is gone the repair takes out, and the rows
    it puts back under their container."""
    try:
        invs = _inventories(fl.Save(b).text(SEC))
    except fl.FeatureError:
        invs = None
    out = []
    for who, nth in NTH.items():
        c = {'key': who, 'name': NAME[who], 'state': 'layout', 'problems': {}, 'changes': None}
        try:
            if invs is None or len(invs) <= nth:
                raise fl.FeatureError('items_layout')
            d = diagnose(invs[nth])
        except fl.FeatureError:
            out.append(c)
            continue
        c['problems'] = d['problems']
        c['state'] = 'ok' if not d['problems'] else 'repairable' if d['fixable'] else 'damaged'
        if d['problems']:
            c['changes'] = {'rows': d['problems'].get('duplicate_rows', 0), 'items': d['problems'].get('items_listed_twice', 0),
                            'orphans': d['orphans']['removed'], 'reparented': d['orphans']['reparented']}
        out.append(c)
    return {'feature': FEATURE, 'characters': out, 'risk': 'experimental', 'fixed': list(FIXED), 'unfixed': list(UNFIXED)}


# ---------------------------------------------------------------- apply
def _norm(choice):
    who = choice.get('characters') if isinstance(choice, dict) else None
    if not isinstance(who, list) or not who or any(w not in NTH for w in who):
        raise fl.FeatureError('bad_request')
    return sorted(set(who), key=lambda w: NTH[w])


def _expected(inv, d):
    """The parsed inventory the splice must give: the planned parent indices, the dropped positions out of each column,
    ParentGuids and Items as planned."""
    exp = copy.deepcopy(inv)
    for li, L in enumerate(LISTS, 1):
        dropped = d['drop'].get(li, ())
        moved = {pos: to for (l2, pos), to in d['parent'].items() if l2 == li}
        if not dropped and not moved:
            continue
        for k, v in exp[L].items():
            vals = _values(v)
            if k == P:
                vals = [moved.get(i, x) for i, x in enumerate(vals)]
            vals = [x for i, x in enumerate(vals) if i not in dropped]
            if isinstance(v, list):
                exp[L][k] = vals
            else:
                v['$data'] = vals
    if d['items'] is not None:
        exp[money.K_ITEMS]['$data'] = d['items']
    if d['parents'] is not None:
        exp[money.K_PARENTS]['$data'] = d['parents']
    return exp


def _splice(t, nth, d):
    """The section text with one character's inventory repaired: tokens removed, parent indices, ParentGuids and Items
    written again; nothing else."""
    import garage
    a_invs, _ = fl.walk(t, fl.CODE, fl.key(SEC), guns.K_INVS)
    inv_at = fl.elements(t, a_invs)[nth][0]
    mem = {k: (vs, ve) for k, vs, ve in fl.members(t, inv_at)}
    edits = []
    for li, L in enumerate(LISTS, 1):
        dropped = d['drop'].get(li, ())
        moved = {pos: to for (l2, pos), to in d['parent'].items() if l2 == li}
        if not dropped and not moved:
            continue
        for k, cvs, cve in fl.members(t, mem[L][0]):
            if not dropped and k != P:
                continue
            (s0, s1), toks, _bare = garage._col_span(t, cvs, cve)
            if k == P:
                toks = [b'%d' % moved[i] if i in moved else tok for i, tok in enumerate(toks)]
            edits.append((s0, s1, b','.join(tok for i, tok in enumerate(toks) if i not in dropped)))
    if d['items'] is not None:
        (s0, s1), _toks, _bare = garage._col_span(t, *mem[money.K_ITEMS])
        edits.append((s0, s1, b','.join(b'%d' % x for x in d['items'])))
    if d['parents'] is not None:
        (s0, s1), toks, _bare = garage._col_span(t, *mem[money.K_PARENTS])
        old = _values(fl.payload(t, SEC)[guns.K_INVS][nth][money.K_PARENTS])
        edits.append((s0, s1, b','.join(toks[i] if i < len(old) and old[i] == g else b'%d' % g
                                        for i, g in enumerate(d['parents']))))
    for s0, s1, new in sorted(edits, key=lambda e: -e[0]):
        t = t[:s0] + new + t[s1:]
    return t


def _rows_kept(old, new, d):
    """Every row the plan doesn't take out is in the new inventory, in its order, the same in every column, but for the
    planned ParentIndex of a re-parented row; and no other row is there."""
    pcol = {li: list(old[L]).index(P) for li, L in enumerate(LISTS, 1)}
    a = [r for r in _rows(old) if r['pos'] not in d['drop'].get(r['list'], ())]
    b = _rows(new)
    if [r['list'] for r in a] != [r['list'] for r in b]:
        return False
    for x, y in zip(a, b):
        to = d['parent'].get((x['list'], x['pos']))
        want = x['key'] if to is None else x['key'][:pcol[x['list']]] + (json.dumps(to),) + x['key'][pcol[x['list']] + 1:]
        if y['key'] != want:
            return False
    return True


def apply(b, choice):
    """{'characters': ['lucia', ...]} -> (bytes, log): each named character's inventory repaired (see the docstring), or
    FeatureError with nothing written."""
    who_list = _norm(choice)
    s = fl.Save(b)
    t0 = s.text(SEC)
    t = t0
    log = []
    for who in who_list:
        nth = NTH[who]
        invs = _inventories(t)
        d = diagnose(invs[nth])
        if not d['problems']:
            raise fl.FeatureError('inventory_ok')
        if not d['fixable']:
            raise fl.FeatureError('not_repairable')
        exp = _expected(invs[nth], d)
        t2 = _splice(t, nth, d)
        try:
            invs2 = _inventories(t2)
            json.loads(t2)
        except (fl.FeatureError, ValueError) as e:
            raise fl.FeatureError('verify_failed') from e
        if invs2[nth] != exp or any(x != y for i, (x, y) in enumerate(zip(invs, invs2)) if i != nth) or len(invs2) != len(invs) \
                or not _rows_kept(invs[nth], invs2[nth], d):
            raise fl.FeatureError('verify_failed')
        try:
            guns._view(invs2[nth], who)                  # all four rules kept now
        except fl.FeatureError as e:
            raise fl.FeatureError('not_repairable' if str(e) == 'inventory_damaged' else 'verify_failed') from e
        if diagnose(invs2[nth])['problems']:
            raise fl.FeatureError('verify_failed')
        n_rows, n_items = d['problems'].get('duplicate_rows', 0), d['problems'].get('items_listed_twice', 0)
        o = d['orphans']
        said = ['%d copied rows' % n_rows] * bool(n_rows) + ['%d repeated Items entries' % n_items] * bool(n_items) \
            + ['%d rows whose container is gone' % o['removed']] * bool(o['removed'])
        to = '; '.join((['%s taken out' % ' and '.join(said)] if said else [])
                       + (['%d rows put back under their container' % o['reparented']] if o['reparented'] else []))
        log.append({'what': 'items', 'feature': FEATURE, 'character': who, 'label': 'Inventory fixed (%s)' % NAME[who],
                    'from': '', 'to': to, 'rows': n_rows, 'items': n_items, 'orphans': o['removed'],
                    'reparented': o['reparented'], 'experimental': True})
        t = t2
    s.set_text(SEC, t)
    out = s.build()
    s2, s0 = fl.Save(out), fl.Save(b)                    # every other section byte for byte as it was
    if len(s2.secs) != len(s0.secs) or any(x != y for i, (x, y) in enumerate(zip(s0.secs, s2.secs)) if i != s0.index(SEC)) \
            or s2.text(SEC) != t:
        raise fl.FeatureError('verify_failed')
    return out, log
