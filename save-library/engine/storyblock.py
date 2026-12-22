# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Story missions a save hasn't finished yet that still have to give or sell clothes or guns, so the bulk adds leave
those items out, and a way out for a mission already stuck (1.58.0; Save Garage feature module: read() feeds the
Wardrobe and gear section, the Guns tab and the Completion tab's Experiments; apply() is EXPERIMENTAL, not tested on a
PS5).

THE REPORTS (Discord, 1.57.0, PS5)
  * avnue.alt and 9ygm: after adding all clothes, Bird in the Hand (Chapter 5, the first mission) sends Lucia to the
    wardrobe in Giorgio's penthouse, and the wardrobe there showed only Exit: no way to change, no way out of the room.
    9ygm restarted from Chapter 1. Remove owned clothing keeps story garments (removeclothes.py), so it didn't help.
  * 93cu: Gear Up (Chapter 1, Jason's third mission, ft_amuco) asks him to "Purchase a longarm" (its text table:
    "Purchase a ~o~longarm~s~", "Browse Andrew's inventory") at Chuck's Tackle & Shot. After adding all guns the shop
    showed every gun as owned except the BuckMe ones, so there was nothing to buy and the mission couldn't go on.

WHAT LET THE ITEMS IN (1.57.0)
  Add everything and Unlock all clothing for both leave out the catalogue's 'story' garments unless "Include story
  items" is on (1.49.0, after adrian_tortuganinja's report of the same Bird in the Hand stop: tools/gen_storyitems.py).
  But a category's own Add all (Tops, Bottoms, Shoes, ..., ui/app.js wdAddAll with one category) added everything the
  list showed, story garments included, and so did any bulk add with the switch on. Nothing at all kept guns out: the
  Guns tab's Pick all and Everything and the Weapons category's Add all give every gun the shop sells.

THE MECHANISM (likely for Bird in the Hand, as the reports describe it for Gear Up; neither tested on a PS5)
  Bird in the Hand's wardrobe step hands out the mission's own garments (tools/gen_storyitems.py 'bird': Lucia's
  tactical trousers, combat boots and T-shirt, Jason's tactical trousers and hiking boots, the catalogue garments of the
  mission's outfit 167 / 151, outfit type cb3500b6 in coastguardstealhelis), and the 'ch5start' set comes just before
  it. In every game-written save on the development machine (the owner's playthroughs A and B, the timestamped
  backups, 20 distinct saves) all 29 are unowned while the save has no completion record for Bird in the Hand
  (5f04e6e1, coa_helis) and owned once it has one; the same holds for every group below against its mission's record.
  A save that owns them first is a shape the game never writes there, and the reports are what it does then. Gear Up
  is a shop step: with every longarm already owned there is nothing for the step to sell, which is what 93cu saw.
  The item cap was checked too (money.py): nothing points at a hard limit in the game (5,492 Items entries is a fresh,
  unedited PS5 save), so a full inventory is not shown to be the cause; the bulk adds keep some room anyway (ROOM).

THE MISSIONS (MISSIONS; done = the save has one of the completion records, tasks.records: ScriptGameCompletion,
  the mission's content id = joaat of its mission id, dev_scratch/research/mission-control/02-gamefiles.md)
  * Gear Up (5cb7db5c, Chapter 1, Jason): the gun shop's longarms (GEARUP_GUNS, below).
  * Thrillbillies (03cdad54, Chapter 2, optional): the 44 garments of the Mud Club merch stall (sells).
  * Credit Check (75c603d9, Chapter 3): its two pairs of masks (gives one pair).
  * Hidden Charges (6bf5fc36 or 373641d7, Chapter 3): the 59 garments the story gives after Slam Dunk and before it.
  * Too Much Baggage (c9bb6db9, Chapter 4): the 53 garments the story gives after Hidden Charges and before it.
  * Fresh Evidence (71431e6f, Chapter 4): Jason's blue surgeon gloves (gives).
  * Bird in the Hand (5f04e6e1, Chapter 5): its 5 garments and the 24 the story gives just before it.
  The garments are the catalogue's 'story' garments by their notes ('sn', tools/gen_storyitems.py). Left out here:
  the Cellerica cap (its side mission is recorded under another id, tasks.py WEAK_IDS) and the story weapon kits (no
  mission record names them); the "Include story items" switch still governs those.

GEARUP_GUNS
  The gun shop's stock (story000.rpf/data/itemdatabase/catalog_shop_sp.rpf/catalog_shop_sp.zmt, root e85aa04f, the
  entry of shop kind 15812a9b, the kind of the 27 gun shop shelves of root 1c51e604) less the pistols, revolvers, SMGs,
  melee, thrown and special weapons (weapontypes.py): the shotguns, rifles, sniper rifles, machine guns and launchers.
  Which of them Chuck's sells during Gear Up isn't known, so all of them stay out of a bulk add for Jason until the save
  has the Gear Up record; buying one in the game is the step. The SMGs aren't in the list: the step asks for a longarm,
  and the game's loadout calls only the long guns that ("two sidearms and two longarms").

WHAT THE PAGE DOES WITH read() (ui/app.js)
  Add everything, Unlock all clothing for both, a category's Add all, the Guns tab's Pick all and Everything leave out
  every 'pending' item of the character (whatever the switches say) and say how many and why; a pick one by one still
  adds one. ROOM: while a mission is pending, the bulk adds also stop ITEM_RESERVE (300) Items entries below ITEM_MAX
  (the most the game itself has written for one character), so the story has room for what it gives later.

THE WAY OUT (apply, the Completion tab's Experiments: "Stuck story missions"; experimental, not tested on a PS5)
  For a mission the save hasn't finished, takes out exactly that mission's items the character owns: its garments
  (items.remove_garments: wardrobe rows, not worn; one being worn is left and said) or its guns (items.remove_guns: a
  stored gun with its kits and parts; one being carried is left and said). Nothing else changes: the story flow, the
  OwnedWeaponsHistory list, the compendium and the unlock lists stay as they are. The game then gives or sells them in
  the mission as it would have. A mission already done is never offered.
  Choice: {'missions': [mission ids]}. Refused (FeatureError, nothing written): bad_request, not_offered (unknown id),
  progress_unknown (the save's completion records can't be read), and the item removals' items_layout,
  inventory_damaged, verify_failed.
"""
import featurelib as fl
import garmentnames
import guns
import itemcatalog
import items
import money
import tasks
import weapontypes

FEATURE = 'storyBlock'
CHARACTERS = ('lucia', 'jason')

# the gun shop's longarms (GEARUP_GUNS above), in hash order
GEARUP_GUNS = (
    0x01b42dd9,   # assault_rifle: Kozlov Hind Assault Rifle
    0x13a8dc79,   # sniper_rifle: Laird 350 Sniper
    0x1cdd313e,   # assault_rifle: Heathen Assault Rifle
    0x1fef3cbd,   # launcher: H-AT Launcher
    0x218cbd7d,   # shotgun: Girardi Verro Shotgun
    0x298d4e30,   # assault_rifle: Duke 556 Assault Rifle
    0x2e40179c,   # shotgun: Girardi AZ1200 Shotgun
    0x2f824957,   # sniper_rifle: FF-SR Sniper
    0x3a7f4de1,   # shotgun: Shrewsbury Drifter Shotgun
    0x3db03763,   # sniper_rifle: SM-69 Sniper
    0x5694b416,   # small_game_rifle: W-22 Small Game Rifle
    0x5dd5e66d,   # assault_rifle: KZ-59 Assault Rifle
    0x62315124,   # shotgun: KVGA-12 Shotgun
    0x6ee185ac,   # shotgun: MK Longshot Shotgun
    0x7115d13a,   # launcher: GLR40 Launcher
    0x73c0e6bd,   # shotgun: Gorse 425 Shotgun
    0x77080f3e,   # tactical_rifle: W-14 Rifle
    0x8a47693c,   # shotgun: Comshot 12 Shotgun
    0x9a605b86,   # launcher: Boomer Launcher
    0xa4c51aae,   # shotgun: Girardi Super400 Shotgun
    0xacbf3e81,   # tactical_rifle: M306 Rifle
    0xb371b958,   # assault_rifle: VF-G1 Assault Rifle
    0xc4e9d4ed,   # sniper_rifle: SMS-01 Sniper
    0xcf339c0d,   # tactical_rifle: M306 TMR Rifle
    0xd1882243,   # machine_gun: M350 LMG
    0xd20c3144,   # assault_rifle: FRA Assault Rifle
    0xdd26fa33,   # shotgun: MK Shortstraw Shotgun
    0xe685e32f,   # tactical_rifle: H&L Mediator Rifle
    0xf238661c,   # shotgun: Moreland 850 Shotgun
    0xf2fb85f4,   # machine_gun: LMG 6 Machine Gun
    0xf6a49c8c,   # shotgun: Shrewsbury Hobo Shotgun
    0xf6f083a9,   # sniper_rifle: FF-50 Sniper
)

# id, the game's title, chapter, records (any one marks it done), what it does with the items ('gives', 'sells' or
# 'before': the story gives them before the mission), whose items, and the catalogue story notes ('sn' prefixes) of its
# garments or its guns. In story order.
MISSIONS = (
    {'id': 'gearup', 'title': 'Gear Up', 'chapter': 1, 'done': (0x5cb7db5c,), 'how': 'sells', 'kind': 'guns',
     'who': ('jason',), 'guns': GEARUP_GUNS},
    {'id': 'thrillbillies', 'title': 'Thrillbillies', 'chapter': 2, 'done': (0x03cdad54,), 'how': 'sells',
     'kind': 'clothing', 'notes': ('Sold at the Mud Club merch stall',)},
    {'id': 'creditcheck', 'title': 'Credit Check', 'chapter': 3, 'done': (0x75c603d9,), 'how': 'gives',
     'kind': 'clothing', 'notes': ('Credit Check (Chapter 3) gives',)},
    {'id': 'hiddencharges', 'title': 'Hidden Charges', 'chapter': 3, 'done': (0x6bf5fc36, 0x373641d7), 'how': 'before',
     'kind': 'clothing', 'notes': ('Given in Chapter 2 or 3, after Slam Dunk and before Hidden Charges',)},
    {'id': 'toomuchbaggage', 'title': 'Too Much Baggage', 'chapter': 4, 'done': (0xc9bb6db9,), 'how': 'before',
     'kind': 'clothing', 'notes': ('Given early in Chapter 4, after Hidden Charges and before Too Much Baggage',)},
    {'id': 'freshevidence', 'title': 'Fresh Evidence', 'chapter': 4, 'done': (0x71431e6f,), 'how': 'gives',
     'kind': 'clothing', 'notes': ('Fresh Evidence gives',)},
    {'id': 'bird', 'title': 'Bird in the Hand', 'chapter': 5, 'done': (0x5f04e6e1,), 'how': 'gives', 'kind': 'clothing',
     'notes': ('Bird in the Hand (Chapter 5, first mission) gives',
               'Given at the end of Chapter 4 or the start of Chapter 5, just before Bird in the Hand')},
)
BY_ID = {m['id']: m for m in MISSIONS}
ROOM = money.ITEM_RESERVE                       # Items entries the bulk adds keep free below ITEM_MAX while one is pending


def _garments(m):
    """{who: [item hashes]} of a clothing mission: the catalogue's story garments whose note starts with one of its
    notes, each to the character the catalogue gives it to."""
    out = {w: [] for w in CHARACTERS}
    for e in itemcatalog.ITEMS:
        if e['k'] != 'clothing' or 'story' not in e['tg'] or not any((e.get('sn') or '').startswith(n) for n in m['notes']):
            continue
        for w in CHARACTERS:
            if items.WHO_CODE[w] in e['c']:
                out[w].append(int(e['id'], 16))
    return out


def mission_items(m):
    """{who: [item hashes]} a mission gives or sells (its garments, or its guns for the characters it names)."""
    if m['kind'] == 'guns':
        return {w: list(m['guns']) if w in m['who'] else [] for w in CHARACTERS}
    return _garments(m)


ITEMS = {m['id']: mission_items(m) for m in MISSIONS}


def _done(b):
    """The set of completion record ids of save b, or None when they can't be read."""
    try:
        return {h for h, _ in tasks.records(fl.Save(b))}
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        return None


def _name(h):
    """A garment's or gun's readable name for the page and the log."""
    w = weapontypes.WEAPONS.get(h)
    if w and w[2]:
        return w[2]
    e = items.ITEMS.get(h) or {}
    return e.get('t') or e.get('n') or '%08x' % h


def _label(h):
    """_name for the page: a garment's readable name from garmentnames (display only, read() alone uses it)."""
    return (garmentnames.parts(h) or [None])[0] or _name(h)


def _holdings(b):
    """{who: (set of item hashes held, set of garments worn, {weapon hash: True when carried})} or {who: None} for a
    character whose inventory can't be read."""
    out = {w: None for w in CHARACTERS}
    try:
        _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return out
    for who in CHARACTERS:
        try:
            inv = invs[items.NTH[who]]
            st = items._State(inv, who)
            flags = items._column(inv[items.K_WARDROBE][items.F])
            worn = {r['item'] for r in st.view['rows'] if r['list'] == 4 and r['pos'] < len(flags) and flags[r['pos']] is True}
            locs = items._column(inv[items.K_WEAPONS][guns.LOCATIONS])
            carried = {}
            for r in st.view['rows']:
                if r['list'] == 3:
                    carried[r['item']] = carried.get(r['item'], False) or (r['pos'] < len(locs) and locs[r['pos']] != 0)
            out[who] = (st.have, worn, carried)
        except (fl.FeatureError, IndexError, KeyError, TypeError):
            out[who] = None
    return out


def read(b):
    """{'feature', 'known': False when the completion records can't be read (then nothing is pending), 'missions': [{'id',
    'title', 'chapter', 'how', 'kind', 'done', 'items': {who: [hex]}, 'owned': {who: [{'id', 'name', 'worn' or
    'carried'}]} (only for a mission not done), 'canFix'}], 'pending': {who: [hex]} (every item of the missions not done),
    'room': ROOM, 'roomCap': ITEM_MAX less ROOM, 'risk'}. Read only."""
    done = _done(b)
    out = {'feature': FEATURE, 'known': done is not None, 'missions': [], 'pending': {w: [] for w in CHARACTERS},
           'room': ROOM, 'roomCap': items.ITEM_MAX - ROOM, 'risk': 'experimental'}
    if done is None:
        return out
    hold = _holdings(b)
    pend = {w: set() for w in CHARACTERS}
    for m in MISSIONS:
        its = ITEMS[m['id']]
        is_done = any(r in done for r in m['done'])
        x = {'id': m['id'], 'title': m['title'], 'chapter': m['chapter'], 'how': m['how'], 'kind': m['kind'], 'done': is_done,
             'items': {w: ['%08x' % h for h in its[w]] for w in CHARACTERS}, 'owned': {w: [] for w in CHARACTERS}, 'canFix': False}
        if not is_done:
            for w in CHARACTERS:
                pend[w].update(its[w])
                h = hold[w]
                if h is None:
                    continue
                have, worn, carried = h
                for i in its[w]:
                    if m['kind'] == 'guns':
                        if i in carried:
                            x['owned'][w].append({'id': '%08x' % i, 'name': _label(i), 'carried': carried[i]})
                    elif i in have:
                        x['owned'][w].append({'id': '%08x' % i, 'name': _label(i), 'worn': i in worn})
            x['canFix'] = any(not (o.get('worn') or o.get('carried')) for w in CHARACTERS for o in x['owned'][w])
        out['missions'].append(x)
    out['pending'] = {w: sorted('%08x' % h for h in pend[w]) for w in CHARACTERS}
    return out


def pending(b):
    """{who: set of item hashes} the missions save b hasn't finished still have to give or sell (empty when the save's
    progress can't be read)."""
    r = read(b)
    return {w: {int(h, 16) for h in r['pending'][w]} for w in CHARACTERS}


def _choice(choice):
    if choice is None:
        return []
    if not isinstance(choice, dict) or set(choice) - {'missions'} or not isinstance(choice.get('missions', []), list):
        raise fl.FeatureError('bad_request')
    ids = choice.get('missions') or []
    if not all(isinstance(x, str) for x in ids):
        raise fl.FeatureError('bad_request')
    if any(x not in BY_ID for x in ids):
        raise fl.FeatureError('not_offered')
    return list(dict.fromkeys(ids))


def apply(b, choice):
    """Take out of the save the items each chosen mission (not done yet) still has to give or sell that its character
    owns: garments not worn, guns not carried (THE WAY OUT) -> (new bytes, log). A mission already done, or with
    nothing to take, changes nothing."""
    ids = _choice(choice)
    if not ids:
        return b, []
    done = _done(b)
    if done is None:
        raise fl.FeatureError('progress_unknown')
    hold = _holdings(b)
    clothes = {w: set() for w in CHARACTERS}
    gunsout = {w: set() for w in CHARACTERS}
    kept = {}
    for mid in ids:
        m = BY_ID[mid]
        if any(r in done for r in m['done']):
            continue
        for w in CHARACTERS:
            h = hold[w]
            if h is None:
                if ITEMS[mid][w]:
                    raise fl.FeatureError('items_layout')
                continue
            have, worn, carried = h
            for i in ITEMS[mid][w]:
                if m['kind'] == 'guns':
                    if i in carried:
                        (kept.setdefault((mid, w), []).append(i) if carried[i] else gunsout[w].add(i))
                elif i in have:
                    (kept.setdefault((mid, w), []).append(i) if i in worn else clothes[w].add(i))
    if not any(clothes.values()) and not any(gunsout.values()):
        return b, [_kept_log(mid, w, hs) for (mid, w), hs in kept.items()]
    s = fl.Save(b)
    t = s.text(money.SEC_INV)
    removed_g, removed_w = {}, {}
    if any(clothes.values()):
        t, removed_g = items.remove_garments(t, {w: v for w, v in clothes.items() if v})
    if any(gunsout.values()):
        t, res = items.remove_guns(t, {w: v for w, v in gunsout.items() if v})
        removed_w = {w: r['removed'] for w, r in res.items() if r['removed']}
        for w, r in res.items():
            for i in r['carried']:
                mid = next(x for x in ids if BY_ID[x]['kind'] == 'guns' and i in ITEMS[x][w])
                kept.setdefault((mid, w), []).append(i)
    s.set_text(money.SEC_INV, t)
    log = []
    for mid in ids:
        for w in CHARACTERS:
            mine = set(ITEMS[mid][w])
            gone = [h for h in removed_g.get(w, []) + removed_w.get(w, []) if h in mine]
            if gone:
                log.append({'what': 'completion', 'label': 'Stuck mission fix: %s (%s)' % (BY_ID[mid]['title'], items.NAME[w]),
                            'from': '', 'to': len(gone), 'character': w, 'mission': mid,
                            'items': sorted(_name(h) for h in gone)})
    log += [_kept_log(mid, w, hs) for (mid, w), hs in kept.items()]
    return s.build(), log


def _kept_log(mid, w, hs):
    what = 'carried' if BY_ID[mid]['kind'] == 'guns' else 'worn'
    return {'what': 'completion', 'label': 'Stuck mission fix: %s (%s), kept: %s' % (BY_ID[mid]['title'], items.NAME[w], what),
            'from': '', 'to': 0, 'character': w, 'mission': mid, 'kept': what, 'items': sorted(_name(h) for h in hs)}
