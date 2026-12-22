# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Lucia's and Jason's attributes, criminal profile and relationship, and full armour for the vest of a character who has
none (Save Garage feature module, shown on the World tab).

WHAT IT CHANGES (each value is replaced in place after its old token is checked; everything else stays as written)
  PlayerCharacter section 22a87829: attributeSet $0xdad204f6 holds one entry per character, found by its Name
  $0xacec22be (joaat 'lucia' or 'jason'), with attributes $0x749dbb9e (int_array of 37) and the criminal profile
  $0x177caa16 (a float). The relationship $0xab1347a3 belongs to the pair and sits next to relationshipScriptCap
  $0x41319109, relationshipScriptLowerCap $0xe32a3fbf, relationshipLevel $0x650b110b, relationshipDisabled $0xa166f47a
  and relationshipLocked $0x5a51aa09.
  PlayerAppearance section 9653b39d: PlayerSavedOutfits $0x32fe6867 holds one entry per character, found by its $key
  (joaat 'player_lucia' or 'player_jason'; Jason's comes first in every save), with ArmourParts $0x5e8a4ee1 (6 parts
  of fArmour $0x45b925e3, fMaxArmour $0x9f8e2fa0 and $0x8034969a) and bCachedArmourValues $0x65be54f8. The entry's
  ActiveOutfitSlot $0x6a7e136d and SavedOutfits $0x05d6ce7c (the record of that slot lists the outfit's IncludedKits
  $0xfb5bb20d by KitName $0x65121749 and StateName $0x3eaddcd7), and each character's vest row and its EquippedFlags in
  Inventory, are read for the vest state and written only by 'wear the vest'.

  * Special meter: attribute slot 24 raised to 100. Raise only.
  * Skills: attribute slots 9, 10, 13, 15, 19, 20 and 35 raised to a chosen value up to 99. Raise only. Up to 1.53.1
    slot 14 was one of them; it is BodyWeight, the body fat the game works out from the body value (levels.py THE
    LOOK), so a skills edit no longer writes it: on 27 Nov the game set a raised 14 back from 99 to 40 while the
    other skill slots kept 99, and a 99 there fought the weight the World tab writes.
  * Criminal profile: set to a value from -100 to +4, written as the game writes it (float32, six decimals). The page
    offers six profile presets (PROFILES): Professional (+4, level 0) and Hardened (-25, level 0), both PS5-tested, plus
    four experimental presets for PS5/Xbox testing: Violent (-55, level 0), Psycho (-100, level 0), Psycho at a breaking
    point (-100, level 2) and Irredeemable (-100, level 3). The breaking-point level $0x5a5b3473 next to the score is
    read (profileLevel) and can be set on its own from 0 to 3 ('profileLevel', experimental), or reset to 0 by the
    override below. PS5 and Xbox Series X|S story saves share this decrypted PlayerCharacter (22a87829) layout.
  * Criminal profile override ('profileForce', per character, 1.51.0): for a character whose profile level is above 0
    (the breaking points: at 3 the profile is Irredeemable for good, and setting the score alone leaves it there), sets
    the level back to PROFILE_FORCE_LEVEL (0, what every save without a breaking point holds and what Neon Tide's
    editor writes for Professional) and the score to the profile picked with it, or Professional (+4) when none is
    picked. Experimental and not tested on a PS5: the game may hold the profile through something not in the save, or
    count the breaking points again. Refused for a character at level 0 (profile_not_held) or with an unreadable level.
  * Relationship: set within relationshipScriptLowerCap..relationshipScriptCap, only while relationshipLocked and
    relationshipDisabled are false. relationshipLevel is left as it is.
  * Relationship override ('relationshipForce'): for a save where the story has locked or switched the relationship off
    (so the value above can't be set), clears relationshipLocked and relationshipDisabled, sets the value to the save's
    own cap and relationshipLevel to REL_FORCE_LEVEL, the top level the game shows (4 of 4). Experimental and not tested
    on a PS5: the game may reset the relationship on load, so it's offered only as a last resort.
  * The vest is the shop's Body Armor in any of its colours (1.57.0, VESTS: Black, Earthy Green, Brown, Brown Camo, one
    model at the same slots); the Black one (VEST) is the one every save on hand holds.
  * Vest: for a character whose six armour parts are all 0/0 and who owns the vest garment, part 1 becomes 150/150
    and bCachedArmourValues true: the armour the game keeps for the vest. The vest isn't put on (its EquippedFlags and
    the outfit stay as they are), and the game shows armour only while the vest is worn, so the player puts it on at a
    wardrobe in the game. A vest with armour already, worn or not, is left as is (Fill armour tops it up).
  * Wear the vest: puts the vest on in the save, so a 'can_add' or 'stored' vest reads 'worn'. It writes the two marks the
    game sets for a worn vest - EquippedFlags true on the vest's wardrobe row (slotid_wardrobe_armor_torso), and the vest
    appended to the IncludedKits of the outfit the character has on, {KitName: the vest, StateName: BASE 0x44e21c90}, the
    entry every game-written worn save holds - and gives a bare vest its 150/150 armour first. What it does NOT write is
    $0xcabbe057, the entry's resolved per-component render cache: the game rebuilds that at a wardrobe, and whether it
    rebuilds it from the outfit on load (showing the armour) or needs a wardrobe visit first is the open PS5 question. A
    vest kept only in the locker (no wardrobe row) can't be equipped here and is refused (no_vest).
  * Remove body armour ('removeVest', issue #95): the game treats the vest as a permanent wardrobe item, so its colour
    can't be changed. This takes the character back to the state of a save from before its first vest, so the player
    can get a new vest in the game and pick its colour. Three parts, all checked and verified before anything is kept:
      - Inventory: every vest row, worn or stored in the locker, is taken out (items.remove_vests; the evidence and
        the byte-exact row removal are described there). Nothing else in any inventory changes.
      - The outfit the character has on: a vest among its IncludedKits (the second mark of a worn vest, which 'wear the
        vest' appends) is taken out, so no outfit is left wearing a vest that no longer exists. Every other kit stays
        byte for byte. Other saved outfits are left alone: the game's saved outfits and ScriptOutfits name garments
        the character doesn't own all the time (the game's costume outfits; ScriptOutfits in 21 of 22 saves).
      - The armour: every ArmourParts fArmour and fMaxArmour becomes 0.000000 and bCachedArmourValues false, the state
        every game-written save without a vest has (8 of 8 character states). The armour belongs to the vest, so none
        is left on a vest that no longer exists. $0x8034969a must be false on every part (it always is), or the edit
        is refused. $0xcabbe057, the outfit's render cache, is left as the game wrote it (as 'wear the vest' does).
    A character with no vest rows, no armour and no vest in its outfit is left as it is, so a second run changes
    nothing. It can't be combined with 'vest' or 'wear the vest' for the same character (bad_request).

EVIDENCE FROM THE SAVES (15 game-written saves, 30 character states)
  * attributes has 37 ints in every save. Slots 9, 10, 13, 15, 19, 20 and 35 are 50 in every state and slot 14 is 40
    (60 once): no game-written state has more than 60 in any of them. Slot 24 is 50 or 100 (100 twice). Slots 17 and
    23 rise and fall between saves like running meters, 0-3 are the capacity bars (growth.py) and 30-33 repeat them;
    those are never changed here, and are read-only in the Save data browser. The names come from other editors
    (GarlicSaves, from a NinjaSaves before/after): skills, and the special ability meter for slot 24. GarlicSaves
    writes 99 to the skills and reports it tested in the game. The game's own names for the slots aren't known.
  * The criminal profile runs from -100 (Lucia late in one playthrough) to +0.25 in the owner's saves and +3 for both
    characters in the "100%" save; a new playthrough starts Lucia at exactly -25. The game's text calls it the criminal
    profile, a temperament with the profiles Professional, Hardened, Violent, Psycho and Irredeemable, shown in the
    Jason & Lucia menu. Higher is better: TwistIt research (1.50.0) read on a PS5 +4.0 as Professional, the best profile,
    and -24.2, -25 and -27 as Hardened (Jason at -24.2 stayed Hardened in the save where Lucia's +4 read Professional).
    Where Hardened ends and the lower three begin isn't mapped on a PS5 yet, so Violent and Psycho are offered as
    experimental score presets to help map them; the breaking-point level is what actually pins Irredeemable (below).
  * Next to it each character has a level $0x5a5b3473 (named by Neon Tide's editor, which writes 0 with +9 for
    Professional): 0 in 63 distinct game-written saves of five playthroughs, and 3 for Lucia (at -100) in all 10 saves
    of the owner's own playthrough from its 3 Dec autosave on: the playthrough whose Lucia stayed Irredeemable on the
    PS5 at +4 (5 Dec) while Jason at level 0 turned Professional. In that same playthrough her level was still 0 at
    -100 in "The End of the Road" (A6, 2 Dec); between the two Lucia's numnegativetemperamentevents went from 164 to
    394 (Jason's stayed 48), so she broke during play, not through a story step. 1.51.0 compared every value of the
    PlayerCharacter section and every ScriptFlow command (by Id) across all saves: the level is the only one that is
    the same in all level-3 saves and different in all others, so no second value, story flag or per-chapter cap holds
    the profile. The game text explains it: 'A psycho criminal profile puts you at risk of becoming irredeemable. If
    you reach a breaking point you may want to reconsider your actions to avoid a permanent impact', the warnings
    'Nearing Irredeemable' and 'Almost Irredeemable', and 'Lucia is now irredeemable. This is permanent and has a
    lasting impact.' So the level counts the breaking points (1 and 2 are probably the two warnings, not seen in a save)
    and 3 is Irredeemable, which the score alone can't undo. The browser keeps it read-only; the override writes it.
  * The relationship is 52 to 100. relationshipScriptCap is 69 (lower cap 22) early in each playthrough and 100 (0)
    later; relationshipLocked turns true later in the story; relationshipDisabled is always false.
  * Armour: part 1 is the vest's, with a maximum of 150 whenever it has armour; the other parts are always 0/0 and
    $0x8034969a always false, and bCachedArmourValues is true exactly when part 1 has armour. The vest is a wardrobe
    item: garment_s01_armortorsomilitary_fr1_000_001 in Lucia's inventory (InventoryId 0xC0000002), ..._mr1_... in
    Jason's (0xC0000003), in every save of the first playthrough and none of the second; vests kept in the locker are
    the same garment at slotid_locker_armor_01 to 03. The game records a worn vest twice: EquippedFlags true on the
    vest's row at slotid_wardrobe_armor_torso, and the vest among the IncludedKits of the outfit the character has on.
    Part 1 is the armour the game keeps for the vest, also while the vest is off, and the game shows it only while the
    vest is worn (on a PS5, 30 Nov 2026: 150 of 150 kept, the vest off, no armour shown). In 34 distinct saves (68
    character states) the two marks always agree: worn 3, armour kept with the vest off 27, bare 38.

REFUSED (FeatureError, nothing written): attributes_layout (not exactly one attribute set per character, or not 37
  ints), relationship_locked, relationship_disabled, no_vest (no vest garment for the armour), out_of_range, bad_value,
  bad_request, layout_changed, verify_failed; for removing body armour also armour_layout (a vest row, the armour or
  the outfit worn now isn't laid out as the game writes it) and inventory_damaged.

RISK: the special meter caution; skills experimental; relationship experimental. Criminal profile (risk 'profile', per
character): a profile of +4 and of -25 read on a PS5 as Professional and Hardened in someasshole's tests. Save Garage's
own write of +4 was tested on the owner's PS5 (5 Dec 2026, an end-of-story save): Jason then showed Professional
('tested'), but Lucia still showed Irredeemable ('experimental'): her level was 3, so her profile is held by its
breaking points, not by the story. The override ('profileForce', experimental) isn't tested on a PS5. The vest
tested on a PS5 after title update 930.087.001 (30 Nov 2026): with the vest put on at a wardrobe, the armour showed.
'Wear the vest' experimental: it writes the two marks a game-written worn vest has, but equipping in the save (rather than
at a wardrobe) hasn't been PS5-tested, so the game may still need a wardrobe visit to show the armour. 'Remove body
armour' tested on a PS5 (3 Dec 2026, the owner's save): with Jason's vests removed, a new vest could be bought and its
colour picked (the point of issue #95).
"""
import json
import math
import re

import featurelib as fl
import jsonedit as je
import money

FEATURE = 'player'
CHAR, LOOKS = 0x22a87829, 0x9653b39d
K_SETS, K_NAME, K_ATTRS, K_PROFILE = '$0xdad204f6', '$0xacec22be', '$0x749dbb9e', '$0x177caa16'
K_REL, K_REL_CAP, K_REL_LOW, K_REL_LEVEL = '$0xab1347a3', '$0x41319109', '$0xe32a3fbf', '$0x650b110b'
K_REL_OFF, K_REL_LOCKED = '$0xa166f47a', '$0x5a51aa09'
K_OUTFITS, K_PARTS, K_ARMOUR, K_MAX, K_PART_FLAG, K_CACHED = ('$0x32fe6867', '$0x5e8a4ee1', '$0x45b925e3', '$0x9f8e2fa0',
                                                              '$0x8034969a', '$0x65be54f8')
# ActiveOutfitSlot, SavedOutfits, IncludedKits and KitName: the kits of the outfit a character has on
K_ACTIVE, K_SAVED, K_KITS, K_KIT = '$0x6a7e136d', '$0x05d6ce7c', '$0xfb5bb20d', '$0x65121749'
K_KIT_STATE, KIT_BASE = '$0x3eaddcd7', 0x44e21c90          # a kit's StateName; BASE is the state a worn garment's kit has
K_INVENTORIES, K_INVENTORY_ID, K_WARDROBE = '$0x789bdd41', '$0x3e226822', money.K_SUBLISTS[2]
CHARACTERS = (('lucia', 'Lucia'), ('jason', 'Jason'))
NAME = dict(CHARACTERS)
SET_NAME = {'lucia': fl.joaat('lucia'), 'jason': fl.joaat('jason')}                     # attributeSet Name
OUTFIT_KEY = {'lucia': fl.joaat('player_lucia'), 'jason': fl.joaat('player_jason')}     # PlayerSavedOutfits $key
INVENTORY_ID = {'lucia': 0xc0000002, 'jason': 0xc0000003}
VEST = {'lucia': fl.joaat('garment_s01_armortorsomilitary_fr1_000_001'),
        'jason': fl.joaat('garment_s01_armortorsomilitary_mr1_000_001')}
VEST_SLOT = fl.joaat('slotid_wardrobe_armor_torso')             # the vest's wardrobe row (a locker's vests are elsewhere)
# 1.57.0 (VEST COLOURS): the shop's Body Armor vest in each colour the game's item database gives the character, the
# same vest model at the same slots (_001 Black, _002 Earthy Green, _003 Brown, _004 Brown Camo): a vest bought in
# another colour, or added in that colour in the Wardrobe (items.OWNER_ONLY), is the character's vest here too. The
# vest written into an outfit worn is the one in the wardrobe row (VEST, Black, where nothing else says which).
VESTS = {who: frozenset(fl.joaat('garment_s01_armortorsomilitary_%s_000_%03d' % (body, n)) for n in (1, 2, 3, 4))
         for who, body in (('lucia', 'fr1'), ('jason', 'mr1'))}
N_ATTRS = 37
METER_SLOT, METER_FULL = 24, 100
SKILL_SLOTS = (9, 10, 13, 15, 19, 20, 35)
SKILL_MIN, SKILL_MAX = 1, 99
SKILL_CHOICES = (60, 99)         # the most the game wrote in any save checked; what GarlicSaves writes
# never changed here, and read-only in the Save data browser: the four capacity bars, kept twice (growth.py sets them on
# the World tab, with their two stats rows), and the two running meters, which the game rewrites as it plays
CAPACITY_SLOTS, METER_SLOTS = (0, 1, 2, 3, 30, 31, 32, 33), (17, 23)
# BodyWeight (14) and the muscle slot (29): levels.py writes them with the body value on the World tab (THE LOOK)
BODY_SLOTS = (14, 29)
NEVER = CAPACITY_SLOTS + METER_SLOTS + BODY_SLOTS
PROFILE_MIN, PROFILE_MAX, PROFILE_NEW_GAME = -100.0, 4.0, -25.0
K_PROFILE_LEVEL = '$0x5a5b3473'                                 # the criminal profile's breaking-point level, an int 0..3
PROFILE_FORCE_LEVEL = 0            # a level without breaking points, as every save that was never irredeemable holds
PROFILE_LEVEL_MIN, PROFILE_LEVEL_MAX = 0, 3       # 0 normal, 1 and 2 the two breaking-point warnings, 3 Irredeemable (permanent)
# The six profile presets the page offers, each (key, name, score, level, PS5-seen score range or None, PS5-tested).
# Professional (+4, level 0) and Hardened (-25, level 0; a PS5 also read -24.2 to -27) are the two confirmed on a PS5.
# Violent (-55), Psycho (-100) and Irredeemable (-100, level 3) come from the game's own profile names and its breaking-
# point text ('Nearing Irredeemable', 'Almost Irredeemable', then the permanent 'now irredeemable'); their scores are
# best-guess presets for PS5/Xbox testing, not yet confirmed, so they ship experimental. Real saves hold -100 at level 0
# before a character breaks and -100 at level 3 once the game has locked them in as Irredeemable.
PROFILES = (('professional', 'Professional', 4.0, 0, (4.0, PROFILE_MAX), True),
            ('hardened', 'Hardened', -25.0, 0, (-27.0, -24.2), True),
            ('violent', 'Violent', -55.0, 0, None, False),
            ('psycho', 'Psycho', -100.0, 0, None, False),
            ('psycho_breaking', 'Psycho (Breaking Point)', -100.0, 2, None, False),
            ('irredeemable', 'Irredeemable', -100.0, 3, None, False))
REL_FORCE_LEVEL = 4            # the top relationship level the game shows (4 of 4); the override maxes the value to the cap
N_PARTS, VEST_PART, VEST_ARMOUR = 6, 1, 150.0
KEYS = ('lucia', 'jason', 'relationship', 'relationshipForce')  # the World tab's edits handled here
CHAR_KEYS = ('meter', 'skills', 'profile', 'profileLevel', 'profileForce', 'vest', 'wearVest', 'removeVest')
# why the Save data browser keeps the relationship's own fields read-only (see raw_rules)
STORY_LIMIT = 'set by the story to limit the relationship'
PROFILE_LEVEL_UNKNOWN = 'the criminal profile\'s breaking points (3: Irredeemable): use the World tab'
CAPACITY_SET = 'use the World tab'                              # ... and the attributes' capacity bars and running meters
METER_RUNNING = 'the game updates this as you play'
REL_LOCKED = 'the story has locked the relationship at this point'
REL_OFF = 'the story has switched the relationship off at this point'

_INT = re.compile(rb'-?(?:0|[1-9][0-9]*)')
_FLOAT = re.compile(rb'-?[0-9]+\.[0-9]+')
_HASH = re.compile(rb'"0x([0-9a-fA-F]{8})"')


# ---------------------------------------------------------------- finding the values
def _spans(t, s):
    """{key: (start, end)} of the object at s. A repeated key is a layout this module doesn't know."""
    m = fl.members(t, s)
    d = {k: (vs, ve) for k, vs, ve in m}
    if len(d) != len(m):
        raise fl.FeatureError('layout_changed')
    return d


def _hash_of(t, span):
    """A typed hash {"$data":"0x2fe5af54"} or a "0x…" string -> int, else None."""
    vs, ve = span
    if t[vs] == ord('{'):
        m = _spans(t, vs)
        if set(m) != {'$data'}:
            return None
        vs, ve = m['$data']
    g = _HASH.fullmatch(t[vs:ve])
    return int(g.group(1), 16) if g else None


def _root(t):
    s, _ = fl.walk(t, fl.CODE, fl.key(CHAR))
    return _spans(t, s)


def _sets(t, root):
    """{character: spans of its attribute set}. Exactly one set per character, or attributes_layout."""
    if K_SETS not in root or t[root[K_SETS][0]] != ord('['):
        raise fl.FeatureError('attributes_layout')
    who_of = {h: who for who, h in SET_NAME.items()}
    out = {}
    for es, _ in fl.elements(t, root[K_SETS][0]):
        if t[es] != ord('{'):
            raise fl.FeatureError('attributes_layout')
        m = _spans(t, es)
        who = who_of.get(_hash_of(t, m[K_NAME])) if K_NAME in m else None
        if who is None:
            continue                                   # a set for someone else is left alone
        if who in out:
            raise fl.FeatureError('attributes_layout')
        out[who] = m
    if set(out) != set(SET_NAME):
        raise fl.FeatureError('attributes_layout')
    return out


def _attributes(t, m):
    """(start of the int_array object, its 37 tokens), or attributes_layout."""
    if K_ATTRS not in m or t[m[K_ATTRS][0]] != ord('{'):
        raise fl.FeatureError('attributes_layout')
    obj = m[K_ATTRS][0]
    om = _spans(t, obj)
    if t[slice(*om.get('$content', (0, 0)))] != b'"int_array"':
        raise fl.FeatureError('attributes_layout')
    _, toks = fl.typed_values(t, obj)
    if len(toks) != N_ATTRS or not all(_INT.fullmatch(x) for x in toks):
        raise fl.FeatureError('attributes_layout')
    return obj, toks


def _profile(t, m):
    """((start, end), token) of the criminal profile, or layout_changed."""
    if K_PROFILE not in m or not _FLOAT.fullmatch(t[slice(*m[K_PROFILE])]):
        raise fl.FeatureError('layout_changed')
    return m[K_PROFILE], t[slice(*m[K_PROFILE])]


def _relationship(t, root):
    """({value, lowerCap, cap, level, locked, disabled}, span of the value), or layout_changed."""
    out = {}
    for k, name in ((K_REL, 'value'), (K_REL_LOW, 'lowerCap'), (K_REL_CAP, 'cap'), (K_REL_LEVEL, 'level')):
        tok = t[slice(*root[k])] if k in root else b''
        if not _INT.fullmatch(tok):
            raise fl.FeatureError('layout_changed')
        out[name] = int(tok)
    for k, name in ((K_REL_LOCKED, 'locked'), (K_REL_OFF, 'disabled')):
        tok = t[slice(*root[k])] if k in root else b''
        if tok not in (b'true', b'false'):
            raise fl.FeatureError('layout_changed')
        out[name] = tok == b'true'
    if out['lowerCap'] > out['cap']:
        raise fl.FeatureError('layout_changed')
    return out, root[K_REL]


def _rel_problem(r):
    return 'relationship_disabled' if r['disabled'] else 'relationship_locked' if r['locked'] else None


def _in_outfit(t, m, vests):
    """Whether the vest (any of `vests`, VEST COLOURS) is among the IncludedKits of the outfit a character has on (the SavedOutfits record whose $key is
    its ActiveOutfitSlot), or None when that outfit can't be read."""
    try:
        if K_ACTIVE not in m or K_SAVED not in m:
            return None
        active = _hash_of(t, m[K_ACTIVE])
        recs = [r for r in (_spans(t, rs) for rs, _ in fl.elements(t, m[K_SAVED][0]))
                if '$key' in r and _hash_of(t, r['$key']) == active]
        if active is None or len(recs) != 1 or K_KITS not in recs[0]:
            return None
        kits = [_spans(t, ks) for ks, _ in fl.elements(t, recs[0][K_KITS][0])]
        return any(K_KIT in k and _hash_of(t, k[K_KIT]) in vests for k in kits)
    except fl.FeatureError:
        return None


def _outfits(t):
    """{character: {'parts': [spans of each armour part], 'cached': span of bCachedArmourValues, 'inOutfit': whether its
    vest is in the outfit it has on (None: can't tell)}}, or layout_changed."""
    s, _ = fl.walk(t, fl.CODE, fl.key(LOOKS), K_OUTFITS)
    if t[s] != ord('['):
        raise fl.FeatureError('layout_changed')
    who_of = {h: who for who, h in OUTFIT_KEY.items()}
    out = {}
    for es, _ in fl.elements(t, s):
        if t[es] != ord('{'):
            raise fl.FeatureError('layout_changed')
        m = _spans(t, es)
        who = who_of.get(_hash_of(t, m['$key'])) if '$key' in m else None
        if who is None:
            continue
        if who in out or K_PARTS not in m or K_CACHED not in m or t[m[K_PARTS][0]] != ord('['):
            raise fl.FeatureError('layout_changed')
        parts = []
        for ps, _ in fl.elements(t, m[K_PARTS][0]):
            if t[ps] != ord('{'):
                raise fl.FeatureError('layout_changed')
            pm = _spans(t, ps)
            if set(pm) != {K_ARMOUR, K_MAX, K_PART_FLAG}:
                raise fl.FeatureError('layout_changed')
            parts.append(pm)
        out[who] = {'parts': parts, 'cached': m[K_CACHED], 'inOutfit': _in_outfit(t, m, VESTS[who])}
    return out


def _vest_state(t, o, owns, on):
    """('worn' | 'stored' | 'can_add' | 'no_vest' | 'unknown', armour, its maximum) for one character: o is its saved
    outfit (_outfits), owns and on what _vests() says of its vest. The vest is worn when both marks the game sets for a
    worn vest are there: its wardrobe row equipped (on) and the vest in the outfit the character has on. The armour is
    the game's own record for the vest, kept while the vest is off too ('stored'), and shown only while it is worn."""
    if not o or len(o['parts']) != N_PARTS:
        return 'unknown', None, None
    vals = []
    for pm in o['parts']:
        a, mx, flag = (t[slice(*pm[k])] for k in (K_ARMOUR, K_MAX, K_PART_FLAG))
        if not (_FLOAT.fullmatch(a) and _FLOAT.fullmatch(mx)) or flag not in (b'true', b'false'):
            return 'unknown', None, None
        vals.append((float(a), float(mx), flag == b'true'))
    cached = t[slice(*o['cached'])]
    armour, top = sum(v[0] for v in vals), sum(v[1] for v in vals)
    if cached not in (b'true', b'false') or on is None or o['inOutfit'] is None or on != o['inOutfit']:
        return 'unknown', armour, top                     # half a worn vest, or one that can't be read: no save has shown it
    kept = any(v[0] or v[1] for v in vals)
    if on:
        return ('worn' if kept else 'unknown'), armour, top      # worn without an armour record: no save has shown it
    if kept:
        return 'stored', armour, top
    if cached == b'true' or any(v[2] for v in vals):      # bare but flagged: a state no save has shown
        return 'unknown', armour, top
    return ('can_add' if owns else 'no_vest'), armour, top


def _vests(inv_txt):
    """{character: (owns, on)} by InventoryId: whether its wardrobe list holds its vest garment (the wardrobe's row, or
    one stored in the locker), and whether the vest's wardrobe row (at slotid_wardrobe_armor_torso) has EquippedFlags
    true, None when that flag can't be read."""
    invs = json.loads(inv_txt)[fl.CODE][fl.key(money.SEC_INV)][K_INVENTORIES]
    out = dict.fromkeys(INVENTORY_ID, (False, False))
    for inv in invs:
        iid = inv.get(K_INVENTORY_ID)
        who = next((w for w, i in INVENTORY_ID.items() if isinstance(iid, int) and iid & fl.M32 == i), None)
        if who:
            w = inv.get(K_WARDROBE) or {}
            items, slots, flags = (money._data(w.get(k)) for k in (money.K_ITEM, money.K_SLOT, money.K_FLAG))
            vest = [i for i, x in enumerate(items) if isinstance(x, int) and x & fl.M32 in VESTS[who]]
            rows = [i for i in vest if i < len(slots) and isinstance(slots[i], int) and slots[i] & fl.M32 == VEST_SLOT]
            known = all(i < len(flags) and isinstance(flags[i], bool) for i in rows)
            out[who] = (bool(vest), any(flags[i] for i in rows) if known else None)
    return out


def _vest_rows(inv_txt):
    """{character: (index of its Inventory in PlayerInventories, index of its vest's wardrobe row at
    slotid_wardrobe_armor_torso, the vest garment in that row: VEST COLOURS)}; None when there is no such row (a vest kept only in the locker, or none) or it can't be
    read. This is the row whose EquippedFlags 'wear the vest' sets; the game puts the vest on from the wardrobe row, so a
    vest with only a locker copy has no row to equip here."""
    out = dict.fromkeys(INVENTORY_ID, None)
    try:
        invs = json.loads(inv_txt)[fl.CODE][fl.key(money.SEC_INV)][K_INVENTORIES]
    except (KeyError, ValueError, TypeError):
        return out
    for nth, inv in enumerate(invs):
        iid = inv.get(K_INVENTORY_ID) if isinstance(inv, dict) else None
        who = next((w for w, i in INVENTORY_ID.items() if isinstance(iid, int) and iid & fl.M32 == i), None)
        if who is None:
            continue
        w = inv.get(K_WARDROBE) or {}
        items, slots, flags = (money._data(w.get(k)) for k in (money.K_ITEM, money.K_SLOT, money.K_FLAG))
        for i, x in enumerate(items):
            if (isinstance(x, int) and x & fl.M32 in VESTS[who] and i < len(slots) and isinstance(slots[i], int)
                    and slots[i] & fl.M32 == VEST_SLOT and i < len(flags) and isinstance(flags[i], bool)):
                out[who] = (nth, i, x & fl.M32)
                break
    return out


def _vest_kit(who, vest=None):
    """The IncludedKits entry the game writes for a worn vest: the vest garment as KitName and StateName BASE. Byte for
    byte what every game-written worn save holds, so inserting it matches the game's own outfit record. vest: the
    garment in the character's vest row (VEST COLOURS), else its Black vest."""
    return ('{"%s":{"$data":"0x%08x"},"%s":{"$data":"0x%08x"}}' % (K_KIT, vest or VEST[who], K_KIT_STATE, KIT_BASE)).encode()


def _active_kits(t, who):
    """((start, end) span of the IncludedKits array of the outfit `who` has on, the vest already among them); None when
    the entry or that outfit can't be located, so nothing is inserted."""
    try:
        s, _ = fl.walk(t, fl.CODE, fl.key(LOOKS), K_OUTFITS)
        if t[s] != ord('['):
            return None
        for es, _ in fl.elements(t, s):
            if t[es] != ord('{'):
                return None
            m = _spans(t, es)
            if '$key' not in m or _hash_of(t, m['$key']) != OUTFIT_KEY[who]:
                continue
            if K_ACTIVE not in m or K_SAVED not in m:
                return None
            active = _hash_of(t, m[K_ACTIVE])
            recs = [r for r in (_spans(t, rs) for rs, _ in fl.elements(t, m[K_SAVED][0]))
                    if '$key' in r and _hash_of(t, r['$key']) == active]
            if active is None or len(recs) != 1 or K_KITS not in recs[0]:
                return None
            ks, ke = recs[0][K_KITS]
            if t[ks] != ord('['):
                return None
            present = any(K_KIT in k and _hash_of(t, k[K_KIT]) in VESTS[who]
                          for k in (_spans(t, e) for e, _ in fl.elements(t, ks)))
            return (ks, ke), present
        return None
    except fl.FeatureError:
        return None


# ---------------------------------------------------------------- removing body armour (issue #95)
def _vest_garments():
    import items                                     # the vest garments and the row removal live with the inventory code
    return items.VEST_GARMENTS


def _active_outfit_kits(t, who):
    """((start, end) of the IncludedKits array of the outfit `who` has on, [(start, end) of each kit in it], [the KitName
    of each kit, None when it has none]); None when the entry or that outfit can't be located."""
    try:
        s, _ = fl.walk(t, fl.CODE, fl.key(LOOKS), K_OUTFITS)
        if t[s] != ord('['):
            return None
        for es, _ in fl.elements(t, s):
            if t[es] != ord('{'):
                return None
            m = _spans(t, es)
            if '$key' not in m or _hash_of(t, m['$key']) != OUTFIT_KEY[who]:
                continue
            if K_ACTIVE not in m or K_SAVED not in m or t[m[K_SAVED][0]] != ord('['):
                return None
            active = _hash_of(t, m[K_ACTIVE])
            recs = [r for r in (_spans(t, rs) for rs, _ in fl.elements(t, m[K_SAVED][0]))
                    if '$key' in r and _hash_of(t, r['$key']) == active]
            if active is None or len(recs) != 1 or K_KITS not in recs[0] or t[recs[0][K_KITS][0]] != ord('['):
                return None
            ks, ke = recs[0][K_KITS]
            els = fl.elements(t, ks)
            names = []
            for a, _ in els:
                if t[a] != ord('{'):
                    return None
                km = _spans(t, a)
                names.append(_hash_of(t, km[K_KIT]) if K_KIT in km else None)
            return (ks, ke), els, names
        return None
    except fl.FeatureError:
        return None


def _armour_off(lt, who, outfit):
    """The LOOKS edits that take `who` back to the no-vest state: [((start, end), old token, new token)] and what they
    do {'armour': kept armour before, 'inOutfit': a vest was in the outfit worn now}. outfit is _outfits()[who]. Refuses
    armour_layout when the armour parts or the outfit worn now aren't as every game-written save has them."""
    if not outfit or len(outfit['parts']) != N_PARTS:
        raise fl.FeatureError('armour_layout')
    swaps, armour = [], 0.0
    zero = b'%.6f' % 0.0
    for pm in outfit['parts']:
        if lt[slice(*pm[K_PART_FLAG])] != b'false':
            raise fl.FeatureError('armour_layout')           # $0x8034969a is false on every part of every game save
        for k in (K_ARMOUR, K_MAX):
            tok = lt[slice(*pm[k])]
            if not _FLOAT.fullmatch(tok):
                raise fl.FeatureError('armour_layout')
            if k == K_ARMOUR:
                armour += float(tok)
            if float(tok) != 0.0:
                swaps.append((pm[k], tok, zero))
    cached = lt[slice(*outfit['cached'])]
    if cached not in (b'true', b'false'):
        raise fl.FeatureError('armour_layout')
    if cached == b'true':
        swaps.append((outfit['cached'], cached, b'false'))
    kits = _active_outfit_kits(lt, who)
    if kits is None:
        raise fl.FeatureError('armour_layout')
    (ks, ke), els, names = kits
    vests = _vest_garments()
    in_outfit = any(n in vests for n in names)
    if in_outfit:                                          # the kits of the outfit worn now, without the vest, each byte for byte
        kept = [lt[a:z] for (a, z), n in zip(els, names) if n not in vests]
        swaps.append(((ks, ke), lt[ks:ke], b'[' + b','.join(kept) + b']'))
    return swaps, {'armour': armour, 'inOutfit': in_outfit}


def _parsed_hash(x):
    if isinstance(x, dict):
        x = x.get('$data')
    if isinstance(x, str) and x[:2] == '0x':
        return int(x, 16)
    return x & fl.M32 if isinstance(x, int) else None


def _looks_expected(old_lt, whos):
    """The parsed PlayerAppearance payload removing body armour must produce, worked out from the parsed old one (not from
    the text edits): for each character in whos every armour part 0 of 0, bCachedArmourValues false, and no vest among
    the IncludedKits of the outfit it has on. Everything else as it was."""
    import copy
    exp = copy.deepcopy(fl.payload(old_lt, LOOKS))
    vests = _vest_garments()
    for ent in exp[K_OUTFITS]:
        who = next((w for w, h in OUTFIT_KEY.items() if _parsed_hash(ent.get('$key')) == h), None)
        if who not in whos:
            continue
        for part in ent[K_PARTS]:
            part[K_ARMOUR] = 0.0
            part[K_MAX] = 0.0
        ent[K_CACHED] = False
        active = _parsed_hash(ent[K_ACTIVE])
        for rec in ent[K_SAVED]:
            if _parsed_hash(rec.get('$key')) == active:
                rec[K_KITS] = [k for k in rec[K_KITS] if _parsed_hash(k.get(K_KIT)) not in vests]
    return exp


def _remove_vests(s, whos, log):
    """Remove body armour for the characters in whos, in the Save s (its Inventory and PlayerAppearance sections), and log
    it. Inventory first (items.remove_vests, verified there), then the armour and the outfit worn now, each old token
    checked as it is replaced; then the whole PlayerAppearance payload is checked against _looks_expected and every
    character's vest must read no_vest. Nothing is kept unless all of it passes."""
    import items
    inv_txt, lt = s.text(money.SEC_INV), s.text(LOOKS)
    try:
        outfits = _outfits(lt)
    except fl.FeatureError as e:
        raise fl.FeatureError('armour_layout') from e
    swaps, info = [], {}
    for who in whos:
        sw, info[who] = _armour_off(lt, who, outfits.get(who))
        info[who]['changes'] = len(sw)
        swaps += sw
    inv2, removed = items.remove_vests(inv_txt, whos)
    lt2 = lt
    for (vs, ve), old, new in sorted(swaps, key=lambda x: -x[0][0]):   # the last span first keeps the others valid
        if lt2[vs:ve] != old:
            raise fl.FeatureError('verify_failed')
        lt2 = lt2[:vs] + new + lt2[ve:]
    if lt2 != lt:
        if fl.payload(lt2, LOOKS) != _looks_expected(lt, whos):
            raise fl.FeatureError('verify_failed')
    outfits2, vests2 = _outfits(lt2), _vests(inv2)
    for who in whos:
        if _vest_state(lt2, outfits2.get(who), *vests2[who])[0] != 'no_vest':
            raise fl.FeatureError('verify_failed')
    for who, name in CHARACTERS:
        if who not in whos:
            continue
        r = removed.get(who, {})
        if not r and not info[who]['changes']:
            continue                                       # nothing of a vest here (a second run): nothing to log
        log.append({'what': 'world', 'label': 'Body armour removed (%s)' % name, 'from': r.get('vests', 0), 'to': 0,
                    'character': who, 'vests': r.get('vests', 0), 'worn': bool(r.get('worn')) or info[who]['inOutfit'],
                    'locker': r.get('locker', 0), 'armour': info[who]['armour'], 'items': r.get('items')})
    if inv2 != inv_txt:
        s.set_text(money.SEC_INV, inv2)
    if lt2 != lt:
        s.set_text(LOOKS, lt2)


# ---------------------------------------------------------------- read
def profile_tier(v, level=0):
    """The profile key for a score and its breaking-point level. The level decides first: 3 is 'irredeemable' (the
    permanent hold) and 1 or 2 is a breaking point on the way there ('psycho_breaking'). At level 0 the score decides,
    matching a PS5-seen range ('professional', 'hardened') or an exact experimental preset ('violent', 'psycho'). None
    where the level-0 score isn't mapped (or the score is unknown)."""
    if level is not None and level >= PROFILE_LEVEL_MAX:
        return 'irredeemable'
    if level:
        return 'psycho_breaking'
    if v is None:
        return None
    for key, _, score, lv, seen, _ in PROFILES:
        if lv != 0:
            continue
        if seen is not None and seen[0] <= v <= seen[1]:
            return key
        if seen is None and fl.f32(v) == fl.f32(score):
            return key
    return None


def read(b):
    s = fl.Save(b)
    t, lt = s.text(CHAR), s.text(LOOKS)
    root, sets, set_problem = None, None, 'attributes_layout'
    try:
        root = _root(t)
        sets, set_problem = _sets(t, root), None
    except fl.FeatureError as e:
        set_problem = str(e)
    try:
        outfits = _outfits(lt)
    except fl.FeatureError:
        outfits = {}
    try:
        inv_txt = s.text(money.SEC_INV)
        vests, rows = _vests(inv_txt), _vest_rows(inv_txt)
    except (KeyError, ValueError, TypeError, IndexError, AttributeError):
        vests, rows, inv_txt = {}, {}, None
    try:
        import items
        vest_rows = items.vest_status(inv_txt) if inv_txt is not None else {}
    except (fl.FeatureError, KeyError, ValueError, TypeError, IndexError, AttributeError):
        vest_rows = {}
    chars = []
    for who, name in CHARACTERS:
        c = {'key': who, 'name': name, 'meter': None, 'skills': None, 'profile': None, 'profileTier': None, 'profileLevel': None, 'profileHeld': False,
             'attributesProblem': set_problem}
        if sets:
            try:
                _, toks = _attributes(t, sets[who])
                c['meter'] = int(toks[METER_SLOT])
                c['skills'] = [int(toks[i]) for i in SKILL_SLOTS]
            except fl.FeatureError as e:
                c['attributesProblem'] = str(e)
            lv = t[slice(*sets[who][K_PROFILE_LEVEL])] if K_PROFILE_LEVEL in sets[who] else b''
            c['profileLevel'] = int(lv) if _INT.fullmatch(lv) else None
            # held: breaking points counted (at 3 Irredeemable), which the score alone doesn't undo; the override can
            c['profileHeld'] = c['profileLevel'] is not None and c['profileLevel'] != PROFILE_FORCE_LEVEL
            try:                                            # the shown profile depends on both the score and the level
                c['profile'] = float(_profile(t, sets[who])[1])
                c['profileTier'] = profile_tier(c['profile'], c['profileLevel'])
            except fl.FeatureError:
                pass
        owns, on = vests.get(who, (None, None))
        state, armour, top = _vest_state(lt, outfits.get(who), bool(owns), on)
        # 'wear the vest' can put it on in the save only when it is off with its armour known (can_add or stored) and there
        # is a wardrobe row to equip (not a vest kept only in the locker)
        can_wear = state in ('can_add', 'stored') and rows.get(who) is not None
        c['vest'] = {'state': state, 'armour': armour, 'max': top, 'owned': owns, 'canWear': can_wear}
        # remove body armour (issue #95): offered when the character has a vest row, kept armour or a vest in the outfit
        # worn now, and the vests, the armour and that outfit are laid out as the game writes them
        vr = vest_rows.get(who) or {'problem': 'armour_layout'}
        problem = vr.get('problem')
        if problem is None:
            try:
                sw, _ = _armour_off(lt, who, outfits.get(who))
                anything = vr['vests'] or sw                        # a vest row, or armour or an outfit mark to clear
            except fl.FeatureError as e:
                problem, anything = str(e), state != 'no_vest'
        else:
            anything = state != 'no_vest'                       # a layout problem is shown only where there is a vest to remove
        c['vest'].update({'vests': vr.get('vests'), 'locker': vr.get('locker'), 'worn': vr.get('worn'),
                          'canRemove': problem is None and bool(anything), 'removeProblem': problem if anything else None})
        chars.append(c)
    rel = {'problem': 'layout_changed'}
    if root is not None:
        try:
            rel, _ = _relationship(t, root)
            rel['problem'] = _rel_problem(rel)
        except fl.FeatureError as e:
            rel = {'problem': str(e)}
    return {'feature': FEATURE, 'characters': chars, 'relationship': rel,
            'meterSlot': METER_SLOT, 'meterFull': METER_FULL, 'skillSlots': list(SKILL_SLOTS), 'skillMin': SKILL_MIN,
            'skillMax': SKILL_MAX, 'skillChoices': list(SKILL_CHOICES), 'profileMin': PROFILE_MIN,
            'profileMax': PROFILE_MAX, 'profileNewGame': PROFILE_NEW_GAME, 'vestArmour': VEST_ARMOUR,
            'profiles': [{'key': k, 'name': n, 'value': v, 'level': lv, 'seen': list(r) if r else [], 'tested': tested}
                         for k, n, v, lv, r, tested in PROFILES],
            'profileLevelMin': PROFILE_LEVEL_MIN, 'profileLevelMax': PROFILE_LEVEL_MAX,
            'relationshipForceLevel': REL_FORCE_LEVEL, 'profileForceLevel': PROFILE_FORCE_LEVEL,
            'risk': {'profileForce': 'experimental', 'profileLevel': 'experimental', 'meter': 'caution',
                     'skills': 'experimental', 'profile': {'jason': 'tested', 'lucia': 'experimental'},
                     'relationship': 'tested',
                     'vest': 'tested', 'wearVest': 'experimental', 'removeVest': 'tested'}}


# ---------------------------------------------------------------- apply
def _number(v, whole):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise fl.FeatureError('bad_value')
    if whole:
        if isinstance(v, float) and not v.is_integer():
            raise fl.FeatureError('bad_value')
        return int(v)
    return float(v)


def _checked(edit):
    """The edit with its types and fixed ranges checked (the relationship's range comes from the save)."""
    if not isinstance(edit, dict) or set(edit) - set(KEYS):
        raise fl.FeatureError('bad_request')
    out = {}
    for who in SET_NAME:
        c = edit.get(who)
        if c is None:
            continue
        if not isinstance(c, dict) or set(c) - set(CHAR_KEYS):
            raise fl.FeatureError('bad_request')
        cc = {}
        if c.get('meter') is not None:
            if c['meter'] != 'full':
                raise fl.FeatureError('bad_request')
            cc['meter'] = METER_FULL
        if c.get('skills') is not None:
            cc['skills'] = _number(c['skills'], True)
            if not SKILL_MIN <= cc['skills'] <= SKILL_MAX:
                raise fl.FeatureError('out_of_range')
        if c.get('profile') is not None:
            cc['profile'] = _number(c['profile'], False)
            if not PROFILE_MIN <= cc['profile'] <= PROFILE_MAX:
                raise fl.FeatureError('out_of_range')
        if c.get('profileLevel') is not None:
            cc['profileLevel'] = _number(c['profileLevel'], True)
            if not PROFILE_LEVEL_MIN <= cc['profileLevel'] <= PROFILE_LEVEL_MAX:
                raise fl.FeatureError('out_of_range')
        if c.get('profileForce') is not None:
            if c['profileForce'] is not True:
                raise fl.FeatureError('bad_request')
            if cc.get('profileLevel'):               # the override's whole point is to clear the level to 0; a non-zero level fights it
                raise fl.FeatureError('bad_request')
            cc['profileForce'] = True
        if c.get('vest') is not None:
            if c['vest'] is not True:
                raise fl.FeatureError('bad_request')
            cc['vest'] = True
        if c.get('wearVest') is not None:
            if c['wearVest'] is not True:
                raise fl.FeatureError('bad_request')
            cc['wearVest'] = True
        if c.get('removeVest') is not None:
            if c['removeVest'] is not True or cc.get('vest') or cc.get('wearVest'):
                raise fl.FeatureError('bad_request')        # removing the vest and giving it armour or putting it on contradict
            cc['removeVest'] = True
        out[who] = cc
    if edit.get('relationship') is not None and edit.get('relationshipForce') is not None:
        raise fl.FeatureError('bad_request')             # setting a value and the override are two different edits
    if edit.get('relationshipForce') is not None:
        if edit['relationshipForce'] is not True:
            raise fl.FeatureError('bad_request')
        out['relationshipForce'] = True
    if edit.get('relationship') is not None:
        out['relationship'] = _number(edit['relationship'], True)
    return out


def _zero(tok):
    return bool(_FLOAT.fullmatch(tok)) and float(tok) == 0.0


def profile_token(v):
    """The criminal profile as the game writes it: the float32 value with six decimals ('-45.450001')."""
    v = fl.f32(v)
    return b'%.6f' % (v if v else 0.0)


def apply(b, edit):
    """edit: {'lucia': {'meter': 'full', 'skills': 99, 'profile': -25.0, 'vest': True}, 'jason': {...},
    'relationship': 69}; any key may be missing -> (new bytes, log). Applying the result again changes nothing."""
    edit = _checked(edit)
    s = fl.Save(b)
    t = s.text(CHAR)
    log = []
    for who, name in CHARACTERS:
        c = edit.get(who) or {}
        want = {}
        if c.get('meter'):
            want[METER_SLOT] = c['meter']
        if c.get('skills') is not None:
            want.update((i, c['skills']) for i in SKILL_SLOTS)
        if want:
            obj, toks = _attributes(t, _sets(t, _root(t))[who])
            raised = [(i, int(toks[i]), v) for i, v in sorted(want.items()) if v > int(toks[i])]     # raise only
            for i, old, v in raised:
                t = fl.typed_set(t, obj, i, toks[i], b'%d' % v)                              # old token checked
            if any(i == METER_SLOT for i, _, _ in raised):
                old = next(o for i, o, _ in raised if i == METER_SLOT)
                log.append({'what': 'world', 'label': 'Special meter (%s)' % name, 'from': old, 'to': METER_FULL})
            skills = [(i, o, v) for i, o, v in raised if i in SKILL_SLOTS]
            if skills:
                log.append({'what': 'world', 'label': 'Skills (%s)' % name, 'from': min(o for _, o, _ in skills),
                            'to': c['skills'], 'slots': [i for i, _, _ in skills]})
        if c.get('profileForce'):                        # the override: the level back to 0, then the score below
            target = c['profile'] if c.get('profile') is not None else PROFILES[0][2]    # Professional when none is picked
            m = _sets(t, _root(t))[who]
            lv = t[slice(*m[K_PROFILE_LEVEL])] if K_PROFILE_LEVEL in m else b''
            if not _INT.fullmatch(lv):
                raise fl.FeatureError('layout_changed')
            if int(lv) != PROFILE_FORCE_LEVEL:
                ls, le = m[K_PROFILE_LEVEL]
                t = t[:ls] + b'%d' % PROFILE_FORCE_LEVEL + t[le:]
                log.append({'what': 'world', 'label': 'Criminal profile level (%s)' % name, 'from': int(lv),
                            'to': PROFILE_FORCE_LEVEL, 'forced': True})
            elif _profile(t, m)[1] != profile_token(target):
                raise fl.FeatureError('profile_not_held')        # nothing holds this profile: set the score on its own
            c = dict(c, profile=target)
        elif c.get('profileLevel') is not None:          # set the breaking-point level directly (0-3), for Violent/Psycho/Irredeemable testing
            m = _sets(t, _root(t))[who]
            lv = t[slice(*m[K_PROFILE_LEVEL])] if K_PROFILE_LEVEL in m else b''
            if not _INT.fullmatch(lv):
                raise fl.FeatureError('layout_changed')
            if int(lv) != c['profileLevel']:
                ls, le = m[K_PROFILE_LEVEL]
                t = t[:ls] + b'%d' % c['profileLevel'] + t[le:]
                log.append({'what': 'world', 'label': 'Criminal profile level (%s)' % name, 'from': int(lv),
                            'to': c['profileLevel']})
        if c.get('profile') is not None:
            (vs, ve), tok = _profile(t, _sets(t, _root(t))[who])
            new = profile_token(c['profile'])
            if new != tok:
                t = t[:vs] + new + t[ve:]
                log.append({'what': 'world', 'label': 'Criminal profile (%s)' % name, 'from': float(tok), 'to': float(new),
                            **({'forced': True} if c.get('profileForce') else {})})
    if edit.get('relationshipForce'):
        root = _root(t)
        rel, _ = _relationship(t, root)
        value = rel['cap']                               # the most the save's own cap allows (100 late in the story)
        targets = ((K_REL_LOCKED, b'true' if rel['locked'] else b'false', b'false'),
                   (K_REL_OFF, b'true' if rel['disabled'] else b'false', b'false'),
                   (K_REL, b'%d' % rel['value'], b'%d' % value),
                   (K_REL_LEVEL, b'%d' % rel['level'], b'%d' % REL_FORCE_LEVEL))
        spans = []
        for k, old, new in targets:
            ks, ke = root[k]
            if t[ks:ke] != old:                          # the field still holds the value the override read
                raise fl.FeatureError('verify_failed')
            if old != new:
                spans.append((ks, ke, new))
        for ks, ke, new in sorted(spans, key=lambda x: -x[0]):   # write the last span first so the earlier ones stay valid
            t = t[:ks] + new + t[ke:]
        if spans:
            log.append({'what': 'world', 'label': 'Relationship', 'from': rel['value'], 'to': value, 'forced': True})
    elif edit.get('relationship') is not None:
        rel, (vs, ve) = _relationship(t, _root(t))
        if _rel_problem(rel):
            raise fl.FeatureError(_rel_problem(rel))
        v = edit['relationship']
        if not rel['lowerCap'] <= v <= rel['cap']:
            raise fl.FeatureError('out_of_range')
        if v != rel['value']:
            if t[vs:ve] != b'%d' % rel['value']:
                raise fl.FeatureError('verify_failed')
            t = t[:vs] + b'%d' % v + t[ve:]
            log.append({'what': 'world', 'label': 'Relationship', 'from': rel['value'], 'to': v})
    if t != s.text(CHAR):
        s.set_text(CHAR, t)
    vest_want = {who for who, _ in CHARACTERS if (edit.get(who) or {}).get('vest')}
    wear_want = {who for who, _ in CHARACTERS if (edit.get(who) or {}).get('wearVest')}
    if vest_want or wear_want:
        lt, inv_txt = s.text(LOOKS), s.text(money.SEC_INV)
        outfits, vests, rows = _outfits(lt), _vests(inv_txt), _vest_rows(inv_txt)
        swaps, flags = [], []                                                # LOOKS edits, then EquippedFlags in Inventory
        for who, _ in CHARACTERS:
            if who not in vest_want and who not in wear_want:
                continue
            wear = who in wear_want
            state, _, _ = _vest_state(lt, outfits.get(who), *vests[who])
            if state == 'can_add':                                           # give the vest the armour the game keeps for it
                part = outfits[who]['parts'][VEST_PART]
                swaps += [(part[K_ARMOUR], _zero, b'%.6f' % VEST_ARMOUR), (part[K_MAX], _zero, b'%.6f' % VEST_ARMOUR),
                          (outfits[who]['cached'], lambda tok: tok == b'false', b'true')]
                log.append({'what': 'world', 'label': 'Vest (%s)' % NAME[who], 'from': 0.0, 'to': VEST_ARMOUR})
            elif state not in ('worn', 'stored'):    # worn/stored already have the kept armour (a second run, too)
                raise fl.FeatureError('no_vest' if state == 'no_vest' else 'layout_changed')
            if wear and state != 'worn':             # put the vest on: the two marks the game sets for a worn vest
                if rows.get(who) is None:            # no vest row in the wardrobe to equip (kept only in the locker)
                    raise fl.FeatureError('no_vest')
                kits = _active_kits(lt, who)
                if kits is None:
                    raise fl.FeatureError('layout_changed')
                (ks, ke), present = kits
                if not present:                      # append the vest to the IncludedKits of the outfit it has on
                    orig = lt[ks:ke]
                    new = orig[:-1] + (b',' if orig != b'[]' else b'') + _vest_kit(who, rows[who][2]) + b']'
                    swaps.append(((ks, ke), lambda cur, o=orig: cur == o, new))
                flags.append(rows[who][:2])
                log.append({'what': 'world', 'label': 'Wear the vest (%s)' % NAME[who], 'from': state, 'to': 'worn'})
        for (vs, ve), was, new in sorted(swaps, key=lambda x: -x[0][0]):     # the last span first keeps the others valid
            if not was(lt[vs:ve]):                                           # the old token is still the value the edit expects
                raise fl.FeatureError('verify_failed')
            lt = lt[:vs] + new + lt[ve:]
        if swaps:
            s.set_text(LOOKS, lt)
        for nth, idx in flags:                       # EquippedFlags true on each equipped vest's wardrobe row
            path = [fl.CODE, fl.key(money.SEC_INV), K_INVENTORIES, nth, K_WARDROBE, money.K_FLAG, idx]
            if je.get(inv_txt, path) != b'false':
                raise fl.FeatureError('verify_failed')
            inv_txt = je.put(inv_txt, path, b'true')
        if flags:
            s.set_text(money.SEC_INV, inv_txt)
    remove_want = [who for who, _ in CHARACTERS if (edit.get(who) or {}).get('removeVest')]
    if remove_want:                                  # remove body armour (issue #95): inventory rows, armour, the outfit worn now
        _remove_vests(s, remove_want, log)
    if not log:
        return b, []
    return s.build(), log


# ---------------------------------------------------------------- the Save data browser's rules for the same fields
def relationship_rule(txt, path):
    """The relationship value: within the story's caps, read-only while the story has it locked or switched off."""
    try:
        rel, _ = _relationship(txt, _root(txt))
    except (fl.FeatureError, KeyError, IndexError, ValueError):
        return STORY_LIMIT
    if rel['disabled']:
        return REL_OFF
    if rel['locked']:
        return REL_LOCKED
    return (rel['lowerCap'], rel['cap'])


def attribute_rule(txt, path):
    """One element of a character's attributes: the special meter up to 100 and the skills up to 99, as on the World tab;
    the capacity bars (which the World tab sets in all four places together), the body's fat and muscle (written with
    the body value, levels.py THE LOOK) and the running meters read-only."""
    if len(path) < 2 or path[-2] != '$data' or not isinstance(path[-1], int):
        return None
    if path[-1] in CAPACITY_SLOTS or path[-1] in BODY_SLOTS:
        return CAPACITY_SET
    if path[-1] in METER_SLOTS:
        return METER_RUNNING
    if path[-1] == METER_SLOT:
        return (0, METER_FULL)
    if path[-1] in SKILL_SLOTS:
        return (0, SKILL_MAX)
    return None


def armour_rule(txt, path):
    """fArmour of one armour part: up to that part's fMaxArmour, as the World tab fills it."""
    try:
        return (0.0, float(je.get(txt, list(path[:-1]) + [K_MAX])))
    except (je.PathError, ValueError, IndexError):
        return None


def raw_rules():
    """{(section, key): rule} for savebrowse.FIELD_RULES."""
    return {(CHAR, K_PROFILE): (PROFILE_MIN, PROFILE_MAX), (CHAR, K_PROFILE_LEVEL): PROFILE_LEVEL_UNKNOWN,
            (CHAR, K_REL): relationship_rule, (CHAR, K_ATTRS): attribute_rule,
            (CHAR, K_REL_CAP): STORY_LIMIT, (CHAR, K_REL_LOW): STORY_LIMIT, (CHAR, K_REL_LOCKED): STORY_LIMIT,
            (CHAR, K_REL_OFF): STORY_LIMIT, (LOOKS, K_ARMOUR): armour_rule, (LOOKS, K_MAX): (0.0, VEST_ARMOUR)}
