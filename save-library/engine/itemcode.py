# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Add by item code (Save Garage 1.57.0, Wardrobe and gear > Tools & hair): what an item code is, and which of Save
Garage's own ways can give it to Lucia or Jason. Display data only: nothing here reads or writes a save.

WHY (Discord, December 2026: "how do I add from hash code", thread 1580397408414605404; "how do I enter the outfit ids",
1580392793191485610; "is there a hash code for the long straight NPC hair to use on Lucia?", 1580334021597069403)
  Players find item codes in other tools, on GTA VI Explorer and in chats, and Save Garage took them in two places
  only, both hard to find and both meant for something else: "Equip item by hash" (equip.py, which puts a garment on)
  and the Outfit editor's "Add a piece by its code" (under Advanced options). Neither said what a code is, whose it
  is, or whether the character has it. This looks the code up everywhere Save Garage knows items and says which of its
  existing ways adds it; the page then adds it that way, with that way's own checks. Nothing new is ever written.

WHAT A CODE MAY BE
  * a hash: 8 hexadecimal digits, with or without 0x (0x0DB60FAF, 0db60faf); anything else is bad_code;
  * an internal name: the name the game hashes into the code (garment_s01_hatcowboy_mr1_001_001, groom_s01_...,
    garment_costumeanimal_mr1_004_003_006), hashed with joaat as the game does, lower case;
  * a model name Save Garage lists a piece under (costumeanimal_mr1_004, hairlob_fr1_040_straight_l09): its first
    piece, the others in 'others'.

WHERE IT IS LOOKED UP, IN THIS ORDER, AND THE WAY ('route') THAT ADDS IT
  1. the Barber's offer (barber.OFFER): a barber hairstyle, colour or beard, a story style, or 1.57.0 other characters'
     long straight hair (storyhair.NPC_STYLES) -> 'barber' (the Barber is experimental: not tested on a PS5).
  2. the item catalogue (itemcatalog, items.ITEMS) -> 'wardrobe' (Wardrobe and gear's add, items.py), or 'weapons' for
     a gun, gun kit, part, camo or finish (Weapons & gear, which knows the gun it goes on). Proven ('proven' True)
     only for an item seen in a game-written save (tag 'game'): adding one of those is tested on a PS5. Any other tag
     (only seen in edited saves, from the item database, from the game's own outfits) is experimental.
  3. other characters' pieces to try on (items.TRY_ON: the Costume Bondage suit and tryonpieces.py) -> 'outfit' (the
     Outfit editor, through the outfit's "Allow pieces the game hasn't given"; experimental, never seen in a save).
     A try-on piece no longer offered (tryonpieces offered=False: Vicki's dancer boots, GitHub #263) -> 'none', why
     'not_offered', with tryonpieces.NOT_SHOWN_NOTE as the reason (1.57.0).
  4. a piece that exists only inside the game's own outfits (items.ONLY_IN: the Mascot costume's suit and head, the
     Cartel Heist bodysuits) -> 'saved_outfit' (Saved outfits adds the game outfit that holds it, as the game writes
     it; 'outfits' names them), else 'outfit' when no outfit Save Garage offers holds it.
  5. a garment Save Garage only has a name for (garmentnames.LABELS: pieces of the game's outfits and looks) -> 'outfit'
     (experimental, as 3).
  6. a game hair style or colour no barber sells and Save Garage doesn't offer (hairdata) -> 'none', why
     'hair_not_offered'.
  7. an item of the game's item database Save Garage doesn't offer (gamewardrobeitems.NOT_OFFERED) -> 'none', why
     'not_offered', with the reason.
  Anything else is unknown ('known' False, why 'unknown'): it is never written.

WHAT IT SAYS ABOUT THE CODE
  name, kind, the page's category, slot (and its name), who it is for (['lucia'], ['jason'], both, or [] when the
  tables don't say), 'seen' (whether the game has ever written it: 'game' seen in a game-written save, 'edited' only
  in saves another tool edited, 'itemdb' in the game's item database only, 'gamedata' in the game's own outfits only,
  'barber' written by the game when bought at a barber, 'story' worn in Lucia's or Jason's story looks, 'npc' worn by
  other characters only, 'outfit' inside the game's own outfits only, 'never' in no save), 'worn' (who else wears it),
  'trunk' (a mask or other character's piece that stays on when worn from the car trunk), and 'noLucia' for the Mascot
  costume's pieces (tryonpieces.NO_LUCIA_MASCOT: the game has no Lucia version). Whether the character owns it is the
  page's to say: it has what each character owns from GET /api/items.
"""
import re

import barber
import featurelib as fl
import gamenames
import garmentdata
import garmentfamilies
import garmentnames
import gamewardrobeitems
import hairdata
import items
import outfitdata
import storyhair
import tryonpieces

WHO = ('lucia', 'jason')
HEX = re.compile(r'^(?:0[xX])?([0-9a-fA-F]{8})$')
NAME = re.compile(r'^[a-z][a-z0-9_]{2,127}$')
GEAR = ('weapon', 'weapon_kit', 'attachment', 'camo', 'finish')
ROUTES = ('barber', 'wardrobe', 'weapons', 'outfit', 'saved_outfit', 'none')


def parse(code):
    """(hash int, internal name or None) for a code: 8 hex digits (0x optional) or a lower-case internal name (hashed
    with joaat). bad_code for anything else."""
    if not isinstance(code, str):
        raise fl.FeatureError('bad_code')
    c = code.strip()
    m = HEX.match(c)
    if m:
        return int(m.group(1), 16), None
    n = c.lower()
    if NAME.match(n):
        return fl.joaat(n), n
    raise fl.FeatureError('bad_code', 'Use 8 hexadecimal digits, like 0x0DB60FAF, or an internal name')


def _who_of_name(n):
    """Whose body a model or internal name is for: ['lucia'] for fr1, ['jason'] for mr1, else []."""
    return ['lucia'] if '_fr1_' in (n or '') else ['jason'] if '_mr1_' in (n or '') else []


def _who_of_family(h):
    """Whose garment family holds the item, from garmentfamilies ('L:' or 'J:' keys), else []."""
    v = garmentfamilies.VARIANTS.get(h)
    if not v:
        return []
    return ['lucia'] if v[0].startswith('L:') else ['jason'] if v[0].startswith('J:') else []


def _outfits(h):
    """The game's own outfits (outfitdata) that hold the item: [{'id', 'name', 'who', 'story'}], at most 6."""
    out = []
    for o in outfitdata.OUTFITS:
        if any(g == h for g, _ in o['kits']):
            out.append({'id': o['id'], 'name': o.get('mission') or o.get('name') or o['id'], 'who': o['who'],
                        'story': bool(o.get('story'))})
    return out[:6]


def _models():
    """model or drawable name -> [ids] for the pieces Save Garage lists by model: the try-on pieces, other characters'
    hair, and the garment families."""
    out = {}
    for p in tryonpieces.PIECES:
        for k in (p['model'], p['drawable']):
            out.setdefault(k, []).append(p['id'])
    for i, _, m, _ in storyhair.NPC_STYLES:
        out.setdefault(m, []).append(i)
        out.setdefault(re.sub(r'_non_[a-z]+_[a-z]$', '', m), []).append(i)
    for f in garmentfamilies.FAMILIES.values():
        out.setdefault(f[1], []).extend(x for x in f[6] if x not in out.get(f[1], []))
    return out


MODELS = _models()


def _barber(h):
    """(who, kind, offer entry) for an id the Barber offers, else None."""
    x = '%08x' % h
    for who in WHO:
        for kind, by in barber.BY_ID[who].items():
            if x in by:
                return who, kind, by[x]
    return None


def _base(x, code, via, internal):
    return {'input': code, 'hash': x, 'via': via, 'internal': internal, 'known': False, 'name': None, 'kind': None,
            'cat': None, 'slot': None, 'slotName': None, 'who': [], 'route': 'none', 'proven': False, 'seen': None,
            'tags': [], 'worn': [], 'outfits': [], 'trunk': False, 'why': None, 'reason': None, 'source': None,
            'barberKind': None, 'noLucia': x in tryonpieces.MASCOT_IDS, 'others': []}


def _slot_name(slot):
    import equip
    return equip.SLOT_NAME.get(int(slot, 16)) if slot else None


def describe(h, code=None, via='hash', internal=None):
    """What Save Garage knows of the id h (int), as the module docstring says."""
    x = '%08x' % h
    r = _base(x, code if code is not None else '0x' + x, via, internal)
    shown = gamenames.text(h) or garmentnames.label(h)                 # the game's own name first
    b = _barber(h)
    if b:
        who, kind, o = b
        r.update(known=True, name=o['name'], kind='hair', cat='hair', who=[who], route='barber', proven=False,
                 source=o['source'], barberKind=kind, worn=list(o.get('worn') or []),
                 seen={'barber': 'barber', 'story': 'story', 'npc': 'npc'}[o['source']])
        e = items.ITEMS.get(h)
        if e:
            r.update(slot=e['s'], slotName=_slot_name(e['s']), tags=list(e.get('tg') or []))
        return r
    e = items.ITEMS.get(h)
    if e:
        tags = list(e.get('tg') or [])
        r.update(known=True, name=shown or e.get('t') or e.get('n') or x, kind=e['k'], cat=e['cat'], slot=e['s'],
                 slotName=_slot_name(e['s']), who=[w for w in WHO if items.WHO_CODE[w] in e['c']], tags=tags,
                 route='weapons' if e['k'] in GEAR else 'wardrobe', seen=tags[0] if tags else None,
                 proven=bool(tags) and tags[0] == 'game')
        import npcgarments
        r['worn'] = list(npcgarments.WORN_BY.get(x, []))
        r['trunk'] = h in tryonpieces.TRUNK
        return r
    p = tryonpieces.BY_ID.get(x)
    if p and not p['offered']:                      # 1.57.0: a try-on piece no longer offered (Vicki's boots, GitHub #263)
        r.update(known=True, name=shown or p['name'], kind='garment', cat=p['cat'], who=[p['who']], route='none',
                 why='not_offered', reason=tryonpieces.NOT_SHOWN_NOTE, seen='never', worn=list(p['worn']))
        return r
    t = items.TRY_ON.get(x)
    if t:
        p = tryonpieces.BY_ID.get(x)
        r.update(known=True, name=shown or x, kind='garment', cat=t['cat'], who=[t['who']], route='outfit', proven=False,
                 seen='never', worn=list(p['worn']) if p else [], trunk=bool(p and p['trunk']))
        return r
    if x in items.ONLY_IN:
        outs = _outfits(x)
        offered = [o for o in outs if not o['story']]
        r.update(known=True, name=shown or x, kind='garment', who=_who_of_family(x) or sorted({o['who'] for o in outs}),
                 route='saved_outfit' if offered else 'outfit', proven=bool(offered), seen='outfit', outfits=outs,
                 reason=items.ONLY_IN[x].get('db'))
        return r
    if x in garmentnames.LABELS and garmentnames.LABELS[x][4] != 'kind':
        n = (garmentdata.FOUND.get(x) or [None])[0]
        r.update(known=True, name=shown or x, kind='garment', who=_who_of_family(x) or _who_of_name(n), route='outfit',
                 proven=False, seen='outfit' if _outfits(x) else 'never', outfits=_outfits(x))
        return r
    if h in hairdata.STYLES or h in hairdata.COLOURS:
        r.update(known=True, name=hairdata.NAMES.get(x) or x, kind='hair', cat='hair', route='none', why='hair_not_offered',
                 seen='never')
        return r
    no = gamewardrobeitems.NOT_OFFERED.get(x)
    if no:
        r.update(known=True, name=no[0] or shown or x, kind=no[1], who=[w for w in WHO if items.WHO_CODE[w] in (no[2] or '')],
                 route='none', why='not_offered', reason=no[3], seen='itemdb')
        return r
    r.update(why='unknown', name=shown)
    return r


def lookup(code):
    """What a code is and how Save Garage can add it (see the module docstring); bad_code when it is neither a hash nor
    a name. A name whose hash Save Garage doesn't know is tried as a model name before it is called unknown."""
    h, n = parse(code)
    r = describe(h, code.strip(), 'name' if n else 'hash', n)
    if n and not r['known'] and n in MODELS:
        ids = MODELS[n]
        r = describe(int(ids[0], 16), code.strip(), 'model', n)
        r['others'] = [{'hash': i, 'name': garmentnames.label(int(i, 16)) or storyhair.name(int(i, 16)) or i}
                       for i in ids[1:13]]
    if n and r['via'] == 'name' and not r['who']:
        r['who'] = _who_of_name(n)
    return r
