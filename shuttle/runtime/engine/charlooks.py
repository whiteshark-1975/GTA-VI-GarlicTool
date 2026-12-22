# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Character looks (Save Garage 1.57.0, the Wardrobe's Barber & salon part, experimental): put another character's
face, hair and body (Vicki, Mandy and more) on Lucia, or a man's on Jason, in their look records, and put Lucia's or
Jason's own look back. Asked for by the owner from two community outfit files of a PS5 mod menu that dress a character
live in memory (dev_scratch/research/npcreskin/01-decode.md has the decode; the files and their author aren't named in
the product). NOT TESTED ON A PS5: the game may not show these pieces on the player, or may show them wrongly.

WHAT THE COMMUNITY FILES ARE (decoded 10 Dec 2026; every hash resolved)
  An outfit file is a model key and a list of (item, variant) pairs. The model keys are the menu's 64-bit model keys
  (MurmurHash3 of the model name: cs_vicki 63073d1ee4a0783a, cs_mandy 95460bfdb3907738; its favourites hold
  player_story000_00, Lucia's model, and a frog). Every item is a kit of the character's own ped wardrobe data (SixNG
  ped-variations of cs_vicki and cs_mandy), and every variant is that kit's StateName (44e21c90 'base'; 0ca9532a
  'no_belt' on Mandy's shorts): the same (KitName, StateName) pair a save's IncludedKits holds. 'base' c9754acf on
  Vicki's file is the outfit type of her listed outfit eff6b078. Three entries (f0f10001, f0f10200, f0f10201 with
  5c6a2490, 'true' and the float 1.0) are the menu's own settings, no game kit.
  A file is a WHOLE look: the head set (head, eyes, eye caps, teeth), the grooming set (brows, lashes, the face and skin
  overlays, the hair colour), the hands and feet, the build and body-shape controls, the hair, and the clothes. Lucia's
  base look record 3db5f65a holds exactly that kind of list for her own head set, grooming set and body (her head kit
  9b098d4e, lookrepair.HEADS, among them): the record shape is the game's own.
  The files dress the NPC's own model, not Lucia's: the menu loads a preset as "the model, then the outfit", and the
  "Mandy as Lucia" file's model is cs_mandy (a runtime patch of that menu maps Lucia's model to Mandy's; research_scratch
  /player-model/NOTES.md). So they show that the pieces work on Mandy's and Vicki's own models, not on Lucia's.

WHY IT MIGHT WORK, AND WHY IT MIGHT NOT
  For: Vicki and Mandy are on Lucia's body (fit fr1), every head of that body is the same base head with per-head vertex
  offsets (SixNG head-deltas), Lucia's own ped data already holds another fr1 head (head_fr1_cau_076_o, abc637da)
  beside hers, the hands and feet are the same drawables retextured, and the body-shape controls are the same rig
  controls her own presets use (gcweight*, gcmuscle*, gcbreasts...). Nothing is tied to another skeleton.
  Against: every face, skin and body kit of theirs is in their own ped data only (not Lucia's, not the item database),
  and kits from other characters' wardrobes have not stayed on a player when written into a save: other characters'
  waist bags didn't show and neck gaiter colours didn't stay (owner's PS5, 8 Dec 2026, tryonpieces.py), and Vicki's,
  Andy's and Valentina's pieces in a PC player's saved outfits were swapped for Lucia's own after a reload
  (dev_notes/npc_clothing.md). Those were outfit records; nothing has tested a look record (the body layer) yet. Kits of
  her own data that no shop sells did stay in her looks (storyhair.py, PS5-tested). So it is offered behind
  Experimental, with her own look kept for one-click restore.

WHAT A WORKING SAVE HOLDS (10 Dec 2026, dev_scratch/research/npcreskin/02-mandy-saves.md)
  Community "play as" story saves that players report working on PS5 and Xbox (Mandy, Vicki; Sexy Red and Valentina
  are made the same way) change Lucia's entry in PlayerAppearance and nothing else that says who she is: PlayerPed and
  ScriptInitialSpawn still say player_lucia or player_jason, no ped model is written anywhere, and the profile file
  holds no look. In Lucia's entry:
  * the look records that hold her face (3db5f65a, 2750d0b2, 13cbed55) hold the other character's head, eyes, lashes,
    brows, make-up decals, complexion, hairstyle, hands, feet, body-shape controls, build and body decals, plus the
    barber's Light Blonde colour 18661102; her own skin overlays, eye caps, teeth, upper-body skin c4a50ff5, strand
    colours 776b20b8 and 72c83830, nails, bra and tattoos stay (her head, eyes, brows, lashes, hair, hands 492eee75 and
    feet don't);
  * the outfit she wears, 9d26590d (ActiveOutfitSlot $0x6a7e136d and $0x8272bc03 both point at it), holds the other
    character's drawn pieces (head, eyes, hands, feet, lashes, hair, body decals) and her clothes and nails;
  * the entry's render cache $0xcabbe057 (23 entries in every game-written save: 12, 10 and 1) holds the game's
    resolved entry for each of those kits that isn't Lucia's own: they fill entries 12-21, what was there and the body
    decals follow entry 22 (27 entries). An entry is the same bytes for the same kit in every save (CW.LOOKS 'cache').
  The Vicki look comes from the full-body Vicki save: her face, hair (bun 49ac91c5), skin overlays, complexion, body
  shape controls and tattoo on Mandy's brows, make-up, build and one body decal (d7ecebfc). (An earlier Vicki save,
  Vicki's face on Mandy's whole body, works too.) The Sexyy Red and Valentina saves are made the same way: their
  face, hair and skin (Valentina's dress, piercing, rings, necklace, watch and shoes are her outfit) on Mandy's hands,
  feet, lashes, brows and make-up. In saves the game filled further, some of a look's entries sit in entries 0-11;
  they are written after entry 22 here (the place differs between working saves of the same look).
  The confirmed looks (CW, tools/gen_charlooksworn.py) write exactly those kits ('confirmed': True; the
  community-file picks of charlooksdata are not used for them), keep what the working saves keep, and also write the
  worn record (the drawn pieces of the parts picked; with the part 'outfit', the clothes there become the look's), the
  cache and the two pointers. Restore puts all of it back: the kept copy has the worn record and the pointers, and the
  cache is rebuilt from the worn record (a write is refused, looks_layout 'cache', unless that rebuild gives the
  cache's own bytes back). The look keeps the order of her records; the working saves' records came from another
  player's Lucia, so their own kits (a tattoo, unknown kits 4f23a9d1, dd500b66, 1da907af) and their hats and glasses in
  the cache are not copied.

THE GAME'S OTHER PEOPLE (1.58.0, npcall; tools/gen_charlooksnpc.py, engine/charlooksnpc.py)
  Every ped model of a PS5 mod menu's ped list (1,664) resolved to the game's ped data; those on Lucia's body (fr1) or
  Jason's (mr1) with a whole look are offered beside the hand-made looks above ('gen': generated, never tried on a
  console; the page says "Not tested yet"). 'cast' looks (one face: the story cast and cameos) are whole looks like
  Andrea's; 'people' looks (a model of many people: the game's ambient peds) are one face of it, face and hair only
  (nothing in the data says which of its skin sets goes with which face, so the player's own body stays). A brow or
  lash kit a character's data lacks is the player's own, so a face write never leaves them without. They are written
  like every other look (below).

EVERY LOOK THE WORKING SAVES' WAY (1.58.0, playaswrite; dev_scratch/research/playaswrite-158/README.md)
  Players reported that 1.57.0's looks other than the confirmed ones (Andy, Dre'Quan, every Jason look) don't show in
  the game. Those wrote the look records only; every working community save also wears the other character's drawn
  pieces in the outfit the character has on (9d26590d, both outfit pointers on it) with a render-cache entry for
  each. So every look (the hand-made 'game' looks, the generated ones, Lucia and Jason) now writes that too:
  * the worn record: the other character's kits of WORN_ROLES (head, eyes, hands, feet, lashes, hair, and the eye caps,
    teeth, skin overlays, make-up and tattoos when they are the character's own and not the player's), for the groups
    picked, after what the record holds (her clothes stay; a look taken off takes its pieces back out);
  * the render cache: each of those kits' entry, built from the game's data by tools/gen_charlookscache.py
    (charlookscache.py; the rule gives 64 of the 66 entries of other characters' worn pieces in the seven working
    saves byte for byte, and all 15 of their look-only pieces; the two misses are a dress whose entry holds the game's
    memory and one hair's tints), in entries 12-21 first (head, eyes, hair, hands, feet, lashes, eye caps, teeth), the
    rest after entry 22;
  * both outfit pointers on 9d26590d.
  A kit with no entry stays in the look records only (none today). Restore and 'own' take all of it back out, the same
  way as for the confirmed looks. Not tested on a console: the page keeps these looks Experimental and 'Not tested
  yet'. A confirmed look also gets the cache entries its working save holds for look kits it doesn't wear (the
  full-body Vicki save: nine, Valentina's: five; CW 'looked').
  'faceOnly': a story character whose skin in the game's data is the player's own (Andrea and 8 generated looks on
  Lucia): only the head, face and hair change, as the page says.

THE PLAYER'S OWN FACIAL HAIR (1.58.0, beardfix; GitHub #312: a Jason look got stubble on top of the beard he had on)
  A look's face replaces the player's in the look records (every kit of the face group comes out, his beard among
  them), but the worn record kept whatever of his own it held: only another look's pieces came out of it. No
  game-written save on hand (55 read on 11 Dec 2026) holds Jason's beard or any of his facial hair in the worn record or
  the render cache (the barber writes the look records; the game writes no cache entry for the player's own kits), but
  Character glitches puts a kit into every record but the saved outfits, the worn record among them, and the Barber
  writes a beard into every record with a hairstyle, so a worn record can hold one, and then it stayed under the new
  face and its skin overlays. So a look that changes the face (hand-made, generated or a story disguise; not 'own')
  also takes the player's own facial hair out of the worn record (GROOMING), as the look records lose it: Jason's
  beards, moustaches and stubble (his own 'brows' kits, the barber's beards, the beard colour's item and shade kits)
  and his own skin overlays; Lucia's own brows or lashes when the look brings brows or lashes of its own (a generated
  look without them uses hers). A look never wears brows, beards or the player's own kits there, so nothing of the look
  goes. The kept copy holds the worn record as it was, so the way back is byte for byte. The render cache has no entry
  for them to take out. Jason's beard colour kits are in the face group with his beard (1.57.0 put the shade kits and
  two of the colour items in the hair group, so a face-only look left them). The generated looks no longer get his own
  'Short stubble' 1f9f4954 put in with his brows where a character's data has none (tools/gen_charlooksnpc.py FILL:
  three looks, Cmp Chop guard, Police Dispatch WS, Tal Sk, wore it on top of a face without a beard).

WHERE IT WRITES (PlayerAppearance 9653b39d, the character's entry, like storyhair and lookrepair)
  Every record of the character that holds a head (a kit with the role 'head' or 'eyes' in OWN or ROLES): her base look
  3db5f65a and the other looks the game keeps with her face (2750d0b2, 13cbed55, a714bf1a in 16 of 27 game-written
  saves; an outfit she has on that holds her face, 9d26590d, in one). The 11 saved-outfit slots never.
  In each, by group (face, hair, body; the page picks which): every kit of that group (her own, from her ped data, or
  her barber and story hair, or a preset's) comes out, and the preset's kits of that group go in at the place of the
  first one. A group the record has no kit of isn't added. A hairstyle or hair colour the preset puts in replaces the
  record's own, whatever group either is in (1.58.0, reskin): a look written here never holds two hair colours, which
  made the Barber's hair colour fail the whole save in 1.57.0 ("save_barber_layout / two_colours (record 3db5f65a)";
  Character looks itself never left two; the one edit that did is My Mods' Character glitches, mmchar.py, which now
  replaces a colour too). Everything else in the record stays where it was, byte for
  byte (garments, piercings, tattoos and make-up she bought, nails, first-person hands, body hair). The outfit part is
  not written here: the page puts the character's outfit into a free saved-outfit slot through the Outfit editor (with
  "Allow pieces the game hasn't written", as the costume looks), so all its checks apply.
  RESTORE: read() gives the character's look records as they are when no preset kit is in them ('own': the records and
  the file's size); the page keeps that copy (this browser) before the first look is written, and {'restore':
  {'records': {slot: [[kit, state]]}, 'size': n}} writes it back, kit for kit, and gives the file the copy's length
  again (a look can make the file longer, and an edit never makes it shorter: money._rebuild pads it with zeros; the
  restore keeps every byte of content and only drops or adds trailing zeros, money.repad). It is refused (restore_mismatch) unless each record is still there with every kit
  outside the three groups exactly as in the copy (so it is this save, and the game hasn't changed what she wears
  since), and every kit in the copy is either such a kept kit or one of the groups'. The result is the copy, byte for
  byte (the whole file, when nothing else in the edit changed it). Without a copy, the preset 'own' puts back the look the game gives the character (OWN_LOOK).

WHAT IT CHANGES ({'experimental': True, 'lucia': {'preset': id, 'parts': ['face', 'hair', 'body', 'outfit']} |
                  {'restore': {'records': {...}, 'size': n, 'worn': {'active', 'last'}}}, 'jason': {...}})
  The kit lists of the records above and, for every look but a story disguise (and to take one off), the worn record
  9d26590d, the render cache and the two outfit pointers; nothing else. 'outfit' is a confirmed look's part only;
  without 'parts' a confirmed look writes all four. Checked before writing: the section parses to the old one with
  exactly the planned kit lists, every other section is byte for byte the same, and the same edit again changes
  nothing. A save whose records already hold the chosen look is left as it is.

REFUSED (FeatureError, nothing written)
  experimental_off (the edit doesn't carry 'experimental': true), bad_request, not_offered (an unknown preset, or one
  for the other body: "that look is Jason's"), looks_layout (the character's entry or looks can't be read, or a record to
  change holds a kit not written the game's way; the record as the detail), no_look (no record of theirs holds a head),
  restore_mismatch, verify_failed.
  Never because of the render cache (1.58.0, looksfix): a cache that is missing, shorter than the game's 23 entries,
  holds an entry not written the game's way, or is laid out so that taking the look off couldn't give it back byte for
  byte is left as it is; the look, the worn record and the pointers are still written, and the log says why
  ('cacheSkipped', 'note': CACHE_SKIP; the job's log, Show details). 1.57.0 refused the whole edit (looks_layout
  'cache').
"""
import json
import re

import barber as BB
import barberdata as BD
import charlookscache as CC
import charlooksdata as C
import charlooksnpc as NPC
import charlooksworn as CW
import featurelib as fl
import hairdata
import items
import money
import outfitdata as D
import player as P
import storyhair as SH

FEATURE = 'charlooks'
LOOKS, K_OUTFITS, K_SAVED, K_KITS, K_KIT, K_STATE = P.LOOKS, P.K_OUTFITS, P.K_SAVED, P.K_KITS, P.K_KIT, P.K_KIT_STATE
BASE = '%08x' % P.KIT_BASE
WHO = ('lucia', 'jason')
GROUPS = ('face', 'hair', 'body')
OUTFIT_SLOTS = frozenset(int(x, 16) for x in D.OUTFIT_SLOTS)
GROUP = {'head': 'face', 'eyes': 'face', 'eyecaps': 'face', 'teeth': 'face', 'brows': 'face', 'lashes': 'face',
         'overlay': 'face', 'complexion': 'face', 'decal': 'face',
         'hair': 'hair', 'haircolour': 'hair',
         'hands': 'body', 'feet': 'body', 'build': 'body', 'shape': 'body', 'tattoo': 'body'}
HEAD_ROLES = ('head', 'eyes')
KIT = SH.KIT                                              # {"$0x65121749":{"$data":"0x<kit>"},"$0x3eaddcd7":{"$data":"0x<state>"}}
HEX = re.compile(r'^[0-9a-f]{8}$')
# The look the game gives each character, for 'own' (no copy kept): the role kits of the base look 3db5f65a that 21 of
# the 27 game-written saves of research_scratch/player-model/saves.txt hold (Lucia: the same 17 face and 4 body kits in
# all 21; Jason: the same 17 face and 2 body kits, hairstyle cce8414e and five colour kits in 21). Lucia's hairstyle in
# those saves is one she bought (a barber item), so hers is her default story ponytail c3705dc9 in the story colour
# b9691420 (storyhair.py), with the two strand colour kits all 21 hold.
OWN_LOOK = {
    'lucia': {'face': ['adb206b7', '9b098d4e', '144e6ee3', '9a20772d', '2e50b2e8', '5305781b', '9df06b83', '446b58a5',
                       '57a44e85', '6b138f66', '568c336a', '311dcee0', '20b0fcc8', '117d2b10', '09ee558b', '3556a951',
                       'c59b1098'],
              'hair': ['c3705dc9', 'b9691420', '776b20b8', '72c83830'],
              'body': ['07d27af3', '492eee75', 'c4a50ff5', '5ba5864b']},
    'jason': {'face': ['bf43d9dd', '90355d25', '1ffa54dc', '9bb292b4', '025f155a', '1f9f4954', '0a10293e', '404369b4',
                       '4763f298', '879757f2', '97cea2b6', '9b355f82', 'af03009b', 'af85056d', '55a08b23', '32fe9e34',
                       'b543c553'],
              'hair': ['cce8414e', '1aa4451f', '38c92bd2', 'bb795106', 'bdbfef4d', 'ca00e972'],
              'body': ['b9bab173', '25789079']}}
# Outfit pieces are written by the Outfit editor, which refuses a StateName the game writes for no garment of hers
# (bad_state); a piece in such a state (Vicki's shorts 3b8f741e, her nose piercing 9dbbfb97) is left out of the outfit
# the page adds, and the page says so.
OUTFIT_STATES = frozenset({BASE, '0ca9532a', '1e2f0834', '9ed83011', 'a03cdd16', 'cf0f312f', '7374b376', 'f8a80346'})
# Looks confirmed by working saves (CW, see "WHAT A WORKING SAVE HOLDS" above): the outfit she wears, the entry's two
# outfit pointers and its render cache, and what such a look keeps of her own.
WORN = 0x9d26590d                                          # the record the working saves wear (not a saved-outfit slot)
K_ACTIVE, K_LAST, K_CACHE = '$0x6a7e136d', '$0x8272bc03', '$0xcabbe057'
PARTS = GROUPS + ('outfit',)                               # 'outfit': the look's clothes in the worn record (CW looks)
CACHE_A, CACHE_B, CACHE_N = 12, 10, 23                     # the cache: 12 entries, 10 entries, 1 entry (every game save)
EMPTY_ENTRY = (b'{"$0x65121749":{"$data":"0x00000000"},"$0x080eec39":{"$data":"0x00000000"},"$0xebacf18c":[],'
               b'"$0xb53667be":{"$data":"0x00000000"},"$0x5ecf9331":{"$data":"0x00000000"},"$0xc4d75d79":255,'
               b'"$0xf4fb3dec":255,"$0xab5d2a85":255,"$0xa41d353b":15,"$0xe13ebaf8":{"$data":"0x00000000"},'
               b'"$0x12f85293":[],"$0x9a289423":[]}')
KEEP_ROLES = frozenset({'overlay', 'eyecaps', 'teeth', 'decal', 'tattoo'})   # her own kits of these roles stay (CW)
KEEP_KITS = frozenset({'c4a50ff5', '776b20b8', '72c83830'})  # her upper-body skin and her two strand colours stay (CW)
CW_CACHE = {k: v.encode() for d in CW.LOOKS.values() for k, v in d['cache'].items()}
CW_LOOK = {k for d in CW.LOOKS.values() for g in GROUPS for k, _ in d[g]}
CW_OUTFIT = {k for d in CW.LOOKS.values() for k, _ in d['outfit']}
CW_NOTE = 'Matches a save confirmed working on PS5 and Xbox.'
# 1.58.0 (npcall): the game's other people on the players' bodies, generated from the game's ped data for every ped
# model of a PS5 mod menu's ped list (tools/gen_charlooksnpc.py, engine/charlooksnpc.py; the hand-made looks of
# charlooksdata stay as they are and come first). Never tried on a console: 'gen' tells the page so. A 'people' look is
# one face of a model of many people (the game's ambient peds), face and hair only: the player's own body stays.
ROLES = {**{k: r for r, ks in NPC.ROLES.items() for k in ks.split()}, **C.ROLES}
# 1.58.0 (playaswrite): every look is written the way the working saves hold one (see "EVERY LOOK THE WORKING SAVES'
# WAY" above): the drawn pieces of the other character, in this order, also go into the outfit the character wears,
# each with the render-cache entry built from the game's data for it (charlookscache.py, tools/gen_charlookscache.py).
WORN_ROLES = ('head', 'eyes', 'hands', 'feet', 'lashes', 'hair', 'eyecaps', 'teeth', 'overlay', 'decal', 'tattoo')
ZONE_ROLES = ('head', 'eyes', 'hair', 'hands', 'feet', 'lashes', 'eyecaps', 'teeth')   # cache entries 12-21 first
GEN_CACHE = {k: v.encode() for k, v in CC.entries().items()}
ALL_CACHE = {**GEN_CACHE, **CW_CACHE}                     # a working save's own bytes win over the built ones


def _unpack(s):
    return [[x[:8], x[9:] if len(x) > 8 else BASE] for x in s.split()]


def _npc():
    for pid, model, who, kind, name, n, face, hair, body, outfit in NPC.LOOKS:
        yield {'id': pid, 'model': model, 'who': who, 'fit': 'fr1' if who == 'lucia' else 'mr1', 'name': name, 'about': '',
               'src': 'gen', 'gen': True, 'kind': kind, 'outfits': n, 'face': _unpack(face), 'hair': _unpack(hair),
               'body': _unpack(body), 'outfit': _unpack(outfit)}


def worn_candidates(p):
    """The pieces of a look (not a working save's, not a story disguise) that go into the outfit she wears when they
    have a render-cache entry: the other character's kits of WORN_ROLES, in that order. A kit of the player's own (eye
    caps, teeth, Lucia's lashes put in for a character without) stays in the look only, as hers do in every
    game-written save. (tools/gen_charlookscache.py builds the entries of these.)"""
    if p.get('confirmed') or p['id'] == 'own' or p.get('src') == 'story':
        return []
    own = C.OWN[p['who']]
    kits = [(k, s) for g in GROUPS for k, s in p.get(g) or [] if k not in own and ROLES.get(k) in WORN_ROLES]
    return [list(x) for x in sorted(kits, key=lambda x: WORN_ROLES.index(ROLES[x[0]]))]


def face_only(p):
    """A story character whose skin in the game's data is the player's own (no hands and feet of its own: Andrea and 8
    generated looks on Lucia): like a 'people' look, only the head, face and hair change (1.58.0; players' reports say
    a swap without a body of its own gives just the head)."""
    if p.get('kind') == 'people':
        return False
    own = C.OWN[p['who']]
    return not any(ROLES.get(k) in ('hands', 'feet') and k not in own for k, _ in p.get('body') or [])


def worn_of(p):
    """worn_candidates() that have a render-cache entry (charlookscache.SKIPPED: the rest stay in the look only)."""
    return [x for x in worn_candidates(p) if x[0] in ALL_CACHE]


def _presets():
    out = {}
    for p in C.PRESETS:
        w = CW.LOOKS.get(p['id']) if p['who'] == 'lucia' else None
        if w:                                              # the look of the working save, not the community file's pick
            p = {**p, 'src': 'save', 'confirmed': True, 'note': CW_NOTE,
                 **{g: [list(x) for x in w[g]] for g in GROUPS + ('worn', 'outfit')}, 'looked': list(w.get('looked', []))}
        elif p['src'] != 'story':                          # the story disguises are her own pieces: look records only
            p = {**p, 'worn': worn_of(p), 'faceOnly': face_only(p)}
        out[(p['who'], p['id'])] = p
    for p in _npc():                                       # generated looks: never over a hand-made one
        p['worn'], p['faceOnly'] = worn_of(p), face_only(p)
        out.setdefault((p['who'], p['id']), p)
    for who in WHO:
        out[(who, 'own')] = {'id': 'own', 'who': who, 'name': P.NAME[who], 'model': ('player_story000_00' if who == 'lucia'
                                                                                     else 'player_story000_01'),
                             'src': 'own', **{g: [[k, BASE] for k in OWN_LOOK[who][g]] for g in GROUPS}, 'outfit': []}
    return out


PRESETS = _presets()
_PRESET_KITS = {}                                          # kit -> group, for every preset's look kits
for _p in PRESETS.values():
    for _g in GROUPS:
        for _k, _s in _p[_g]:
            _PRESET_KITS.setdefault(_k, _g)
# every kit a look puts into the worn record that isn't the character's own: what a restore without the kept copy
# takes back out of it, and what tells the page the worn record isn't her own any more
WORN_KITS = CW_LOOK | {k for p in PRESETS.values() if not p.get('confirmed') for k, _ in p.get('worn') or []}
_ZRANK, _ARANK = {}, {}                                   # a CW kit's place in the cache: zone 12-21 or past 22
for _d in CW.LOOKS.values():
    for _i, _k in enumerate(_d['zone']):
        _ZRANK.setdefault(_k, _i)
    for _i, _k in enumerate(_d['after']):
        _ARANK.setdefault(_k, _i)
_HAIR = (SH.STORY_STYLE_IDS | hairdata.STYLES | hairdata.COLOURS | {SH.STORY_COLOUR}
         | {int(x, 16) for x in BD.ALL_STYLES} | {int(x, 16) for x in BD.ALL_COLOURS})
_FACE = BB.BROW_IDS | BB.LASH_IDS
_BEARD = BB.BEARD_KITS | set(BB.BC_ITEMS) | set(BB.BC_SUBS) | {int(x, 16) for x in BD.ALL_BEARD_COLOURS}


def group_of(who, kit):
    """The group a kit of this character's look records is in ('face', 'hair', 'body'), or None (kept as it is)."""
    r = C.OWN[who].get(kit) or ROLES.get(kit)
    if r:
        return GROUP[r]
    if kit in _PRESET_KITS:
        return _PRESET_KITS[kit]
    h = int(kit, 16)
    if who == 'jason' and h in _BEARD:            # a beard colour's kits go with his beard (some are hair colours too)
        return 'face'
    e = items.ITEMS.get(h)
    if e and e['k'] == 'hair':
        return 'face' if who == 'jason' and int(e['s'], 16) in (BB.SLOT['beard'], BB.SLOT['beardColour']) else 'hair'
    if h in _HAIR:
        return 'hair'
    if h in _FACE or (who == 'jason' and h in _BEARD):
        return 'face'
    return None


GROOMING = {'jason': ('brows', 'overlay'), 'lucia': ('brows', 'lashes')}   # his 'brows' kits are his beards too


def grooming(who, kit):
    """The player's own facial hair or grooming kit's role ('brows', 'lashes', 'overlay'), or None (module docstring,
    THE PLAYER'S OWN FACIAL HAIR): Jason's own brows, beards, stubble and skin overlays and the barber's beards and
    beard colours; Lucia's own and the barber's brows and lashes."""
    r = C.OWN[who].get(kit)
    if r in GROOMING[who]:
        return r
    if who == 'jason':
        return 'brows' if HEX.match(kit or '') and int(kit, 16) in _BEARD else None
    k = _bkind(who, kit)
    return k if k in ('brows', 'lashes') else None


def own_grooming_out(who, kits, p):
    """The worn record's kits less the player's own facial hair a face look replaces (GROOMING): every one of Jason's,
    Lucia's brows or lashes only when the look brings its own."""
    brings = {ROLES.get(k) for k, _ in p.get('face') or [] if k not in C.OWN[who]}
    return [(k, s) for k, s in kits if not (grooming(who, k) and (who == 'jason' or grooming(who, k) in brings))]


def look_group(who, kit, preset):
    """group_of, but a look confirmed by a working save (CW) keeps her own skin overlays, eye caps, teeth, make-up,
    tattoos, upper-body skin and strand colours, as the working saves do."""
    if preset.get('confirmed') and (kit in KEEP_KITS or C.OWN[who].get(kit) in KEEP_ROLES):
        return None
    return group_of(who, kit)


def is_head(who, kit):
    return (C.OWN[who].get(kit) or ROLES.get(kit)) in HEAD_ROLES


def _entry(t, who):
    try:
        s, _ = fl.walk(t, fl.CODE, fl.key(LOOKS), K_OUTFITS)
        mine = []
        for a, _ in fl.elements(t, s):
            if t[a] != ord('{'):
                continue
            m = {k: (vs, ve) for k, vs, ve in fl.members(t, a)}
            if '$key' in m and t[slice(*m['$key'])] == b'"0x%08x"' % P.OUTFIT_KEY[who]:
                mine.append(m)
    except (fl.FeatureError, KeyError, IndexError, ValueError) as e:
        raise fl.FeatureError('looks_layout', 'entry') from e
    if len(mine) != 1:
        raise fl.FeatureError('looks_layout', 'entry_missing' if not mine else 'entry_twice')
    m = mine[0]
    if K_SAVED not in m or t[m[K_SAVED][0]] != ord('['):
        raise fl.FeatureError('looks_layout', 'records')
    return m


def records(t, who):
    """[(slot, (start, end) of its kits list, [(kit, state)] or None when a kit isn't in the game's form)] of every
    record of `who` that holds a head, saved-outfit slots left out."""
    m = _entry(t, who)
    out = []
    for ra, _ in fl.elements(t, m[K_SAVED][0]):
        if t[ra] != ord('{'):
            continue
        rm = {k: (vs, ve) for k, vs, ve in fl.members(t, ra)}
        key = re.fullmatch(rb'"0x([0-9a-f]{8})"', t[slice(*rm.get('$key', (0, 0)))])
        if not key or K_KITS not in rm or t[rm[K_KITS][0]] != ord('['):
            continue
        slot = int(key.group(1), 16)
        if slot in OUTFIT_SLOTS or slot == WORN:                 # the worn record: worn_for() (extras)
            continue
        kits, odd = [], False
        for ka, kz in fl.elements(t, rm[K_KITS][0]):
            k = KIT.fullmatch(t[ka:kz])
            if k:
                kits.append((k.group(1).decode(), k.group(2).decode()))
            else:
                odd = True
                hx = re.search(rb'"0x([0-9a-f]{8})"', t[ka:kz])      # a head written another way still counts
                kits.append((hx.group(1).decode() if hx else '', None))
        if any(is_head(who, k) for k, _ in kits):
            out.append((slot, rm[K_KITS], None if odd else kits))
    return out


def kept(who, kits):
    return [(k, s) for k, s in kits if group_of(who, k) is None]


def reskin(who, kits, preset, parts):
    """The record's kits with the preset's groups in `parts` put in (module docstring). A hairstyle or hair colour the
    preset puts in replaces the record's own (1.58.0, barber.DOUBLED): every look ends with at most the one, whatever
    group a preset lists it in, so the Barber never finds two in a look written here."""
    out, done, put = [], set(), set()
    for k, s in kits:
        g = look_group(who, k, preset)
        if g in parts:
            if g not in done:
                done.add(g)
                put.update(range(len(out), len(out) + len(preset[g])))
                out += [(x, y) for x, y in preset[g]]
            continue
        out.append((k, s))
    brought = {kind for kind in BB.DOUBLED if any(_bkind(who, out[i][0]) == kind for i in put)}
    if brought:                                    # (a kit no group holds is never taken out: a restore keeps it)
        out = [x for i, x in enumerate(out) if i in put or _bkind(who, x[0]) not in brought or group_of(who, x[0]) is None]
    return out


def _bkind(who, kit):
    """What a kit is to the Barber ('style', 'colour', ...), or None."""
    return BB._kind(who, int(kit, 16)) if HEX.match(kit or '') else None


def now(who, recs):
    """Which look the records hold: a preset id, 'own' (no preset kit and her own head), 'mixed', or None."""
    heads = {k for _, _, kits in recs if kits for k, _ in kits if is_head(who, k)}
    if not heads:
        return None
    found = set()
    for (w, pid), p in PRESETS.items():
        if w == who and any(k in heads for k, _ in p['face'] if (C.OWN[who].get(k) or ROLES.get(k)) == 'head'):
            found.add(pid)
    if len(found) == 1:
        return found.pop()
    return 'mixed' if found else None


def _text(kits):
    return b'[' + b','.join(b'{"$0x65121749":{"$data":"0x%s"},"$0x3eaddcd7":{"$data":"0x%s"}}' % (k.encode(), s.encode())
                            for k, s in kits) + b']'


def _choice(who, c):
    if not isinstance(c, dict) or set(c) - {'preset', 'parts', 'restore'} or (('preset' in c) == ('restore' in c)):
        raise fl.FeatureError('bad_request', who)
    if 'restore' in c:
        r = c['restore']
        if not isinstance(r, dict) or set(r) - {'records', 'size', 'worn'} or not isinstance(r.get('records'), dict) or not r['records']:
            raise fl.FeatureError('bad_request', who)
        ptr = None
        if r.get('worn') is not None:
            w = r['worn']
            if not isinstance(w, dict) or set(w) - {'active', 'last'} or not all(isinstance(v, str) and HEX.match(v) for v in w.values()):
                raise fl.FeatureError('bad_request', who)
            ptr = {{'active': K_ACTIVE, 'last': K_LAST}[k]: v for k, v in w.items()}
        size = r.get('size')
        if size is not None and (not isinstance(size, int) or isinstance(size, bool) or not 0 < size < 1 << 31):
            raise fl.FeatureError('bad_request', who)
        recs = {}
        for slot, kits in r['records'].items():
            if not isinstance(slot, str) or not HEX.match(slot) or not isinstance(kits, list):
                raise fl.FeatureError('bad_request', who)
            if not all(isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) and HEX.match(y) for y in x) for x in kits):
                raise fl.FeatureError('bad_request', who)
            recs[int(slot, 16)] = [tuple(x) for x in kits]
        return ('restore', recs, size, ptr)
    pid = c['preset']
    p = PRESETS.get((who, pid)) if isinstance(pid, str) else None
    parts = c.get('parts', list(PARTS if p and p.get('confirmed') else GROUPS))
    if not isinstance(pid, str) or not isinstance(parts, list) or not parts or set(parts) - set(PARTS):
        raise fl.FeatureError('bad_request', who)
    if (who, pid) not in PRESETS:
        other = next((w for w in WHO if (w, pid) in PRESETS), None)
        raise fl.FeatureError('not_offered', other)
    p = PRESETS[(who, pid)]
    parts = [g for g in PARTS if g in parts and p.get(g) and (g != 'outfit' or p.get('confirmed'))]
    if not parts:                     # a story face has no body: her own stays; the outfit part is a confirmed look's only
        raise fl.FeatureError('bad_request', who)
    return ('preset', (p, parts), None)


def _kitid(e):
    m = re.match(rb'\{"\$0x65121749":\{"\$data":"0x([0-9a-f]{8})"\}', e)
    if not m:
        raise fl.FeatureError('looks_layout', 'cache')
    return m.group(1).decode()


def worn_state(t, who):
    """The worn record and the cache of the character's entry: {'kits': (span, [(kit, state)]) or None, 'cache': (span,
    [entry bytes]) or None, 'ptr': {key: (span, slot)}}."""
    m = _entry(t, who)
    out = {'kits': None, 'cache': None, 'ptr': {}}
    for ra, _ in fl.elements(t, m[K_SAVED][0]):
        if t[ra] != ord('{'):
            continue
        rm = {k: (vs, ve) for k, vs, ve in fl.members(t, ra)}
        if t[slice(*rm.get('$key', (0, 0)))] != b'"0x%08x"' % WORN or K_KITS not in rm or t[rm[K_KITS][0]] != ord('['):
            continue
        kits = []
        for ka, kz in fl.elements(t, rm[K_KITS][0]):
            k = KIT.fullmatch(t[ka:kz])
            if not k:
                kits = None
                break
            kits.append((k.group(1).decode(), k.group(2).decode()))
        out['kits'] = (rm[K_KITS], kits)
    if K_CACHE in m and t[m[K_CACHE][0]] == ord('['):
        out['cache'] = (m[K_CACHE], [bytes(t[x:y]) for x, y in fl.elements(t, m[K_CACHE][0])])
    for k in (K_ACTIVE, K_LAST):
        if k in m:
            v = re.fullmatch(rb'\{"\$data":"0x([0-9a-f]{8})"\}', t[slice(*m[k])])
            if v:
                out['ptr'][k] = (m[k], v.group(1).decode())
    return out


def cache_for(entries, worn):
    """The cache with the entries of the worn record's look kits in it (CW: a working save's bytes; the rest built
    from the game's data, charlookscache.py), as the working saves hold them: the second zone (entries 12-21) takes them
    first (a CW look's in its working save's order; any other look's head, eyes, hair, hands, feet, lashes, eye caps
    and teeth), then the entries that were in that zone before; what doesn't fit follows entry 22, with the body
    decals, skin overlays, make-up and tattoos last. A worn record without such kits gives the cache the game wrote."""
    if len(entries) < CACHE_N:
        raise fl.FeatureError('looks_layout', 'cache')
    ours = [k for k in dict.fromkeys(k for k, _ in worn) if k in ALL_CACHE]
    # the places of the working save these kits come from (looks share kits: Valentina wears Mandy's hands and lashes)
    d = max(CW.LOOKS.values(), key=lambda d: len(set(d['zone'] + d['after']) & set(ours)), default=None)
    if d and set(ours) <= set(CW_CACHE):                  # a working save's look: as before (1.57.0)
        zr = {k: i for i, k in enumerate(d['zone'])}
        ar = {k: i for i, k in enumerate(d['after'])}
        inzone = lambda k: k in zr if k in zr or k in ar else k in _ZRANK  # noqa: E731
        zone = sorted((k for k in ours if inzone(k)), key=lambda k: (zr.get(k, 99), _ZRANK.get(k, 99)))
        after = sorted((k for k in ours if not inzone(k)), key=lambda k: (ar.get(k, 99), _ARANK.get(k, 99)))
    else:                                                  # any other look: by the role of each piece
        rank = lambda k: WORN_ROLES.index(ROLES[k]) if ROLES.get(k) in WORN_ROLES else 99  # noqa: E731
        zone = sorted((k for k in ours if ROLES.get(k) in ZONE_ROLES), key=lambda k: ZONE_ROLES.index(ROLES[k]))
        after = sorted((k for k in ours if ROLES.get(k) not in ZONE_ROLES), key=rank)
    rest = entries[CACHE_A:CACHE_A + CACHE_B] + entries[CACHE_A + CACHE_B + 1:]
    user = [e for e in rest if _kitid(e) != '00000000' and _kitid(e) not in ALL_CACHE]
    seq = [ALL_CACHE[k] for k in zone] + user + [ALL_CACHE[k] for k in after]
    zb = seq[:CACHE_B] + [EMPTY_ENTRY] * max(0, CACHE_B - len(seq))
    return entries[:CACHE_A] + zb + [entries[CACHE_A + CACHE_B]] + seq[CACHE_B:]


def worn_for(who, kits, choice):
    """The worn record's new kits for a choice (module docstring), or None when it doesn't change."""
    kind, arg, _size = choice[:3]
    if kind == 'restore':
        if WORN in arg:
            return list(arg[WORN])
        return [(k, s) for k, s in kits if k not in WORN_KITS]
    p, parts = arg
    groups = [g for g in parts if g in GROUPS]
    if not p.get('confirmed'):
        mine = {k: g for g in GROUPS for k, _ in p[g]}
        worn = [tuple(x) for x in p.get('worn') or [] if mine.get(x[0]) in groups]
        if any(is_head(who, k) and k not in WORN_KITS for k, _ in kits):
            # her own face worn there (6 of the 137 game-written saves on hand): as a look record, with the drawn pieces
            # moved to the end in the worn order, so that the same edit again (the path below) changes nothing
            # (1.58.0, looksfix: playaswrite left them in place and the read-back refused it, verify_failed)
            ks = {k for k, _ in worn}
            return [x for x in reskin(who, kits, p, groups) if x[0] not in ks] + worn
        # another look's pieces of these groups come out (its drawn pieces, and what a look record held of it there);
        # this look's own pieces held that way stay where they are, its drawn pieces go to the end in the worn order
        ks = {k for k, _ in worn}
        new = [(k, s) for k, s in kits if not ((k in WORN_KITS or (k in _PRESET_KITS and k not in C.OWN[who]))
                                              and _PRESET_KITS.get(k) in groups and (k in ks or k not in mine))]
        if 'face' in groups and p['id'] != 'own':   # the player's own facial hair goes with the face (GitHub #312)
            new = own_grooming_out(who, new, p)
        have = {k for k, _ in new}
        return new + [x for x in worn if x[0] not in have]
    drop = {k for k, _ in kits if look_group(who, k, p) in groups}
    if 'outfit' in parts:
        drop |= {k for k, _ in kits if look_group(who, k, p) is None}    # her clothes there: the look's outfit instead
    new = [(k, s) for k, s in kits if k not in drop]
    have = {k for k, _ in new}
    out = set(k for k, _ in p['outfit'])
    new += [tuple(x) for x in p['worn'] if x[0] not in have
            and (('outfit' in parts) if x[0] in out else _PRESET_KITS.get(x[0]) in groups)]
    return new


# Why a look's render-cache entries were left out (extras 'cacheSkipped'), as the job's log says it (1.58.0, looksfix)
CACHE_SKIP = {
    'missing': "the character's entry has no render cache",
    'short': "the render cache has fewer entries than the 23 every game-written save on hand has",
    'entry': 'an entry of the render cache is written in a way the game writes none on hand',
    'layout': "the render cache is laid out differently from every game-written save on hand, so taking the look off "
              "again couldn't give it back byte for byte"}


def extras(t, who, choice):
    """[(start, end, new bytes)] for the worn record, the cache and the two outfit pointers, and what they become."""
    kind, arg, _size = choice[:3]
    st = worn_state(t, who)
    out, info = [], {}
    if st['kits'] is None:
        if kind == 'preset' and (arg[0].get('confirmed') or arg[0].get('worn')):     # the worn record is part of it
            raise fl.FeatureError('looks_layout', '%08x' % WORN)
        return out, info
    span, kits = st['kits']
    if kits is None:
        raise fl.FeatureError('looks_layout', '%08x' % WORN)
    new = worn_for(who, kits, choice)
    if new != kits:
        out.append((span[0], span[1], _text(new)))
        info['worn'] = new
    looked = []                         # a working save's look kits it has a cache entry for but doesn't wear (1.58.0)
    if kind == 'preset' and arg[0].get('confirmed'):
        mine = {k: g for g in GROUPS for k, _ in arg[0][g]}
        looked = [(k, BASE) for k in arg[0].get('looked') or [] if mine.get(k) in arg[1]]
    # 1.58.0 (looksfix): a render cache this can't change safely never fails the save (1.57.0 refused the whole edit,
    # looks_layout 'cache': scooter50kubov, PS5, Mandy and Valentina, on a fresh download too). The look, the worn
    # record and the pointers are written, the cache is left exactly as the game wrote it, and why goes into the log
    # ('cacheSkipped', the job's Show details): CACHE_SKIP.
    if st['cache'] is not None:
        cspan, entries = st['cache']
        try:
            ours = [_kitid(e) for e in entries]
        except fl.FeatureError:
            ours = None
        if ours is None:
            if any(k in ALL_CACHE for k, _ in new):
                info['cacheSkipped'] = 'entry'
        elif any(k in ALL_CACHE for k, _ in new) or any(k in ALL_CACHE for k in ours):
            why = None
            if len(entries) < CACHE_N:
                why = 'short'
            else:
                got = cache_for(entries, new + looked)
                if not any(k in ALL_CACHE for k in ours):                # first write: the way back must be exact
                    if cache_for(got, [x for x in new if x[0] not in ALL_CACHE]) != entries:
                        why = 'layout'
            if why:
                if any(k in ALL_CACHE for k, _ in new):
                    info['cacheSkipped'] = why
            elif got != entries:
                out.append((cspan[0], cspan[1], b'[' + b','.join(got) + b']'))
                info['cache'] = got
    elif any(k in ALL_CACHE for k, _ in new):
        info['cacheSkipped'] = 'missing'
    want = None
    if kind == 'preset' and (arg[0].get('confirmed') or any(k in ALL_CACHE for k, _ in new)):
        want = {K_ACTIVE: '%08x' % WORN, K_LAST: '%08x' % WORN}      # she wears the record the look's pieces are in
    elif kind == 'restore' and len(choice) > 3 and choice[3]:
        want = choice[3]
    for k, v in (want or {}).items():
        if k in st['ptr'] and st['ptr'][k][1] != v:
            sp = st['ptr'][k][0]
            out.append((sp[0], sp[1], b'{"$data":"0x%s"}' % v.encode()))
            info.setdefault('ptr', {})[k] = v
    return out, info


def plan(t, who, choice):
    """[(slot, (start, end), old kits, new kits)] of the records that change."""
    kind, arg, _size = choice[:3]
    recs = records(t, who)
    if kind == 'restore':
        by = {s: (span, kits) for s, span, kits in recs}
        out = []
        for slot, back in arg.items():
            if slot == WORN and slot not in by:
                continue                                         # the worn record: extras() puts it back
            if slot not in by:
                raise fl.FeatureError('restore_mismatch', '%08x' % slot)
            span, kits = by[slot]
            if kits is None:
                raise fl.FeatureError('looks_layout', '%08x' % slot)
            if kept(who, kits) != kept(who, back):
                raise fl.FeatureError('restore_mismatch', '%08x' % slot)
            if not any(is_head(who, k) for k, _ in back):
                raise fl.FeatureError('restore_mismatch', '%08x' % slot)
            if back != kits:
                out.append((slot, span, kits, list(back)))
        return out
    if not recs:
        raise fl.FeatureError('no_look')
    preset, parts = arg
    parts = [g for g in parts if g in GROUPS]
    out = []
    for slot, span, kits in recs:
        if kits is None:
            raise fl.FeatureError('looks_layout', '%08x' % slot)
        new = reskin(who, kits, preset, parts)
        if new != kits:
            out.append((slot, span, kits, new))
    return out


def _short(p):
    """read()'s entry for a generated look (1.58.0), short (a thousand of them): its outfit's kits as one string ('item'
    or 'item.state', space-separated: the page expands it), the outfit pieces left out as a count."""
    kits = [k for k in p['outfit'] if k[1] in OUTFIT_STATES]
    return {'id': p['id'], 'name': p['name'], 'model': p['model'], 'src': 'gen', 'gen': True, 'kind': p['kind'],
            'faceOnly': bool(p.get('faceOnly')),
            'kits': {g: len(p[g]) for g in GROUPS}, 'parts': [g for g in GROUPS if p.get(g)],
            'outfit': {'kits': ' '.join(k if s == BASE else '%s.%s' % (k, s) for k, s in kits), 'label': 'cbe62f7c',
                       'flag': 0, 'allowUnwritten': True} if kits else None,
            'left': sum(1 for k in p['outfit'] if k[1] not in OUTFIT_STATES)}


_GEN = None


def generated():
    """{who: [read()'s entry of each generated look]}: the same for every save (GET /api/charlooks/presets)."""
    global _GEN
    if _GEN is None:
        _GEN = {w: [_short(p) for (x, _), p in PRESETS.items() if x == w and p.get('gen')] for w in WHO}
    return _GEN


def read(b, lazy=False):
    """{'presets': {who: [{'id', 'name', 'about', 'model', 'src', 'outfits', 'kits': {group: n}, 'outfit': {'kits',
    'label', 'flag', 'allowUnwritten'} | None, 'left': [[kit, state]] (outfit pieces left out), 'gen': generated (1.58.0),
    'kind': 'cast' | 'people'}]}, 'characters': {who:
    {'problem', 'detail', 'records': [slot], 'now': preset id | 'own' | 'mixed' | None, 'own': {slot: [[kit, state]]}
    (the records as they are, when 'own': the copy the page keeps for a restore)}}}
    A generated look ('gen') is shorter (_short()). lazy (GET /api/items): the generated looks are left out and 'more':
    {who: how many} says to ask generated() for them (they are the same for every save)."""
    out = {'presets': {w: [] for w in WHO}, 'characters': {}}
    if lazy:                              # the generated looks come from generated() (GET /api/charlooks/presets), once
        out['more'] = {w: len(g) for w, g in generated().items()}
    for (who, pid), p in PRESETS.items():
        if p.get('gen'):
            if not lazy:
                out['presets'][who].append(_short(p))
            continue
        kits = [k for k in p['outfit'] if k[1] in OUTFIT_STATES]
        out['presets'][who].append({'id': pid, 'name': p['name'], 'about': p.get('about', ''), 'model': p['model'],
                                    'src': p['src'], 'outfits': p.get('outfits', 0),
                                    'kits': {g: len(p[g]) for g in GROUPS},
                                    'outfit': {'kits': kits, 'label': 'cbe62f7c', 'flag': 0, 'allowUnwritten': True} if kits else None,
                                    'left': [k for k in p['outfit'] if k[1] not in OUTFIT_STATES],
                                    'confirmed': bool(p.get('confirmed')), 'note': p.get('note'),
                                    'parts': [g for g in PARTS if p.get(g)],
                                    'gen': bool(p.get('gen')), 'kind': p.get('kind') or 'cast',
                                    'faceOnly': bool(p.get('faceOnly'))})
    try:
        t = fl.Save(b).text(LOOKS)
    except Exception:
        t = None
    for who in WHO:
        c = {'problem': None, 'detail': None, 'records': [], 'now': None, 'own': None}
        try:
            if t is None:
                raise fl.FeatureError('looks_layout', 'section')
            recs = records(t, who)
            c['records'] = ['%08x' % s for s, _, _ in recs]
            odd = next(('%08x' % s for s, _, k in recs if k is None), None)
            if odd:
                c['problem'], c['detail'] = 'looks_layout', odd
            elif not recs:
                c['problem'] = 'no_look'
            else:
                c['now'] = now(who, recs) or ('own' if not any(_PRESET_KITS.get(k) and k not in C.OWN[who]
                                                               for _, _, kits in recs for k, _ in kits) else 'mixed')
                if c['now'] == 'own':
                    c['own'] = {'records': {'%08x' % s: [list(x) for x in kits] for s, _, kits in recs}, 'size': len(b)}
                    st = worn_state(t, who)                  # the worn record and the outfit pointers (CW looks change them)
                    if st['kits'] and st['kits'][1] is not None and not any(k in WORN_KITS for k, _ in st['kits'][1]):
                        c['own']['records']['%08x' % WORN] = [list(x) for x in st['kits'][1]]
                    if len(st['ptr']) == 2:
                        c['own']['worn'] = {'active': st['ptr'][K_ACTIVE][1], 'last': st['ptr'][K_LAST][1]}
        except fl.FeatureError as e:
            c['problem'], c['detail'] = str(e), getattr(e, 'detail', None)
        out['characters'][who] = c
    return out


def apply(b, choice):
    """-> (bytes, log). See the module docstring."""
    if not isinstance(choice, dict) or set(choice) - {'experimental', 'lucia', 'jason'}:
        raise fl.FeatureError('bad_request')
    if choice.get('experimental') is not True:
        raise fl.FeatureError('experimental_off')
    s = fl.Save(b)
    try:
        t = s.text(LOOKS)
    except Exception as e:
        raise fl.FeatureError('looks_layout', 'section') from e
    t2, log, size = t, [], None
    for who in WHO:
        if who not in choice:
            continue
        ch = _choice(who, choice[who])
        found = plan(t2, who, ch)
        more, info = extras(t2, who, ch)
        if not found and not more:
            continue
        cuts = [(x, y, _text(new)) for _slot, (x, y), _old, new in found] + more
        for x, y, new in sorted(cuts, key=lambda c: -c[0]):
            t2 = t2[:x] + new + t2[y:]
        # the read-back: the section parses to the old one with exactly these kit lists (and the worn record, the cache
        # and the outfit pointers as planned), and the same edit again changes nothing
        try:
            exp, got = json.loads(t), json.loads(t2)          # t: the section before this character's change
        except ValueError as e:
            raise fl.FeatureError('verify_failed') from e
        want = {sl: new for sl, _, _, new in found}
        if 'worn' in info:
            want[WORN] = info['worn']
        e = next(x for x in exp[fl.CODE][fl.key(LOOKS)][K_OUTFITS] if x.get('$key') == '0x%08x' % P.OUTFIT_KEY[who])
        for r in e[K_SAVED]:
            if isinstance(r, dict) and r.get('$key') and int(r['$key'], 16) in want:
                r[K_KITS] = [{K_KIT: {'$data': '0x' + k}, K_STATE: {'$data': '0x' + st}} for k, st in want[int(r['$key'], 16)]]
        if 'cache' in info:
            e[K_CACHE] = [json.loads(x) for x in info['cache']]
        for k, v in info.get('ptr', {}).items():
            e[k] = {'$data': '0x' + v}
        if exp != got or plan(t2, who, ch) or extras(t2, who, ch)[0]:
            raise fl.FeatureError('verify_failed')
        t = t2
        kind, arg, sz = ch[:3]
        size = sz or size
        if kind == 'restore':
            label, what = 'Own look put back (%s)' % P.NAME[who], 'restore'
        else:
            label, what = '%s look (%s)' % (arg[0]['name'], P.NAME[who]), arg[0]['id']
        log.append({'what': FEATURE, 'feature': FEATURE, 'character': who, 'label': label, 'look': what,
                    'parts': [] if kind == 'restore' else arg[1], 'records': sorted('%08x' % sl for sl, _, _, _ in found),
                    'from': sum(len(o) for _, _, o, _ in found), 'to': sum(len(n) for _, _, _, n in found),
                    'worn': 'worn' in info, 'cache': 'cache' in info, 'pointers': sorted(info.get('ptr', {})),
                    'confirmed': bool(kind == 'preset' and arg[0].get('confirmed')), 'experimental': True})
        if info.get('cacheSkipped'):                  # the cache left as the game wrote it: the reason, for Show details
            log[-1]['cacheSkipped'] = info['cacheSkipped']
            log[-1]['note'] = ('%s: the look was written without its render-cache entries, because %s. The game may not '
                               'draw it until it adds them itself.' % (label, CACHE_SKIP[info['cacheSkipped']]))
    if not log:
        return b, []
    s.set_text(LOOKS, t2)
    out = s.build()
    if size:                                       # a restore: the file as long as the one the copy was kept from (the
        bare = money.repad(out)                    # build never makes it shorter than this one; only zero padding moves)
        if len(bare) <= size:
            out = bare + b'\0' * (size - len(bare))
        else:                                      # a file with less padding than the game's usual (one save on hand
            ents, _, _, _, tail = money._load(out)  # has a single zero): the copy's length, if the content fits in it
            end = ents[-1][3] + ents[-1][4] + len(tail)
            if end < size and not out[end:].strip(b'\0'):
                out = out[:end] + b'\0' * (size - end)
    s2, s0 = fl.Save(out), fl.Save(b)
    if len(s0.secs) != len(s2.secs) or any(x != y for i, (x, y) in enumerate(zip(s0.secs, s2.secs)) if i != s0.index(LOOKS)):
        raise fl.FeatureError('verify_failed')
    if fl.Save(out).text(LOOKS) != t2:
        raise fl.FeatureError('verify_failed')
    return out, log
