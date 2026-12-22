# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Tryhard and modded outfits (Save Garage feature module, the Wardrobe's Saved outfits, 1.53.0, experimental): a
curated list of ready-made looks for Lucia and Jason, the way GTA V players made "modded outfits" (pieces the in-game
wardrobe won't put together) and "tryhard" looks (all black, masked, gloved, tactical). Asked for by the owner from a
TikTok post of "best tryhard outfits" (Lucia in an all-black skin-tight bodysuit, black gloves, black boots and an anime
face mask).

NOTHING HERE WRITES A SAVE
  A look is a list of [garment, StateName] the page puts into a free outfit slot through the Outfit editor's own path
  (oeSet, then outfiteditor.check and apply on Save), exactly as an imported share code: every check, refusal and allow
  switch of outfiteditor.py applies. A look that needs a costume piece outside its game outfit carries 'allowUnwritten'
  (the Outfit editor's per-outfit switch), never more: equip.HIDES ('hides_outfit') and garmentdrops.DROPPED
  ('garment_dropped'), the PS5-proven refusals, stay refused for every look (tests/test_modded_looks.py checks each look
  against outfiteditor.check on a save with free slots, without acknowledgeUnverified or allowUntested).

THE ANIME MASK
  Not in the game's files: no wardrobe item, costume piece, 3D model or text of the game is an anime or doll face mask
  (searched: the item catalogue, garmentnames, gamenames, gamewardrobeitems, the 3D manifest and the game's text in 13
  languages for anime, kawaii, doll, manga, cartoon). "Anime Girl" (7bb27b5b) is a cosmetic (a tattoo design) with no
  character. The screenshot's look uses the closest real piece: the Creepy Woman Mask (a pale face mask), and says so.

WHAT IS "MODDED" IN GTA VI (COMBOS, with the evidence for each)
  'ps5'      seen working on a PS5 in a saved outfit (docs/outfit-notes.md, outfiteditor.PS5_SEEN, the module docstrings)
  'game'     the game's own outfit data or game-written saves hold the combination (outfitdata, the story outfits)
  'untested' nothing shows it either way yet
  A look is experimental when it uses a combination the in-game wardrobe doesn't offer ('blocked'), or a costume piece
  outside its game outfit (allowUnwritten). Its 'combos' say which, and the page shows the one-line note of each.

TESTED ON A PS5 (owner, 6 Dec 2026, 1.53.0 test round, Manual save 2: each character's All-black tryhard and one
experimental look, through the Outfit editor)
  Lucia's All-black tryhard and Black bodysuit and doll mask were listed and worn without their masks (the 1 Hole Ski
  Mask and the Creepy Woman Mask): Saved Outfits takes masks off (outfits.py, the car trunk tip), and read() gives each
  look's 'trunkPieces' so the page says so. Her Eris Elite Unitard ec27a5ec (garment_s01_fullbodybodysuit_fr1_000_008)
  showed as a camo bodysuit, not black: its colour name is wrong. Jason's Black tactical stealth was listed without the
  surgical mask. Jason's All-black tryhard was not listed at all: it had the Hoxxoh Hoodie in BASE, a state the game
  never gives a pullover hoodie (equip.no_base), so it now has the hoodie hood down, the way the game wears it.

COSTUME LOOKS (1.54.0, group 'costume', experimental, not tested on a PS5)
  Furry, mascot and animal costumes and a few uniforms, most of them with the other characters' pieces the Outfit editor
  offers to try on (tryonpieces.py, items.TRY_ON: the Mascot costume's other colours and heads, animal masks, a mermaid
  tail, the firefighter's turnout gear, a maid's dress). Those are no wardrobe item of the character, so each such look
  carries 'allowUnwritten' and the combination 'try_on'; a look with a mascot head also says 'mascot_head' (a player
  saw one come off even from a car trunk, docs/outfit-notes.md), and it gets no trunk tip for it (outfits.TRUNK_COSTUME).
  The page lists them under their own heading, Costume looks. Lucia has fewer pieces to try on than Jason (no mascot
  suit or animal head has an item for her body), so her animal looks are built on her own Peewees x Mr Enigma Onesie.
  1.57.0: "Security guard" for each (Discord feature requests: the private security outfit), the guards' uniform
  polo, cargo trousers and cap (tryonpieces.py SECURITY GUARD UNIFORM) with a duty belt (Jason's own Police duty belt,
  as his Police outfit wears it; Lucia's model of it, to try on) and the shop's tactical boots (no other character's
  shoes: the game dropped them from Lucia, GitHub #263).

ORANGE MASCOT (1.57.0, GitHub #297, xlukesmashx-dot on an Xbox)
  The Costume look "Orange mascot" was the orange animal suit 408405aa, colour 7 paws 31e1a092 and tail 7fe398da, the
  Mascot's shoes and the orange head c69879c5. Worn on an Xbox, the suit never showed on Jason, head on or off; with the
  head on the tail showed black, with the head off the paws and tail were gone too. Only the orange head showed. The
  suit and the tail are now refused (tryonpieces NOT SHOWN ON XBOX, outfiteditor 'not_shown'), and the look, now "Mascot
  with the orange head", is Jason's own Mascot outfit (outfitdata j-9dc7a0b3: suit 6df7e091, paws ecd49679, shoes
  37d14207, tail 918a3c27, as the game wears them) with the orange head, another colour of the outfit's own head model
  (its garment family). The same shape as the Eagle mascot. This mix is not tested on a console (combo 'orange_head').

IDEAS NOT USED
  Two pieces at one wardrobe slot (a second pair of trousers, a mask over a ski mask): 'slot_clash', which hid a whole
  outfit on a PS5. Jason's sports gloves d63d6549, Lucia's military vest 39fc8baa and work boots e54125f5 (equip.HIDES).
  Jason's black hiking boots a66d06e4 (in each of his outfits that went missing on a PS5, docs/outfit-notes.md; not
  proven, but left out). Untested ways of wearing (allowUntested): no look relies on one.
"""
import outfitdata as D
import outfits as O

FEATURE = 'modded_looks'
GENERIC = 'cbe62f7c'                                    # the game's "Outfit", the name of an outfit a player saves
BASE = '44e21c90'
TUCK_LONG, TUCK_SHORT = '7374b376', 'cf0f312f'          # tucked_long_tshirt, tucked_short_tshirt (PS5, PS5_SEEN)
HOODUP, LACED = 'a03cdd16', '1e2f0834'                  # hoodup; the footwear state the game gives these boots
HOODDOWN = '9ed83011'                                   # hooddown: how the game wears every pullover hoodie it doesn't put the hood up on

# the combinations, with what shows them (module docstring). 'blocked': the in-game wardrobe doesn't put it together
COMBOS = {
    'gloves_jason': {'evidence': 'ps5', 'blocked': True,
                     'note': 'Gloves on Jason: his wardrobe has no gloves page, but a PS5 kept these gloves in a saved outfit.'},
    'costume_mask': {'evidence': 'ps5', 'blocked': True,
                     'note': 'The black surgical mask is a costume piece the wardrobe never offers. A PS5 showed it in a saved outfit.'},
    'tucked': {'evidence': 'ps5', 'blocked': True,
               'note': 'The top is tucked in, a way of wearing it a PS5 showed in a saved outfit.'},
    'costume_mix': {'evidence': 'ps5', 'blocked': True,
                    'note': 'Costume pieces from different game outfits. A mix like this worked on Jason on a PS5, and a Lucia mix was hidden once.'},
    'costume_plus': {'evidence': 'ps5', 'blocked': True,
                     'note': 'A whole game outfit with pieces added. A player wore one like this on a PS5 (pyjamas with a belt and gloves).'},
    'costume_piece': {'evidence': 'untested', 'blocked': True,
                      'note': 'A costume piece away from its game outfit. The game may hide the whole outfit or drop the piece.'},
    'mask_helmet': {'evidence': 'untested', 'blocked': True,
                    'note': 'A mask under a helmet. Not tested on a PS5 yet: the game may hide the outfit.'},
    'mask_hat': {'evidence': 'untested', 'blocked': True,
                 'note': 'A mask with a hat. Not tested on a PS5 yet: the game may hide the outfit.'},
    'hood_hat': {'evidence': 'game', 'blocked': True,
                 'note': 'Hood up with a hat. One of the game’s own looks does this; not tested on a PS5 yet.'},
    # 1.54.0, the costume looks (COSTUME LOOKS in the module docstring)
    'try_on': {'evidence': 'untested', 'blocked': True,
               'note': 'Pieces only other characters wear in the game, tried on. The game may drop them or hide the outfit.'},
    'mascot_head': {'evidence': 'ps5', 'blocked': True,
                    'note': 'A mascot head came off for a player even when the outfit was worn from a car trunk.'},
    # 1.57.0 (GitHub #297): the rebuilt orange look (ORANGE MASCOT in the module docstring)
    'orange_head': {'evidence': 'untested', 'blocked': True,
                    'note': 'Jason’s Mascot outfit with the orange head. The head showed on an Xbox; this mix is not tested yet.'},
}


def _whole(oid, *extra):
    """A game outfit's kits (outfitdata, by id) and extra [garment, state] pairs after them. 1.57.0: without its pieces
    only an owner can wear (outfits.OWNED_ONLY: Lucia's Body Armor vest in The Cartel Heist and Bird in the Hand), which
    hid the outfit for a player who hadn't bought armour; the Outfit editor counts the rest as the whole game outfit."""
    o = next(x for x in D.OUTFITS if x['id'] == oid)
    drop = O.OWNED_ONLY.get(oid, ())
    return [list(k) for k in o['kits'] if k[0] not in drop] + [list(k) for k in extra]


# Each look: id, who, title (the page's words, translated), kits, combos (COMBOS keys), base (the game outfit it is
# built on, or None), allowUnwritten (only where a costume piece leaves its game outfit), anime (the screenshot's look),
# group ('costume' for the costume looks, 1.54.0; the others are Tryhard and modded)
LOOKS = [
    # ---- Lucia
    {'id': 'l-md-anime', 'who': 'lucia', 'title': 'Black bodysuit and doll mask', 'anime': True, 'base': 'l-look-72bb1dbb',
     'combos': ['costume_plus'],
     'kits': _whole('l-look-72bb1dbb',                                  # the black wetsuit (Story look 10)
                    ['f4f941c2', LACED],                                # Lightweight Tactical Boots (Black)
                    ['51a1206f', BASE],                                 # Mayhem Racing Gloves (Black Skull Print & Orange)
                    ['7b4ab8f2', BASE])},                               # Creepy Woman Mask (Nude): the anime mask stand-in
    {'id': 'l-md-anime-gloves', 'who': 'lucia', 'title': 'Black unitard, black gloves', 'anime': True, 'base': None,
     'combos': ['costume_piece'], 'allowUnwritten': True,
     'kits': [['60740e83', BASE],                                       # Eris Basics Unitard (Black)
              ['e91b96f1', BASE],                                       # black gloves (Colossus and Police costume piece)
              ['572496a3', BASE],                                       # Combat Boots (Black)
              ['295fd6ea', BASE]]},                                     # Creepy Woman Mask (Putty)
    {'id': 'l-md-rider-mask', 'who': 'lucia', 'title': 'Masked rider', 'base': 'l-b8a05664-ps5',
     'combos': ['costume_plus', 'mask_helmet'],
     'kits': _whole('l-b8a05664-ps5', ['44f79a15', BASE])},             # The AudaCity (PS5) + 1 Hole Ski Mask (Black)
    {'id': 'l-md-cartel-blackout', 'who': 'lucia', 'title': 'Cartel blackout', 'base': 'l-e251a9c6-ps5',
     'combos': ['costume_plus'],
     'kits': _whole('l-e251a9c6-ps5', ['e2473ae8', BASE])},             # The Cartel Heist (PS5) + Full Respirator (Black)
    {'id': 'l-md-bird-ski', 'who': 'lucia', 'title': 'Black ops', 'base': 'l-fd375f91-ps5',
     'combos': ['costume_plus'],
     'kits': _whole('l-fd375f91-ps5', ['44f79a15', BASE])},             # Bird in the Hand (PS5) + 1 Hole Ski Mask
    {'id': 'l-md-wetsuit-ops', 'who': 'lucia', 'title': 'Night diver', 'base': 'l-look-72bb1dbb',
     'combos': ['costume_plus'],
     'kits': _whole('l-look-72bb1dbb', ['e2473ae8', BASE], ['572496a3', BASE], ['51a1206f', BASE])},
    {'id': 'l-md-police-hockey', 'who': 'lucia', 'title': 'Hockey mask cop', 'base': 'l-police-ps5',
     'combos': ['costume_plus', 'mask_hat'],
     'kits': _whole('l-police-ps5', ['99aad10d', BASE])},               # Police (PS5) + Hockey Mask (Cracked Earth)
    {'id': 'l-md-prologue-beanie', 'who': 'lucia', 'title': 'Hood up, beanie on', 'base': 'l-880274e1-ps5',
     'combos': ['costume_plus', 'hood_hat'],
     'kits': _whole('l-880274e1-ps5', ['6091bfd3', BASE])},             # Prologue (PS5, hood up) + Rib Knit Beanie (Black)
    {'id': 'l-md-pyjama-cop', 'who': 'lucia', 'title': 'Pyjama cop', 'base': 'l-bunny-pyjamas-game',
     'combos': ['costume_plus'], 'allowUnwritten': True,              # PxrpXO's PS5 outfit (outfiteditor's docstring)
     'kits': _whole('l-bunny-pyjamas-game', ['ccffceef', BASE], ['e91b96f1', BASE])},
    {'id': 'l-md-moto-respirator', 'who': 'lucia', 'title': 'Biker with a respirator', 'base': None,
     'combos': ['mask_helmet'],
     'kits': [['431ebb22', BASE],                                       # Sport Motorcycle Helmet (Matte Black)
              ['78b5145f', BASE],                                       # Half Respirator (Black)
              ['315c9c28', BASE],                                       # Andy's Biker Jacket (Black Distressed Leather)
              ['2dfa5776', BASE],                                       # Laced Leather Pants (Black Distressed)
              ['572496a3', BASE],                                       # Combat Boots (Black)
              ['51a1206f', BASE]]},                                     # Mayhem Racing Gloves
    {'id': 'l-md-all-black', 'who': 'lucia', 'title': 'All-black tryhard', 'base': None,
     'combos': [],
     'kits': [['ec27a5ec', BASE],                                       # Eris Elite Unitard (Black)
              ['8f23675e', BASE],                                       # Classic Biker Jacket (Black)
              ['f4f941c2', LACED],                                      # Lightweight Tactical Boots (Black)
              ['51a1206f', BASE],                                       # Mayhem Racing Gloves
              ['44f79a15', BASE]]},                                     # 1 Hole Ski Mask (Black Rib Knit)
    {'id': 'l-md-wires', 'who': 'lucia', 'title': 'Wired mask, leather', 'base': None,
     'combos': [],
     'kits': [['c781ea51', BASE],                                       # Bigness Mask (Black & White Wires)
              ['ec90aa99', BASE],                                       # Sleeveless Turtleneck Bodysuit (Black)
              ['7d8094c9', BASE],                                       # High Waist Training Leggings (Black)
              ['315c9c28', BASE],                                       # Andy's Biker Jacket
              ['572496a3', BASE],                                       # Combat Boots (Black)
              ['51a1206f', BASE]]},                                     # Mayhem Racing Gloves
    # ---- Jason
    {'id': 'j-md-stealth', 'who': 'jason', 'title': 'Black tactical stealth', 'base': None,
     'combos': ['gloves_jason', 'costume_mask', 'tucked'],
     'kits': [['f8511dd0', TUCK_LONG],                                  # Long Sleeve Crew Neck (Black), tucked (PS5)
              ['7dcfb6c3', BASE],                                       # Slim Classic Cargos (Black Contrast Stitch)
              ['c906e1c8', BASE],                                       # Lightweight Tactical Boots (Black)
              ['7b3dc03d', BASE],                                       # black fingerless tactical gloves (PS5)
              ['6fa0a94b', BASE]]},                                     # black surgical mask (PS5)
    {'id': 'j-md-bodysuit', 'who': 'jason', 'title': 'Black bodysuit and ski mask', 'base': None,
     'combos': ['costume_piece', 'gloves_jason'], 'allowUnwritten': True,
     'kits': [['40845b23', BASE],                                       # sports bodysuit, black (costume piece)
              ['be0ca13f', BASE],                                       # black sports gloves (PS5)
              ['c906e1c8', BASE],                                       # Lightweight Tactical Boots (Black)
              ['e05b6c78', BASE]]},                                     # 1 Hole Ski Mask (Black Rib Knit)
    {'id': 'j-md-moto-respirator', 'who': 'jason', 'title': 'Biker with a respirator', 'base': None,
     'combos': ['mask_helmet', 'gloves_jason'],
     'kits': [['79485834', BASE],                                       # Sport Motorcycle Helmet (Matte Black)
              ['0703d646', BASE],                                       # Full Respirator (Black)
              ['89cf7151', BASE],                                       # Double Pocket Zip Jacket (Black)
              ['7dcfb6c3', BASE],                                       # Slim Classic Cargos
              ['c906e1c8', BASE],                                       # Lightweight Tactical Boots
              ['be0ca13f', BASE]]},                                     # black sports gloves (PS5)
    {'id': 'j-md-soldier-ski', 'who': 'jason', 'title': 'Masked soldier', 'base': 'j-b8a05664-ps5',
     'combos': ['costume_plus', 'mask_helmet'],
     'kits': _whole('j-b8a05664-ps5', ['e05b6c78', BASE])},             # Soldier (PS5, helmet) + 1 Hole Ski Mask
    {'id': 'j-md-hood-cap-ski', 'who': 'jason', 'title': 'Hood, cap and ski mask', 'base': 'j-look-425babcf',
     'combos': ['costume_plus', 'hood_hat', 'mask_hat'],
     'kits': _whole('j-look-425babcf', ['e05b6c78', BASE])},            # the game's hood-up-and-cap look + ski mask
    {'id': 'j-md-police-spikes', 'who': 'jason', 'title': 'Hockey mask cop', 'base': 'j-ca6379ea-ps5',
     'combos': ['costume_plus', 'mask_hat'],
     'kits': _whole('j-ca6379ea-ps5', ['88c33563', BASE])},             # Police (PS5) + Hockey Mask (Black & White Spikes)
    {'id': 'j-md-bird-surgical', 'who': 'jason', 'title': 'Black ops', 'base': 'j-fd375f91-ps5',
     'combos': ['costume_plus', 'costume_mask'],
     'kits': _whole('j-fd375f91-ps5', ['6fa0a94b', BASE])},             # Bird in the Hand (PS5) + black surgical mask
    {'id': 'j-md-savage-hockey', 'who': 'jason', 'title': 'Masked commando', 'base': 'j-9dc7a0b3-ps5',
     'combos': ['costume_plus', 'mask_hat'],
     'kits': _whole('j-9dc7a0b3-ps5', ['a4e1df9b', BASE])},             # Operation Savage Glory (PS5) + Hockey Mask
    {'id': 'j-md-riot-hero', 'who': 'jason', 'title': 'Riot hero', 'base': None,
     'combos': ['costume_mix'], 'allowUnwritten': True,                # the mix tested on the owner's PS5 (outfit-notes)
     'kits': [['c3cfb786', 'eb7ff01d'],                                 # SWAT top
              ['fffc9516', '3b218482'],                                 # SWAT trousers
              ['f6343f87', BASE],                                       # SWAT arm pads
              ['e49462f2', LACED],                                      # Officer XXX's tall lace-up boots
              ['03b49e0f', 'f4fa40f6'],                                 # Police duty belt
              ['bdfb6b05', BASE],                                       # the cape
              ['fc317d49', BASE]]},                                     # black gloves
    {'id': 'j-md-tucked-tee', 'who': 'jason', 'title': 'Tucked tee, gloves and mask', 'base': None,
     'combos': ['tucked', 'gloves_jason', 'costume_mask'],
     'kits': [['fbb41b17', TUCK_SHORT],                                 # Vice City T-Shirt (Black), tucked (PS5)
              ['7dcfb6c3', BASE],                                       # Slim Classic Cargos
              ['c906e1c8', BASE],                                       # Lightweight Tactical Boots
              ['be0ca13f', BASE],                                       # black sports gloves (PS5)
              ['6fa0a94b', BASE],                                       # black surgical mask (PS5)
              ['aa0360d4', BASE]]},                                     # Dodos Rising Cap (Black)
    {'id': 'j-md-all-black', 'who': 'jason', 'title': 'All-black tryhard', 'base': None,
     'combos': [],
     'kits': [['dab21d5b', HOODDOWN],                                   # Hoxxoh Hoodie (Black), hood down (BASE hid the outfit)
              ['7dcfb6c3', BASE],                                       # Slim Classic Cargos
              ['c906e1c8', BASE],                                       # Lightweight Tactical Boots
              ['88c33563', BASE]]},                                     # Hockey Mask (Black & White Spikes)
]

# ---- 1.54.0: costume looks (COSTUME LOOKS above). Pieces marked (try on) are tryonpieces.py's; (costume) a game
# outfit's own piece away from its outfit
_TRY = {'combos': ['try_on'], 'allowUnwritten': True, 'base': None, 'group': 'costume'}
_MASCOT = {'combos': ['try_on', 'mascot_head'], 'allowUnwritten': True, 'base': None, 'group': 'costume'}
COSTUME_LOOKS = [
    # ---- Jason: furry, mascot and animal
    # 1.57.0 (GitHub #297, ORANGE MASCOT above): the Mascot outfit with the orange head, not the orange suit and tail
    dict(_MASCOT, id='j-co-mascot-orange', who='jason', title='Mascot with the orange head',
         combos=['try_on', 'mascot_head', 'orange_head'],
         kits=[['6df7e091', BASE],                                      # the Mascot's animal suit (costume)
               ['ecd49679', BASE],                                      # the Mascot's gloves (costume)
               ['37d14207', LACED],                                     # the Mascot's shoes (costume)
               ['918a3c27', BASE],                                      # the Mascot's tail (costume)
               ['c69879c5', BASE]]),                                    # Mascot head, orange (try on): showed on an Xbox
    dict(_MASCOT, id='j-co-mascot-cat', who='jason', title='Pink cat mascot',
         kits=[['6515cecd', BASE],                                      # Animal suit, pink (try on)
               ['23a0040f', BASE],                                      # Novelty gloves, colour 6 (try on)
               ['8c896b7a', LACED],                                     # Novelty shoes, colour 6 (try on)
               ['918a3c27', BASE],                                      # the Mascot's tail (costume)
               ['f253ef95', BASE]]),                                    # Cat mascot head (try on)
    dict(_MASCOT, id='j-co-mascot-eagle', who='jason', title='Eagle mascot',
         kits=[['6df7e091', BASE],                                      # the Mascot's animal suit (costume)
               ['ecd49679', BASE],                                      # the Mascot's gloves (costume)
               ['37d14207', LACED],                                     # the Mascot's shoes (costume)
               ['764295ab', BASE]]),                                    # Eagle mascot head (try on)
    dict(_TRY, id='j-co-bunny', who='jason', title='Bunny onesie',
         kits=[['ae55c064', BASE],                                      # Animal onesie (try on)
               ['04912531', BASE],                                      # Rabbit mask (try on)
               ['5424b945', BASE],                                      # Tail, tan (try on)
               ['07e75ff4', LACED]]),                                   # Novelty shoes, colour 1 (try on)
    dict(_TRY, id='j-co-werewolf', who='jason', title='Werewolf',
         kits=[['b93f835c', BASE],                                      # Werewolf mask (try on)
               ['bc12dbd9', BASE],                                      # Big cartoon gloves (try on)
               ['5424b945', BASE],                                      # Tail, tan (try on)
               ['dab21d5b', HOODDOWN],                                  # Hoxxoh Hoodie (Black), hood down
               ['7dcfb6c3', BASE],                                      # Slim Classic Cargos
               ['c906e1c8', BASE]]),                                    # Lightweight Tactical Boots
    dict(_TRY, id='j-co-reindeer', who='jason', title='Reindeer onesie',
         kits=[['83350801', BASE],                                      # Animal onesie, colour 2 (try on)
               ['5275975e', BASE],                                      # Antlers (try on)
               ['6d5688a9', BASE],                                      # Cartoon gloves (try on)
               ['a839d1ac', LACED]]),                                   # Novelty shoes, model 3 (try on)
    dict(_TRY, id='j-co-merman', who='jason', title='Merman',
         kits=[['8a8f4553', BASE],                                      # Mermaid tail (try on, the Merman's)
               ['13275913', BASE]]),                                    # Shell pasties (try on, the Merman's)
    # ---- Jason: other costumes
    dict(_TRY, id='j-co-firefighter', who='jason', title='Firefighter',
         kits=[['5622698a', BASE],                                      # Firefighter coat (try on)
               ['dc93521c', BASE],                                      # Firefighter trousers (try on)
               ['fd2bb3ed', BASE],                                      # Firefighter helmet (try on)
               ['c906e1c8', BASE]]),                                    # Lightweight Tactical Boots
    dict(_TRY, id='j-co-pilot', who='jason', title='Pilot',
         kits=[['f2b22559', BASE],                                      # Flight suit, green (try on)
               ['585bd111', BASE],                                      # Uniform cap (try on)
               ['c906e1c8', BASE]]),                                    # Lightweight Tactical Boots
    dict(_TRY, id='j-co-doctor', who='jason', title='Doctor',
         kits=[['65af7810', BASE],                                      # Lab coat (try on)
               ['f70c339b', BASE],                                      # Scrubs top, blue (try on)
               ['32d06f51', BASE],                                      # scrubs trousers (costume, Jumpsuit)
               ['abfc95ad', BASE],                                      # Shoe covers (try on)
               ['a5897208', BASE]]),                                    # Surgical Mask (Light Blue)
    dict(_TRY, id='j-co-demon', who='jason', title='Demon',
         kits=[['566c6919', BASE],                                      # Demon horns (try on)
               ['9851d678', BASE],                                      # Wooden demon mask (try on)
               ['dab21d5b', HOODDOWN],                                  # Hoxxoh Hoodie (Black), hood down
               ['7dcfb6c3', BASE],                                      # Slim Classic Cargos
               ['c906e1c8', BASE]]),                                    # Lightweight Tactical Boots
    # ---- Lucia: animal looks on her own onesie, and other costumes
    dict(_TRY, id='l-co-bunny', who='lucia', title='Bunny onesie',
         kits=[['ad37e894', BASE],                                      # Peewees x Mr Enigma Onesie (her own)
               ['7f442986', BASE]]),                                    # Bunny masquerade mask (try on)
    dict(_TRY, id='l-co-party-animal', who='lucia', title='Party animal',
         kits=[['ad37e894', BASE],                                      # Peewees x Mr Enigma Onesie
               ['33c11108', BASE]]),                                    # Star shades, yellow (try on)
    dict(id='l-co-onesie-shades', who='lucia', title='Onesie and fun shades', base=None, group='costume', combos=[],
         kits=[['ad37e894', BASE],                                      # Peewees x Mr Enigma Onesie
               ['90335981', BASE]]),                                    # Fun Cat Eye Shades (Orange & Blue)
    dict(_TRY, id='l-co-bunny-girl', who='lucia', title='Masquerade bunny',
         kits=[['6e835cda', BASE],                                      # Lingerie teddy, red (try on)
               ['5d61ba5b', BASE],                                      # Fishnet Tights (Black)
               ['fa01d66f', BASE],                                      # Ankle Strap Stilettos (Black Leather)
               ['7f442986', BASE]]),                                    # Bunny masquerade mask (try on)
    dict(_TRY, id='l-co-devil', who='lucia', title='Little devil',
         kits=[['356158ca', BASE],                                      # Demon strap top (try on)
               ['7d8094c9', BASE],                                      # High Waist Training Leggings (Black)
               ['572496a3', BASE],                                      # Combat Boots (Black)
               ['759d771d', BASE],                                      # Demon horns (try on)
               ['b44fbbd1', BASE]]),                                    # Demon claws (try on)
    dict(_TRY, id='l-co-maid', who='lucia', title='Maid',
         kits=[['38a6b07a', BASE],                                      # Maid dress (try on, Emelda's)
               ['5d61ba5b', BASE],                                      # Fishnet Tights (Black)
               ['fa01d66f', BASE]]),                                    # Ankle Strap Stilettos (Black Leather)
    dict(_TRY, id='l-co-firefighter', who='lucia', title='Firefighter',
         kits=[['80c79f84', BASE],                                      # Firefighter coat (try on)
               ['2e37a72a', BASE],                                      # Firefighter trousers (try on)
               ['c0ef1b4e', BASE],                                      # Firefighter helmet (try on)
               ['572496a3', BASE]]),                                    # Combat Boots (Black)
    dict(_TRY, id='l-co-doctor', who='lucia', title='Doctor',
         kits=[['8d087f6a', BASE],                                      # Lab coat (try on)
               ['44e14540', BASE],                                      # Scrubs top, blue (try on)
               ['375af2f1', BASE],                                      # scrubs trousers (costume, Jumpsuit)
               ['760b7e9d', BASE],                                      # Shoe covers, blue (try on)
               ['4746ac23', BASE]]),                                    # Surgical Mask (Light Blue)
    # ---- 1.57.0: the security guard uniform (tryonpieces.py SECURITY GUARD UNIFORM), for both
    dict(_TRY, id='j-co-security', who='jason', title='Security guard',
         kits=[['18c35e07', BASE],                                      # Security guard polo shirt, navy (try on)
               ['230f4b5f', BASE],                                      # Security guard cargo trousers, brown (try on)
               ['7660646d', BASE],                                      # Security guard cap, black (try on)
               ['03b49e0f', 'f4fa40f6'],                                # Police duty belt, as his Police outfit wears it
               ['c906e1c8', BASE]]),                                    # Lightweight Tactical Boots
    dict(_TRY, id='l-co-security', who='lucia', title='Security guard',
         kits=[['65601d69', BASE],                                      # Security guard polo shirt, navy (try on)
               ['6e46059e', BASE],                                      # Security guard cargo trousers, brown (try on)
               ['8820ed70', BASE],                                      # Security guard cap, navy (try on)
               ['1cd3b40f', BASE],                                      # Duty belt, black (try on)
               ['f4f941c2', LACED]]),                                   # Lightweight Tactical Boots (Black), the guards' model
]
LOOKS += COSTUME_LOOKS


def experimental(look):
    """A look relies on a combination the in-game wardrobe doesn't offer, or a costume piece outside its outfit."""
    return bool(look.get('allowUnwritten')) or any(COMBOS[c]['blocked'] for c in look['combos'])


def target(look):
    """The Outfit editor's target for a look (outfiteditor._target's shape)."""
    t = {'kits': [list(k) for k in look['kits']], 'label': GENERIC, 'flag': 0}
    if look.get('allowUnwritten'):
        t['allowUnwritten'] = True
    return t


def read():
    """For the page (GET /api/modded-looks): the looks per character, each with its target, share code, combos (with
    their evidence and notes), whether it is experimental and 'trunkPieces' (the pieces Saved Outfits takes off, which a
    car trunk keeps: outfits.trunk_pieces). Nothing about any save."""
    import outfitshare
    out = {'lucia': [], 'jason': []}
    for lk in LOOKS:
        t = target(lk)
        out[lk['who']].append({'id': lk['id'], 'title': lk['title'], 'base': lk.get('base'), 'anime': bool(lk.get('anime')),
                               'group': lk.get('group') or 'modded',
                               'target': t, 'experimental': experimental(lk),
                               'code': outfitshare.encode(lk['who'], [tuple(k) for k in t['kits']], GENERIC, 0),
                               'trunkPieces': O.trunk_pieces(t['kits']),
                               'combos': [{'id': c, **COMBOS[c]} for c in lk['combos']]})
    return {'feature': FEATURE, 'looks': out, 'risk': 'experimental'}
