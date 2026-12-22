# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Copy bundled saved outfits into Lucia's and Jason's outfit slots, and clear or replace an outfit slot (Save Garage
feature module, the Wardrobe and gear section's Saved outfits part).

WHERE THEY ARE (PlayerAppearance section 9653b39d)
  CodeSaveBlock / $0x9653b39d / PlayerSavedOutfits $0x32fe6867: two entries, Jason ($key 0x072b3ff4) then Lucia
  (0xd058819f), each with the same 11 keys in every save. An entry's SavedOutfits $0x05d6ce7c holds 31 records, one per
  slot, with the same 31 slot keys in the same order in every save (outfitdata.SLOTS). A record, as compact JSON:
    {"$key":"0x<slot>","$0xfb5bb20d":[<kit>,...],"$0x890aca98":[],"$0xce95106e":{"$data":"0x<label>"},"$0xd690d968":0}
    <kit> = {"$0x65121749":{"$data":"0x<garment>"},"$0x3eaddcd7":{"$data":"0x<state>"}}
  IncludedKits: each garment's KitName (its item hash, as the inventory's ItemIds) and StateName (how it is worn, BASE
  for most); KitPedDefinitions, empty in every save; WardrobeName, the hash of one of the game's text labels (an outfit
  a player saves in the game is named "Outfit"), or 0; and a flag whose meaning is unknown: a small number, 0 mostly.
  The owner's 23 game-written saves hold only 0, the bundled outfits 0 and 1 (Lucia's second "Nudist", so perhaps the
  number the game shows after a name used twice); marczukmichal reports 1, 2 and 3 on three of Lucia's player-saved
  "Outfit"s in saves his game wrote (issue #104).
  11 of the 31 slots hold saved outfits (outfitdata.OUTFIT_SLOTS): each holds either the empty record (no kits,
  WardrobeName 0, flag 0) or a named outfit. A named outfit may have no garments, so that is accepted (and counts as
  in use, never overwritten): marczukmichal reads one from a save his game wrote after he saved an outfit undressed
  (label 0xcbe62f7c, issue #104), and two of the owner's game-written saves have one too (Lucia's slot ca6379ea, label
  0x3b325f58, in research_scratch/leonida saves-0002 and saves-2326, where the game emptied the record itself after a
  load; main refused both saves with outfits_layout before). The other 20 are the game's own (the outfit being worn, story
  outfits, sets of dozens of garments) and are never named; they are never touched.

LEFTOVERS: A NAME WITH NO GARMENTS (1.50.0)
  The game empties a saved outfit on its own: at a load it drops every garment of a record it rejects (one of the other
  character's, an unknown piece) and writes the record back with its WardrobeName and no kits (research_scratch/leonida
  saves-2326: Lucia's slot ca6379ea, label 3b325f58). A user's save ("outfits full" with 1 saved, Discord, 1.50.0):
  Jason's 11 outfit slots and 10 of Lucia's were in use by the count above, yet only one record, Jason's e251a9c6, held
  garments, and his game listed that one outfit. The other 20 were leftovers: bundled outfits' labels (Nudist, Officer
  XXX, Bird in the Hand, Soldier, Get the Chop, Mascot...; Lucia's Stripper and Get the Chop in Jason's slots) with no
  kits, flag 0, a1205245 among them for both. So Save Garage read every slot as taken (Jason 'over') and offered no room.
  A leftover (no kits, a label other than the game's "Outfit", cbe62f7c) now counts as an empty slot: an add may write
  over it (the whole record replaced, as in an empty slot; not tested on a PS5 yet), it isn't counted towards LIMIT
  and read() lists it as empty, with 'leftover'. A naked outfit the player saved carries "Outfit" (issue #104) and still
  counts as in use. The per-character StateName evidence (equip.STATES_SEEN_BY) only matters to the Outfit editor's
  writes, not to this count.

THE OUTFITS (outfitdata.OUTFITS)
  The mega save's 11 named outfits a character (thanks to slaysohard on Discord for the save); 9 a character are the same
  record in the same slot in the "100%" save. Most of their garments are costume pieces that no save holds as an item,
  the two source saves included: their outfits reference them and nobody owns them. Three editor-made outfits from a
  community save (src 'modded', 2 for Jason and 1 for Lucia): no readable name (the page shows them as "Outfit N"), and
  every garment a real item-catalogue garment or piercing. And 18 of Lucia's and seven of Jason's captured with the
  Leonida mod menu or built with the Outfit Studio, and tested on the owner's PS5 (src 'leonida': listed under Saved
  Outfits with the game's own names, and wearable). Lucia's bundled "Officer XXX" was taken out in 1.48.0, and six of
  her bundled ones and the three bundled Nudist ones (both characters) were confirmed on that PS5 too ('tested'). That is 29 outfits for Lucia and 20 for Jason, for 11
  slots each, of which the game lists 10.

THE 10-OUTFIT LIMIT
  The game lists at most 10 saved outfits a character (its wardrobe says "10/10 outfits created"), though the save has
  11 outfit slots. So an edit never leaves more than LIMIT (10) of a character's outfit slots filled: an outfit that
  would fill an 11th is skipped ('slot_in_use', as when no slot is empty).
  The slot the game leaves out is a1205245, the sixth in the save's order (HIDDEN): on a PS5 it isn't listed at the
  wardrobe for either character (docs/outfit-notes.md: Jason's Soldier and Lucia's Waitress there, the Leonida test's
  Cartel Heist copy there hidden while its twin in e251a9c6 showed), and none of the game-written saves checked has an
  outfit in it. 1.48.0 took the last slot, fefd631d, for the one left out and filled from the first, so once the first
  five were in use the next outfit added went into a1205245 and never showed ("slot 6 doesn't work, slot 11 does", vitriolzz, for both
  characters). So no outfit is written into a1205245, by the first-empty fill or a place; it can still be cleared, and an
  outfit already in it still counts towards LIMIT (the game's own count may include it). A replace (an outfit placed into a slot that
  held an outfit and is cleared in the same edit) is always allowed, since it fills no more slots than before; a save
  that already has 11 filled keeps them (read() says so with 'over', and the page warns that one may not show).
  Tested on a PS5 (owner, 4 Dec 2026): ten of Lucia's bundled outfits added with slot 6 cleared and left empty, and
  the wardrobe said "10/10 outfits created" with all ten listed.

WHERE AN OUTFIT GOES
  A record's slot is only where the game keeps it: the slot key is the record's $key, and nothing in the record
  depends on it. The same label sits in different slots in different saves (the Jumpsuit label 30005f6d in Lucia's
  slot 9dc7a0b3 and Jason's 880274e1 in the mega save, and in Lucia's 9c0b9d3b in the PS5-tested Leonida save), and the
  'leonida' outfits were listed on the PS5 from slots chosen for the test, not ones of their own (The Cartel Heist from
  e251a9c6 after an earlier test save had it in a1205245, Bird in the Hand from fd375f91 after e251a9c6). So an outfit
  is written into an empty outfit slot:
    * explicitly, when the edit names the slot ('place', the page's "Replace with" on a slot in use, which also clears
      that slot);
    * otherwise, in outfitdata's order, into the first empty (or cleared) listed outfit slot in the save's slot order
      that no place names (1.48.0; before, an outfit went into its own source slot first). So the slots fill from the
      first one the save lists, skipping a1205245 (HIDDEN), and an outfit is skipped once no listed slot is empty or
      10 are filled (THE 10-OUTFIT LIMIT).
  The record written is the source record with its $key set to the slot it goes into: the kits, label and flag text
  exactly as the source save has them; in its own slot, the source record byte for byte (1.57.0: less a piece the
  character doesn't own and Save Garage can't give, PIECES ONLY AN OWNER CAN WEAR). An outfit counts as in a save
  ('has') when any outfit slot holds that record whatever its key, so the same outfit is never written twice.

WHAT IT CHANGES
  1. The garments of the outfits to be written that are item catalogue clothing for that character and that it lacks go
     into its wardrobe first, through items.apply (the Wardrobe and gear section's own add path, within money.item_cap).
     A garment that isn't a catalogue item can't be owned: the outfit holds it as the source save does.
  2. A cleared outfit slot (one of outfitdata.OUTFIT_SLOTS, named explicitly) has the empty record written back into it
     (no kits, WardrobeName 0, flag 0), unless an outfit is placed into it in the same edit (clear + add = replace).
  3. Each outfit is written into the slot found above, the record's text replaced in place, nothing re-serialised, the
     rest of the section byte for byte as it was. An outfit already in the save, or one with no empty slot left, is
     skipped, so the same edit again changes nothing (a record already holding exactly what it would get is not
     rewritten), and so is one that would fill more than 10 outfit slots. ActiveOutfitSlot, what the characters wear and
     the other 20 slots are never touched.

CHECKED BEFORE AND AFTER (refused with FeatureError, nothing written)
  outfits_layout (PlayerSavedOutfits isn't laid out exactly as above: not the two entries in that order with their 11
  keys, not the 31 slots in order, a record of any other shape, a game slot named or a game slot's empty record with a
  flag; .detail names the slot, as "outfit slot 6 (a1205245)"), not_offered, bad_request, items.apply's refusals for the garments
  (item_limit, items_layout, inventory_damaged, guid_overflow), verify_failed (the section read back isn't the old one
  with exactly the planned outfit-slot records replaced, or step 1 changed it).

UNKNOWN SLOTS: ONE ODD RECORD NO LONGER BLOCKS THE REST (1.53.0)
  A user's save (Discord, 1.52.0, "The End of the Road", manual save 12): Lucia's outfit slot a1205245 held garments
  with WardrobeName 0, a record no game-written save shows (the game names every outfit it saves; another tool probably
  wrote it). Until 1.52.0 that one record made outfits_layout refuse every outfit slot of both characters, here and in
  the Outfit editor, with "outfit slot a1205245 holds garments without a name". The check was never about which
  garments a slot holds (nothing here checks a saved outfit's garment hashes against the catalogue): it was a guard
  against a misread layout, and the record itself is the game's shape (RECORD), so the slots around it are read right.
  So now an outfit slot whose record is the game's shape but holds garments without a name, or no garments, no name
  and a flag (_unknown), is only that slot's problem: read() lists it ('unknown', 'pieces', and the character's
  'unknownSlots'), it counts as in use, no outfit is written into it (by an add or a place, even with the slot cleared
  in the same edit), the Outfit editor won't rewrite it, and its garments aren't evidence there. It can be cleared
  (experimental, not tested on a PS5): the game's own empty record (empty_text) is written, and the section read back
  is verified as for any clear. Every other slot, and the Story outfits, work as before. A structurally broken layout
  (above) still refuses everything.

THE OUTFIT BEING WORN (1.52.0)
  A character's ActiveOutfitSlot ($0x6a7e136d) can name one of its outfit slots: the game wears a saved outfit directly
  there (Lucia's "Crime Wave" in game-written saves), as well as a copy in its own slot. That slot is never cleared or
  replaced here, as the Outfit editor never rewrites it (slot_worn): what the character has on would point at an empty
  record, and a game that writes what is worn back into it would bring the outfit back (Discord, 1.51.0: "you remove
  them, they still show", "then they are just randomly back"; not tested on a PS5). read() marks it ('worn') and the
  page offers no Remove or Replace for it; a clear or a place for it in an edit (one saved by an older version) is left
  out, with a line in the log saying so. To free it, the player wears something else in the game and saves there.

STORY OUTFITS (1.53.0, experimental)
  outfitdata's rows with 'story' are the game's own looks of the two characters (tools/gen_gamewardrobe.py, STORY
  OUTFITS: every whole player look, duplicates left out, hair and body left out, a piece equip.HIDES lists taken
  out), written exactly as the PS5-tested game outfits (Overnight Charges, the two Coming Home ones): the look's garments
  in the states the game gives them, a label the game shows (a mission's text key, else "Outfit"), flag 0. They are
  bundled outfits like the others here (has, place, the 10-outfit limit, the catalogue garments added first), with
  'title', 'group' (the mission, else the chapter), 'chapter', 'mission' and 'descIds' for the page's Story outfits
  list, which adds them one at a time: 'all' leaves them out. None is tested on a PS5.

PIECES ONLY AN OWNER CAN WEAR: THE BODY ARMOUR (1.57.0, OWNED_ONLY)
  Discord (elputoshars, Xbox, and a second player; GitHub #211 on Xbox too): Lucia's ready-made "The Cartel Heist"
  added to a save with free slots never showed in her wardrobe, while Jason's "The Cartel Heist" added the same way and
  her own outfit did. The two records differ in one way that matters: hers holds aa9decef,
  garment_s01_armortorsomilitary_fr1_000_001, the Body Armor vest the gun shop sells her (player.VEST), and his holds
  82c4094b, a costume colour of his armour that is no item at all. The vest is an item of the game's item database
  (gamewardrobeitems.GAME_ITEMS) that Save Garage doesn't offer (several wardrobe slots: NOT_OFFERED), so step 1 below
  never gives it, and a character who hasn't bought armour has no vest row (items.py, removing body armour: the second
  playthrough's saves hold none). Every PS5 test that listed Lucia's Cartel Heist, Operation Savage Glory and Bird in
  the Hand (the three bundled outfits with the vest: research_scratch ps5test-145, player-model saves-1737, leonida
  batch2 and birdtest) ran on a save where she owned it, while each piece a PS5 showed hiding her saved outfits
  (equip.HIDES: the Earthy Green vest 39fc8baa and the work boots e54125f5) is an item-database garment she didn't
  own there. Costume pieces with no item never needed owning (docs/outfit-notes.md). So such a piece is only written
  when the character owns that very garment (a row in its inventory): otherwise the outfit is written without it, the
  rest of the record exactly as bundled, and read() and the log name what was left out ('leftOut'). An outfit is 'has'
  whichever of the two records a slot holds. OWNED_ONLY is that kind of piece in the bundled and story outfits: Lucia's
  vest (the three above and three story looks, among them The Cartel Heist 02 and 04) and three colours of Jason's vest
  in three of his story looks. Not tested on a console yet.
  1.57.0: the Wardrobe offers the vest's colours and the motocross chest guards one at a time (items.OWNER_ONLY); they
  stay pieces only an owner wears here (owned_only, _catalog): an outfit never adds one, so owning one is the player's
  choice in the Wardrobe first.

RISK: shown in the Wardrobe (no switch). The bundled outfits were tested on a PS5 after title update 930.087.001 (30 Nov
2026, the owner's SARC0006), each in its own slot: they were listed in the game and could be worn. The nine 'leonida'
outfits of Lucia's were tested on the owner's PS5 on 2-3 Dec 2026 in the slots outfitdata gives them, two of them in a
slot other than an earlier test save had them in; the seven of Jason's on 3 Dec 2026, in the slots outfitdata gives
them; the nine more of Lucia's on 3 Dec 2026 (Outfit Studio builds). The 10-outfit limit is what the owner's PS5 showed
("10/10 outfits created"), and so is the slot 6 fix (4 Dec 2026: ten bundled outfits of Lucia's, slot 6 left empty,
all ten listed), which also put bundled outfits in slots other than their own and cleared seven slots first. Clearing
writes the game's own empty record.
"""
import json
import re

import featurelib as fl
import gamelabels
import gamewardrobeitems
import garmentdata
import guns
import items
import money
import outfitdata as D
import tryonpieces

FEATURE = 'outfits'
SEC = 0x9653b39d
K_PLAYERS = '$0x32fe6867'                                       # PlayerSavedOutfits
K_OUTFITS = '$0x05d6ce7c'                                       # SavedOutfits
ENTRY_KEYS = ('$key', K_OUTFITS, '$0x6a7e136d', '$0x8272bc03', '$0x5e8a4ee1', '$0x65be54f8', '$0x80f2b967', '$0xcabbe057',
              '$0x86a96822', '$0xfb82c1d0', '$0x3d5b2169')     # $key, SavedOutfits, ActiveOutfitSlot, ... in every save
ENTRIES = (('jason', 0x072b3ff4), ('lucia', 0xd058819f))       # the entries' order: player_jason, player_lucia
NAME = guns.NAME
NTH = guns.NTH
ITEM_LIMIT, ITEM_MAX, ITEM_HEADROOM = money.ITEM_LIMIT, money.ITEM_MAX, money.ITEM_HEADROOM
SLOTS = tuple(int(x, 16) for x in D.SLOTS)
OUTFIT_SLOTS = frozenset(int(x, 16) for x in D.OUTFIT_SLOTS)
OUTFIT_ORDER = tuple(s for s in SLOTS if s in OUTFIT_SLOTS)    # the outfit slots in the save's order
OUTFIT_LABEL = 0xcbe62f7c                                       # "Outfit", the name the game gives an outfit a player saves
HIDDEN = 0xa1205245                                             # the outfit slot the game's wardrobe doesn't list (THE 10-OUTFIT LIMIT)
LISTED = tuple(s for s in OUTFIT_ORDER if s != HIDDEN)          # the 10 it lists, in the save's order: where an outfit may go
LIMIT = 10                                                      # the most saved outfits the game lists a character ("10/10 outfits created")
BY_ID = {o['id']: o for o in D.OUTFITS}
ORDER = {who: [o['id'] for o in D.OUTFITS if o['who'] == who] for who, _ in ENTRIES}
# Outfits an earlier version offered and this one doesn't: {id: (character, name)}. A pick of one still comes in after an
# update (the edits a save was saved with are kept, and the page sends them again with the next save), so it is left
# out with a note (retired_picks) instead of refusing the whole save (Discord, 4 Dec 2026: save_not_offered after 1.48.0).
RETIRED = {'l-ca6379ea': ('lucia', 'Officer XXX')}            # taken out in 1.48.0
GEAR = ('weapon', 'weapon_kit') + items.PART_KINDS
_KIT = rb'\{"\$0x65121749":\{"\$data":"0x[0-9a-f]{8}"\},"\$0x3eaddcd7":\{"\$data":"0x[0-9a-f]{8}"\}\}'
RECORD = re.compile(rb'\{"\$key":"0x([0-9a-f]{8})","\$0xfb5bb20d":\[((?:' + _KIT + rb'(?:,' + _KIT + rb')*)?)\],'
                    rb'"\$0x890aca98":\[\],"\$0xce95106e":\{"\$data":"0x([0-9a-f]{8})"\},"\$0xd690d968":([0-9]+)\}')
KEY_LEN = len(b'{"$key":"0x00000000"')                          # a record's text up to its first comma: the slot key


# ---------------------------------------------------------------- what Saved Outfits takes off: the car trunk tip (1.53.0)
# PS5 (owner, 6 Dec 2026, Save Garage 1.53.0 test round, Manual save 2): worn from Wardrobe > Saved Outfits, every
# outfit kept its clothes, glasses (The Cartel Heist's sunglasses, VCIA Takedown's glasses) and caps (Gone Fishing's
# baseball cap), but lost its mask: Lucia's 1 Hole Ski Mask 44f79a15 and Creepy Woman Mask 7b4ab8f2 (both at the
# wardrobe's mask slot, headwear_03) and Jason's black surgical mask 6fa0a94b (a costume piece; an earlier PS5 test had
# shown it, then seen it taken off inside the apartment). The owner's earlier tests (3 Dec 2026, outfitdata notes on
# Diver, Jumpsuit and The Cartel Heist) found the diving mask and air tank, the full respirator and the bandana stay on
# when the outfit is worn from a car trunk instead (the game's own text: "add them to your trunk from your wardrobe",
# up to five a character). A player (Discord, 6 Dec 2026) found a mascot costume's head came off even from the trunk,
# so full-head costume pieces get no trunk tip (TRUNK_COSTUME below).
# WHERE THE GAME KEEPS A TRUNK OUTFIT IS NOT KNOWN: no game-written save on hand (72, the owner's console backups from
# 2 to 6 Dec included) holds one. Every save has the ten character_player_outfit_saved_001..010 rows in each
# character's wardrobe (slotid_loadout_0_kit_looks, never anywhere else, the same columns in every save), nothing
# references their GUIDs, no other section holds outfit kits and no list of up to five appears anywhere. So Save
# Garage can't put an outfit in a trunk: it says which pieces need one, and the player adds it in the game.
TRUNK_SLOT = 0x31ef8d0c                                         # slotid_wardrobe_headwear_03: masks and face covers
TRUNK_KINDS = re.compile(r'masks[a-z]*|wrapbalaclava|wrapneckgaiter|wrapbandana|backpacktank')   # internal name kinds
# costume pieces with no internal name known: the black surgical mask (PS5: taken off) and the two Cartel Heist neck
# gaiters (Lucia's is the "skull bandana" a trunk kept on, 3 Dec 2026). Never by the readable names table, which is
# for display only; a mascot costume's head (b6f2da7a, which a trunk didn't keep) has no name and stays out. 1.54.0: the
# try-on pieces' masks (tryonpieces.TRUNK: animal, face, gas and dust masks; not the mascot heads, which came off anyway)
TRUNK_COSTUME = frozenset({0x6fa0a94b, 0x796bab68, 0xcbab7572}) | tryonpieces.TRUNK
# 1.55.0 (MASK TIP): a garment with no internal name known but a garment family (the catalogue view's families,
# items.FAMILIES_PAGE: the story looks' own balaclavas, diving masks, tactical mask, gaiter and bandana, drawn from their
# models) goes by its family's model kind too, except the models of the try-on pieces without the tip (the mascot heads:
# their family holds b6f2da7a). For the tip only: nothing written to a save reads it
NO_TRUNK_MODELS = frozenset(p['model'] for p in tryonpieces.PIECES if not p['trunk'])


def _kind(g):
    """(kind, model): a garment's internal name kind (garment_s01_<kind>_...) from the catalogue, the hashed names or
    the bundled outfit names, else its try-on piece's or garment family's model kind; (None, None) when none is known."""
    e = items.ITEMS.get(g) or {}
    name = e.get('n') or (garmentdata.FOUND.get('%08x' % g) or [None])[0] or D.NAMES.get('%08x' % g) or ''
    m = re.match(r'garment_s01_([a-z]+)_', name)
    if m:
        return m.group(1), None
    p = tryonpieces.BY_ID.get('%08x' % g)
    if p:
        return p['model'].split('_')[0], p['model']
    v = items.FAMILIES_PAGE['vars'].get('%08x' % g)
    m = re.match(r'^[LJ]:(([a-z]+)_(?:fr1|mr1)_\d{3})', items.FAMILIES_PAGE['keys'][v[0]]) if v else None
    return (m.group(2), m.group(1)) if m else (None, None)


def trunk_piece(g):
    """Whether Saved Outfits takes this garment (int or hex) off and a car trunk keeps it (the tip above): a piece at
    the wardrobe's mask slot, a face piece or air tank by its internal name's kind (catalogue, hashed names, bundled
    outfit names) or, with no name, its garment family's model kind (1.55.0), or one of TRUNK_COSTUME. A try-on piece
    goes by its own 'trunk'."""
    g = int(g, 16) if isinstance(g, str) else g
    if g in TRUNK_COSTUME:
        return True
    if '%08x' % g in tryonpieces.BY_ID:
        return False                                            # a try-on piece without the tip (TRUNK_COSTUME has the rest)
    e = items.ITEMS.get(g) or {}
    if e.get('s') and int(e['s'], 16) == TRUNK_SLOT:
        return True
    kind, model = _kind(g)
    return bool(kind and TRUNK_KINDS.fullmatch(kind) and model not in NO_TRUNK_MODELS)


def mask_piece(g):
    """Whether this garment (int or hex) is a mask or face cover the car trunk tip is for (MASK TIP, 1.55.0): a
    trunk_piece that isn't an air tank."""
    g = int(g, 16) if isinstance(g, str) else g
    p = tryonpieces.BY_ID.get('%08x' % g)
    if p is not None and p['trunk'] and p['sub'] != 'masks':
        return False                                    # 1.57.0: a try-on kit (hat, tie, watch...) has its own tip (KIT_TIP)
    return trunk_piece(g) and _kind(g)[0] != 'backpacktank'


def trunk_pieces(kits):
    """The garments (hex) of an outfit's kits ([garment, state] pairs or garments, int or hex) that trunk_piece names."""
    out = []
    for k in kits:
        g = k[0] if isinstance(k, (list, tuple)) else k
        h = g if isinstance(g, str) else '%08x' % g
        if trunk_piece(h) and h not in out:
            out.append(h)
    return out


_TRUNK_IDS = None
_MASK_IDS = None


def trunk_ids():
    """Every known garment (hex, sorted) trunk_piece names: the catalogue's, the hashed names', the bundled outfits'
    named pieces, the garment families' (1.55.0) and TRUNK_COSTUME (for the Outfit editor, which checks the pieces of an
    outfit as it is being dressed)."""
    global _TRUNK_IDS
    if _TRUNK_IDS is None:
        cand = (set(items.ITEMS) | {int(x, 16) for x in garmentdata.FOUND} | {int(x, 16) for x in D.NAMES} | TRUNK_COSTUME
                | {int(x, 16) for x in items.FAMILIES_PAGE['vars']})
        _TRUNK_IDS = sorted('%08x' % g for g in cand if trunk_piece(g))
    return _TRUNK_IDS


def mask_ids():
    """The trunk_ids that are masks or face covers (mask_piece): the Outfit editor's prominent trunk tip (MASK TIP)."""
    global _MASK_IDS
    if _MASK_IDS is None:
        _MASK_IDS = [h for h in trunk_ids() if mask_piece(h)]
    return _MASK_IDS


# ARMOUR TIP (1.56.0; oosf_ on Discord: "buying body armour reverts the sheriff armour and loses outfits"). Every torso
# armour garment is one garment type, armortorso* (the sheriff and SWAT armour armortorsoswat, Lucia's police vest
# armortorsolaw, the motocross chest armour, and the Body Armor vest the gun shop sells, armortorsomilitary), so a look
# wears one of them at a time. The vest the shop sells is the only one the game keeps armour for (player.py: ArmourParts
# part 1 is the vest's), and the game writes a bought vest into the outfit worn and into its own look records (the
# base looks 13cbed55 and 765d2dbe hold it in several saves). So buying armour puts the vest where the other armour
# was; that the outfits went too is the report's, no before-and-after save shows it yet. For the Outfit editor's tip
# only: nothing written to a save reads it.
def armour_piece(g):
    """Whether this garment (int or hex) is torso armour other than the vest the shop sells (ARMOUR TIP): its internal
    name's kind, or its garment family's model kind, is armortorso*, not armortorsomilitary."""
    g = int(g, 16) if isinstance(g, str) else g
    kind, _ = _kind(g)
    return bool(kind and kind.startswith('armortorso') and kind != 'armortorsomilitary')


_ARMOUR_IDS = None


def armour_ids():
    """Every known garment (hex, sorted) armour_piece names (the same candidates as trunk_ids)."""
    global _ARMOUR_IDS
    if _ARMOUR_IDS is None:
        cand = (set(items.ITEMS) | {int(x, 16) for x in garmentdata.FOUND} | {int(x, 16) for x in D.NAMES}
                | {int(x, 16) for x in items.FAMILIES_PAGE['vars']})
        _ARMOUR_IDS = sorted('%08x' % g for g in cand if armour_piece(g))
    return _ARMOUR_IDS


def record_text(slot, kits, label, flag):
    """A SavedOutfits record as the game writes it: kits [(garment, state)], all hashes as ints."""
    k = b','.join(b'{"$0x65121749":{"$data":"0x%08x"},"$0x3eaddcd7":{"$data":"0x%08x"}}' % (g, s) for g, s in kits)
    return (b'{"$key":"0x%08x","$0xfb5bb20d":[' % slot + k
            + b'],"$0x890aca98":[],"$0xce95106e":{"$data":"0x%08x"},"$0xd690d968":%d}' % (label, flag))


def empty_text(slot):
    return record_text(slot, (), 0, 0)


def outfit_text(o, slot=None, drop=()):
    """The source record of an outfit (outfitdata.OUTFITS entry), with the key of `slot` (an int) when it goes into another
    outfit slot than its own: the kits, label and flag text the same either way. drop: garments (hex) written without
    (left_out, PIECES ONLY AN OWNER CAN WEAR), every other kit as bundled, in its order."""
    return record_text(int(o['slot'], 16) if slot is None else slot,
                       [(int(g, 16), int(s, 16)) for g, s in o['kits'] if g not in drop], int(o['label'], 16), o['flag'])


def _bodies(o):
    """The records (after the slot key) an outfit may be in a save as: as bundled, and without its OWNED_ONLY pieces."""
    return {_body(outfit_text(o)), _body(outfit_text(o, drop=OWNED_ONLY.get(o['id'], ())))}


def _body(rec):
    """A record's text after its slot key: what it holds, wherever it is."""
    return rec[KEY_LEN:]


def _catalog(g, who):
    """The garment's catalogue entry when it is clothing the Wardrobe adds to this character, else None."""
    e = items.ITEMS.get(int(g, 16))
    if e and int(g, 16) in items.OWNER_ONLY:
        return None                                     # 1.57.0: body armour the Wardrobe adds only when asked (items.OWNER_ONLY)
    return e if e and items.WHO_CODE[who] in e['c'] and e['k'] not in GEAR else None


def owned_only(g, who):
    """Whether a garment (hex or int) is a piece only an owner can wear in a saved outfit (PIECES ONLY AN OWNER CAN WEAR):
    a garment of the game's item database that Save Garage doesn't add to this character's wardrobe, or (1.57.0) the
    body armour its Wardrobe adds one at a time but an outfit never gives (items.OWNER_ONLY)."""
    h = g if isinstance(g, str) else '%08x' % g
    return (h in gamewardrobeitems.GAME_ITEMS and _catalog(h, who) is None
            and ((gamewardrobeitems.NOT_OFFERED.get(h) or (None, None))[1] == 'garment' or int(h, 16) in items.OWNER_ONLY))


# {outfit id: (garment hex, ...)}: the OWNED_ONLY pieces of each bundled and story outfit that holds one
OWNED_ONLY = {o['id']: tuple(g for g, _ in o['kits'] if owned_only(g, o['who'])) for o in D.OUTFITS}
OWNED_ONLY = {i: gs for i, gs in OWNED_ONLY.items() if gs}


def left_out(o, have):
    """The OWNED_ONLY pieces (hex) of an outfit that are written without, for a character whose inventory holds `have`
    (ints; None when it can't be read, which leaves them all out)."""
    return [g for g in OWNED_ONLY.get(o['id'], ()) if have is None or int(g, 16) not in have]


def _have(b, who):
    """The garments (ints) of a character's inventory, or None when it can't be read."""
    try:
        _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
        return items._State(invs[NTH[who]], who).have
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return None


# ---------------------------------------------------------------- the layout
def slot_words(slot):
    """A slot as the page names it: "outfit slot 6 (a1205245)" (its number among the 11 outfit slots, 1 to 11, as the
    Outfit editor numbers them), else "game slot 1116fccb"."""
    if slot in OUTFIT_SLOTS:
        return 'outfit slot %d (%08x)' % (OUTFIT_ORDER.index(slot) + 1, slot)
    return 'game slot %08x' % slot


def _unknown(rec):
    """Whether an outfit slot's record is one Save Garage doesn't know (UNKNOWN SLOTS): the game's record shape (RECORD),
    but garments with no WardrobeName, or no garments, no name and a flag. False for any other record."""
    m = RECORD.fullmatch(rec)
    if not m or m.group(3) != b'00000000':
        return False
    return bool(m.group(2)) or m.group(4) != b'0'


def unknown_slots(recs):
    """{slot: the number of garments its record holds} of one character's outfit slots ({slot: record bytes}) that
    Save Garage doesn't know (UNKNOWN SLOTS)."""
    return {slot: len(_KITS.findall(rec)) for slot, rec in recs.items() if _unknown(rec)}


def _bad(detail):
    """outfits_layout, with `detail` saying which expectation the save broke (shown on the page, so a save this can't
    edit says why instead of silently adding nothing)."""
    e = fl.FeatureError('outfits_layout')
    e.detail = detail
    return e


def _layout(t):
    """{who: {slot: (start, end) of its record}} in the section text t, after every check of the docstring
    (outfits_layout otherwise, with .detail naming the check that failed)."""
    try:
        try:
            s, _ = fl.walk(t, fl.CODE, fl.key(SEC), K_PLAYERS)
        except (fl.FeatureError, ValueError, IndexError, KeyError, TypeError) as e:
            raise _bad('PlayerSavedOutfits ($0x32fe6867) is not in the PlayerAppearance section: this save has no saved-outfit data yet '
                       '(or the game wrote it in another layout)') from e
        entries = fl.elements(t, s)
        if len(entries) != len(ENTRIES):
            raise _bad('PlayerSavedOutfits holds %d character entries, expected %d (Jason, Lucia)' % (len(entries), len(ENTRIES)))
        out = {}
        for (who, h), (a, _) in zip(ENTRIES, entries):
            mem = fl.members(t, a)
            keys = tuple(k for k, _, _ in mem)
            if keys != ENTRY_KEYS:
                raise _bad('%s: the entry has keys %s, expected %s' % (who, [k for k in keys if k not in ENTRY_KEYS] or 'in another order',
                                                                       [k for k in ENTRY_KEYS if k not in keys] or 'the same keys'))
            if t[mem[0][1]:mem[0][2]] != b'"0x%08x"' % h:
                raise _bad('%s: the entries are not in the order Jason, Lucia' % who)
            recs = fl.elements(t, mem[1][1])
            if len(recs) != len(SLOTS):
                raise _bad('%s: %d saved-outfit slots, expected %d' % (who, len(recs), len(SLOTS)))
            spans = {}
            for slot, (ra, rz) in zip(SLOTS, recs):
                m = RECORD.fullmatch(t[ra:rz])
                if not m:
                    raise _bad('%s: %s is not a record of the expected shape (kits, WardrobeName, flag)' % (who, slot_words(slot)))
                if int(m.group(1), 16) != slot:
                    raise _bad('%s: slot %08x is where %s was expected (the slots are in another order)' % (who, int(m.group(1), 16), slot_words(slot)))
                kits, named = bool(m.group(2)), m.group(3) != b'00000000'
                # an outfit slot holding garments without a name, or an empty record with a flag, is the game's record
                # shape with values no game-written save shows: that slot alone is left alone (UNKNOWN SLOTS, 1.53.0)
                if slot not in OUTFIT_SLOTS and named:
                    raise _bad('%s: game slot %08x is named (this save uses a slot Save Garage treats as the game\'s own)' % (who, slot))
                if slot not in OUTFIT_SLOTS and not kits and not named and m.group(4) != b'0':
                    raise _bad('%s: game slot %08x is empty but its flag is set' % (who, slot))
                spans[slot] = (ra, rz)
            out[who] = spans
        return out
    except (fl.FeatureError, ValueError, IndexError, KeyError, TypeError) as e:
        if isinstance(e, fl.FeatureError) and hasattr(e, 'detail'):
            raise
        err = fl.FeatureError('outfits_layout')
        err.detail = 'the section could not be read (%s)' % type(e).__name__
        raise err from e


# 1.53.0 (speed): the layout of a text seen a moment ago (the Outfit editor's check and a save ask for it several times
# on the same text, a whole scan of the section each time)
_layout = fl.TextMemo(_layout, copy=lambda spans: {who: dict(v) for who, v in spans.items()})


def _slots(t, spans):
    """One character's outfit slots: {slot: record bytes}, in the save's order."""
    return {slot: t[spans[slot][0]:spans[slot][1]] for slot in OUTFIT_ORDER}


def _at(recs, o):
    """The outfit slot holding this outfit (its record, whatever the key, with or without its OWNED_ONLY pieces), or None."""
    bodies = _bodies(o)
    return next((slot for slot, rec in recs.items() if _body(rec) in bodies), None)


def _leftover(slot, rec):
    """Whether a record is a leftover (LEFTOVERS): named, but no garments and not the game's "Outfit" (a naked outfit the
    player saved)."""
    m = RECORD.fullmatch(rec)
    return bool(m) and not m.group(2) and m.group(3) not in (b'00000000', b'%08x' % OUTFIT_LABEL)


def _vacant(slot, rec):
    """Whether an outfit slot is free for an outfit: the empty record, or a leftover (LEFTOVERS)."""
    return rec == empty_text(slot) or _leftover(slot, rec)


def _worn(t):
    """{who: the slot (int) its ActiveOutfitSlot names} in the section text t (THE OUTFIT BEING WORN)."""
    out = {}
    for e in json.loads(t)[fl.CODE][fl.key(SEC)][K_PLAYERS]:
        for who, h in ENTRIES:
            if e.get('$key') == '0x%08x' % h:
                out[who] = int(e[ENTRY_KEYS[2]]['$data'], 16)
    return out


def _in_use(recs):
    """How many of one character's outfit slots hold an outfit (neither the empty record nor a leftover)."""
    return sum(1 for slot, rec in recs.items() if not _vacant(slot, rec))


_KITS = re.compile(rb'"\$0x65121749":\{"\$data":"0x([0-9a-f]{8})"\},"\$0x3eaddcd7":\{"\$data":"0x([0-9a-f]{8})"\}')
LABEL_NAMES = {}                                                # a WardrobeName's words: a bundled outfit's name, else None
for _o in D.OUTFITS:
    if _o['name']:
        LABEL_NAMES.setdefault(int(_o['label'], 16), _o['name'])


def label_name(label):
    """The words the game shows for an outfit's WardrobeName (display only): "Outfit" for the name the game gives one a
    player saves, a bundled outfit's name, a mission title the game's text has (gamelabels.OWNER_LABELS), else None."""
    if label == OUTFIT_LABEL:
        return 'Outfit'
    return LABEL_NAMES.get(label) or gamelabels.OWNER_LABELS.get(label)


def _what(rec):
    """(label, flag, [(garment hex, state hex)]) of a record outfits.py accepts (RECORD), else (None, None, [])."""
    m = RECORD.fullmatch(rec)
    if not m:
        return None, None, []
    return int(m.group(3), 16), int(m.group(4)), [(g.decode(), st.decode()) for g, st in _KITS.findall(m.group(2))]


def _state(recs, o):
    """'has' (an outfit slot holds this outfit), 'add' (a listed outfit slot is empty and fewer than LIMIT are filled) or
    'slot_in_use' (no room: every listed outfit slot holds another outfit, or LIMIT of them do; only a replace can bring
    it in)."""
    if _at(recs, o) is not None:
        return 'has'
    room = _in_use(recs) < LIMIT and any(_vacant(slot, recs[slot]) for slot in LISTED)
    return 'add' if room else 'slot_in_use'


def _plan(recs, adds, clears, places, have=None):
    """Where one character's outfits go. recs: its outfit slots ({slot: record bytes}); adds: outfit ids in outfitdata's
    order; clears: slots to empty; places: {id: slot} chosen by the player; have: the garments (ints) its inventory
    holds, for the OWNED_ONLY pieces written (None: none of them). -> ({slot: the record it should hold}, for the
    cleared slots and the outfits placed; {id: 'add' | 'has' | 'slot_in_use'}; {id: slot it goes into}).
    Two rounds: the player's places (each into its slot, if that is empty or being cleared); then the rest, in
    outfitdata's order, each into the first free listed outfit slot in the save's order (never HIDDEN, which a clear
    may still empty). A slot the player chose is never taken
    by another outfit, even when its place was skipped; an outfit an outfit slot holds already (one that stays: not
    being cleared) is 'has' and written nowhere. THE 10-OUTFIT LIMIT: an outfit that would leave more than LIMIT slots
    filled is 'slot_in_use' and written nowhere, except a place into a slot that held an outfit before (a replace: the
    count stays as it was). A slot Save Garage doesn't know (UNKNOWN SLOTS) gets no outfit, even when cleared: a place
    into it is 'slot_in_use'."""
    target = {slot: empty_text(slot) for slot in clears}
    vacant = [slot for slot in OUTFIT_ORDER if slot in clears or _vacant(slot, recs[slot])]   # leftovers too (LEFTOVERS)
    odd = unknown_slots(recs)                                      # UNKNOWN SLOTS: cleared at most, never written into
    free = [slot for slot in vacant if slot != HIDDEN and slot not in odd]   # where an outfit may go: a listed slot
    held = {_body(rec) for slot, rec in recs.items() if slot not in clears and not _vacant(slot, rec)}   # what stays
    states, where, chosen = {}, {}, set(places.values())
    filled = len(OUTFIT_ORDER) - len(vacant)                       # the slots that stay in use, HIDDEN included

    def put(i, slot):
        nonlocal filled
        o = BY_ID[i]
        free.remove(slot)
        filled += 1
        rec = outfit_text(o, slot, left_out(o, have))
        held.add(_body(rec))
        target[slot] = rec
        states[i], where[i] = 'add', slot
    for i in [i for i in adds if i in places]:                     # 1. the player's places
        slot = places[i]
        replace = not _vacant(slot, recs[slot])                    # it held an outfit (it is free, so it is being cleared)
        if _bodies(BY_ID[i]) & held:
            states[i] = 'has'
        elif slot in free and (replace or filled < LIMIT):
            put(i, slot)
        else:
            states[i] = 'slot_in_use'
    for i in [i for i in adds if i not in places]:                 # 2. into the first free slot, while under the limit
        avail = [s for s in free if s not in chosen]
        if _bodies(BY_ID[i]) & held:
            states[i] = 'has'
        elif avail and filled < LIMIT:
            put(i, avail[0])
        else:
            states[i] = 'slot_in_use'
    return target, states, where


# ---------------------------------------------------------------- read
def read(b):
    """The outfits each character can be given, for the page (GET /api/items' 'outfits'): per outfit its name (the game's
    text for its label; None without one: the page calls it "Outfit" and its number) and 'variant' (hood_up or hood_down
    where two outfits share a name, else None), its number among the character's outfits, where it comes from ('src':
    'both' saves, the 'mega' save only, 'modded', 'leonida': captured or built and tested on a PS5, or 'game': built
    from the game's own outfit data by tools/gen_gamewardrobe.py, not tested), its own
    slot, what adding it on its own would do ('state': 'add' into an empty outfit slot, 'has' when an outfit slot holds
    it already, at 'at', or 'slot_in_use' when there is no room: every outfit slot holds another outfit, or LIMIT do),
    'tested' (confirmed on a PS5: every 'leonida' one, and the bundled ones outfitdata marks), 'notes' (what that
    testing showed, short English phrases, or []), 'trunkPieces' (1.53.0: the garments Saved Outfits takes off and a
    car trunk keeps, trunk_piece; the page's trunk tip), 'gameOutfit' (the game's own outfit id it was built from, for the
    whole look in 3D; None for the others), 'leftOut' (1.57.0: the OWNED_ONLY pieces it is written without, since the
    character doesn't own them, PIECES ONLY AN OWNER CAN WEAR) and the garments it is written with, each with
    'catalog' (clothing the Wardrobe can add to this character), 'owned' (in its inventory; None when the inventory can't
    be read) and the name a hash search found ('n', for garments the catalogue doesn't name). Per character also the
    room for more outfits ('free': the empty listed outfit slots an add may fill, at most LIMIT less the slots in use),
    the listed slots empty ('empty', leftovers included) and the outfit slots in use ('inUse', HIDDEN included; a leftover
    is not), 'leftovers' (the slots holding a name and no garments, LEFTOVERS), 'unknownSlots' ([{'slot', 'number',
    'pieces'}]: the outfit slots Save Garage doesn't know and leaves alone, UNKNOWN SLOTS), 'over' (True when more than LIMIT are in use: the game may not show one),
    each of the 11 outfit slots in turn ('outfitSlots': [{'slot', 'number': its place among the 11 in the save's order,
    1 to 11, as the Outfit editor numbers them (6 is HIDDEN), 'empty', 'unknown' (UNKNOWN SLOTS: only a clear is offered),
    'pieces' (how many garments it holds), 'worn' (the slot its ActiveOutfitSlot names: never
    cleared or replaced, THE OUTFIT BEING WORN), 'has': the id of
    a bundled outfit that fills it, or None, 'listed': False for HIDDEN, which the game doesn't list, 'leftover', 'label'
    (hex), 'labelName' (label_name: display only), 'flag', 'kits' [{'id', 'state'}]: what the record holds, so the page
    can say which slot is which (1.51.0), 'trunkPieces'}], None when the
    section can't be read, for the Wardrobe's clear/replace controls), the inventory's Items and those left under money.item_cap; 'problem' when PlayerSavedOutfits can't be changed
    (outfits_layout), 'itemsProblem' when the inventory can't (then no garment can be added)."""
    s = fl.Save(b)
    detail = None
    try:
        t = s.text(SEC)
        spans = _layout(t)
        problem = None
    except (fl.FeatureError, money.SaveError) as e:
        t, spans, problem = None, None, 'outfits_layout'
        detail = getattr(e, 'detail', 'the PlayerAppearance section (9653b39d) is missing from this save')
    try:
        _, invs = guns._inventories(s.text(money.SEC_INV))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        invs = None
    chars = []
    for who, name, nth in guns.CHARACTERS:
        c = {'key': who, 'name': name, 'problem': problem, 'problemDetail': detail, 'itemsProblem': None, 'items': None, 'itemsFree': None,
             'free': None, 'empty': None, 'inUse': None, 'over': None, 'leftovers': None, 'unknownSlots': None, 'outfitSlots': None,
             'outfits': []}
        have = None
        try:
            if invs is None:
                raise fl.FeatureError('items_layout')
            st = items._State(invs[nth], who)
            have = st.have
            c['items'] = len(st.view['items'])
            c['itemsFree'] = money.item_cap(c['items'], ITEM_MAX, ITEM_HEADROOM) - c['items']
        except fl.FeatureError as e:
            c['itemsProblem'] = str(e)
        recs = _slots(t, spans[who]) if spans else None
        worn = _worn(t).get(who) if recs else None
        if recs:
            empty = {slot for slot, rec in recs.items() if _vacant(slot, rec)}          # leftovers too (LEFTOVERS)
            leftover = {slot for slot, rec in recs.items() if _leftover(slot, rec)}
            c['inUse'], c['empty'] = len(OUTFIT_SLOTS) - len(empty), len(empty - {HIDDEN})     # empty: listed slots only
            c['leftovers'] = len(leftover)
            c['free'] = max(0, min(c['empty'], LIMIT - c['inUse']))     # THE 10-OUTFIT LIMIT: the room an add may fill
            c['over'] = c['inUse'] > LIMIT
            odd = unknown_slots(recs)                                # UNKNOWN SLOTS: listed, left alone, clearable
            c['unknownSlots'] = [{'slot': '%08x' % slot, 'number': OUTFIT_ORDER.index(slot) + 1, 'pieces': n}
                                 for slot, n in odd.items()]
        for n, oid in enumerate(ORDER[who], 1):
            o = BY_ID[oid]
            garments, gone = [], left_out(o, have)
            for g, st_ in o['kits']:
                if g in gone:                               # written without it: not one of its garments here
                    continue
                cat = _catalog(g, who) is not None
                garments.append({'id': g, 'state': st_, 'catalog': cat, 'owned': None if have is None else int(g, 16) in have,
                                 'n': D.NAMES.get(g)})
            at = _at(recs, o) if recs else None
            c['outfits'].append({'id': oid, 'name': o['name'], 'variant': o.get('variant'), 'number': n, 'label': o['label'], 'flag': o['flag'],
                                 'slot': o['slot'], 'src': o['src'], 'tested': o['src'] == 'leonida' or bool(o.get('tested')),
                                 'notes': list(o.get('notes', ())), 'gameOutfit': o.get('gameOutfit'),
                                 **({'story': True, 'title': o['title'], 'group': o['group'], 'mission': o['mission'],
                                     'chapter': o['chapter'], 'grade': o['grade'], 'look': o['look'], 'descIds': o['descIds'],
                                     'descWords': o['descWords'], 'storyNumber': o['number']} if o.get('story') else
                                    {'group': o['group'], 'chapter': o.get('chapter')} if o.get('group') else {}),
                                 'state': _state(recs, o) if recs else None, 'at': None if at is None else '%08x' % at,
                                 'trunkPieces': trunk_pieces(o['kits']), 'leftOut': gone, 'garments': garments})
        if recs:                                            # each outfit slot's occupancy, for the clear/replace controls
            has_by_slot = {}
            for o in c['outfits']:
                if o['at'] is not None:
                    has_by_slot.setdefault(o['at'], o['id'])
            c['outfitSlots'] = []
            for n, slot in enumerate(OUTFIT_ORDER, 1):
                label, flag, kits = _what(recs[slot])
                c['outfitSlots'].append({'slot': '%08x' % slot, 'number': n, 'empty': slot in empty, 'has': has_by_slot.get('%08x' % slot),
                                         'listed': slot != HIDDEN, 'leftover': slot in leftover, 'worn': slot == worn,
                                         'unknown': slot in odd, 'pieces': len(kits),
                                         'label': None if label is None else '%08x' % label,
                                         'labelName': label_name(label) if label else None, 'flag': flag,
                                         'trunkPieces': trunk_pieces(kits), 'kits': [{'id': g, 'state': st} for g, st in kits]})
        chars.append(c)
    return {'feature': FEATURE, 'characters': chars, 'types': D.TYPES, 'slots': len(OUTFIT_SLOTS), 'limit': LIMIT, 'itemLimit': ITEM_LIMIT,
            'itemMax': ITEM_MAX, 'itemSeen': money.ITEM_SEEN, 'itemHeadroom': ITEM_HEADROOM, 'risk': 'experimental'}


# ---------------------------------------------------------------- apply
def _slot_key(sk):
    """An outfit slot key as the edit gives it (8 hex digits, '0x' optional) -> int; bad_request or not_offered."""
    if not isinstance(sk, str):
        raise fl.FeatureError('bad_request')
    try:
        si = int(sk, 16)
    except ValueError as e:
        raise fl.FeatureError('bad_request') from e
    if si not in OUTFIT_SLOTS:
        raise fl.FeatureError('not_offered')
    return si


def _choice(choice):
    """The Saved-outfits edit -> ({who: [outfit ids to add, in outfitdata's order]}, {who: [slot ints to clear]},
    {who: {outfit id: slot int}}). Per character ('lucia', 'jason') the value is one of:
        [outfit ids] | 'all'                           the outfits to add, each into an empty outfit slot
        {'add': [ids] | 'all', 'clear': [slot keys], 'place': {id: slot key}}
                                                       the same add, the outfit slots to empty first, and the slot an
                                                       added outfit goes into (one that is empty or being cleared)
    A bare list or 'all' is the add on its own, so the older {'lucia': [ids]} / 'all' shape still parses. A slot key is
    one of outfitdata.OUTFIT_SLOTS (8 hex digits, '0x' optional); a place names an outfit being added, one a slot, and
    never HIDDEN (not_offered: the game wouldn't list the outfit there)."""
    if not isinstance(choice, dict) or set(choice) - set(ORDER):
        raise fl.FeatureError('bad_request')
    adds, clears, places = {}, {}, {}
    for who, _ in sorted(ENTRIES, key=lambda x: NTH[x[0]]):       # Lucia, then Jason
        spec = choice.get(who)
        if spec is None:
            continue
        if isinstance(spec, dict):
            if set(spec) - {'add', 'clear', 'place'}:
                raise fl.FeatureError('bad_request')
            add, clear, place = spec.get('add'), spec.get('clear'), spec.get('place')
        else:
            add, clear, place = spec, None, None
        ids = []
        if add == 'all':
            ids = [i for i in ORDER[who] if not BY_ID[i].get('story')]     # the story outfits only one by one (STORY OUTFITS)
        elif add is not None:
            if not isinstance(add, list) or not all(isinstance(x, str) for x in add):
                raise fl.FeatureError('bad_request')
            for x in add:
                if x in RETIRED and RETIRED[x][0] == who:
                    continue                                    # no longer offered: left out (retired_picks)
                if BY_ID.get(x, {}).get('who') != who:
                    o = BY_ID.get(x)
                    raise fl.FeatureError('not_offered', "Saved outfit %s can't be given to %s" % (
                        "'%s' (%s)" % (o['name'] or 'Outfit', x) if o else x, NAME[who]))
            ids = [i for i in ORDER[who] if i in set(add)]
        if ids:
            adds[who] = ids
        if clear is not None:
            if not isinstance(clear, list):
                raise fl.FeatureError('bad_request')
            slots = [_slot_key(sk) for sk in clear]
            if slots:
                clears[who] = sorted(set(slots), key=OUTFIT_ORDER.index)
        if place is not None:
            if not isinstance(place, dict) or not all(isinstance(i, str) for i in place):
                raise fl.FeatureError('bad_request')
            pl = {i: _slot_key(sk) for i, sk in place.items() if i not in RETIRED}
            hid = [i for i, sk in pl.items() if sk == HIDDEN]
            if hid:
                o = BY_ID.get(hid[0])
                raise fl.FeatureError('not_offered', "Saved outfit %s can't go in outfit slot 0x%08x, which the game's wardrobe doesn't list" % (
                    "'%s' (%s)" % (o['name'] or 'Outfit', hid[0]) if o else hid[0], HIDDEN))
            if set(pl) - set(ids) or len(set(pl.values())) != len(pl):    # a place for an outfit not added, or two in a slot
                raise fl.FeatureError('bad_request')
            if pl:
                places[who] = pl
    return adds, clears, places


def retired_picks(choice):
    """The picks in a Saved-outfits edit that are no longer offered (RETIRED), {who: [names]}, for the note savedit.apply
    adds; {} when there are none or the edit isn't one _choice reads."""
    out = {}
    if not isinstance(choice, dict):
        return out
    for who, spec in choice.items():
        add = spec.get('add') if isinstance(spec, dict) else spec
        if isinstance(add, list):
            names = [RETIRED[x][1] for x in add if isinstance(x, str) and RETIRED.get(x, ('',))[0] == who]
            if names:
                out[who] = names
    return out


def classify(b, choice):
    """What applying `choice`'s adds to save `b` would do with each outfit: ([(who, id)], ['add' | 'has' |
    'slot_in_use']), nothing written. copyedits.py keeps the outfits another save can take; clears and places are a
    save's own thing and aren't copied, so they are left out here. 'add' only for as many outfits as the save has room
    for (empty outfit slots, up to LIMIT filled), in outfitdata's order, as apply places them. outfits_layout for a save that can't take any."""
    adds, _clears, _places = _choice(choice)
    entries = [(who, i) for who in sorted(adds, key=lambda w: NTH[w]) for i in adds[who]]
    if not entries:
        return entries, []
    t = fl.Save(b).text(SEC)
    spans = _layout(t)
    states = {who: _plan(_slots(t, spans[who]), adds[who], (), {})[1] for who in adds}
    return entries, [states[who][i] for who, i in entries]


def _verify(t, t2, writes):
    """The section read back: laid out as before, and the old one with exactly the planned slot records replaced
    (outfits written and slots cleared alike), nothing else changed. writes is {who: {slot int: record bytes}}."""
    spans = _layout(t2)
    old, new = json.loads(t), json.loads(t2)
    entries = old[fl.CODE][fl.key(SEC)][K_PLAYERS]
    for who, h in ENTRIES:
        e = next(x for x in entries if x['$key'] == '0x%08x' % h)
        for slot, rec in writes.get(who, {}).items():
            if slot not in OUTFIT_SLOTS:
                raise fl.FeatureError('verify_failed')
            e[K_OUTFITS][SLOTS.index(slot)] = json.loads(rec)
            if t2[spans[who][slot][0]:spans[who][slot][1]] != rec:
                raise fl.FeatureError('verify_failed')
    if new != old:
        raise fl.FeatureError('verify_failed')


def apply(b, choice):
    """choice: per character ('lucia', 'jason') one of
        [outfit ids] | 'all'                           add those saved outfits, each into an empty outfit slot
        {'add': [ids] | 'all', 'clear': [slot keys], 'place': {id: slot key}}
                                                       add those, and/or empty those outfit slots first, and put an added
                                                       outfit into the slot named for it
    -> (new bytes, log). The older {'lucia': [ids]} / 'all' shape still works (a bare list or 'all' is the add on its
    own). Clears are applied before adds, so clearing a slot and placing an outfit into it replaces what it held. Where
    an outfit without a place goes: the first empty (or cleared) listed outfit slot in the save's order (WHERE AN OUTFIT GOES);
    an outfit already in the save, or with no empty slot left or LIMIT filled (THE 10-OUTFIT LIMIT), is skipped. The chosen outfits'
    catalogue garments the character lacks are added first (items.apply); then, for every slot whose record must change
    (clearing an already-empty slot or writing what a slot already holds writes nothing), the one record is rewritten in
    place and the section is re-parsed and verified to be the original with exactly those records changed."""
    adds, clears, places = _choice(choice)
    if not adds and not clears:
        return b, []
    t0 = fl.Save(b).text(SEC)
    spans0 = _layout(t0)
    worn, kept = _worn(t0), {}                                     # THE OUTFIT BEING WORN: never cleared or replaced
    for who in list(clears):
        if worn.get(who) in clears[who]:
            kept[who] = worn[who]
            clears[who] = [sl for sl in clears[who] if sl != worn[who]]
    # the records to actually rewrite, {who: {slot: new bytes}}: a write whose record equals the one already there is
    # dropped (clearing an empty slot, or an outfit replaced by itself, changes nothing)
    writes, added = {}, []
    odd_cleared, have = {}, {}                                    # have: PIECES ONLY AN OWNER CAN WEAR
    for who in sorted(set(adds) | set(clears), key=lambda w: NTH[w]):
        recs = _slots(t0, spans0[who])
        odd_cleared[who] = sorted('%08x' % sl for sl in unknown_slots(recs) if sl in clears.get(who, ()))
        have[who] = _have(b, who) if any(i in OWNED_ONLY for i in adds.get(who, ())) else None
        target, _, where = _plan(recs, adds.get(who, []), clears.get(who, ()), places.get(who, {}), have[who])
        for slot, rec in target.items():
            if rec != recs[slot]:
                writes.setdefault(who, {})[slot] = rec
        for i, slot in where.items():
            if target[slot] != recs[slot]:
                added.append((who, BY_ID[i], slot))
    if not writes:
        return b, []
    log_kept = [{'what': 'outfits', 'label': 'Outfit slot %08x kept: it is the outfit %s is wearing' % (sl, NAME[who]), 'from': '',
                 'to': 'kept', 'character': who, 'kept': '%08x' % sl} for who, sl in sorted(kept.items(), key=lambda x: NTH[x[0]])]
    added.sort(key=lambda x: (NTH[x[0]], ORDER[x[0]].index(x[1]['id'])))
    # 1. the garments the Wardrobe can add for the outfits being written, through its own add path; refused, nothing written
    plan, need, lacking = {}, {}, {}
    for who, o, _ in added:
        plan.setdefault(who, []).append(o)
    for who, os_ in plan.items():
        gs = []
        for o in os_:
            gs += [g for g, _ in o['kits'] if _catalog(g, who) and g not in gs]
        if gs:
            need[who] = gs
    log, b1 = [], b
    if need:
        _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
        for who, gs in need.items():
            st = items._State(invs[NTH[who]], who)                # inventory_damaged or items_layout: refused
            miss = [g for g in gs if int(g, 16) not in st.have]
            if miss:
                lacking[who] = miss
        if lacking:
            b1, ilog = items.apply(b, {'add': [{'owner': who, 'item': g} for who in sorted(lacking, key=lambda w: NTH[w])
                                               for g in lacking[who]]})
            for x in ilog:
                if x.get('what') == 'items' and x.get('character'):     # not the variants' unlock line (weaponunlocks.py)
                    x['label'] = 'Items added for saved outfits (%s)' % NAME[x['character']]
            log += ilog
    # 2. the records, rewritten in the section's text from the last to the first, so every span found stays put
    s = fl.Save(b1)
    t = s.text(SEC)
    if t != t0:
        raise fl.FeatureError('verify_failed')
    spans = _layout(t)
    t2 = t
    for a, z, new in sorted(((spans[who][slot] + (rec,)) for who, w in writes.items() for slot, rec in w.items()),
                            key=lambda x: -x[0]):
        t2 = t2[:a] + new + t2[z:]
    _verify(t, t2, writes)
    s.set_text(SEC, t2)
    out = s.build()
    first = True
    for who in sorted(set(writes) | set(plan), key=lambda w: NTH[w]):
        cleared = sorted('%08x' % slot for slot, rec in writes.get(who, {}).items() if rec == empty_text(slot))
        if cleared:
            log.append({'what': 'outfits', 'label': 'Saved outfit slots cleared (%s)' % NAME[who], 'from': '',
                        'to': len(cleared), 'character': who, 'cleared': cleared,
                        **({'unknownCleared': odd_cleared[who]} if odd_cleared.get(who) else {}),
                        **({'bytes': len(t2) - len(t)} if first else {})})
            first = False
        os_ = [(o, slot) for w, o, slot in added if w == who]
        if os_:
            gone = {o['id']: left_out(o, have.get(who)) for o, _ in os_ if left_out(o, have.get(who))}
            notitems = sum(1 for o, _ in os_ for g, _ in o['kits'] if not _catalog(g, who) and g not in gone.get(o['id'], ()))
            log.append({'what': 'outfits', 'label': 'Saved outfits added (%s)' % NAME[who], 'from': '', 'to': len(os_),
                        'character': who, 'outfits': [o['id'] for o, _ in os_], 'names': [o['name'] for o, _ in os_],
                        'slots': ['%08x' % slot for _, slot in os_],
                        'garments': sum(len(o['kits']) - len(gone.get(o['id'], ())) for o, _ in os_),
                        'itemsAdded': len(lacking.get(who, [])), 'notItems': notitems,
                        **({'leftOut': gone} if gone else {}),
                        **({'bytes': len(t2) - len(t)} if first else {})})
            first = False
    return out, log + log_kept
