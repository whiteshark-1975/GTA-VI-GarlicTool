# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Notes on garments, as data (Save Garage feature module, GET /api/garments). READ ONLY: nothing here reads or writes a
save, and nothing here is evidence for what the editors write. The names found by hashing (garmentdata.FOUND) and the
notes below are for people to read; they are deliberately kept out of itemcatalog, outfitdata.NAMES, equip.EXTRA_NAMES
and equip.NAMED_SLOT, which decide what may be written.

READABLE NAMES (garmentnames.py, DISPLAY ONLY)
  garmentnames.LABELS gives every wardrobe item and outfit piece a name to read ("Crewneck T-shirt, style 35, colour
  24", "Soldier costume piece"), from tested labels, shop names, the internal names here and the costume pieces' outfits
  (tools/gen_garmentnames.py). Only the page's views read it: items.catalog, outfiteditor's garments as shown,
  equip.resolve and build() below. No check or apply code may read it (tests/test_garmentnames.py checks that), as a
  name is never evidence for what may be written.

WHAT A GARMENT HASH IS
  The garment's item hash: joaat('garment_s01_<type>_<body>_<model>_<colour>'), body mr1 (Jason's rig) or fr1 (Lucia's),
  model and colour three digits each (docs/outfit-notes.md). The game's 3D files are per model, named
  '<type>_<body>_<model>_<fit and state words>', so a named garment gives its model exactly, and its colour as a number
  only: no source with a licence gives the colours themselves.

WHERE EACH PART COMES FROM (the 'nameFrom' and 'grade' of a garment)
  catalogue   itemcatalog.ITEMS 'n' (names checked against game-written saves when the catalogue was built)
  outfits     outfitdata.NAMES (names of bundled outfit garments, found by hashing)
  search      garmentdata.FOUND: found by hashing the pattern over every real model; grade 'family' (another colour of the
              same model is named too) or 'single'. A decoy run measured about 0.25 false names among the 1,113 searched.
  evidence    EVIDENCE below: what a player's PS5 tests and the game's own outfit lists show, graded 'confirmed'
              (two independent proofs), 'ps5' (seen on a PS5) or 'candidate' (a likely reading, not
              proven). A candidate is never shown as a match.
  Costume pieces (in bundled outfits, no wardrobe row, no name) are listed with the outfits that hold them.
"""
import re

import equip
import featurelib as fl
import garmentdata as G
import garmentnames
import itemcatalog as IC
import outfitdata as D
import tryonpieces

FEATURE = 'garments'
GARMENT = re.compile(r'^garment_s01_([a-z]+)_((?:m|f)[a-z]?[0-9])_([0-9]{3})_([0-9]{3})$')
WHO_CODE = {'L': 'lucia', 'J': 'jason'}
BODY_WHO = {'mr1': 'jason', 'fr1': 'lucia'}

STATES = {'%08x' % h: w for h, w in equip.STATES.items()}        # StateName words; other StateName hashes in the bundled outfits are unknown words

# a type word's category where the catalogue has no garment of that type: the first prefix that matches
TYPE_RULES = (('piercing', 'piercings'), ('basebottoms', 'bottoms'), ('basetops', 'tops'), ('shoes', 'shoes'),
              ('boots', 'shoes'), ('socks', 'shoes'), ('hat', 'hats'), ('helmet', 'hats'), ('masks', 'hats'),
              ('wrap', 'hats'), ('bandana', 'hats'), ('headphones', 'hats'), ('shades', 'glasses'), ('specs', 'glasses'),
              ('goggles', 'glasses'), ('gloves', 'bags'), ('backpack', 'bags'), ('bag', 'bags'), ('belt', 'bags'),
              ('necklace', 'jewellery'), ('bracelet', 'jewellery'), ('watch', 'jewellery'), ('rings', 'jewellery'),
              ('undies', 'underwear'), ('bra', 'underwear'), ('swimsuit', 'underwear'), ('lingerie', 'underwear'),
              ('pants', 'bottoms'), ('shorts', 'bottoms'), ('skirt', 'bottoms'), ('dress', 'tops'), ('fullbody', 'tops'),
              ('bodice', 'tops'), ('jacket', 'tops'), ('shirt', 'tops'), ('tshirt', 'tops'), ('tanktop', 'tops'),
              ('hoodie', 'tops'), ('sweatshirt', 'tops'), ('gilet', 'tops'), ('armor', 'tops'))
CATEGORIES = ('tops', 'bottoms', 'shoes', 'hats', 'glasses', 'jewellery', 'underwear', 'bags', 'other', 'piercings', 'costume')

# What is known of particular garments beyond their name (docs/outfit-notes.md). 'label' replaces
# the type words on the page; 'models' are candidate 3D models (type_body_number), never shown as the garment's own.
# 'candidate' only where the label is a guess; a costume piece nobody has a reading for has a note only.
EVIDENCE = {
    '8c8642bf': {'label': 'Jason Blue Surgeon Gloves', 'grade': 'confirmed',
                 'note': 'Jason’s blue disposable gloves (model glovesdisposable_mr1_000, colour tag blue in the game’s outfit '
                         'data), worn in two of his game outfits (a zipped hoodie with cargo trousers). Named by .pedro22 on '
                         'Discord, from Fresh Evidence (1.51.0). In no save checked; not tested on a PS5.'},
    '5d61ba5b': {'label': 'Fishnet stockings', 'grade': 'confirmed',
                 'note': 'Lucia’s fishnets. Name found by hashing (garment_s01_basebottomstights_fr1_002_001); its model’s 3D file is '
                         'basebottomstights_fr1_002_stockings. The game’s own outfit list for Lucia has an outfit of exactly the '
                         'Cooties look (romper, these stockings, sneakers 4df03376, bandana ba4d4518), and it was seen '
                         'on a PS5.'},
    '4df03376': {'grade': 'confirmed', 'note': 'Sneakers of the Cooties mission outfit: the name has 12 sibling colours in the '
                                               'catalogue, and the game’s outfit for that look has this model.'},
    'ba4d4518': {'label': 'Bandana', 'grade': 'confirmed',
                 'note': 'A bandana over the face, worn “down” in the Cooties mission outfit (the game’s outfit for that look '
                         'has this model). Its state pairs with “raised”, as masks do; no wardrobe row, so not in the catalogue.'},
    'd63d6549': {'label': 'Sports gloves', 'note': 'Jason’s gloves (slotid_wardrobe_gloves). In two PS5 tests (2026-12-02) every saved '
                                                   'outfit holding them was missing from his wardrobe, and in a third, '
                                                   'with them in the worn outfit, they didn’t show.'},
    '51a1206f': {'label': 'Sports gloves', 'note': 'Lucia’s gloves (slotid_wardrobe_gloves).'},
    'bb95c020': {'label': 'Yellow waist bag', 'grade': 'ps5',
                 'note': 'Costume piece. On the PS5, removing it from Jason’s outfit removed his yellow waist bag. Held by '
                         'Jason’s Costume Party and Lucia’s Colossus. Which waist-bag model it uses isn’t known.',
                 'models': ['beltattachmentfannypack_mr1_000', 'beltattachmentfannypack_mr1_002', 'beltattachmentfannypack_fr1_001',
                            'beltattachmentfannypack_fr1_002', 'beltattachmentfannypack_fr1_004']},
    'bdfb6b05': {'label': 'Cape', 'grade': 'ps5',
                 'note': 'Costume piece shared by Jason’s Costume Party and Lucia’s Colossus. Lucia kept the cape with it and without e91b96f1 (PS5 test, 2026-12-02).'},
    'fc317d49': {'label': 'Black gloves', 'grade': 'ps5',
                 'note': 'Costume piece, Jason only (Costume Party). Black gloves showed with it, and no cape (PS5 test, 2026-12-02).'},
    'e91b96f1': {'label': 'Black gloves', 'grade': 'ps5',
                 'note': 'Costume piece, Lucia only (Colossus). Without it she had the cape but no gloves (PS5 test, 2026-12-02).'},
    '5fbc5b9f': {'label': 'Thigh-high boots', 'grade': 'ps5',
                 'note': 'Costume piece, Lucia only: in both Stripper and Colossus, which share only these boots (PS5 test, 2026-12-02).'},
    '9845448e': {'label': 'Motocross goggles', 'grade': 'ps5',
                 'note': 'Part of Jason’s Dirt Bike (PS5 test, 2026-12-02).'},
    '8c81e84d': {'label': 'Motocross chest armour', 'grade': 'ps5',
                 'note': 'Part of Jason’s Dirt Bike (PS5 test, 2026-12-02).'},
    '7a223a03': {'label': 'Motocross arm guards', 'grade': 'ps5',
                 'note': 'Part of Jason’s Dirt Bike (PS5 test, 2026-12-02).'},
    'ec51037d': {'label': 'Motocross long-sleeved top', 'grade': 'ps5',
                 'note': 'Part of Jason’s Dirt Bike (PS5 test, 2026-12-02).'},
    '53a416ea': {'label': 'Motocross gloves, white and dark', 'grade': 'ps5',
                 'note': 'Part of Jason’s Dirt Bike (PS5 test, 2026-12-02).'},
    '49cb59be': {'label': 'Motocross trousers', 'grade': 'ps5',
                 'note': 'Part of Jason’s Dirt Bike (PS5 test, 2026-12-02).'},
    '870b4320': {'label': 'Motocross boots', 'grade': 'ps5',
                 'note': 'Part of Jason’s Dirt Bike (PS5 test, 2026-12-02).'},
    'c3cfb786': {'label': 'SWAT top', 'grade': 'ps5',
                 'note': 'Part of Jason’s SWAT. Its state cuts away what the vest and pads cover (PS5 test, 2026-12-02).'},
    'e49462f2': {'label': 'Tall lace-up boots', 'grade': 'ps5',
                 'note': 'Jason’s Officer XXX (PS5 test, 2026-12-02).'},
    'e928138c': {'label': 'Dark trousers', 'grade': 'ps5',
                 'note': 'Part of Jason’s Police; they replaced the SWAT trousers (PS5 test, 2026-12-02).'},
    'fffc9516': {'label': 'SWAT trousers (likely)', 'grade': 'candidate',
                 'note': 'Part of Jason’s SWAT. Its state cuts away what the pads cover; read from the PS5 test, not shown alone.'},
    '4efa7dce': {'label': 'SWAT boots (likely)', 'grade': 'candidate',
                 'note': 'Part of Jason’s SWAT; read from the PS5 test, not shown alone.'},
    '5599fb5b': {'label': 'SWAT vest (likely)', 'grade': 'candidate',
                 'note': 'Part of Jason’s SWAT; the one piece left for the vest in the PS5 test.'},
    '03b49e0f': {'label': 'Police duty belt', 'grade': 'ps5',
                 'note': 'Part of Jason’s Police: holster, handcuffs and radio, shown without a shirt (PS5 test, 2026-12-02).'},
    '83cab552': {'label': 'Motocross goggles', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Dirt Bike (PS5 test, 2026-12-02).'},
    '1b3f8f56': {'label': 'Motocross chest armour', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Dirt Bike (PS5 test, 2026-12-02).'},
    '57083a58': {'label': 'Motocross arm guards', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Dirt Bike (PS5 test, 2026-12-02).'},
    '18b2f3a2': {'label': 'Motocross top', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Dirt Bike (PS5 test, 2026-12-02).'},
    'd047460f': {'label': 'Motocross gloves, white and dark', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Dirt Bike (PS5 test, 2026-12-02).'},
    '7e7b7381': {'label': 'Motocross trousers', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Dirt Bike (PS5 test, 2026-12-02).'},
    'ea8316ae': {'label': 'Motocross boots', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Dirt Bike (PS5 test, 2026-12-02).'},
    '72e81543': {'label': 'Peaked cap', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Police (PS5 test, 2026-12-02).'},
    'a1f3e038': {'label': 'Police shirt', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Police (PS5 test, 2026-12-02).'},
    '24fa27f3': {'label': 'Police vest', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Police (PS5 test, 2026-12-02).'},
    'bc6fec64': {'label': 'Ripped black jeans', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Police (PS5 test, 2026-12-02).'},
    '013863ac': {'label': 'Lace-up boots', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Police (PS5 test, 2026-12-02).'},
    'bc3515b9': {'label': 'Sunglasses', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Police (PS5 test, 2026-12-02).'},
    'ccffceef': {'label': 'Police duty belt', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Police (PS5 test, 2026-12-02).'},
    # 1.56.0: pieces players asked for by name (night vision goggles, the Headliners "SECURITY" T-shirt)
    '94cb20e2': {'label': 'Bird in the Hand night vision goggles (costume)', 'grade': 'confirmed',
                 'note': 'A night vision headset with two green lenses (model gogglestactical_mr1_001; Save Garage’s 3D picture of it), '
                         'worn in Jason’s Bird in the Hand story look. Players asked for night vision goggles (1.56.0). '
                         'No item in the game’s item database, so it is no wardrobe item: it comes with the Bird in the '
                         'Hand outfit, and the Outfit editor can put it in another outfit (Allow pieces the game hasn’t '
                         'given). For looks only.'},
    'a6e45ac6': {'label': 'Bird in the Hand night vision goggles (costume)', 'grade': 'confirmed',
                 'note': 'A night vision headset with two green lenses (model gogglestactical_fr1_001; Save Garage’s 3D picture of it), '
                         'worn in Lucia’s Bird in the Hand story look. Players asked for night vision goggles (1.56.0). '
                         'No item in the game’s item database, so it is no wardrobe item: it comes with the Bird in the '
                         'Hand outfit, and the Outfit editor can put it in another outfit (Allow pieces the game hasn’t '
                         'given). For looks only.'},
    '0ba2a683': {'label': 'Headliners security T-shirt (black)', 'grade': 'confirmed',
                 'note': 'Lucia’s black crewneck T-shirt (tshirtcrewneck_fr1_005) of her Headliners story look, worn with an '
                         'earpiece: the "SECURITY" T-shirt players asked for (1.56.0). The print isn’t in Save Garage’s 3D '
                         'pictures (no shop T-shirt’s print is), so the word on it isn’t checked here. No item in the game’s '
                         'item database, so it is no wardrobe item: it comes with the Headliners outfit, and the Outfit '
                         'editor can put it in another outfit (Allow pieces the game hasn’t given).'},
    '37291f24': {'label': 'Headliners security T-shirt (black)', 'grade': 'confirmed',
                 'note': 'Jason’s black crewneck T-shirt (tshirtcrewneck_mr1_012) of his Headliners story look, worn with an '
                         'earpiece: the "SECURITY" T-shirt players asked for (1.56.0). The print isn’t in Save Garage’s 3D '
                         'pictures (no shop T-shirt’s print is), so the word on it isn’t checked here. No item in the game’s '
                         'item database, so it is no wardrobe item: it comes with the Headliners outfit, and the Outfit '
                         'editor can put it in another outfit (Allow pieces the game hasn’t given).'},
    '8175868d': {'note': 'Costume piece shared by Costume Party and Colossus, worn with a state whose word '
                                               'isn’t known (9a169951).'},
    '72909e34': {'note': 'Costume piece shared by Costume Party and Colossus.'},
    'b01fda7c': {'note': 'Costume piece shared by Costume Party and Colossus.'},
    'e8b80b13': {'note': 'Costume piece, Jason only (Costume Party).'},
    '5981b546': {'label': 'Choker', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Stripper; shown without the corset in her own outfit (PS5 test, 2026-12-02).'},
    'f00d49e6': {'label': 'Underbust corset', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Stripper (PS5 test, 2026-12-02).'},
    'f8511dd0': {'label': 'Black crew-neck top, long sleeves', 'grade': 'ps5',
                 'note': 'Plain black. Tucked in with the state 7374b376 (tucked_long_tshirt) (PS5 test, 2026-12-03).'},
    'fbb41b17': {'label': 'Black T-shirt with a print', 'grade': 'ps5',
                 'note': 'Tucked in with the state cf0f312f (tucked_short_tshirt) (PS5 test, 2026-12-03).'},
    '6fa0a94b': {'label': 'Black surgical mask', 'grade': 'ps5', 'who': 'jason',
                 'note': 'Costume piece, the model of the blue mask a5897208. The game wrote it into one of Jason’s records itself. Works '
                         'in a saved outfit and on the equipment wheel, and stays on the wheel after a save and load. Not an item: '
                         'the game drops an inventory row for it, so the wardrobe can’t list it (PS5 tests, 2026-12-03).',
                 'models': ['maskssurgical_mr1_000']},
    '7b3dc03d': {'label': 'Black tactical gloves, fingerless', 'grade': 'ps5', 'who': 'jason',
                 'note': 'Costume piece. Works in a saved outfit; the game drops an inventory row for it (PS5 tests, 2026-12-03).',
                 'models': ['glovestactical_mr1_000']},
    'be0ca13f': {'label': 'Black sports gloves', 'grade': 'ps5', 'who': 'jason',
                 'note': 'Costume piece. Works in a saved outfit; the game drops an inventory row for it (PS5 tests, 2026-12-03).',
                 'models': ['glovessports_mr1_001']},
    'fe941ccf': {'note': 'Costume piece of Lucia’s Stripper outfit.'},
    '11a1bdcf': {'label': 'Fishnet sleeves', 'grade': 'ps5',
                 'note': 'Part of Lucia’s Stripper (PS5 test, 2026-12-02).'},
    '3ca00518': {'label': "Crowex Octane 'Bobby Ambrose'", 'who': 'jason',
                 'note': 'Jason’s watch from the Halifax mission (garment_s01_watchcrowex_mr1_002_001), confirmed in the game by '
                         'ricothebold.'},
    '19755ec5': {'label': 'Senator mask', 'who': 'jason',
                 'note': 'Jason’s Senator mask (garment_masksnovelty_mr1_063_002_001), its hash from .pedro22. on Discord. '
                         'GTA VI Explorer lists it as a colourway of the mask model masksnovelty_mr1_063, which only has a Jason '
                         'version. In the item catalogue as edited: not tested on a PS5 yet.',
                 'models': ['masksnovelty_mr1_063']},
    # Credit Check's mask choice (1.49.0): the game gives the pair picked in the planning room, one mask each
    # (tools/gen_storyitems.py, group masks, says how the pairs were found); tagged story in the catalogue
    'ac5c6ab0': {'label': 'Old Person Mask (old man)', 'who': 'jason',
                 'note': 'Jason’s mask of the "Old People" pair in Credit Check’s planning room: a latex old man’s head with grey '
                         'hair (garment_s01_masksnovelty_mr1_053_001). The game’s name for it is "Old Person Mask". Game-written in '
                         'the 100% save.',
                 'models': ['masksnovelty_mr1_053']},
    '7da2183b': {'label': 'Old Person Mask (old woman)', 'who': 'lucia',
                 'note': 'Lucia’s mask of the "Old People" pair in Credit Check’s planning room: a latex old woman’s head with '
                         'short messy hair (garment_s01_masksnovelty_fr1_055_001). The game’s name for it is "Old Person Mask". '
                         'Game-written in the 100% save.',
                 'models': ['masksnovelty_fr1_055']},
    '96ca337c': {'label': 'Caricature Mask (smiling face)', 'who': 'jason',
                 'note': 'Jason’s mask of the "Caricature" pair in Credit Check’s planning room: a pale smiling face '
                         '(garment_s01_masksnovelty_mr1_027_001). The game’s name for it is "Caricature Mask". Game-written in the '
                         'owner’s saves from Credit Check on.',
                 'models': ['masksnovelty_mr1_027']},
    '295fd6ea': {'label': 'Caricature Mask (smiling face)', 'who': 'lucia',
                 'note': 'Lucia’s mask of the "Caricature" pair in Credit Check’s planning room: a pale smiling face '
                         '(garment_s01_masksnovelty_fr1_027_001). The game’s name for it is "Caricature Mask". Game-written in the '
                         'owner’s saves from Credit Check on.',
                 'models': ['masksnovelty_fr1_027']},
    # 1.53.1: another character's piece the Outfit editor offers to try on (items.TRY_ON, experimental)
    'c98f25b5': {'label': 'Bondage suit (costume)', 'who': 'jason',
                 'note': 'The game’s “Costume Bondage”: a black one-piece suit covering the head (eye and mouth openings), '
                         'hands and feet (model costumebondage_mr1_000_compression_ws00_full). Item id and colour from GTA VI '
                         'Explorer, which lists it for other characters only, none in Jason’s wardrobe; the game '
                         'drops ids from other characters’ wardrobes, so it may not stay on. Not tested on a PS5.',
                 'models': ['costumebondage_mr1_000']},
}
EVIDENCE.update(tryonpieces.evidence())             # 1.54.0: the other try-on pieces (tryonpieces.py, experimental)


def _types():
    t = dict(IC.TYPES)
    t.update(D.TYPES)
    t.update(G.TYPES)
    return t


def _type_cat():
    out = {}
    for e in IC.ITEMS:
        m = GARMENT.match(e.get('n', ''))
        if m:
            out.setdefault(m.group(1), e['cat'])
    return out


def _cat_for(t, cats):
    if t in cats:
        return cats[t]
    return next((c for p, c in TYPE_RULES if t.startswith(p)), 'other')


def build():
    """Every garment the app knows (the catalogue's wardrobe garments and piercings, the bundled outfits' garments and the
    garments only a name search found), the bundled outfits, the StateName words and the categories, for the page."""
    types, cats = _types(), _type_cat()
    cat = {e['id']: e for e in IC.ITEMS if e['k'] in ('clothing', 'piercing')}
    in_outfits, states = {}, {}
    bundled = [o for o in D.OUTFITS if not o.get('story')]       # the story outfits (1.53.0) are Saved outfits' own list
    for o in bundled:
        for g, s in o['kits']:
            in_outfits.setdefault(g, []).append(o['id'])
            st = states.setdefault(g, [])
            if s not in st:
                st.append(s)
    extra = {'%08x' % h: n for h, n in equip.EXTRA_NAMES.items()}
    hides = {'%08x' % g: [w for w in ('lucia', 'jason') if g in equip.HIDES.get(w, {})] for x in equip.HIDES.values() for g in x}
    ids = sorted(set(cat) | set(in_outfits) | set(G.FOUND) | set(EVIDENCE) | set(hides))
    who_of = {o['id']: o['who'] for o in bundled}
    out = []
    for h in ids:
        e = cat.get(h)
        name, src, grade = None, None, None
        if e and e.get('n'):
            name, src = e['n'], 'catalogue'
        elif h in D.NAMES:
            name, src = D.NAMES[h], 'outfits'
        elif h in extra:
            name, src, grade = extra[h], 'search', 'family'
        elif h in G.FOUND:
            name, src, grade = G.FOUND[h][0], 'search', G.FOUND[h][1]
        m = GARMENT.match(name or '')
        t, body, model, colour = m.groups() if m else (None, None, None, None)
        ev = EVIDENCE.get(h, {})
        grade = ev.get('grade') or grade
        if e:
            who = [WHO_CODE[c] for c in 'LJ' if c in e['c']]
        elif h in in_outfits:
            who = sorted({who_of[o] for o in in_outfits[h]}, key=('lucia', 'jason').index)
        else:
            who = [ev['who']] if ev.get('who') else [BODY_WHO[body]] if body in BODY_WHO else hides.get(h, [])
        if e:
            category = e['cat']
        elif t:
            category = _cat_for(t, cats)
        else:
            category = 'costume'
        label = ev.get('label') or (types.get(t) or t if t else None)
        if not label:
            label = ('Unnamed piercing' if e['k'] == 'piercing' else 'Unnamed garment') if e else 'Costume piece'
        g = {'id': h, 'label': label, 'readable': garmentnames.label(h), 'name': name, 'nameFrom': src, 'grade': grade, 'type': t, 'body': body, 'model': model,
             'colour': colour, 'cat': category, 'kind': e['k'] if e else ('clothing' if name else 'costume'), 'who': who,
             'slot': e['s'] if e else None,
             'tags': list(e.get('tg', [])) if e else [], 'inCatalogue': bool(e), 'outfits': in_outfits.get(h, []),
             'states': states.get(h, []), 'note': ev.get('note'),
             'hidesOutfit': hides.get(h, [])}                    # equip.HIDES: never written by the editors
        out.append({k: v for k, v in g.items() if v not in (None, [], False) or k in ('who', 'inCatalogue')})
    outfits = [{'id': o['id'], 'who': o['who'], 'name': o['name'], 'slot': o['slot'], 'kits': o['kits']} for o in bundled]
    slots = sorted({g['slot'] for g in out if g.get('slot')})
    return {'feature': FEATURE, 'garments': out, 'outfits': outfits, 'states': STATES, 'categories': list(CATEGORIES),
            'slots': {s: equip.SLOT_NAME.get(int(s, 16)) for s in slots},
            'sources': {'names': 'NotHGM/gta6-hash-database (MIT): the game’s 3D model file names the search tries'}}


def info(h):
    """One garment as build() lists it, or None (h: int or hex)."""
    hx = '%08x' % (h if isinstance(h, int) else equip.parse_hash(h))
    return next((g for g in build()['garments'] if g['id'] == hx), None)
