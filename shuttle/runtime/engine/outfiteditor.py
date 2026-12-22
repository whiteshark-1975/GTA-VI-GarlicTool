# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""The Custom Outfit Editor (Save Garage feature module, the Wardrobe and gear section's "Outfit editor" part,
experimental): read what each character wears and holds in its 11 saved-outfit slots, and rewrite one or more of those
slots with a chosen list of garments, a name label and the flag.

TESTED ON A PS5 (Discord, 5 Dec 2026, Save Garage 1.50.0): pxrpxo added a police belt and gloves to Lucia's bunny
pyjamas (Overnight Charges) with the editor and wore the outfit in the game (photo of the TV): "that fit is just default
pyjamas outfit that was added last update, but i added police belt and gloves", "all within save garages app". Which
belt and gloves isn't known: if they were the police duty belt ccffceef and the black gloves e91b96f1, an unowned
piece doesn't hide an outfit by itself (UNOWNED below). The 1.51.0 checks added since then aren't tested on a PS5.
Still experimental: one player's test.

WHAT A SAVED OUTFIT IS (outfits.py's docstring has the full layout; docs/outfit-notes.md the evidence)
  One SavedOutfits record a slot: {"$key": slot, IncludedKits [{KitName: garment, StateName: state}], KitPedDefinitions
  [], WardrobeName {label}, flag (a small number)}. The editor only ever writes that exact shape (outfits.record_text), into one of
  the 11 outfit slots (outfitdata.OUTFIT_SLOTS), never the game's 20 own slots, never the outfit being worn, never
  ActiveOutfitSlot / PreferredActiveOutfitSlot.

WHAT IS EDITABLE, AND WHAT COUNTS AS EVIDENCE
  * A garment is accepted when this character can have it: an item-catalogue wardrobe item (list 4) for this character,
    or a garment the game itself wrote into one of this character's 31 records in this save, or into a bundled outfit
    for this character (outfitdata). Anything else is 'unverified_garment', never written: a hash nothing shows the game
    writing is a value the game never wrote, and one piece the game rejects hides the whole outfit (below). A catalogue
    item for the other character is 'not_compatible' (never written).
  * Garments a PS5 showed hiding a whole saved outfit for that character (equip.HIDES) are 'hides_outfit', never written.
  * Two garments at one wardrobe slot are 'slot_clash', never written: in the owner's 23 game-written saves (dev_scratch,
    backups, research_scratch/leonida, timestamps, ps5test-145) none of the 1,431 records (outfit and game slots, 6,204
    kits) and none of the 34 bundled outfits has two garments at one slot, and on a PS5 two lower-body pieces in one
    saved outfit hid it. A garment's slot is its wardrobe row's in this save, else the catalogue's; costume pieces with
    neither are not compared. One exception (1.57.0, TIGHTS UNDER UNDERWEAR below): Lucia's fishnet tights with one
    pair of briefs, bikini bottoms or a thong, which the game draws on two layers.
  * A garment's StateName must be one this garment has somewhere in that evidence; a garment never seen worn gets
    equip.state_for's answer (BASE only where every garment seen at its slot is BASE), or the one state the other colours
    of its model have in that evidence (family_state, 1.51.0), or a state the game's own outfit definitions give it
    (wearstates, game_states, 1.51.0: the item itself, or the other colours of its model on one drawing in one state).
    Otherwise 'unknown_state' (or 'untested_state', UNTESTED below). A
    StateName no record of this save, no bundled outfit and no known word (equip.STATES) has at all is 'bad_state',
    never written (a value the game never wrote).
  * A garment and state in PS5_SEEN, worn in a saved outfit on a PS5, are accepted for that character as well.
  * The name (WardrobeName) is a hash of a game text label, not free text: it must be a label this character's records
    already use, a bundled outfit's label, or the game's generic "Outfit" (0xcbe62f7c). A mission's text key the game
    has a title for (gamelabels.OWNER_LABELS, the kind of label the nine 'leonida' outfits carry, shown by name on a PS5)
    is 'unknown_label'; any other hash is 'bad_label', never written. A record
    with garments must have a name (no game-written save shows one without); one without garments may (game-written saves
    hold such records, outfits.py), and no name and no garments is the empty record.
  * The flag ($0xd690d968, meaning unknown: 0 mostly, 1 in two bundled outfits, 2-3 reported) may be non-zero only where the
    slot already has that value or the whole record is an exact copy of a record this character has in the save or a
    bundled outfit; otherwise 'unverified_flag', never written (the owner's game-written saves hold only 0, the bundled
    outfits 0 and 1; 2 and 3 are reported from a contributor's saves). 0-999 (outfits.RECORD's range); anything else is
    bad_request.
  ALLOWING GARMENTS THE GAME HASN'T WRITTEN FOR THIS CHARACTER (1.51.0, per outfit, experimental)
  A slot's target may carry 'allowUnwritten': true (the page's "Allow garments the game hasn't written for this
  character (experimental)", asked for by a player who dresses Lucia in another character's clothes with a PC mod menu,
  where the game hides or drops them on reload). For that slot only, a garment that would be 'unverified_garment' (no
  catalogue item for this character, never written for this character in this save or a bundled outfit) is written,
  as 'unwritten_garment' in the check and the log; its StateName must still be one the game writes (bad_state
  otherwise), and the unknown_state such a garment always gets is covered by the same override. Still refused, override
  or not: equip.HIDES for either character ('hides_outfit': a piece a PS5 showed hiding a whole outfit),
  garmentdrops.DROPPED ('garment_dropped': the 934 garments the owner's PS5 dropped after a load,
  research_scratch/leonida/notes/garments-rejected.json; 1.55.0: but the 27 masks offered to try on, TRY ON below), a catalogue item for the other character ('not_compatible':
  the other body), two garments at one slot and every other check above. The game may hide the whole outfit or drop
  the piece when the save loads: that is what the player saw on PC, and the page says so next to the switch.
  acknowledgeUnverified lets unknown_state and unknown_label through (a word or a title the game uses, on a garment or
  outfit it wasn't seen on), and the preview says so; everything else above, bad shapes and layout problems are never
  let through.

UNTESTED: A CATALOGUE PIECE WHOSE WAY OF WEARING NOTHING SHOWS (1.51.0, per character, experimental)
  Some of a character's catalogue wardrobe items have no StateName in any evidence above: never worn in this save or a
  bundled outfit, at a slot whose garments use states other than BASE, no other colour of the model worn, nothing in the
  game's outfit definitions (Evidence.untested; the page marks them "Not tested yet"). A character's 'allowUntested':
  true (the page's "Allow pieces with an untested way of wearing (experimental)") writes such a piece in its guess
  (Evidence.guess: the state most used by the other colours of its model in the game's outfit definitions, where they
  disagree, and in this save, else BASE) or in BASE, as 'untested_state' in the check and the log. Any other state stays
  'unknown_state'. Still refused: equip.HIDES ('hides_outfit', checked first) and every other check. The game may hide
  the outfit or show the piece another way: no PS5 has shown these states on these pieces.

UNOWNED: A PIECE THE CHARACTER DOESN'T OWN AND CAN'T BE GIVEN (1.51.0, experimental, not tested on a PS5)
  A player's 7-garment Lucia outfit (Discord, 1.50.0) was hidden in the game. Three of its pieces were costume pieces
  she didn't own and that have no wardrobe item to give her: the Cartel Heist neck gaiter 796bab68 (from the bundled
  The Cartel Heist), the black gloves e91b96f1 (Colossus, Police) and the police duty belt ccffceef (Police). On a PS5
  such pieces showed inside the game's own outfits they come from (docs/outfit-notes.md, garments.py: 'Part of
  Lucia's Police (PS5 test)'), never mixed into another outfit. So a garment that isn't in the character's wardrobe
  and isn't a catalogue item for it (Evidence.ownable) is 'unowned_garment', never written, unless the record holds the
  whole game outfit it comes from (every garment of one of this save's records or of a bundled outfit:
  that is how the bundled outfits and "Copy into a new outfit" write them), or the slot held that piece already in this
  save (1.52.0, below). The slot's allowUnwritten lets it through as 'unwritten_garment'. Whether an unowned piece is what hid that outfit isn't proven: it is the one thing the
  hidden outfit had that the PS5-tested ones don't. Catalogue items the character lacks are still added first (below).
  KEPT PIECES (1.52.0, Discord, 1.51.0): a player took one piece off a game (mission) outfit in its own slot, and Save
  failed with only 'save_unowned_garment 05040263': without that piece the record no longer held the whole game outfit,
  so the costume piece left in it became unowned_garment. A costume piece the slot's record already holds in this save
  (the record before the edit, which the game keeps: a record it rejects it writes back without garments, LEFTOVERS in
  outfits.py) stays writable in that slot, so taking pieces off an outfit never refuses the ones left. It isn't
  allowed into another slot, and only unowned_garment is relaxed: hides_outfit, garment_dropped (the PS5-proven
  refusals), not_compatible, bad_state and slot_clash are checked as before. Not tested on a PS5: such an outfit is a
  part of a game outfit, which no PS5 has shown yet.

  PIECES ONLY AN OWNER CAN WEAR (1.57.0, outfits.py): a garment of the game's item database that Save Garage can't
  give (outfits.owned_only: the shop's Body Armor vest and its colours) gets no pass from a whole outfit while the
  character doesn't own it, so it is 'unowned_garment' (or 'unwritten_garment' with the slot's allowUnwritten): Lucia's
  Cartel Heist with her vest, which she hadn't bought, never showed. A bundled or story outfit without such pieces
  counts as whole too (the record Saved outfits writes then), and a slot that already holds the piece keeps it.
  1.57.0: the Wardrobe offers the vest's other colours and the chest guards one at a time (items.OWNER_ONLY); an outfit
  holding one still doesn't add it (ownable, WHAT IT CHANGES), so it is the player's choice in the Wardrobe first.

LAYERS: TWO PIECES IN THE BOTTOMS AREA (1.53.1, the page's picker only; nothing above changes)
  The page's 3D picker files every lower-body garment under one body part ('bottom'), so picking a skirt took the
  fishnets off, though the engine never refused the pair (pxrpxo, PS5, 1.53.0: a skirt added by code over fishnets was
  worn in the game). The game's own rule is one garment a wardrobe slot (slot_clash above): the bottoms area is three
  slots, slotid_wardrobe_lower_layer_02 (trousers, jeans, shorts, skirts, leggings, dresses, rompers),
  slotid_wardrobe_undergarments_lower (tights, fishnets, briefs, thongs, bikini bottoms) and slotid_wardrobe_footwear_01
  (sports socks). The game wears a lower_layer_02 piece over an undergarments_lower one in its own outfits and in
  game-written saves (the owner's 33 saves and backups, 1,709 records, and the 441 bundled and story outfits, Dec 2026):
  the Cooties romper over the fishnets 5d61ba5b (a game outfit, seen on a PS5), cargo and tube skirts, a mini dress,
  cargo and track trousers and cargo shorts over briefs, thongs and bikini bottoms; and sports socks under shorts,
  leggings, jeans, cargo, dress and track trousers. None of those records has two lower_layer_02 pieces (a skirt over
  leggings) or two undergarments_lower pieces (fishnets with a thong; 1.57.0 allows that pair, TIGHTS UNDER UNDERWEAR
  below). LAYERS is those slot pairs, sent to the page as
  'layers'; the page keeps both pieces of such a pair and still replaces a piece at the same slot. check() is
  unchanged: it already accepts such a pair (two slots).

TIGHTS UNDER UNDERWEAR (1.57.0, check() and the page's picker)
  Players on Discord (comeoutside, vxnv) couldn't save Lucia in a bikini or underwear with her Fishnet Tights 5d61ba5b
  (slot_clash), though another player wears that in the game. Both sit at slotid_wardrobe_undergarments_lower, but the
  game draws them on two layers: tights (basebottomstights) on layer 9583343f, briefs, bikini bottoms, G-strings, tangas
  and thongs (undies*) on 397a7c2f, the layer of every such piece in Lucia's own game outfits (SixNG ped-look of the
  owner's game files, Dec 2026). And the game's own outfits for other characters on Lucia's body
  (fr1) wear the two together: Vicki's beach look (cs_vicki 81c6e6d6, 5b7e9a46) fishnet stockings 18b3299a over swim
  bottoms 54451fcd, Annabelle's (cs_annabelle da6916ad) stockings 87cbd03d with the VCIA Takedown swim briefs e6756d72,
  one of Lucia's own catalogue pieces, and stockings with a G-string (cs_annabelle 918b04f2, bed35f82; cs_baelux 184a4384,
  a77ee42f). The model of Lucia's fishnets (basebottomstights_fr1_002) is on that same layer 9583343f in Baelux's and Jada
  Watts's outfits. None of the owner's saves and backups (70 files, 2,726 records with garments, Dec 2026) has the pair:
  no record there has two pieces at one slot. So two pieces at undergarments_lower are no clash when one is in TIGHTS
  and the other in UNDIES (Lucia's catalogue pieces of those models); anything else there stays a slot_clash: two
  undies, two tights, and leggings (basebottomssports, drawn on the trousers' layers) with either, which no game outfit
  wears. Jason's basebottomstights leggings aren't in TIGHTS: no game outfit on his body (mr1) shows the layering. Sent to
  the page as 'pieceLayers' ([TIGHTS, UNDIES]), so the picker keeps the tights when underwear is put on (and the other
  way round). Not tested on a PS5 through Save Garage.

TRY ON: OTHER CHARACTERS' PIECES (1.53.1, experimental, not tested on a PS5)
  items.TRY_ON lists pieces of other characters' clothes the page's picker offers to try on (the Costume Bondage suit
  c98f25b5, made for Jason's body). They are no catalogue item and nothing of this character's shows the game writing
  them, so they are 'unverified_garment' (refused, the piece in .detail) unless the slot's allowUnwritten lets them through
  as 'unwritten_garment', as any piece added by code; nothing else about them is relaxed. On the other character they are
  'not_compatible' (never written): the model is made for the other body. 1.54.0: 76 more, Jason's and Lucia's
  (tryonpieces.py: the Mascot costume's other colours and heads, animal masks, a mermaid tail, uniforms), the same way.
  1.57.0 (OTHER BODY): a costume piece that is in no catalogue and no try-on list and that only the other character's
  game outfits hold (outfitdata: the Mascot outfit's suit 6df7e091 and head b6f2da7a are only in Jason's, as their
  models are made for his body) is 'not_compatible' on the other character too, the outfit's allowUnwritten or not, unless this save
  shows the game writing it for that character (a piece a PS5 showed hiding an outfit stays 'hides_outfit'). Before, allowUnwritten let Jason's Mascot suit into Lucia's outfit
  (Discord asked for the suit on Lucia: the game has no Lucia model of it, tryonpieces NO MASCOT COSTUME FOR LUCIA). No
  game outfit, ready-made or costume look holds a piece of the other body.
  1.55.0: masks (tryonpieces.py MASKS): other characters' ski masks, neck gaiters, diving masks and tactical masks, and
  the 27 masks the owner's PS5 dropped from the wardrobe after a load (tryonpieces.DROPPED_OK, garmentdrops.DROPPED).
  That test wore them as owned wardrobe rows, where masks come off anyway; the owner has since found masks stay on
  when the outfit is worn from the car trunk. So these 27, and only these, are written with the slot's allowUnwritten
  as 'unwritten_garment' instead of refused as 'garment_dropped'; every other dropped garment stays refused. Not
  tested inside an outfit on a PS5. The page says how to wear any outfit with a mask (outfits.mask_ids, MASK TIP).
  NOT SHOWN (1.57.0, GitHub #297): a try-on piece a player's console never showed on the character (tryonpieces.NO_SHOW:
  the orange Mascot suit 408405aa and its colour 7 tail 7fe398da, on an Xbox) is 'not_shown', a hard refusal like
  hides_outfit: never written, the slot's allowUnwritten or not. read() lists them per character ('noShow').

STORY OUTFITS (1.53.0, experimental, not tested on a PS5)
  The story outfits (outfitdata rows with 'story', built by tools/gen_gamewardrobe.py from the game's own looks) count
  as whole outfits and their labels as bundled labels, as the other bundled outfits do, so one written whole (Saved
  outfits' Story outfits, or the same garments here) keeps its costume pieces. Their garments' states are evidence only
  for those garments (story_states): a garment in a state a game look wears it in is not 'unverified_garment' or
  'unknown_state', and nothing else about the other garments' states changes.

WHAT IT CHANGES
  The garments the records will hold that are catalogue wardrobe items the character lacks are added to its wardrobe
  first (items.apply, as outfits.py does: an outfit can't hold a garment the character doesn't own and keep it). Then
  each changed record's text is replaced by the new record's in place, nothing re-serialised, and the section is re-parsed
  and compared with the original with exactly those records replaced (outfits._verify). Setting a slot to what it
  already holds writes nothing; so the same edit again changes nothing.

REFUSED (FeatureError, nothing written)
  outfits_layout (with .detail), bad_request, bad_hash, bad_state, bad_label, hides_outfit, slot_clash, not_offered (not an outfit slot),
  slot_unknown (1.53.0: a slot Save Garage doesn't know, outfits.py UNKNOWN SLOTS, set to anything but empty; emptying
  it is allowed, experimental), slot_worn (the slot is the
  character's ActiveOutfitSlot: the game usually wears a copy in its own slot, but can wear a saved outfit directly, as
  Lucia's "Crime Wave" in game-written saves; the outfit being worn is never rewritten), not_compatible, too_many_kits,
  unnamed_outfit, unverified_garment and unowned_garment (unless the slot allows them; with .detail, the garment), garment_dropped,
  not_shown (1.57.0, NOT SHOWN below), unverified_flag, unknown_state, unknown_label (the last two unless acknowledged;
  each of these refusals of one slot has .part 'outfitEditor' and .field '<who>:<slot hex>', _where),
  bad_export (an import that isn't this editor's export), items.apply's refusals, verify_failed.
"""
import json
import re

import equip
import featurelib as fl
import gamelabels
import garmentdata
import garmentdrops
import garmentnames
import items
import money
import outfitdata as D
import outfits as O
import tryonpieces
import wearstates

FEATURE = 'outfit_editor'
SEC = O.SEC
WHO = ('lucia', 'jason')
GENERIC = 0xcbe62f7c                                            # the game's "Outfit": the name of an outfit a player saves
BASE = equip.BASE
# the most garments one record may hold (pull request #115: 32 refused another editor's 48 and 49 garment presets). In
# the game-written saves on hand the 11 outfit slots hold at most 19 garments; the game's own slots, the same record
# shape in the same list, hold up to 56 in saves players sent and 64 in one third-party save (none holds 68). 60 stays
# within what the game writes in that list. Tested on the owner's PS5 (5 Dec 2026): records of 42 (Lucia) and 60
# (Jason) garments the game wrote in its own slot 3db5f65a of a game-written 100% save, copied into an empty outfit slot
# each, were listed and could be worn. The game listed them under its own name for them (Nudist), not "Outfit".
MAX_KITS = 60
EXPORT_FORMAT, EXPORT_VERSION = 'save-garage-outfit', 1
ENTRY = dict(O.ENTRIES)
BUNDLED_LABELS = {}
for _o in D.OUTFITS:
    if _o['name']:
        BUNDLED_LABELS.setdefault(int(_o['label'], 16), _o['name'])
BUNDLED = {w: [o for o in D.OUTFITS if o['who'] == w and not o.get('story')] for w in WHO}
# the story outfits (outfitdata 'story', 1.53.0: the game's own looks, STORY OUTFITS below): whole outfits and labels like
# the bundled ones, but their states are only evidence for those garments in those states (story_states)
STORY = {w: [o for o in D.OUTFITS if o['who'] == w and o.get('story')] for w in WHO}
# BARE / "Remove all clothing" (1.56.0, experimental, the page's one-click preset): the game's own Nudist outfit for
# this character, which is the closest valid bare look the game actually stores. There is no true "nothing equipped" the
# game keeps (an empty outfit record is not a worn state), so the preset writes the game's Nudist costume pieces, the
# flag-0 ones (outfitdata.py, "Undresses the character; the game may put underwear back after a load or cutscene"). They
# are a whole bundled game outfit (ev.whole_kits), so the not-owned rule leaves the costume pieces alone and the label
# "Nudist" is a bundled label: the preset goes through check() cleanly, with nothing to acknowledge. Reversible: pick
# clothing again, Undo, or "Put back the original". {who: {'kits': [[garment hex, state hex]], 'label': hex}}
BARE = {}
for _o in D.OUTFITS:
    if _o.get('name') == 'Nudist' and not _o.get('flag') and _o['who'] in WHO:
        BARE.setdefault(_o['who'], {'kits': [[g, s] for g, s in _o['kits']], 'label': _o['label']})
# BARE_PIECES (1.56.0): every garment the game's Nudist (bare) outfits use, both flags and both characters (hex). An
# outfit here that holds one relies on a bare/undressed look. A GTA VI game update whose note says it "fixed an issue
# causing player character models to become invisible" has, by several reports since, stopped such looks showing in the
# game and dropped them from the wardrobe. Save Garage only ever writes the game's own Nudist costume garments (a whole
# bundled outfit, so nothing unowned), not a fabricated invisible component value, so a normal outfit (no bare piece) is
# untouched; the page warns on the ones that hold a bare piece. Not tested on a PS5 on the updated game.
BARE_PIECES = sorted({g for _o in D.OUTFITS if _o.get('name') == 'Nudist' and _o['who'] in WHO for g, _ in _o['kits']})
# garment and StateName pairs seen in a saved outfit on marczukmichal's PS5 (issue #104), kept by the game after a save and load (3 Dec 2026), that the
# bundled outfits don't have: a tucked long-sleeved top and T-shirt, the black surgical mask, black tactical and sports gloves
PS5_SEEN = {'jason': {(0xf8511dd0, 0x7374b376), (0xfbb41b17, 0xcf0f312f), (0x6fa0a94b, 0x44e21c90), (0x7b3dc03d, 0x44e21c90),
                      (0xbe0ca13f, 0x44e21c90)}, 'lucia': set()}
# LAYERS (module docstring): pairs of wardrobe slots the game wears together in the bottoms area, which the page's picker
# keeps together instead of replacing one piece with the other (tests/test_outfit_layers.py checks the game data)
SLOT_LOWER = 0x7b3af719                                         # slotid_wardrobe_lower_layer_02
SLOT_UNDER_LOWER = 0x75eb6957                                   # slotid_wardrobe_undergarments_lower
SLOT_SOCKS = 0x74b680fb                                         # slotid_wardrobe_footwear_01
LAYERS = (frozenset((SLOT_LOWER, SLOT_UNDER_LOWER)), frozenset((SLOT_LOWER, SLOT_SOCKS)))
# TIGHTS UNDER UNDERWEAR (module docstring): at undergarments_lower, one piece of each set is no clash
# Lucia's Fishnet Tights (basebottomstights_fr1_002), drawn on the tights layer 9583343f
TIGHTS = frozenset((0x5d61ba5b,))
# Lucia's underwear and bikini bottoms at undergarments_lower (undiesgstring, undiesswimming, undiesthong), the layer 397a7c2f
UNDIES = frozenset((
    0xb31b16de, 0xa0bb721b, 0x97885fb5, 0x69318308, 0xad9d1171, 0xe78d82f5,  # undiesgstring_fr1_004
    0xe24dd101, 0x2f146a8d, 0x65efd847, 0x3cc685f5, 0xe6756d72,  # undiesswimming_fr1_004, _005
    0xa4e57279, 0x989459d7, 0x4651b553, 0x341810e0, 0xd888d9bb, 0x8770378f, 0x741290d4, 0x2324eef2,  # undiesswimming_fr1_019
    0xb6ba92d3, 0x1db460c5, 0x0f85c468,
    0x33c695c7, 0x5ea4eb83, 0x50724f1e, 0x7a49a2cc, 0x6c1c0671, 0xf0ec9058, 0x03a335c5, 0xd4ffd87f,  # undiesswimming_fr1_024
    0xe7097c92, 0x178e531f,
    0x478f0b66, 0x77eeec25, 0x2b21528b, 0x5dda37fc, 0x41197e7b, 0xf85b6d00, 0xe23a40be, 0x07110953,  # undiesthong_fr1_005
    0x395aede6))
ACK_CODES = ('unknown_state', 'unknown_label')
ALLOWED_CODES = ('unwritten_garment', 'untested_state')  # written because the slot allows it (allowUnwritten) or the
                                                          # character's allowUntested (UNTESTED, module docstring)
HARD_CODES = ('not_compatible', 'hides_outfit', 'bad_state', 'unverified_garment', 'garment_dropped', 'unowned_garment',
              'not_shown')                                # one garment's, never written
HIDES_ANY = frozenset(g for v in equip.HIDES.values() for g in v)


# A garment's model: its internal name less the colour number (garment_s01_hoodiezip_fr1_008_016 is model
# garment_s01_hoodiezip_fr1_008 in colour 16), from the catalogue or the names found by hashing. Each colour of a model is
# an item of its own, with the same mesh: the way the game wears one colour is the way it wears the others.
_FAMILY = None


def _family(g):
    """The other colours of g's model (ints, g included), or ()."""
    global _FAMILY
    if _FAMILY is None:
        names = {}
        for i, e in items.ITEMS.items():
            if e.get('n'):
                names[i] = e['n']
        for h, v in garmentdata.FOUND.items():
            names.setdefault(int(h, 16), v[0])
        fam = {}
        for i, n in names.items():
            m = re.match(r'(garment_s01_[a-z0-9]+_[a-z0-9]+_\d+)_\d+$', n)
            if m:
                fam.setdefault(m.group(1), []).append(i)
        _FAMILY = {i: tuple(v) for v in fam.values() for i in v}
    return _FAMILY.get(g, ())


def _one_body():
    """{garment int: 'lucia' | 'jason'}: the pieces outside the catalogue that only one character's game outfits hold
    (outfitdata, bundled and story looks alike), so made for that body (1.57.0, OTHER BODY in the module docstring)."""
    by = {}
    for o in D.OUTFITS:
        for g, _ in o['kits']:
            by.setdefault(int(g, 16), set()).add(o['who'])
    return {g: next(iter(w)) for g, w in by.items() if len(w) == 1 and g not in items.ITEMS}


ONE_BODY = _one_body()


def _body(g):
    """Whose body a costume piece is made for (ONE_BODY), else None."""
    return ONE_BODY.get(g)


def _hex(v):
    return '%08x' % v


def _entry(doc, who):
    return next(e for e in doc[fl.CODE][fl.key(SEC)][O.K_PLAYERS] if e.get('$key') == '0x%08x' % ENTRY[who])


def _recs(entry):
    """{slot int: (kits [(garment, state)], label, flag)} of an entry's 31 records."""
    out = {}
    for r in entry[O.K_OUTFITS]:
        out[int(r['$key'], 16)] = ([(int(k[equip.K_KIT]['$data'], 16), int(k[equip.K_STATE]['$data'], 16)) for k in r[equip.K_KITS]],
                                   int(r['$0xce95106e']['$data'], 16), r['$0xd690d968'])
    return out


# 1.53.0 (speed): the PlayerAppearance text parsed once for the evidence of both characters and every step of a check
# (read only: nothing changes what it gives)
_parsed = fl.TextMemo(json.loads, size=3)


class _Evidence:
    """What this save (and the bundled outfits) show for one character: each garment's states, the labels in use, the
    records that exist, the wardrobe rows."""

    def __init__(self, t, inv_txt, who):
        self.who = who
        self.t = t
        doc = _parsed(t)
        self.entry = _entry(doc, who)
        self.recs = _recs(self.entry)
        self.states = {}
        self.whole = set()                                      # exact (kits, label, flag) records the game or a bundle has
        self.whole_kits = set()                                 # the same, garments only: a whole outfit of the game's
        # the outfit slots Save Garage doesn't know (outfits.py UNKNOWN SLOTS): no game wrote them as far as anything
        # shows, so their garments, states and records are no evidence, and only a clear may be written there
        self.unknown = {slot for slot, (kits, label, flag) in self.recs.items()
                        if slot in O.OUTFIT_SLOTS and not label and (kits or flag)}
        for slot, (kits, label, flag) in self.recs.items():
            if slot in self.unknown:
                continue
            for g, s in kits:
                self.states.setdefault(g, set()).add(s)
            self.whole.add((tuple(kits), label, flag))
            self.whole_kits.add(frozenset(g for g, _ in kits))
        for o in BUNDLED[who]:
            kits = [(int(g, 16), int(s, 16)) for g, s in o['kits']]
            for g, s in kits:
                self.states.setdefault(g, set()).add(s)
            self._add_whole(o, kits)
        self.story_states = {}                                  # STORY OUTFITS: the game's own looks
        for o in STORY[who]:
            kits = [(int(g, 16), int(s, 16)) for g, s in o['kits']]
            for g, s in kits:
                self.story_states.setdefault(g, set()).add(s)
            self._add_whole(o, kits)
        # every StateName the game is known to write: the known words, and each state of this character's records, its
        # bundled outfits and the PS5 pairs. A state outside it is bad_state (never written)
        self.known_states = (set(equip.STATES) | {x for v in self.states.values() for x in v} | {st for _, st in PS5_SEEN[who]}
                             | {x for _, sts in wearstates.GAME[who].values() for x in sts}
                             | {x for v in self.story_states.values() for x in v})
        self.labels = {GENERIC: 'Outfit'}
        for lab, name in BUNDLED_LABELS.items():
            self.labels.setdefault(lab, name)
        for slot, (kits, label, flag) in self.recs.items():
            if label:
                self.labels.setdefault(label, O.label_name(label))      # 1.52.0: a mission title the game's text has, too
        try:
            self.rows = equip._wardrobes(inv_txt).get(who, (None, []))[1]
            self.inv_ok = who in equip._wardrobes(inv_txt)
        except fl.FeatureError:
            self.rows, self.inv_ok = [], False
        self.rowmap = equip._row_slots(self.rows)
        self.owned = {i for i, _, _ in self.rows}
        self.worn = {i for i, _, f in self.rows if f}

    def _add_whole(self, o, kits):
        """A bundled or story outfit as a whole outfit of the game's: as bundled, and (1.57.0) without its OWNED_ONLY
        pieces, the record Saved outfits writes for a character who doesn't own them (outfits.py, PIECES ONLY AN OWNER
        CAN WEAR)."""
        drop = {int(g, 16) for g in O.OWNED_ONLY.get(o['id'], ())}
        for ks in ([kits, [k for k in kits if k[0] not in drop]] if drop else [kits]):
            self.whole.add((tuple(ks), int(o['label'], 16), o['flag']))
            self.whole_kits.add(frozenset(g for g, _ in ks))

    def catalog(self, g):
        """'mine' (a catalogue wardrobe item for this character), 'other' (for the other one) or None."""
        e = items.ITEMS.get(g)
        if not e or e['l'] != 4:
            return None
        return 'mine' if items.WHO_CODE[self.who] in e['c'] else 'other'

    def ownable(self, g):
        """Whether the character has, or can be given, a wardrobe item for this garment: a row in its wardrobe, or a
        catalogue wardrobe item for it (apply adds that one first). Unknown (True) when the wardrobe can't be read."""
        return not self.inv_ok or g in self.owned or (self.catalog(g) == 'mine' and g not in items.OWNER_ONLY)

    def garment(self, g, s, allow=False, whole=False, untested=False):
        """[problem codes] for one garment in an outfit of this character. allow: the slot's allowUnwritten (module
        docstring): an unverified garment becomes 'unwritten_garment', unless a PS5 showed it hiding an outfit or
        dropped it. whole: the garment comes with a whole game outfit the record holds (all of the garments of one of this
        save's records or of a bundled outfit), which the not-owned rule (UNOWNED, module docstring)
        leaves alone. untested: the character's allowUntested (UNTESTED, module docstring): an untested way of wearing
        a catalogue item never worn here becomes 'untested_state' when the state is its guess() or BASE."""
        if g in equip.HIDES.get(self.who, {}):          # never written (equip.HIDES)
            return ['hides_outfit']
        if s not in self.known_states:
            return ['bad_state']
        if (g, s) in PS5_SEEN[self.who]:
            return []
        cat = self.catalog(g)
        seen = self.states.get(g)
        story = self.story_states.get(g, ())
        if cat == 'other' and not seen and not story:
            return ['not_compatible']
        # TRY ON: another character's piece made for the other body. tryonpieces.BY_ID too: a piece no longer offered
        # (Vicki's dancer boots, GitHub #263, 1.57.0) left items.TRY_ON but is still made for Lucia's body only
        tw = items.TRY_ON.get(_hex(g), {}).get('who') or (tryonpieces.BY_ID.get(_hex(g)) or {}).get('who')
        if tw not in (None, self.who) and not seen and not story:
            return ['not_compatible']
        if cat is None and _body(g) not in (None, self.who) and g not in HIDES_ANY and not seen and not story:
            return ['not_compatible']                   # 1.57.0: a costume piece only the other body's game outfits hold
        if g in tryonpieces.NO_SHOW_INT:                # never written: a player's console never showed it (NOT SHOWN)
            return ['not_shown']
        out = []
        if cat is None and not seen and not story:
            if not allow:
                return ['unverified_garment']
            if g in HIDES_ANY:
                return ['hides_outfit']
            if g in garmentdrops.DROPPED and g not in tryonpieces.DROPPED_OK:   # MASKS: the dropped masks are try-on pieces
                return ['garment_dropped']
            return ['unwritten_garment']                # its state: only bad_state above, the override covers the rest
        if not whole and not self.ownable(g):           # a costume piece in a mix of the player's own (UNOWNED)
            if not allow:
                return ['unowned_garment']
            out.append('unwritten_garment')
        if s in story:                                  # a state the game's own look wears it in (STORY OUTFITS)
            pass
        elif seen:
            if s not in seen and s not in self.kind_states(g):  # 1.53.0: a hoodie in BASE in this save may be put hood down
                out.append('unknown_state')
        else:
            slot = equip._kit_slot(g, self.rowmap)
            st = None
            if slot is not None:
                st, _ = equip.state_for(self.t, self.who, g, slot, self.rowmap)
            if st != s and self.family_state(g) != s and s not in self.game_states(g) and s not in self.kind_states(g):
                out.append('untested_state' if untested and cat == 'mine' and s in (self.guess(g), BASE) else 'unknown_state')
        return out

    def game_states(self, g):
        """The StateNames the game's own outfit definitions give this garment (wearstates 'item': every state the game
        wears it in) or the other colours of its model, on one drawing, in one state ('model'); () otherwise."""
        k, sts = wearstates.GAME[self.who].get(g, (None, ()))
        return sts if k == 'item' else sts[:1] if k == 'model' else ()

    def kind_states(self, g):
        """The states the game's outfit definitions give every garment of g's kind, when it never wears that kind in
        BASE (equip.no_base: a pullover hoodie is worn hood down or up, 1.53.0); () otherwise."""
        return equip.kind_states(self.who, g) if equip.no_base(self.who, g) else ()

    def guess(self, g):
        """The state the page writes for an untested piece (UNTESTED): the one most used by the other colours of its
        model, in the game's outfit definitions (wearstates 'mixed') and in this save's evidence, else BASE."""
        c = {}
        k, sts = wearstates.GAME[self.who].get(g, (None, ()))
        for i, st in enumerate(sts if k else ()):
            c[st] = c.get(st, 0) + len(sts) - i
        for x in _family(g):
            if x != g:
                for st in self.states.get(x, ()):
                    c[st] = c.get(st, 0) + 1
        c = {st: n for st, n in c.items() if st in self.known_states}
        if not c and self.kind_states(g):               # the game never wears this kind in BASE: its usual state
            return self.kind_states(g)[0]
        return max(sorted(c), key=lambda st: (c[st], st == BASE)) if c else BASE

    def untested(self):
        """The catalogue wardrobe items of this character that garment() would mark 'unknown_state' in any state the page
        can pick for them (never worn here, at a slot whose garments use states other than BASE, no other colour of
        the model worn), hex: the page says "Not tested yet" on them before they are picked. equip.state_for's rule,
        with the records read once."""
        recs = equip._records(self.t, self.who)
        by_slot = {}
        for k, st in recs:
            by_slot.setdefault(equip._kit_slot(k, self.rowmap), set()).add(st)
        code, ps5 = items.WHO_CODE[self.who], {x for x, _ in PS5_SEEN[self.who]}
        out = []
        for g, e in items.ITEMS.items():
            if e['l'] != 4 or code not in e['c'] or g in self.states or g in ps5:
                continue
            slot = equip._kit_slot(g, self.rowmap)
            if slot is not None:
                seen = by_slot.get(slot, set()) | {int(x, 16) for x in equip.STATES_SEEN_BY.get(self.who, {}).get(slot, {})}
                if seen <= {BASE}:
                    continue
            if self.family_state(g) is None and not self.game_states(g) and not self.kind_states(g):
                out.append(_hex(g))
        return sorted(out)

    def guesses(self):
        """{garment: StateName}, hex, for each untested() piece: the state the page writes for it when the character's
        allowUntested is on (guess)."""
        return {h: _hex(self.guess(int(h, 16))) for h in self.untested()}

    def model_states(self):
        """{garment: StateName}, hex, for this character's catalogue wardrobe items never worn here whose model's other
        colours have one state (family_state), else that the game's outfit definitions give a state (game_states, its
        first), else, for a kind the game never wears in BASE, that kind's usual state (kind_states, 1.53.0: a hoodie
        hood down): the state the page writes when one is picked."""
        code, out = items.WHO_CODE[self.who], {}
        for g, e in items.ITEMS.items():
            if e['l'] == 4 and code in e['c'] and g not in self.states:
                st = self.family_state(g)
                if st is None and self.game_states(g):
                    st = self.game_states(g)[0]
                if st is None and self.kind_states(g):      # never worn in BASE by the game (a hoodie): its usual state
                    st = self.kind_states(g)[0]
                if st is not None:
                    out[_hex(g)] = _hex(st)
        return out

    def family_state(self, g):
        """The one StateName the other colours of g's model have in the evidence (1.51.0: the page's picker puts any
        colour on, and a colour never worn here had no evidence of its own), else None."""
        sts = {st for x in _family(g) if x != g for st in self.states.get(x, ())}
        sts |= {st for x, st in PS5_SEEN[self.who] if x != g and x in _family(g)}
        return next(iter(sts)) if len(sts) == 1 else None

    def component(self, g, s):
        """A garment as the page shows it: 'name' the game text or internal name where one is known (the catalogue's,
        else outfitdata.NAMES, else equip.EXTRA_NAMES: a catalogue row without a name falls through to them), 'label'
        and 'labelParts' its readable name (garmentnames: display only, never read by garment() or the checks)."""
        e = items.ITEMS.get(g) or {}
        slot = equip._kit_slot(g, self.rowmap)
        return {'id': _hex(g), 'state': _hex(s), 'name': e.get('t') or e.get('n') or D.NAMES.get(_hex(g)) or equip.EXTRA_NAMES.get(g),
                'label': garmentnames.label(g), 'labelParts': garmentnames.parts(g),
                'slot': _hex(slot) if slot else None, 'slotName': equip.SLOT_NAME.get(slot) if slot else None,
                'cat': e['cat'] if e else None, 'catalog': self.catalog(g), 'owned': (g in self.owned) if self.inv_ok else None,
                'worn': (g in self.worn) if self.inv_ok else None, 'seen': g in self.states}

    def shown(self):
        """{garment: [the StateNames it has somewhere in the evidence]}, hex."""
        out = {g: set(s) for g, s in self.states.items()}
        for g, s in PS5_SEEN[self.who]:
            out.setdefault(g, set()).add(s)
        return {_hex(g): sorted(map(_hex, s)) for g, s in sorted(out.items())}


# ---------------------------------------------------------------- read
def _take_off(t, ev, who, worn_elsewhere):
    """The also-worn items (hex) equip.apply takes off with takeOffKept (the page's "Take off"): catalogue clothing for
    this character, not the vest, whose wardrobe row at its own catalogue slot is flagged worn while the outfit worn
    doesn't hold it. Anything else (an item the catalogue doesn't know, the vest, a row at another slot) has no button,
    and equip.apply refuses it anyway. [] when the outfit worn can't be read the way equip.py reads it."""
    try:
        in_kits = {k for k, _ in equip._active(t, who)[1]}
    except fl.FeatureError:
        return []
    out = []
    for x in worn_elsewhere:
        h = int(x, 16)
        r = equip.resolve(h)
        if not r['known'] or r['kind'] == 'vest' or who not in r['who'] or h in in_kits:
            continue
        slot = int(r['slot'], 16)
        if any(i == h and sl == slot and f for i, sl, f in ev.rows):
            out.append(x)
    return out


def read(b):
    """For the page (GET /api/outfit-editor): per character the outfit it has on ('current': its slot, the preferred
    slot, its garments, the wardrobe rows flagged worn that aren't among them, which the game keeps elsewhere, and
    'takeOff', those of them equip.py can take off), its 11
    outfit slots in the game's order (garments, label and its name where known, flag, empty, 'leftover' (a name and no
    garments other than "Outfit": free for an outfit, as outfits.py counts it, LEFTOVERS), 'listed': False for
    outfits.HIDDEN, the slot the game's wardrobe doesn't list), the labels it may use,
    the StateNames the page offers (every one seen for this character and every one with a known word), 'shown' (each
    garment's StateNames in the evidence), 'owned' (the garments in its wardrobe, None when it can't be read) and
    'wholeOutfits' (the garment lists of the game's own outfits, UNOWNED), 'untested' (Evidence.untested),
    'modelStates' (Evidence.model_states), 'guessStates' (Evidence.guesses), 'unknown' and 'pieces' per slot and
    'unknownSlots' ([{'slot', 'number', 'pieces'}]: the slots Save Garage doesn't know, outfits.py UNKNOWN SLOTS, which
    can only be emptied), and 'problem'/'problemDetail' when PlayerSavedOutfits can't be edited at all. 'trunkPieces'
    (1.53.0): the garments Saved Outfits takes off and a car trunk keeps (outfits.trunk_ids), for the page's tip. 'maskPieces'
    (1.55.0): those that are masks or face covers (outfits.mask_ids), for the page's car trunk tip (MASK TIP). 'layers'
    (1.53.1): LAYERS, the wardrobe slot pairs the picker keeps together. 'pieceLayers' (1.57.0): [TIGHTS, UNDIES], one
    piece of each the picker keeps together at one slot (TIGHTS UNDER UNDERWEAR). 'armourPieces' (1.56.0): torso armour other than
    the shop's vest (outfits.armour_ids), for the page's ARMOUR TIP. 'barePreset' (1.56.0): the game's Nudist look for
    this character ({'kits', 'label'} | None), what the Outfit editor's "Remove all clothing" writes into a slot (BARE).
    'barePieces' (1.56.0): every garment the game's Nudist (bare) outfits use (BARE_PIECES, see its note), so the page
    can warn on "Remove all clothing" and on any outfit holding one that a recent game update may stop showing.
    'notShown' (1.57.0): tryonpieces.NOT_SHOWN, {character: [garments]} the game doesn't show on that character (Vicki's
    dancer boots on Lucia, GitHub #263), no longer offered, so the page notes an outfit that holds one. 'noShow' per
    character (1.57.0): tryonpieces.NO_SHOW_IDS, the offered pieces a player's console never showed (NOT SHOWN), which
    check() refuses as 'not_shown', so the pickers flag them before the check runs."""
    s = fl.Save(b)
    try:
        t = s.text(SEC)
    except money.SaveError:
        t = None
    inv = s.text(money.SEC_INV)
    problem = detail = None
    try:
        if t is None:
            raise O._bad('the PlayerAppearance section (9653b39d) is missing from this save')
        O._layout(t)
    except fl.FeatureError as e:
        problem, detail = 'outfits_layout', getattr(e, 'detail', None)
    chars = []
    for who in WHO:
        c = {'key': who, 'problem': problem, 'problemDetail': detail, 'current': None, 'slots': [], 'labels': [], 'states': [], 'shown': {}}
        if t is None:
            chars.append(c)
            continue
        try:
            ev = _Evidence(t, inv, who)
        except (KeyError, ValueError, TypeError, StopIteration, IndexError):
            c['problem'] = c['problem'] or 'outfits_layout'
            chars.append(c)
            continue
        act = int(ev.entry[equip.K_ACTIVE]['$data'], 16)
        pref = int(ev.entry['$0x8272bc03']['$data'], 16)
        kits = ev.recs.get(act, ([], 0, 0))[0]
        c['current'] = {'slot': _hex(act), 'preferred': _hex(pref), 'kits': [ev.component(g, st) for g, st in kits],
                        'wornElsewhere': [_hex(i) for i, _, f in ev.rows if f and i not in {g for g, _ in kits}]}
        c['current']['takeOff'] = _take_off(t, ev, who, c['current']['wornElsewhere'])
        for slot in O.SLOTS:
            if slot not in O.OUTFIT_SLOTS:
                continue
            k, label, flag = ev.recs[slot]
            c['slots'].append({'slot': _hex(slot), 'empty': not k and not label and not flag, 'leftover': not k and label not in (0, GENERIC),
                               'unknown': slot in ev.unknown, 'pieces': len(k),
                               'label': _hex(label),
                               'labelName': ev.labels.get(label) if label else None, 'flag': flag,
                               'kits': [ev.component(g, st) for g, st in k], 'listed': slot != O.HIDDEN})
        c['unknownSlots'] = [{'slot': _hex(sl), 'number': n, 'pieces': len(ev.recs[sl][0])}
                             for n, sl in enumerate((x for x in O.SLOTS if x in O.OUTFIT_SLOTS), 1) if sl in ev.unknown]
        c['labels'] = [{'hash': _hex(h), 'name': n} for h, n in sorted(ev.labels.items(), key=lambda x: (x[1] is None, x[1] or '', x[0]))]
        seen = {s for x in ev.states.values() for s in x} | set(equip.STATES)
        c['states'] = [{'hash': _hex(s), 'name': equip.STATES.get(s)} for s in sorted(seen, key=lambda s: (s != BASE, equip.STATES.get(s) or '~', s))]
        c['shown'] = ev.shown()
        # for the page's status of each piece (UNOWNED): what is in the wardrobe, and the game's whole outfits
        c['owned'] = sorted(_hex(g) for g in ev.owned) if ev.inv_ok else None
        c['wholeOutfits'] = sorted(sorted(_hex(g) for g in w) for w in ev.whole_kits if w)
        c['untested'] = ev.untested()
        c['modelStates'] = ev.model_states()
        c['guessStates'] = ev.guesses()
        c['barePreset'] = BARE.get(who)             # "Remove all clothing": the game's Nudist look for this character (BARE)
        c['noShow'] = tryonpieces.NO_SHOW_IDS[who]  # 1.57.0: refused as not_shown (NOT SHOWN, GitHub #297)
        chars.append(c)
    # the pieces Saved Outfits takes off and a car trunk keeps (outfits.trunk_piece, 1.53.0): the page's trunk tip
    return {'feature': FEATURE, 'characters': chars, 'maxKits': MAX_KITS, 'generic': _hex(GENERIC), 'trunkPieces': O.trunk_ids(), 'maskPieces': O.mask_ids(),
            'armourPieces': O.armour_ids(), 'barePieces': list(BARE_PIECES), 'notShown': tryonpieces.NOT_SHOWN,
            'layers': [sorted(_hex(x) for x in p) for p in LAYERS], 'pieceLayers': [sorted(map(_hex, TIGHTS)), sorted(map(_hex, UNDIES))],
            'risk': 'experimental'}


# ---------------------------------------------------------------- export / import
def export(b, who, slot):
    """One outfit slot as this editor's JSON export (import takes it back, here or in another save)."""
    if who not in WHO:
        raise fl.FeatureError('bad_request')
    si = equip.parse_hash(slot)
    if si not in O.OUTFIT_SLOTS:
        raise fl.FeatureError('not_offered')
    t = fl.Save(b).text(SEC)
    O._layout(t)
    kits, label, flag = _recs(_entry(json.loads(t), who))[si]
    return {'format': EXPORT_FORMAT, 'version': EXPORT_VERSION, 'character': who, 'slot': _hex(si), 'label': _hex(label),
            'labelName': BUNDLED_LABELS.get(label) or O.label_name(label), 'flag': flag,
            'kits': [[_hex(g), _hex(s)] for g, s in kits]}


def from_export(obj):
    """An export -> (character, slot hex, target), bad_export when it isn't one. The target still goes through every
    check of apply (the garments, states, label and flag against the save it is imported into)."""
    if not isinstance(obj, dict) or obj.get('format') != EXPORT_FORMAT or obj.get('version') != EXPORT_VERSION:
        raise fl.FeatureError('bad_export')
    who, slot, kits = obj.get('character'), obj.get('slot'), obj.get('kits')
    if who not in WHO or not isinstance(slot, str) or not isinstance(kits, list):
        raise fl.FeatureError('bad_export')
    try:
        target = _target({'kits': kits, 'label': obj.get('label'), 'flag': obj.get('flag')})
        si = equip.parse_hash(slot)
    except fl.FeatureError as e:
        raise fl.FeatureError('bad_export') from e
    return who, _hex(si), {'kits': [[_hex(g), _hex(s)] for g, s in target[0]], 'label': _hex(target[1]), 'flag': target[2]}


# ---------------------------------------------------------------- apply
def _target(x):
    """A slot's target {'kits': [[garment, state]], 'label': hex, 'flag': 0-999, 'allowUnwritten': bool (optional)} |
    None (empty) -> (kits, label, flag). allowUnwritten is read by _allowed."""
    if x is None:
        return (), 0, 0
    if not isinstance(x, dict) or set(x) - {'kits', 'label', 'flag', 'allowUnwritten'}:
        raise fl.FeatureError('bad_request')
    if not isinstance(x.get('allowUnwritten', False), bool):
        raise fl.FeatureError('bad_request')
    kits = x.get('kits', [])
    if not isinstance(kits, list):
        raise fl.FeatureError('bad_request')
    if len(kits) > MAX_KITS:
        raise fl.FeatureError('too_many_kits')
    out = []
    for k in kits:
        if not isinstance(k, (list, tuple)) or len(k) != 2:
            raise fl.FeatureError('bad_request')
        out.append((equip.parse_hash(k[0]), equip.parse_hash(k[1])))
    if len({g for g, _ in out}) != len(out):
        raise fl.FeatureError('bad_request')                    # one garment once
    label = x.get('label', '0')
    label = 0 if label in (0, '0', '00000000', '0x00000000', None) else equip.parse_hash(label)
    flag = x.get('flag', 0)
    if not isinstance(flag, int) or isinstance(flag, bool) or not 0 <= flag <= 999:
        raise fl.FeatureError('bad_request')
    if out and not label:
        raise fl.FeatureError('unnamed_outfit')
    if not out and flag:
        raise fl.FeatureError('bad_request')                    # a record without garments never has the flag (outfits._layout)
    return tuple(out), label, flag


def _norm(edit):
    """{who: {'slots': {slot hex: target | None}, 'acknowledgeUnverified': bool, 'allowUntested': bool}} ->
    {who: ({slot int: target}, ack, untested)}."""
    if not isinstance(edit, dict) or set(edit) - set(WHO):
        raise fl.FeatureError('bad_request')
    out = {}
    for who in WHO:
        c = edit.get(who)
        if c is None:
            continue
        if not isinstance(c, dict) or set(c) - {'slots', 'acknowledgeUnverified', 'allowUntested'} or not isinstance(c.get('slots', {}), dict):
            raise fl.FeatureError('bad_request')
        ack, unt = c.get('acknowledgeUnverified', False), c.get('allowUntested', False)
        if not isinstance(ack, bool) or not isinstance(unt, bool):
            raise fl.FeatureError('bad_request')
        slots = {}
        for sk, x in c.get('slots', {}).items():
            si = equip.parse_hash(sk) if isinstance(sk, str) else None
            if si is None:
                raise fl.FeatureError('bad_request')
            if si not in O.OUTFIT_SLOTS:
                raise fl.FeatureError('not_offered')
            slots[si] = _target(x)
        if slots:
            out[who] = (slots, ack, unt)
    return out


def _allowed(edit):
    """{who: {slot int}} of the slots whose target has 'allowUnwritten': true (after _norm has checked the shapes)."""
    out = {}
    for who, c in (edit or {}).items():
        for sk, x in ((c or {}).get('slots') or {}).items():
            if isinstance(x, dict) and x.get('allowUnwritten') is True and (x.get('kits') or []):
                out.setdefault(who, set()).add(equip.parse_hash(sk))
    return out


def _whole(ev, si, kits):
    """The garments of a slot's new kits that the not-owned rule leaves alone (UNOWNED): those of each whole game
    outfit the record holds (all the garments of one of this save's records or of a bundled outfit), and those the
    slot's own record holds already in this save (KEPT PIECES)."""
    have = {g for g, _ in kits}
    out = {g for w in ev.whole_kits if w and have.issuperset(w) for g in w}
    # 1.57.0: a piece only an owner can wear (outfits.OWNED_ONLY's kind: an item-database garment Save Garage can't
    # give) gets no pass from a whole outfit while the character doesn't own it: an outfit holding it didn't show
    out = {g for g in out if not (ev.inv_ok and g not in ev.owned and O.owned_only(g, ev.who))}
    return out | (have & {g for g, _ in ev.recs.get(si, ((), 0, 0))[0]})


def _where(e, who, si):
    """A refusal of one slot, saying which: .part 'outfitEditor' and .field '<who>:<slot hex>', which the job's error
    carries to the page (app.Fail), so its message can name the outfit and open it in the Outfit editor."""
    e.part, e.field = 'outfitEditor', '%s:%s' % (who, _hex(si))
    return e


def slot_clash(at):
    """Whether [(garment, wardrobe slot or None)] puts two garments at one slot (slot_clash, module docstring), but for
    one TIGHTS piece and one UNDIES piece at undergarments_lower (TIGHTS UNDER UNDERWEAR). A garment without a slot is
    not compared."""
    by = {}
    for g, sl in at:
        if sl is not None:
            by.setdefault(sl, []).append(g)
    for sl, gs in by.items():
        if len(gs) < 2:
            continue
        if sl == SLOT_UNDER_LOWER and len(gs) == 2 and len(TIGHTS.intersection(gs)) == 1 and len(UNDIES.intersection(gs)) == 1:
            continue
        return True
    return False


def check(b, edit):
    """Every slot's problems, nothing written: {who: {slot hex: [codes]}} (an empty list: fine). Raises for what can
    never be written (bad shapes, layout, not_compatible, hides_outfit, unverified_garment, bad_state, slot_clash,
    bad_label, unverified_flag, garment_dropped): only ACK_CODES, and ALLOWED_CODES in a slot that allows them, are ever
    left in the lists."""
    plan = _norm(edit)
    allowed = _allowed(edit)
    s = fl.Save(b)
    t = s.text(SEC)
    O._layout(t)
    inv = s.text(money.SEC_INV)
    out = {}
    for who, (slots, ack, unt) in plan.items():
        ev = _Evidence(t, inv, who)
        worn = equip.parse_hash(ev.entry[O.ENTRY_KEYS[2]]['$data'])         # ActiveOutfitSlot ($0x6a7e136d)
        res = {}
        for si, (kits, label, flag) in slots.items():
            if si == worn:
                raise _where(fl.FeatureError('slot_worn'), who, si)
            if si in ev.unknown and (kits or label or flag):        # outfits.py UNKNOWN SLOTS: emptied at most
                raise _where(fl.FeatureError('slot_unknown'), who, si)
            probs = []
            whole = _whole(ev, si, kits)
            for g, st in kits:
                p = ev.garment(g, st, si in allowed.get(who, ()), g in whole, unt)
                for hard in HARD_CODES:
                    if hard in p:
                        raise _where(fl.FeatureError(hard, _hex(g)), who, si)
                probs += [x for x in p if x not in probs]
            if slot_clash([(g, equip._kit_slot(g, ev.rowmap)) for g, _ in kits]):   # one garment a wardrobe slot (docstring)
                raise _where(fl.FeatureError('slot_clash'), who, si)
            if label and label not in ev.labels:
                if label not in gamelabels.OWNER_LABELS:
                    raise _where(fl.FeatureError('bad_label'), who, si)
                probs.append('unknown_label')
            if flag and ev.recs[si][2] != flag and (tuple(kits), label, flag) not in ev.whole:
                raise _where(fl.FeatureError('unverified_flag'), who, si)
            res[_hex(si)] = probs
        out[who] = res
    return out


def check_pieces(b, edit):
    """Each garment's own problem codes, nothing raised for them (the page's status of each piece): {who: {slot hex:
    {garment hex: [codes]}}}. Shapes and layout still raise as in check."""
    plan = _norm(edit)
    allowed = _allowed(edit)
    s = fl.Save(b)
    t = s.text(SEC)
    O._layout(t)
    inv = s.text(money.SEC_INV)
    out = {}
    for who, (slots, ack, unt) in plan.items():
        ev = _Evidence(t, inv, who)
        res = out.setdefault(who, {})
        for si, (kits, label, flag) in slots.items():
            whole = _whole(ev, si, kits)
            res[_hex(si)] = {_hex(g): ev.garment(g, st, si in allowed.get(who, ()), g in whole, unt) for g, st in kits}
    return out


def apply(b, edit):
    """-> (new bytes, log). See the module docstring. Clears and edits alike are 'set this slot to this record'."""
    plan = _norm(edit)
    if not plan:
        return b, []
    problems = check(b, edit)
    for who, (slots, ack, unt) in plan.items():
        for sk, probs in problems[who].items():
            acks = [p for p in probs if p not in ALLOWED_CODES]
            if acks and not ack:
                raise _where(fl.FeatureError(acks[0]), who, int(sk, 16))
    s0 = fl.Save(b)
    t0 = s0.text(SEC)
    spans0 = O._layout(t0)
    writes = {}
    for who, (slots, ack, unt) in plan.items():
        for si, (kits, label, flag) in slots.items():
            rec = O.record_text(si, kits, label, flag)
            if t0[spans0[who][si][0]:spans0[who][si][1]] != rec:
                writes.setdefault(who, {})[si] = rec
    if not writes:
        return b, []
    # 1. catalogue wardrobe items the new records hold that the character lacks, through the Wardrobe's own add path
    log, b1 = [], b
    add = []
    inv = s0.text(money.SEC_INV)
    for who in WHO:
        if who not in writes:
            continue
        ev = _Evidence(t0, inv, who)
        want = []
        for si in writes[who]:
            for g, _ in plan[who][0][si][0]:
                if ev.catalog(g) == 'mine' and g not in want and g not in items.OWNER_ONLY:   # 1.57.0: armour only when owned
                    want.append(g)
        if want and not ev.inv_ok:
            raise fl.FeatureError('items_layout')
        add += [{'owner': who, 'item': _hex(g)} for g in want if g not in ev.owned]
    if add:
        b1, ilog = items.apply(b, {'add': add})
        for x in ilog:
            # not the unlock line weaponunlocks.after_edit adds (owned garments raised from state 0, no character):
            # 1.50.0 relabelled it too and failed with a KeyError, which reached the page as save_bad_request
            # (S1N1S73R, "the edit didn't match this save", 38 changes on a VCIA Takedown save), as outfits.py already knew
            if x.get('what') == 'items' and x.get('character') in O.NAME:
                x['label'] = 'Items added for edited outfits (%s)' % O.NAME[x['character']]
        log += ilog
    # 2. the records, last first, then re-parsed and compared with the original
    s = fl.Save(b1)
    t = s.text(SEC)
    if t != t0:
        raise fl.FeatureError('verify_failed')
    spans = O._layout(t)
    t2 = t
    for a, z, new in sorted((spans[who][si] + (rec,) for who, w in writes.items() for si, rec in w.items()), key=lambda x: -x[0]):
        t2 = t2[:a] + new + t2[z:]
    O._verify(t, t2, writes)
    s.set_text(SEC, t2)
    out = s.build()
    old = {who: _recs(_entry(json.loads(t), who)) for who in writes}
    for who in WHO:
        for si, rec in sorted(writes.get(who, {}).items()):
            k, label, flag = plan[who][0][si]
            ok, olabel, _ = old[who][si]
            what = 'cleared' if not k and not label else 'set' if not ok and not olabel else 'edited'
            log.append({'what': 'outfits', 'label': 'Outfit slot %s %s (%s)' % (_hex(si), what, O.NAME[who]),
                        'from': len(ok), 'to': len(k), 'character': who, 'slot': _hex(si), 'garments': len(k),
                        'unverified': problems[who][_hex(si)]})
    return out, log
