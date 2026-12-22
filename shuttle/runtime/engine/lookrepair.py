# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Fix Lucia's look after a story hairstyle (Save Garage feature module; tested on a PS5, see RISK): the Tools &
hair repair for piercings that show on her after a hair change (Discord, 1.50.0: "I changed my hair and it glitched and
caused me to have facial piercings. I took them all off but there's one floating on my head"; Patch: "a random piercing
in her hair").

RISK: tested on a PS5 by presidentsdaughter on 6 Dec 2026: on a manual save of Credit Check (54%), the repair took out
  the 6 piercings in her base look 3db5f65a, and once sent back and loaded from Load Game they were gone in the game.
  The same repair on the Autosave of that save changed nothing she could see: the game writes the Autosave over as soon
  as it saves again (app.date_edited, 1.52.0, and the page's Autosave notes), not a fault of the repair.

WHAT WAS FOUND (1.51.0)
  The story-hair write of 1.48.0 to 1.50.0 replaced only the 8 KitName digits of hair kits: run again on copies of the 68
  game-written saves on the development machine with the 1.50.0 engine, every kit it replaced is a hair style or colour
  in the game's own part data (player_story000_00 parts: kind hair, slot hair), and nothing else in the save changed. It
  never wrote a piercing. What its records do hold is piercings: in those saves Lucia's look records (the base look
  3db5f65a and the other records that carry her hair) hold 66 piercing kits, 56 of them in no outfit she wears and not
  marked worn in her wardrobe (44 with no wardrobe row at all, so the game's wardrobe can't take them off). A changed
  look record is a look the game applies again, so a hair edit can bring such a piercing back into view, and one with
  no wardrobe row stays on. That is the likeliest cause; it isn't proven on a console.

WHERE THE STRAY PIERCINGS ARE (1.52.0, presidentsdaughter: "facial piercings and one stuck on her head", 6 Dec 2026)
  Her own game-written saves hold one: 'Right Helix & Tragus Set (Gold & Diamond)' 8875e24c in her base look 3db5f65a
  and in 2750d0b2, the two looks with her hair and her head, with no wardrobe row and not in the outfit she has on, so the
  game's wardrobe can't take it off. Across the 77 distinct saves on the development machine, each piercing of hers
  outside the saved outfits and the outfit she has on, and not marked worn, sits in such a look (38) or is an earring
  of one of the game's own story outfits (33, left alone). Nothing else holds one: not RPGData (her make-up), not the kit
  variation list, not the inventory. 1.51.0's repair already reaches those looks; 1.52.0 also reaches a look with her
  head kit (HEADS) that storyhair skips (two styles, an odd hair kit), taking out only the piercing and leaving its hair.
  Make-up she has on is not a piercing and stays: it is a group of face kits in her base look and RPGData's MakeupKit
  (the Remove button takes out only the shop's inventory rows); the salon changes it.

STRAY PIERCINGS IN HER OUTFITS (1.52.0, presidentsdaughter, 6 Dec 2026: "if I'm wearing a story outfit it puts all
  those piercings on me again after I reload ... if I reload my save where I'm not wearing a story editor outfit, no
  piercings appear")
  After the repair took the 6 piercings out of her look 3db5f65a, they came back on a reload only while she wore a
  saved outfit. Where they were found: not in the game's own outfit data (gamefiles peds/player_story000_00.look.json,
  272 outfits, and player_story000_01's 232: the only piercings its outfits give her are STORY_PIERCINGS below, never
  one of the 6), and not in any bundled outfit (outfitdata.OUTFITS: only Large Hoop Earrings 4f4a1246). What most
  likely carries them is the outfit itself: a saved outfit, or the game's copy of the one she has on, is a record in the
  same list with its own IncludedKits, and the game puts the kits of the outfit she has on back on her when it loads the
  save (an outfit saved in the game holds the piercings she had on then, as the game-written saves' outfits hold
  earrings). 1.51.0 and 1.52.0's repair left every outfit record alone, and when the outfit she has on is a
  saved-outfit slot it didn't even count that outfit as worn, so it took the piercings out of her looks and left them in
  the outfit, which put them back. Her saves on the development machine (the earlier Top Billing and Credit Check ones)
  don't hold the 6 at all, so this is read from her report and the layout; not tested on a PS5 yet.
  In the 48 distinct appearance sections of the game-written saves on the development machine and hers (6 Dec 2026),
  every piercing in one of her outfit records (saved slots, the game's own outfit records and the one she has on: 56) is
  one she owns (a wardrobe row, 40) or one of STORY_PIERCINGS (16), so the outfit rule below takes nothing out of any of
  them; over the 61 distinct saves the repair plans exactly what 1.52.0's did.

SHOP PIERCINGS (1.57.0, vitherenegade on Discord, 9 Dec 2026, 1.56.0 on PS5 14.40: "Piercings & hair changing upon
  loading"; after this repair and the Remove button both, the piercings were back once the game loaded)
  Lucia's piercings come in two forms. The game's own ear piercings (4f4a1246 and the like) are wardrobe-list (list 4)
  rows like garments, worn through an outfit; the face piercings the shop sells (the catalogue's 28 main-list
  piercings, all of presidentsdaughter's six and 8875e24c among them) are main-list (list 1) rows at
  slotid_wardrobe_piercing 5f8d7725 under the wardrobe, like make-up and tattoos, and are worn as a kit in her looks.
  The 1.51.0 and 1.52.0 counts above ("no wardrobe row") read the wardrobe list only. Over the 178 distinct saves
  found on the development machine (read only, 9 Dec 2026; the scan scripts stay outside the repository):
  * 27 hold main-list piercing rows for her: 13 all 28 (an older "Add everything", which takes the piercings
    category), the rest 1 to 5. In the 10 saves with a few rows and the kits in her looks, every kit has its row (a
    piercing bought at the shop: the row plus the kit in each look, as a tattoo is written). The stray ones (in her
    looks with no outfit or purchase behind them) are in saves with all 28 rows: presidentsdaughter's two (8875e24c)
    and one more (six); the other two saves with such kits have an inventory that can't be read.
  * A save the game wrote after "Add everything" holds the 28 rows and none of their kits, so the game doesn't put an
    owned face piercing on at every load; what puts one on later isn't known (the reports say a hair change). The
    wardrobe research's PS5 notes say whole batches of added piercing (and hair, make-up, nail) rows blocked changing
    those in the game, and taking them out fixed it, which fits "even if I had removed them".
  * This repair takes their kits out of her looks and outfits and leaves the rows; the Remove button left every
    piercing row (REMOVABLE_KINDS had no piercings), so after both the save still held the 28 rows. From 1.57.0
    items.remove takes the catalogue's main-list piercing rows out too, each with its kits in every record of hers
    (take_out below; the row drop and the kit cut are the writes those two tools already make and were tested on a
    PS5 with); the page marks that part experimental. The game's ear piercings (list 4) are never taken out that way.
  Still left alone, by design or for lack of evidence (what a PS5 capture would have to check):
  * a piercing she owns in list 4 stays in every outfit, and in her looks while it is in the outfit she has on (79 of
    the 178 saves keep one in an outfit after this repair; an "Add everything" save owns most of her 19);
  * the outfit she has on when it holds her head (a game slot with her face and body, as 9d26590d in some saves):
    it counts as a look, so nothing in it is taken out and it shields the same piercings in her other looks;
  * PreferredActiveOutfitSlot (different from ActiveOutfitSlot in 7 of the 178 saves) isn't read;
  * ScriptAppearanceDirector (20c37cf5), whose AppearanceDirectorSlotSaveData keeps kits per character slot: an owned
    ear piercing (02d135cb) of hers sits in slot 1 in 2 saves (one playthrough). Nothing in Save Garage reads or
    writes that section; whether the game puts those kits back on at a load isn't known.
  Nothing else holds a piercing of hers in those saves: not the entry's $0xcabbe057 (worn hats and glasses), not
  RPGData, not another section.

WHAT IT CHANGES ({'lucia': {'repair': true}}, through storyhair.apply, before any story hairstyle in the same edit)
  Only Lucia's own game records (never Jason):
  * in a look (a record that holds a hair kit or her head kit): a piercing kit (an item-catalogue piercing, or a garment
    whose internal name is garment_s01_piercing...) that is not in the outfit she has on (her ActiveOutfitSlot record,
    less what the next point takes out of it) and not marked worn in her wardrobe is taken out ('removed', where
    'look');
  * in an outfit (1.52.0: one of the 11 saved-outfit slots, the outfit she has on, or another record of the game's with
    no hair and no head): a piercing kit she has no wardrobe row for (so the game's wardrobe can't take it off), that is
    not marked worn and is not one the game's own outfits give her (STORY_PIERCINGS, or a piercing of a bundled outfit)
    is taken out ('removed', where 'outfit'). A piercing she owns stays in every outfit: she can take it off in the game;
  * a story hairstyle kit (storyhair.STYLES, which only Save Garage writes) at a StateName other than BASE, which 1.51.0's
    "keep the state" swap can leave, is put back to BASE ('base').
  Everything else stays byte for byte: the kit is cut out with its comma, a state's 8 digits replaced. The section is
  read back and must equal the old one with exactly those changes, other sections must be unchanged, and a new plan on
  the result must find nothing left to fix, or nothing is written (verify_failed). A save with nothing to fix is left
  as it is, so the same edit again changes nothing.

REFUSED (FeatureError, nothing written): hair_layout (her entry can't be found, storyhair's reasons), look_layout (a
  record to be changed, a look or an outfit, holds a kit not written the game's way; the record as its detail),
  items_layout (her wardrobe can't be read, so what she wears isn't known), verify_failed.
"""
import json
import re

import equip
import featurelib as fl
import garmentdata
import items
import money
import outfitdata as D
import player as P
import storyhair as H

FEATURE = 'lookrepair'
PIERCING = re.compile(r'^garment_s01_piercing')
# Her head kit (player_story000_00_head_fr1_lat_000_m_eyes, GTA6 wardrobe research outfit-kits.json): every look of hers
# that holds it is her face and body, never an outfit. In the 77 distinct saves scanned on 6 Dec 2026 every look with
# hair holds it, and no outfit does.
HEADS = frozenset({0x9b098d4e})
# 1.52.0: the piercings the game's own outfits give her (gamefiles peds/player_story000_00.look.json, 272 outfits: Large
# Hoop Earrings 4f4a1246 in 131, Geometric Drop Earrings 1d5192cc in 4, hoops ff72b62f in 2 jumpsuits, a stud 5d171207
# in 1; player_story000_01, Jason's 232, none). An outfit holding one of them is a story outfit as the game made it, so
# the repair leaves them in every outfit, as it does a piercing of a bundled outfit (outfitdata.OUTFITS).
STORY_PIERCINGS = {'lucia': frozenset({0x4f4a1246, 0x1d5192cc, 0xff72b62f, 0x5d171207}), 'jason': frozenset()}


def is_piercing(h):
    """An item-catalogue piercing, or a garment named garment_s01_piercing... (catalogue 'n', garmentdata.FOUND)."""
    e = items.ITEMS.get(h)
    if e and e['k'] == 'piercing':
        return True
    n = (e or {}).get('n') or (garmentdata.FOUND.get('%08x' % h) or [''])[0]
    return bool(PIERCING.match(n or ''))


def _entry(t, who):
    s, _ = fl.walk(t, fl.CODE, fl.key(H.LOOKS), H.K_OUTFITS)
    mine = []
    for a, _ in fl.elements(t, s):
        if t[a] != ord('{'):
            continue
        m = {k: (vs, ve) for k, vs, ve in fl.members(t, a)}
        if '$key' in m and t[slice(*m['$key'])] == b'"0x%08x"' % P.OUTFIT_KEY[who]:
            mine.append(m)
    if len(mine) != 1:
        raise H._layout('entry_missing' if not mine else 'entry_twice')
    return mine[0]


def _face_only(t, ra, slot):
    """1.52.0: a look storyhair skips (two styles, an odd hair kit) as (slot, None, None, None) when it is one of hers
    with a key and a list of kits, so a face look among them still loses a stray piercing (its hair is never touched
    here); None for a saved outfit or a look that can't be read that far."""
    if slot is None or slot in H.OUTFIT_SLOTS or t[ra] != ord('{'):
        return None
    rm = {k: (vs, ve) for k, vs, ve in fl.members(t, ra)}
    if H.K_KITS not in rm or t[rm[H.K_KITS][0]] != ord('['):
        return None
    return slot, None, None, None


def _saved_outfit(t, ra):
    """1.52.0: a saved-outfit slot's record (storyhair leaves those out) as (slot, None, None, None) when it is an object
    with a key and a list of kits; None otherwise (outfits.py's own layout checks say what is wrong with it)."""
    if t[ra] != ord('{'):
        return None
    rm = {k: (vs, ve) for k, vs, ve in fl.members(t, ra)}
    key = re.fullmatch(rb'"0x([0-9a-f]{8})"', t[slice(*rm.get('$key', (0, 0)))])
    if not key or int(key.group(1), 16) not in H.OUTFIT_SLOTS or H.K_KITS not in rm or t[rm[H.K_KITS][0]] != ord('['):
        return None
    return int(key.group(1), 16), None, None, None


def story_piercings(who):
    """The piercings an outfit of this character keeps whatever its wardrobe says: the game's own outfits' (STORY_PIERCINGS)
    and the bundled outfits' (outfitdata.OUTFITS)."""
    return STORY_PIERCINGS.get(who, frozenset()) | {int(k, 16) for o in D.OUTFITS if o['who'] == who and not o.get('story') for k, _ in o['kits']
                                                     if is_piercing(int(k, 16))}


def plan(t, inv_txt, who='lucia'):
    """[(record slot, (start, end) of its kits list text, the new text, [(kit, state, 'removed' | 'base')], 'look' |
    'outfit')], records with nothing to fix left out."""
    m = _entry(t, who)
    if H.K_SAVED not in m or t[m[H.K_SAVED][0]] != ord('['):
        raise H._layout('records_layout')
    act = re.fullmatch(rb'\{"\$data":"0x([0-9a-f]{8})"\}', t[slice(*m[P.K_ACTIVE])]) if P.K_ACTIVE in m else None
    act = int(act.group(1), 16) if act else None
    try:
        rows = equip._wardrobes(inv_txt).get(who, (None, []))[1]
    except fl.FeatureError as e:
        raise fl.FeatureError('items_layout') from e
    worn, owned, story = {i for i, _, f in rows if f}, {i for i, _, _ in rows}, story_piercings(who)
    recs, active, act_where = [], set(), None
    for ra, _ in fl.elements(t, m[H.K_SAVED][0]):
        try:
            r, hair_ok = H._record(t, ra), True
        except fl.FeatureError as e:
            r, hair_ok = _face_only(t, ra, getattr(e, 'slot', None)), False   # 1.52.0: a face look storyhair skips
        if r is None and hair_ok:
            r, hair_ok = _saved_outfit(t, ra), None                          # 1.52.0: a saved outfit
        if r is None:
            continue
        rm = {k: (vs, ve) for k, vs, ve in fl.members(t, ra)}
        kits = [(t[ka:kz], H.KIT.fullmatch(t[ka:kz])) for ka, kz in fl.elements(t, rm[H.K_KITS][0])]
        names = {int(k.group(1), 16) for _, k in kits if k}
        if (hair_ok and (r[1] or r[2] or r[3])) or names & HEADS:     # a record with her hair, or her face (1.52.0)
            where = 'look'
        elif hair_ok is not False:                                   # 1.52.0: a saved outfit, or a record of the game's
            where = 'outfit'                                         # with no hair and no head (an outfit it keeps)
        else:
            where = None                                             # a skipped look without her head: as before
        if r[0] == act:
            active, act_where = set(names), where
        if where:
            recs.append((r[0], rm[H.K_KITS], kits, hair_ok, where))

    def stray(h):                                                    # a piercing an outfit of hers shouldn't carry
        return is_piercing(h) and h not in owned and h not in worn and h not in story
    if act_where == 'outfit':                                        # what the outfit she has on keeps (1.52.0)
        active = {h for h in active if not stray(h)}
    out = []
    for slot, (va, vz), kits, hair_ok, where in recs:
        keep, changes = [], []
        for text, k in kits:
            h, st = (int(k.group(1), 16), int(k.group(2), 16)) if k else (None, None)
            if k and where == 'outfit' and stray(h):
                changes.append((h, st, 'removed'))
            elif k and where == 'look' and is_piercing(h) and h not in active and h not in worn:
                changes.append((h, st, 'removed'))
            elif k and where == 'look' and hair_ok and h in H.STYLE_IDS and st != H.BASE:
                changes.append((h, st, 'base'))
                keep.append(text[:-len(b'%08x"}}' % 0)] + b'%08x"}}' % H.BASE)
            else:
                keep.append(text)
        if changes and where == 'look' and not hair_ok and any(k is None for _, k in kits):
            continue                                       # a skipped look with a kit not in the game's form: as before
        if changes:
            if any(k is None for _, k in kits):            # a record to change holding a kit not in the game's form
                raise fl.FeatureError('look_layout', '%08x' % slot)
            out.append((slot, (va, vz), b'[' + b','.join(keep) + b']', changes, where))
    return out, act


def read(b):
    """{'problem': code | None, 'lucia': [{'record', 'kit', 'state', 'action', 'where' ('look' | 'outfit'), 'worn' (the
    record is the outfit she has on)}]}: what apply would change."""
    s = fl.Save(b)
    try:
        inv = s.text(money.SEC_INV)
    except money.SaveError:
        return {'problem': 'items_layout', 'detail': None, 'lucia': []}       # no inventory section: what she wears isn't known
    try:
        found, act = plan(s.text(H.LOOKS), inv)
    except fl.FeatureError as e:
        return {'problem': str(e), 'detail': getattr(e, 'detail', None), 'lucia': []}
    return {'problem': None, 'detail': None, 'lucia': [{'record': '%08x' % sl, 'kit': '%08x' % h, 'state': '%08x' % st, 'action': a,
                                                        'where': w, 'worn': sl == act}
                                                       for sl, _, _, ch, w in found for h, st, a in ch]}


def _expected(t, found, who):
    """The section's document with the planned changes made on the parsed data (for the read-back)."""
    doc = json.loads(t)
    e = next(x for x in doc[fl.CODE][fl.key(H.LOOKS)][H.K_OUTFITS] if x.get('$key') == '0x%08x' % P.OUTFIT_KEY[who])
    by = {sl: ch for sl, _, _, ch, _ in found}
    for r in e[H.K_SAVED]:
        for h, st, a in by.get(int(r['$key'], 16), []):
            k = next(k for k in r[H.K_KITS] if int(k[P.K_KIT]['$data'], 16) == h and int(k[P.K_KIT_STATE]['$data'], 16) == st)
            if a == 'removed':
                r[H.K_KITS].remove(k)
            else:
                k[P.K_KIT_STATE]['$data'] = '0x%08x' % H.BASE
    return doc


def apply(b, who='lucia'):
    """-> (bytes, log). See the module docstring."""
    s = fl.Save(b)
    t = s.text(H.LOOKS)
    try:
        inv = s.text(money.SEC_INV)
    except money.SaveError as e:
        raise fl.FeatureError('items_layout') from e
    found, _ = plan(t, inv, who)
    if not found:
        return b, []
    t2 = t
    for sl, (x, y), new, _, _ in sorted(found, key=lambda f: -f[1][0]):
        t2 = t2[:x] + new + t2[y:]
    try:
        ok = json.loads(t2) == _expected(t, found, who)
    except ValueError:
        ok = False
    if ok:                                          # 1.52.0: and nothing left to fix (a stray piercing in an outfit and
        try:                                        # in a look both gone)
            ok = plan(t2, inv, who)[0] == []
        except fl.FeatureError:
            ok = False
    if not ok:
        raise fl.FeatureError('verify_failed')
    s.set_text(H.LOOKS, t2)
    out = s.build()
    s2, s0 = fl.Save(out), fl.Save(b)
    if len(s0.secs) != len(s2.secs) or any(x != y for i, (x, y) in enumerate(zip(s0.secs, s2.secs)) if i != s0.index(H.LOOKS)):
        raise fl.FeatureError('verify_failed')
    rem = [(sl, h) for sl, _, _, ch, w in found for h, _, a in ch if a == 'removed' and w == 'look']
    rem_o = [(sl, h) for sl, _, _, ch, w in found for h, _, a in ch if a == 'removed' and w == 'outfit']
    base = [(sl, h) for sl, _, _, ch, _ in found for h, _, a in ch if a == 'base']
    log = []
    if rem:
        log.append({'what': FEATURE, 'feature': FEATURE, 'character': who, 'label': 'Piercings taken out of her looks (%s)' % P.NAME[who],
                    'from': len(rem), 'to': 0, 'kits': sorted({'%08x' % h for _, h in rem}), 'records': sorted({'%08x' % sl for sl, _ in rem})})
    if rem_o:                                       # 1.52.0: out of her saved outfits and the outfit she has on
        log.append({'what': FEATURE, 'feature': FEATURE, 'character': who, 'label': 'Piercings taken out of her outfits (%s)' % P.NAME[who],
                    'from': len(rem_o), 'to': 0, 'kits': sorted({'%08x' % h for _, h in rem_o}), 'records': sorted({'%08x' % sl for sl, _ in rem_o})})
    if base:
        log.append({'what': FEATURE, 'feature': FEATURE, 'character': who, 'label': 'Story hairstyle back to its base state (%s)' % P.NAME[who],
                    'from': len(base), 'to': 0, 'records': sorted({'%08x' % sl for sl, _ in base})})
    return out, log


def take_out(b, who, ids):
    """1.57.0 (vitherenegade): the kits of these piercings out of every record of `who` that holds one (her looks, the
    saved-outfit slots, the game's outfit records and the one she has on), for items.remove when it takes their
    main-list rows out (see SHOP PIERCINGS above), so none stays on her with no row left. ids: the items of the rows it
    takes out (catalogue piercings at slotid_wardrobe_piercing); the story outfits' and bundled outfits' own piercings
    (story_piercings) are never taken out. The same cut as apply's (a kit with its comma, every other byte kept), read
    back the same way: the section must parse to the old one less exactly those kits, the other sections must be
    unchanged and no such kit may be left. -> (bytes, [(record, kit)]); (b, []) when no record holds one or the
    character has no look entry (nothing can be worn then). A record holding one that isn't written the game's way is
    look_layout (its slot as the detail), a section that can't be read hair_layout, a failed read-back verify_failed:
    nothing is written."""
    ids = set(ids) - story_piercings(who)
    if not ids:
        return b, []
    s = fl.Save(b)
    try:
        t = s.text(H.LOOKS)
    except Exception as e:                                       # no PlayerAppearance section at all
        raise H._layout('records_layout') from e
    try:
        m = _entry(t, who)
    except fl.FeatureError as e:
        if getattr(e, 'detail', None) == 'entry_missing':
            return b, []
        raise
    if H.K_SAVED not in m or t[m[H.K_SAVED][0]] != ord('['):
        raise H._layout('records_layout')
    hexes = [b'%08x' % h for h in ids]
    found, gone = [], []
    for ra, rz in fl.elements(t, m[H.K_SAVED][0]):
        holds = any(x in t[ra:rz] for x in hexes)
        if not holds:
            continue
        rm = {k: (vs, ve) for k, vs, ve in fl.members(t, ra)} if t[ra] == ord('{') else {}
        key = re.fullmatch(rb'"0x([0-9a-f]{8})"', t[slice(*rm.get('$key', (0, 0)))])
        if not key or H.K_KITS not in rm or t[rm[H.K_KITS][0]] != ord('['):
            raise fl.FeatureError('look_layout', key.group(1).decode() if key else None)
        slot, keep, drop = int(key.group(1), 16), [], []
        for ka, kz in fl.elements(t, rm[H.K_KITS][0]):
            k = H.KIT.fullmatch(t[ka:kz])
            if k and int(k.group(1), 16) in ids:
                drop.append(int(k.group(1), 16))
            elif not k and any(x in t[ka:kz] for x in hexes):
                raise fl.FeatureError('look_layout', '%08x' % slot)
            else:
                keep.append(t[ka:kz])
        if drop:
            found.append((rm[H.K_KITS], b'[' + b','.join(keep) + b']'))
            gone += [(slot, h) for h in drop]
    if not found:
        return b, []
    t2 = t
    for (x, y), new in sorted(found, key=lambda f: -f[0][0]):
        t2 = t2[:x] + new + t2[y:]
    try:                                                         # the read-back: the old section less exactly those kits
        exp, got = json.loads(t), json.loads(t2)
        e = next(x for x in exp[fl.CODE][fl.key(H.LOOKS)][H.K_OUTFITS] if x.get('$key') == '0x%08x' % P.OUTFIT_KEY[who])
        for r in e[H.K_SAVED]:
            if isinstance(r, dict) and isinstance(r.get(H.K_KITS), list):
                r[H.K_KITS] = [k for k in r[H.K_KITS] if not (isinstance(k, dict) and set(k) == {P.K_KIT, P.K_KIT_STATE}
                                                              and int(k[P.K_KIT]['$data'], 16) in ids)]
        ok = exp == got and not take_out_left(t2, who, ids)
    except (ValueError, KeyError, TypeError, StopIteration):
        ok = False
    if not ok:
        raise fl.FeatureError('verify_failed')
    s.set_text(H.LOOKS, t2)
    out = s.build()
    s2, s0 = fl.Save(out), fl.Save(b)
    if len(s0.secs) != len(s2.secs) or any(x != y for i, (x, y) in enumerate(zip(s0.secs, s2.secs)) if i != s0.index(H.LOOKS)):
        raise fl.FeatureError('verify_failed')
    return out, gone


def take_out_left(t, who, ids):
    """[(record, kit)] of these kits still in a record of `who` in the PlayerAppearance text t (take_out's read-back)."""
    doc = json.loads(t)
    e = next(x for x in doc[fl.CODE][fl.key(H.LOOKS)][H.K_OUTFITS] if x.get('$key') == '0x%08x' % P.OUTFIT_KEY[who])
    return [(r.get('$key'), k[P.K_KIT]['$data']) for r in e[H.K_SAVED] if isinstance(r, dict) and isinstance(r.get(H.K_KITS), list)
            for k in r[H.K_KITS] if isinstance(k, dict) and P.K_KIT in k and int(k[P.K_KIT]['$data'], 16) in ids]
