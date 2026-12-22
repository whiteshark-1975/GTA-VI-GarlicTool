# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Gang hideout watch repair (issue #116; Save Garage feature module, shown in the Completion tab; EXPERIMENTAL, not
tested on a PS5).

THE BUG
  A gang hideout keeps saying 'key items not all collected' after the player has looted everything. In both affected
  saves (the reporter's and SARC0002) every hideout stuck this way has exactly one item slot left un-taken, and it is a
  luxury watch (gangs.py: stats 0e3a164e = taken, 6112a557 = the item's label), while the character already owns that
  watch garment from a bulk add (Wardrobe 'Add everything' before 1.50.0: Lucia 14 of 14 luxury watches, Jason 12 of
  12). The likely cause: the pickup gives the watch garment, and a garment already owned makes the pickup not register.
  Not proven: no save shows a pickup with the watch already owned (gangs.py WATCHES).

THE REPAIR (option (a) on board card gta-main-58)
  Take out of the wardrobe the luxury watch garments the character owns but never picked up in the game, so the
  hideout pickup can give the watch again. Only the watch rows go (items.remove_garments: wardrobe list 4 rows under
  the wardrobe container, not worn, nothing under them; every kept token stays byte for byte). Nothing in the gang
  operation itself (stats, Enterprises, the map) is written: the player loots the watch again in the game.

WHICH WATCH EACH HIDEOUT GIVES (LOCATION_GARMENT, from the game-written saves; the scan scripts stay outside the
repository). In every save where the hideout's watch slot is taken, the character holds that garment; in every
game-written save where it isn't taken, the garment is missing:
  Kingpin Bowling (Crowex)          -> Jason  garment_s01_watchcrowex_mr1_002_002   (10 saves taken, 4 playthroughs)
  Palmer Fishing Warehouse (Crowex) -> Lucia  garment_s01_watchcrowex_fr1_002_001   (owner's A4 -> A5: the pickup and
                                                                                     the garment arrive together)
  Casa Guardia (Crowex)             -> Lucia  garment_s01_watchcrowex_fr1_000_001   (4 playthroughs)
  Saber Shipping Facility (B & G)   -> Jason  garment_s01_watchblancgiroux_mr1_000_003 (4 playthroughs)
  Leonida Carrier Warehouse (Crowex)-> Lucia  garment_s01_watchcrowex_fr1_002_003   (4 playthroughs)
  Kamar Devon Community Center gives a Novak watch: no Novak garment exists, so there is nothing to remove.
  Watson Bay Safehouse (Blanc & Giroux, label 415c4713) has never been taken in a save checked, so its garment is
  unknown. For it (and any other hideout watch not in the table) the page lists every watch of that brand the
  character holds, but only for a character who owns the brand's whole set or one of its watches only ever seen in
  edited saves (the sign of a bulk add: no game-written save holds either) and never one in KEEP, as an explicit choice: each watch unticked, and only the ones the
  player ticks go (choice 'watches'). 'all' and 'locations' never remove them.
  Whether the garment depends on which character picks the watch up isn't known: each hideout was looted by the same
  character in every save seen.

KEPT (never removed)
  * The watch of every hideout whose watch slot is taken (LOCATION_GARMENT).
  * Jason's Crowex mr1_002_001, the Halifax mission's watch (garments.py).
  * A watch tied to a luxury-watch collectible marked found (COLLECTIBLE_GARMENT): blancgiroux005 -> Lucia's Blanc &
    Giroux fr1_000_001 (A1), blancgiroux003 -> Jason's Blanc & Giroux mr1_001_001 (A5 -> A5as). The other collectible
    watches give a garment that isn't known, so a found collectible can't protect any other garment.

THE OTHER WAY OUT (1.51.0): gangs.py's experimental 'Clear gang operations already found' offers the same stuck hideout
(its only item left the watch of LOCATION_GARMENT, owned) and clears it with the watch slot taken and counted, the watch
kept in the wardrobe. It runs before this repair in a save edit, so a hideout cleared that way has nothing left here.

UNMAPPED HIDEOUTS (1.52.1; lulu1125088 on #116 with her save, obossip-pixel #138, Harry-Brazzers on Discord: the
  hideout still didn't count on 1.52.0). The save lulu1125088 sent is stuck on Watson Bay Safehouse, as the original
  #116 save was: its Blanc & Giroux watch is the only item left (3 of 4 Tasks resolved, Status 0xbe, map 0x300, in
  step), and it isn't in LOCATION_GARMENT. So 1.52.0 didn't offer it to the clear at all (items_left), and the repair
  here only listed Lucia's bulk-added Blanc & Giroux watches: never her fr1_000_001 (KEPT: collectible blancgiroux005
  is found) nor any of Jason's (no bulk signature), so the garment the pickup gives could still be owned whoever picked
  it up, and the hideout stayed stuck after she removed the five listed. Now the clear also offers a hideout whose only
  items left are luxury watches of a brand when both characters own every watch of that brand a game-written save has
  shown (brand_owned): whichever garment it gives is already owned, so nothing the game could give is lost, and the
  clear marks the watch taken and counted as for a mapped one. Removing watches here is still offered, unchanged.

THE COLLECTIBLE KEY (1.55.0, collectibles2 HIDEOUT WATCHES): each of these hideouts' watches is also one of the 34
luxury-watch collectibles, and once its key is marked (the old Completion 'watches' pick marked all 34) the pickup there
never registers either. collectibles2 now leaves those 8 keys out of the watches pick until the hideout's slot is taken,
and offers an experimental repair that puts a bulk-stamped key back to not found. Which of the two stops a pickup
registering isn't proven (the #116 save has both a bulk-added garment and a bulk-stamped key), so a save may need both.

SOUTHSIDE TRAP HOUSE (1.55.0; lulu1125088 on #116 again, 7 Dec 2026, Save Garage 1.54.0): her hideout stayed stuck after
she removed the five Blanc & Giroux watches listed here and picked the watch up again. Its watch key (blancgiroux010)
carries the bulk stamp, and Jason, who isn't listed (no bulk signature), owns every game-written Blanc & Giroux watch,
so whichever of the two stopped the pickup was still there. The gang clear refused the hideout as out of step (the game
had dropped its hit bit while it recovers from the robbery, gangs.py ROBBED AND RECOVERING). It now offers it: before
the watches go on the brand rule, after on the marked key (gangs.py KEY MARKED), and the clear needs no garment.

PALMER (1.57.0, gangs.py PALMER): a hideout whose mapped watch isn't owned has nothing to remove here ('not_owned'), and
owning it isn't what stops its pickup. read() now names that watch ('expected'), says whether its collectible key is
found ('keyFound') and lists the other things seen there and not taken ('othersLeft'), so the page can point to the
gang clear, which takes such a hideout (bases 'key' and 'give') once the watch is the only item left.

OFFERED only when the signature matches: a hideout watch slot not taken and the watch to remove owned (worn watches
can't be removed: take it off at a wardrobe first, 'worn').

choice: {'locations': [stats owner name, ...] | 'all', 'watches': {owner: ['<8 hex>', ...]}} (see apply).
REFUSED (FeatureError, nothing written): bad_request, not_offered, items_layout, garment_worn, inventory_damaged,
verify_failed.
RISK: experimental (not tested on a PS5).
"""
import featurelib as fl
import gangs
import garmentnames
import items
import money

FEATURE = 'hideoutWatches'
J = money.joaat

BRANDS = {'Crowex Watch': 'crowex', 'Blanc & Giroux Watch': 'blancgiroux', 'Novak Watch': 'novak'}
LOCATION_GARMENT = {
    'compoundkoltbowlingalley': ('jason', 'garment_s01_watchcrowex_mr1_002_002'),
    'compoundlapolillanegrafishwarehouse': ('lucia', 'garment_s01_watchcrowex_fr1_002_001'),
    'compoundguardiabrothersstagingpoint': ('lucia', 'garment_s01_watchcrowex_fr1_000_001'),
    'compoundguardiabrothersdistributioncenter': ('jason', 'garment_s01_watchblancgiroux_mr1_000_003'),
    'compoundcriminalweaponsexport': ('lucia', 'garment_s01_watchcrowex_fr1_002_003'),
}
STORY_WATCHES = (('jason', 'garment_s01_watchcrowex_mr1_002_001'),)           # the Halifax mission's watch
COLLECTIBLE_GARMENT = {'blancgiroux005': ('lucia', 'garment_s01_watchblancgiroux_fr1_000_001'),
                       'blancgiroux003': ('jason', 'garment_s01_watchblancgiroux_mr1_001_001')}
WHO_CODE = {'lucia': 'L', 'jason': 'J'}


def _watches(who, brand=None):
    """The catalogue's luxury watch garments of one character (tag 'watch'), of one brand or all: {hash: name}."""
    return {h: e['n'] for h, e in items.ITEMS.items() if 'watch' in e.get('tg', []) and e.get('c') == WHO_CODE[who]
            and (brand is None or e['n'].startswith('garment_s01_watch' + brand + '_'))}


def brand_owned(owned, brand):
    """Whether both characters own every watch garment of this brand a game-written save has shown (tag 'game'), so
    whichever one an unmapped hideout gives, the character picking it up has it already (1.52.1, UNMAPPED HIDEOUTS).
    False for a brand without garments (Novak)."""
    for who in ('lucia', 'jason'):
        game = {h for h in _watches(who, brand) if 'game' in items.ITEMS[h].get('tg', [])}
        if not game or not game <= owned.get(who, set()):
            return False
    return True


def _owned(b):
    """{who: set of luxury watch garment hashes in its wardrobe, worn or not}, {who: set of those worn}."""
    _, invs = items.guns._inventories(fl.Save(b).text(money.SEC_INV))
    owned, worn = {}, {}
    for who, _, nth in items.CHARACTERS:
        inv = invs[nth]
        v = items.guns._view(inv, who)
        flags = items._column(inv[items.K_WARDROBE][items.F])
        mine = _watches(who)
        rows = [r for r in v['rows'] if r['item'] in mine and r['list'] == 4]
        owned[who] = {r['item'] for r in rows}
        worn[who] = {r['item'] for r in rows if r['pos'] < len(flags) and flags[r['pos']] is True}
    return owned, worn


def _collectibles_found(b):
    """The luxury-watch collectibles marked found (collectibles2), or an empty set when that section can't be read."""
    import collectibles2 as c2
    try:
        tabs = c2._tables(fl.Save(b).text(c2.SEC))
    except (fl.FeatureError, money.SaveError, KeyError, ValueError, IndexError):
        return set()
    out = set()
    for name, h in c2.WATCHES.items():
        ps = tabs['U']['pos'].get(h & fl.M32)
        if ps and c2._entry(tabs, 'U', ps[0])[1] in (c2.DONE, c2.RETURNED):
            out.add(name)
    return out


def read(b):
    """{'feature', 'locations': [{owner, label, brand, slot, garments: [{who, name}], basis, canRepair, why}], 'keep',
    'offered'}: every hideout watch slot not taken, with the watches the repair would remove for it."""
    try:
        g = gangs.read(b)
        owned, worn = _owned(b)
    except (fl.FeatureError, money.SaveError, KeyError, ValueError, IndexError, TypeError):
        return {'feature': FEATURE, 'locations': [], 'problem': 'layout_changed', 'risk': 'experimental', 'offered': False}
    found = _collectibles_found(b)
    keys = gangs._watch_keys(b)
    keep = {(w, J(n)) for w, n in STORY_WATCHES}
    keep |= {(w, J(n)) for c, (w, n) in COLLECTIBLE_GARMENT.items() if c in found}
    taken_watch = []
    stuck = []
    for loc in g['locations']:
        for sl in loc['items']:
            brand = BRANDS.get(sl['item'] or '')
            if brand is None:
                continue
            (taken_watch if sl['taken'] else stuck).append((loc, sl, brand))
    for loc, _, _ in taken_watch:
        if loc['owner'] in LOCATION_GARMENT:
            w, n = LOCATION_GARMENT[loc['owner']]
            keep.add((w, J(n)))
    out = []
    for loc, sl, brand in stuck:
        targets, basis = set(), 'known'
        if brand == 'novak':
            basis = 'no_garment'
        elif loc['owner'] in LOCATION_GARMENT:
            w, n = LOCATION_GARMENT[loc['owner']]
            if J(n) in owned[w]:
                targets.add((w, J(n)))
        else:
            basis = 'bulk'
            for w in ('lucia', 'jason'):
                whole = _watches(w, brand)
                mine = set(whole) & owned[w]
                # the sign of a bulk add: the brand's whole set, or a watch of it only ever seen in edited saves (tag
                # 'edited'; so a partly done choice stays offered). No game-written save shows either.
                if whole and (set(whole) <= owned[w] or any('edited' in items.ITEMS[h]['tg'] for h in mine)):
                    targets |= {(w, h) for h in mine}
        targets -= keep
        is_worn = sorted(items.ITEMS[h]['n'] for w, h in targets if h in worn[w])
        why = ('no_garment' if basis == 'no_garment' else 'worn' if is_worn
               else 'not_owned' if not targets else None)
        exp = LOCATION_GARMENT.get(loc['owner'])
        out.append({'owner': loc['owner'], 'label': loc['label'], 'gang': loc['gang'], 'item': sl['item'], 'brand': brand,
                    'slot': sl['slot'], 'basis': basis, 'canRepair': why is None, 'why': why, 'worn': is_worn,
                    # PALMER: the watch the pickup gives (mapped hideouts), whether its collectible key is found already
                    # (None: no key, or the section unreadable), and the other things seen there and not taken
                    'expected': {'who': exp[0], 'name': exp[1], 'id': '%08x' % J(exp[1]),
                                 'label': (garmentnames.parts(J(exp[1])) or [None])[0],
                                 'owned': J(exp[1]) in owned.get(exp[0], ())} if exp else None,
                    'keyFound': keys.get(loc['owner']),
                    'othersLeft': [x['item'] for x in loc['items'] if x['item'] and not x['taken'] and x['item'] not in BRANDS],
                    'garments': [{'who': w, 'name': items.ITEMS[h]['n'], 'id': '%08x' % h, 'label': (garmentnames.parts(h) or [None])[0]}
                                 for w, h in sorted(targets, key=lambda x: (x[0] != 'lucia', items.ITEMS[x[1]]['n']))]})
    return {'feature': FEATURE, 'locations': out, 'risk': 'experimental', 'offered': any(x['canRepair'] for x in out),
            'keep': [{'who': w, 'name': items.ITEMS[h]['n']} for w, h in sorted(keep) if h in owned.get(w, ())]}


def gangs_owners():
    """Every hideout's stats owner name as read() reports it."""
    return {name if isinstance(name, str) else (gangs.CRACKED[name][0] if name in gangs.CRACKED else fl.hexid(name))
            for name, *_ in gangs.LOCATIONS}


def apply(b, choice=None):
    """choice: {'locations': [owner, ...] | 'all', 'watches': {owner: ['<8 hex>', ...]}} -> (new bytes, log).
    'locations' repairs the hideouts whose watch is mapped (basis 'known'): their one watch goes. A hideout whose watch
    isn't mapped (basis 'bulk', Watson Bay Safehouse) is never repaired by 'locations' or 'all': only the watches picked
    for it one by one in 'watches' go, each of them one read() lists for that hideout. Only hideouts read() offers."""
    if not isinstance(choice, dict) or set(choice) - {'locations', 'watches'}:
        raise fl.FeatureError('bad_request')
    want = choice.get('locations', [])
    if want != 'all' and (not isinstance(want, list) or not all(isinstance(x, str) for x in want)):
        raise fl.FeatureError('bad_request')
    each = choice.get('watches', {})
    if not isinstance(each, dict) or not all(isinstance(k, str) and isinstance(v, list) and all(isinstance(i, str) for i in v)
                                             for k, v in each.items()):
        raise fl.FeatureError('bad_request')
    r = read(b)
    if r.get('problem'):
        raise fl.FeatureError(r['problem'])
    offered = {x['owner']: x for x in r['locations'] if x['canRepair']}
    asked = set(offered) if want == 'all' else set(want) | set(each)
    if any(x['owner'] in asked and x['why'] == 'worn' for x in r['locations']) and want != 'all':
        raise fl.FeatureError('garment_worn')
    stuck = {x['owner'] for x in r['locations']}
    if any(x not in stuck and x not in gangs_owners() for x in asked):
        raise fl.FeatureError('not_offered')                # not a hideout at all
    # a hideout no longer stuck (its watch taken meanwhile, or nothing of it owned): nothing to do for it
    targets = {'lucia': set(), 'jason': set()}
    picks = []
    for o in sorted(asked & set(offered)):
        loc = offered[o]
        if loc['basis'] == 'known':
            if each.get(o):
                raise fl.FeatureError('not_offered')        # a mapped hideout's watch isn't picked one by one
            if want == 'all' or o in want:
                targets_add = [(g['who'], int(g['id'], 16)) for g in loc['garments']]
            else:
                continue
        else:                                           # unmapped: only the watches picked one by one
            ids = {g['id']: g for g in loc['garments']}
            chosen = [x.lower() for x in each.get(o, [])]
            brand = {'%08x' % h for w in ('lucia', 'jason') for h in _watches(w, loc['brand'])}
            if any(x not in brand for x in chosen):
                raise fl.FeatureError('not_offered')        # not a watch of this hideout's brand
            targets_add = [(ids[x]['who'], int(x, 16)) for x in chosen if x in ids]   # one gone already: nothing to do
        if targets_add:
            picks.append(o)
        for w, h in targets_add:
            targets[w].add(h)
    if not any(targets.values()):
        return b, []
    s = fl.Save(b)
    t2, removed = items.remove_garments(s.text(money.SEC_INV), targets)
    if not removed:
        return b, []
    s.set_text(money.SEC_INV, t2)
    log = [{'what': 'completion', 'label': 'Hideout watches removed (%s)' % items.NAME[w], 'from': '', 'to': len(hs),
            'character': w, 'items': sorted(items.ITEMS[h]['n'] for h in hs),
            'hideouts': [offered[o]['label'] for o in picks]}
           for w, hs in removed.items()]
    return s.build(), log
