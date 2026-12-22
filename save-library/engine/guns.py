# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Add the guns a character doesn't have yet, built the way the game writes a gun it gives you (Save Garage feature
module, shown on the Ammo tab).

WHAT IT CHANGES (inventory section d3f59a5e, Lucia's inventory 0 and Jason's inventory 1 only)
  For each chosen gun the character doesn't have (no row of that weapon in its weapons list, in any slot):
  * the weapons list (list 3, 14 columns): one row under the character's weapon container, at slotid_owned_weapons_0:
    Quantities 1, EquippedFlags false, DamageModes 0, AttachPoints 0xFFFFFFFF, $0x73d707b5 0, Locations 0,
    SourceLocations = the character's InventoryId, IsFavouriteFlags true, $0x0882cd47 true, $0x590ad213 false;
  * the main list: weaponkit_<gun>_001 under the weapon row, and under the kit one weaponmod_<gun>_<part>_regular_01
    row per part (gundata.RECIPES), each holding 1 and equipped, as the game writes a new gun's default parts;
  * ParentGuids: the new weapon and kit, each the parent of the rows under it (a knife's kit has none, so isn't added);
  * Items: (row << 4) | list for every new row;
  * OwnedWeaponsHistory: the weapon, in its sorted place, when it isn't there yet.
  Grenade and sticky bomb: the weapons-list row at slotid_unowned_weapons_0 (Locations = the InventoryId,
  SourceLocations 0) and the ammo row the game added with them, under the character: 5 grenades, 4 sticky bombs.
  They are left out of OwnedWeaponsHistory, as the game leaves them out.
  Compendium (dbf71c51): a weapon that isn't discovered yet is added with its counters (compendium.py), and the 100%
  figure is worked out again (checklist.py).
  Unlock lists (weaponunlocks.py): a gun whose recipe kit is a variant (a story gun's character kit, for example) and
  the finishes the armory switches add are variants the characters then own: each gets the state the game gives an
  owned variant, 15, so the weapon locker equips it (PS5-confirmed by Necrul). Guns and base kits are left as they
  are: the game keeps them at 14 whether they are owned or not.

  New rows are appended with money.py's row helpers (_add_row, _parent_index, _fresh_guid), the mechanism the money
  boxes use; the weapons-list row is appended column by column the same way. Existing rows, their order and every
  other inventory are never changed: the inventory is checked before and after, and the edit is refused when it
  isn't exactly the old one plus the new rows.

EVIDENCE (dev_scratch/gen_gundata.py, 15 game-written saves)
  * Between A5as_mod and A6a the game added about 45 bought weapons. 47 of the 48 gun rows it wrote have exactly the
    column values above (the 48th was holstered straight away). Every gun got its _001 kit and default parts, and
    every gun (not the grenade or sticky bomb) was added to OwnedWeaponsHistory, which the game keeps sorted.
  * A gun is offered to a character only when that character had it in exactly that shape in a game save: 15 guns plus
    the grenade and sticky bomb for Lucia, 16 guns for Jason (gundata.LUCIA, gundata.JASON). Every such instance of a
    gun has the same kit and parts. Other guns were only seen with bought mods, mission or reward kits
    (gundata.NOT_OFFERED), so their default parts aren't known and they aren't offered.
  * Every weapon a character owns is discovered in the compendium in every save, and the purchase added the 13 that
    weren't. The purchase counters (numownedpurchased, spendweapons, ownednow) are not changed: no money is spent, and
    a gun the story gives you leaves them as they are.
  * Guns come without ammo: every ammo type already existed when the guns were bought, so whether the game adds ammo
    with a gun isn't known. The grenade and sticky bomb are their own ammo; the game never wrote one without the other.

CHECKED BEFORE AND AFTER (refused with FeatureError, nothing written)
  guns_layout: the inventory isn't shaped as above (InventoryId, list columns and their order, equal column lengths,
    one character root with one weapon container, a sorted OwnedWeaponsHistory).
  inventory_damaged: the save already breaks a rule the game keeps (a Guid used twice, Items not listing every row
    exactly once, a parent index that dangles, a ParentGuids entry with no child): the "Slam Dunk" case. An inventory
    with more Items entries than money.ITEM_LIMIT (4,095) isn't damaged, only over the usual size: the game itself
    wrote 5,492 for one character (money.ITEM_SEEN). invrepair.py repairs the cases that are safe to undo (a row written twice exactly
    alike, an Items entry listed twice) and names the rest.
  item_limit: Items would pass money.item_cap: 300 past money.ITEM_MAX (5,492, the most the game itself has written
    for one character), or what the character has now when that is more; adding nothing is never refused (money.py).
  not_offered: a gun that can't be added to that character. bad_request: a choice that isn't understood.
  verify_failed: the result isn't the old inventory plus exactly the new rows.
  weapons_lost: after the whole edit (guns, finishes, parts, legendary kits, discovery and the unlock lists), a row a
    character held under its weapon container (weapon, kit, part, camo) isn't there as it was: same Guid, item, parent,
    slot, quantity and equipped flag (held_weapons, check_kept). savedit.apply runs the same check, without the slot,
    quantity and flag, over a whole save edit.

KEEPING WHAT THE PLAYER FOUND (1.52.0, corepanic: "I lost some of the legendary ones I already found, like the Little
  Friend SMG"). A found reward weapon is a kit row beside the gun's other kits under its one weapon row (the 100% save:
  the Little Friend W-10 under weaponspec_smg_micro_default, next to Tyrone's W-10 and the _001 kit). No part of this
  module removes, replaces or re-equips a row: a gun with any weapons-list row is skipped, finishes and parts are only
  appended, and this was checked on every save in research_scratch holding a reward kit (Everything for both
  characters, every old row kept). The check above makes that a guarantee rather than a property of the code.

LEGENDARY WEAPONS (experimental): LEGENDARY, the reward and ex-con finishes of the guns gunvariants knows a kit slot for.
  Each was added (1.52.0) as the game holds a found one: a kit row under the character's gun in the gun's kit slot, 1, not
  equipped, no parts (game-written in the owner's saves for Gutterball Moreland 850, La Polilla Negra KZ-59 and
  Kingfishers W-22, and in the 100% save's own-console rows for 20 more), and its unlock state to 15 (weaponunlocks).
  A character without the gun gets it first by its recipe. The Little Friend W-10 and the Cursed Knife have only been
  seen in edited saves (the 100% save's editor-made rows), so gameWritten is false for them; edition ones are marked.

NOT WORKING YET (1.52.0, LEGENDARY_WORKING False). PS5 test, 6 Dec 2026, on the owner's Chapter 3 save: the Little
  Friend W-10 added this way for Jason (a kit row beside Tyrone's two W-10 kits, not equipped, its unlock state 0 -> 15,
  the compendium's discovered list) was not there in the game, while the other edits of that save were. Everything
  written matches how the owner's game-written saves hold the story reward kits (Gutterball Moreland 850, Kingfishers
  W-22, La Polilla Negra KZ-59: row, slot, quantity, unlock state 15, compendium), so the missing piece isn't in those.
  No game-written save we have holds a picked-up ex-con weapon (the Little Friend is a world pickup at the Sunlite
  Motel), and the inventory's AwardIds list ($0x767f4a33/$0x1234eb01, unnamed hashes with counts) may be what the game
  checks. Until a pair of game-written saves from just before and just after picking up the Little Friend (or any
  ex-con weapon) shows what else the game writes, read() offers no legendary kits (each character's legendary list is
  empty; legendaryOwned still lists the found ones) and apply() refuses a legendary pick with not_offered. The code
  stays for that fix; the tests run it with LEGENDARY_WORKING switched on.

LEGENDARY WEAPONS EQUIPPED (1.53.1, LEGENDARY_WORKING True again; vyriith's PS5 test, Discord, 7 Dec 2026). With the
  group switched on, vyriith added Lyle's H&L .38 equipped with its award id, and the Little Friend W-10 equipped with
  no award id: both showed in the inventory on his PS5. Added not equipped, the gun stayed on its old kit and the
  reward one didn't show. So what was missing in 1.52.0 is the equipped flag, not AwardIds. _legendary now writes, for
  the character it is picked for: the kit row equipped, the kit in use on that gun unequipped (in the gun's row, the
  kit slot: every kit under it is in that slot), the last one in use when several for one gun are picked, and the
  award id where the award catalogue knows it (the game's pickup writes it; harmless). check_kept lets exactly the
  kits unequipped here change their equipped flag, and nothing else (the same guarantee, not strict=False). A kit the
  award catalogue puts under another gun than gunvariants does isn't offered (the Soldier's Combat Knife).
  PS5_TESTED marks the two vyriith saw in the game; the rest are experimental.

STANDOUT WEAPONS (1.53.1, experimental; vyriith, save-garage #156). vyriith's Xbox saves from just before and just after
  picking up Lyle's H&L .38 Revolver in the world (weaponkit_revolver_civilian_excon_secreotrcf_01, 0xb45b016e) show the
  four weapon changes a pickup writes (LEGENDARY in 1.52.0 lacked the equipped kit and the award id; vyriith's PS5 test
  since shows the equipped kit is what makes it show, see LEGENDARY WEAPONS EQUIPPED):
  1. the kit row, for BOTH characters, under the gun's row in the kit's slot (0x27608c92), 1. The character the save was
     made as (Jason there) gets it equipped and the kit it had equipped on that gun unequipped (0xd65874c6 true ->
     false); the other character gets it not equipped;
  2. the weapon's award id (0x4d6ecbbf) appended to both characters' AwardIds ($0x767f4a33 / $0x1234eb01), with 1
     appended to the counts beside them ($0x1085b437);
  3. the kit appended to the compendium's weapons (NameHashes and Flags, as _discover writes it);
  4. its unlock state 0 -> 15 (weaponunlocks).
  WHERE THE AWARD IDS COME FROM: the game's award catalogue (catalog_awards_sp, tools/gen_weaponawards.py ->
  weaponawards.AWARDS). Each of the 65 reward and ex-con kits the item catalogue names (LEGENDARY, the Little Friend
  W-10 and the Cursed Knife among them) has exactly one award, and every one has the same shape: the gun with the kit
  under it, once for each character, and nothing else. 0x4d6ecbbf is Lyle's H&L .38's. The saves agree: in 130 saves on
  this machine, wherever one of these award ids is in AwardIds (953 times, 61 of the weapons), it is there for both
  characters with the count 1, and the kit is under that gun for both, save in two saves where Jason holds the gun
  without those kits (31 times). The award also names the gun and slot, which corrects LEGENDARY's gun for the Soldier's Combat Knife (the
  Combat Knife, 0x4969611c, not the Hunting Knife).
  WHAT IS WRITTEN (_standout): for each weapon picked, what a character lacks of the above: the kit row (equipped on the
  save's character, from teleport's PlayerPed / LastPlayerCharacter, its other kits on that gun unequipped; when several
  for one gun are picked, the last one is the one in use), the award id (only when it isn't there: never twice); then
  the compendium and the unlock state as for any added kit. A weapon both characters already have with its award is
  'owned' and skipped, so applying the result again writes nothing.
  REFUSED: a character without the kit that has no row of the gun at slotid_owned_weapons_0 (not_offered, naming the
  gun and the character). The award gives the gun too, but no save shows how the game writes a gun given that way, so
  the gun has to be there first (bought, or added in the same edit by Add guns, which runs first); a gun row holding
  anything but kits in the kit's slot (not_offered); a save that doesn't say which character it was made as
  (standout_character). check_kept allows exactly the kits unequipped here to change their flag.
  Not tested on a PS5 yet: the recipe is the one vyriith's game wrote on an Xbox.

STORY WEAPONS AS STANDOUTS (1.56.0, experimental; GitHub #194). Gil's Kalinga .50 (0x64572c77), the pistol Lucia
  picks up in the Chapter 3 safe-cracking training, which a player didn't get. The game's award catalogue gives it its
  own award (0xf02040be) of exactly the standout shape above, and every save on the development machine that holds it
  has it under both characters' Kalinga .50 with that award id in both AwardIds (tools/gen_weaponawards.py STORY KITS
  has the counts). So it is in STANDOUT and written as any standout weapon is; read() marks it 'story' (STORY_STANDOUT)
  so the page can say the story gives it. Not tested on a PS5. A save from just before and just after the training
  would show whether the game writes anything else for it.

ONE STANDOUT WEAPONS LIST (1.57.0, GitHub #271, LukaJanky). The Guns tab showed the same reward and ex-con weapons in
  Standout weapons and in Legendary weapons, and 1.57.0's Character and edition weapons a third time. read()'s
  standoutList lists each once with the ways it can be added (the PS5-tested legendary write first; the pickup only
  where that write can't give it), and the characters' 'variants' leave them out. Only read changed: every way is a
  choice apply() already took, so what is written is byte for byte what 1.56.0 wrote (tests/test_gunlists_271.py).

GUNS WITH ONLY A FINISH (1.53.0; PS5 test of 6 Dec 2026 on the owner's "Garage and guns" save: the Kozlov KVGA-12 and
  the Hillinger Heathen added by Everything were not in the weapon wheel, which holds no stored gun; see WHERE ADDED
  GUNS GO). Seven More guns (Kozlov KVGA-12, Hillinger Heathen,
  Girardi ES18, Scorpio Akulus, Goodwin Comshot 12, Fairview FF-50, Shrewsbury SMS-01) had gunvariants.py's
  "story-given" recipe: one reward, ex-con, import or featured finish equipped under the gun and no parts. The game
  kept those rows when it saved again (its autosave of that evening holds them, and it put their finishes in
  OwnedWeaponsHistory), so the rows were read; the owner looked for them in the weapon wheel, where no stored gun is (WHERE ADDED GUNS GO). No game-written save holds a shop gun that
  way: wherever one of the seven is held by a game-written save, its default kit with its parts is there, equipped,
  and any finish sits beside it (gamekits.py has the evidence). They now come from gamekits.RECIPES, the shop's default
  kit and parts from the item database, as the TMR did in 1.51.0; "Every finish" adds the old finish beside it, not
  equipped. read() lists a gun a save still holds the old way for each character (finishOnly) so the page can say it
  may not show in the game; nothing here changes such a gun (no row a character holds is ever changed).
  The guns written with the shop's shape (gundata.py, 1.32.0) showed up in the loadout on a PS5; the seven with their
  new recipe and the bare melee and tool rows (gunvariants.RECIPES with no kit) are not tested on a PS5 yet.

WHERE ADDED GUNS GO (1.53.0, PS5 test rounds 1 to 4 of 6 Dec 2026). The weapon wheel holds only what a character
  carries: weapons-list rows whose Locations is the character's InventoryId (two handguns, AttachPoints 2 and 3; at most
  one long gun on the back, 9 or 10; melee, thrown weapons, tools). Every other owned gun has Locations 0 (7,538 rows in
  154 saves) and is kept in the car's trunk; a gun the game sells you lands there too (47 of the 48 bought between
  A5as_mod and A6a). Save Garage writes an added gun the same way, so in rounds 1 and 2 the owner found none in the
  wheel. Round 4: Jason's added Duke 1922 and Girardi Super400 were in the car's trunk, and the game's autosave of 21:35
  shows the Duke taken from the trunk and holstered (AttachPoints 2, Locations his InventoryId), as the game writes a
  gun the player carries. The added frag grenade and sticky bomb (thrown weapons, which the game writes carried) were in
  both characters' wheels. A long gun written carried (the Super400 for Jason, the Kozlov KVGA-12 for Lucia, AttachPoints
  9) was put back in storage by the game (the same autosave: Locations 0, AttachPoints 0xFFFFFFFF), so guns stay written
  stored, as the game writes a bought one. Lucia's Kozlov KVGA-12 wasn't found in her trunk, though the game kept it
  exactly as it kept Jason's Super400 (the row, its standard kit and its 11 parts, moved to storage, in
  OwnedWeaponsHistory); her frag grenade and sticky bomb, written in the same edit with the same GUID prefix, were in her
  wheel. Nothing in the save says why; the More guns list is not confirmed on a PS5. read() says where added guns go
  (addedTo 'trunk'); the page keeps adding a gun behind its Experimental switch and says to look in the car's trunk.

NEW IN 1.55.0 (experimental, not tested on a PS5; NEW_155, read() marks each 'new' and says where it 'arrives')
  * Five shop guns on the More guns list, the Klose K17 MCD, AdB PD-90, Hillinger M306, Deever Tech GLR40 and Hauners
    H-AT RPG, and the Goodwin LMG 6 switched from Francisco's story kit to the shop's standard kit a1bf5c2b and its 10
    parts: gamekits.py, the item database's default kits, checked part for part against the saves. Written stored like
    every added gun, so they arrive in the car's trunk.
  * The Molotov and the Flash Grenade (gundata.THROWN_155), written like the frag grenade: carried, no kit, not in
    OwnedWeaponsHistory, with their ammo row (5 Molotovs, 3 Flash Grenades), so they arrive in the weapon wheel. Their
    weapons-list row's DamageModes and $0x73d707b5 are the values every game-written row of them holds
    (gundata.THROWN_COLUMNS; the grenade and sticky bomb keep 0 and 0).
  * finishOnly is now only about the eight guns earlier versions added with a finish (gamekits.FINISH_ONLY_BEFORE): a
    Goodwin LMG 6 holding only Francisco's kit is how the story gives it, not an old Save Garage edit.

ONE FITTED PER SLOT (1.56.0, GitHub #199). "Every extra part" wrote each part not fitted, so about 150 slots per
  character ended up holding parts with none fitted, a shape no game-written save has (gungear.py WHAT THE GAME WRITES:
  every slot that holds rows has exactly one fitted). The first extra part for a slot with nothing fitted is now fitted,
  as the game fits a part you buy; the rest stay owned, not fitted, and a slot that has a part fitted keeps it.

RISK: experimental. Added guns go to the car's trunk (PS5-tested for a Duke 1922, round 4; the More guns list not
confirmed); Legendary weapons (1.53.1, equipped) PS5-tested by vyriith for the Little Friend W-10 and Lyle's H&L .38, the
rest experimental; Standout weapons (1.53.1) written as an Xbox pickup wrote it.
"""
import json
import re
from collections import Counter

import featurelib as fl
import gamekits
import gamelabels
import gundata
import gunvariants
import itemnames
import money
import savedit
import weaponawards
import weapontypes

FEATURE = 'guns'
SEC = money.SEC_INV
J = money.joaat
M32 = fl.M32
K_INVS, K_INV_ID, K_HISTORY = '$0x789bdd41', '$0x3e226822', '$0x62edb0ef'
G, P, I, S, Q, F = money.K_GUID, money.K_PARENT, money.K_ITEM, money.K_SLOT, money.K_QTY, money.K_FLAG
DAMAGE, ATTACH, X73, LOCATIONS, SOURCES, FAVOURITE, X08, X59 = (
    '$0x4b22373a', '$0xc0251e62', '$0x73d707b5', '$0xce559722', '$0x37cd3fc1', '$0xc84eb3e9', '$0x0882cd47', '$0x590ad213')
LISTS = (money.K_MAIN,) + money.K_SUBLISTS                      # list numbers 1 to 5: main, vehicles, weapons, wardrobe, character
K_WEAPONS = money.K_SUBLISTS[1]
MAIN_COLUMNS = (G, P, I, S, Q, F)
WEAPON_COLUMNS = (G, P, I, S, Q, F, DAMAGE, ATTACH, X73, LOCATIONS, SOURCES, FAVOURITE, X08, X59)
BOOL_COLUMNS = {F, FAVOURITE, X08, X59}
CHARACTERS = (('lucia', 'Lucia', 0), ('jason', 'Jason', 1))
NAME = dict((k, n) for k, n, _ in CHARACTERS)
NTH = dict((k, i) for k, _, i in CHARACTERS)
INVENTORY_ID = {'lucia': 0xc0000002, 'jason': 0xc0000003}
ROOT_ITEM = J('character')
ROOT_SLOT = {'lucia': J('slotid_character_0'), 'jason': J('slotid_character_1')}
CONTAINER, CONTAINER_SLOT = J('weapon_container'), J('slotid_weapon_container')
OWNED_SLOT, UNOWNED_SLOT, AMMO_SLOT = J('slotid_owned_weapons_0'), J('slotid_unowned_weapons_0'), J('slotid_ammo')
OFFERED = {'lucia': gundata.LUCIA, 'jason': gundata.JASON}
# gunvariants.RECIPES: guns the reference saves add; gamekits.RECIPES: guns the shop sells, from the game's own default
# kits, over a reward finish the saves showed instead (the Hillinger M306 TMR, 1.51.0; seven more in 1.53.0, see GUNS WITH
# ONLY A FINISH)
ALL_RECIPES = {**gundata.ALL_RECIPES, **gunvariants.RECIPES, **gamekits.RECIPES}
EXPERIMENTAL = {who: tuple(sorted(set(gundata.EXPERIMENTAL[who]) | set(gunvariants.RECIPES) | set(gamekits.RECIPES)))
                for who in gundata.EXPERIMENTAL}
OTHER = {'lucia': 'jason', 'jason': 'lucia'}
# guns the saves hold but no compendium lists (flare gun, stun gun, spades, baton, speargun): the game doesn't discover them
UNLISTED = {J(n) for n in gunvariants.RECIPES} - gunvariants.DISCOVERED
UNARMED = J('weaponspec_unarmed_default')
THROWN_BY_HASH = {J(sp): (sp, ammo, amt) for sp, (ammo, amt) in gundata.THROWN.items()}
# the weapons-list row's DamageModes and $0x73d707b5 of a thrown weapon, as game-written saves hold it (0 and 0 for the
# frag grenade and sticky bomb; the Molotov and Flash Grenade, 1.55.0: gundata.THROWN_COLUMNS)
THROWN_COLUMNS = {J(sp): v for sp, v in gundata.THROWN_COLUMNS.items()}
# 1.55.0: the guns and thrown weapons new in this version, marked new and not tested on a PS5 (NEW IN 1.55.0)
NEW_155 = frozenset(gamekits.NEW_155) | frozenset(gundata.THROWN_155)
_ITEMS_BY_HASH = {J(n): n for n in itemnames.ITEM_NAMES}
ITEM_LIMIT, ITEM_RESERVE, ITEM_MAX, ITEM_HEADROOM = money.ITEM_LIMIT, money.ITEM_RESERVE, money.ITEM_MAX, money.ITEM_HEADROOM


def _item_check(who, n, add):
    """Refuses with item_limit (its detail saying who has how many) when adding `add` Items entries to n passes
    money.item_cap, with this module's ITEM_MAX and ITEM_HEADROOM."""
    if money.item_over(n, add, ITEM_MAX, ITEM_HEADROOM, who):
        raise fl.FeatureError('item_limit', money.item_detail(who, n, add, ITEM_MAX, ITEM_HEADROOM))
_HEX = re.compile(r'(?:0x)?([0-9a-fA-F]{8})')
_HIST = re.compile(r'0x[0-9a-f]{8}')


def _h(x):
    return J(x) if isinstance(x, str) else x


def _type(h, gun=None):
    """1.57.0: the weapon's type key (weapontypes.TYPES: 'revolver', 'smg', ...), or a kit's by its gun; None when not
    known. For the page's type tags and search only."""
    return weapontypes.type_of(_h(h), [_h(gun)] if gun is not None else ())


def rows_of(spec):
    """Inventory rows one gun adds (each takes an Items entry)."""
    if spec in gundata.THROWN:
        return 2
    kit, _, mods = ALL_RECIPES[spec]
    return 1 + (1 + len(mods) if kit is not None else 0)


def _label(spec):
    """(what the game calls the weapon, its kind when the name doesn't say it), as the Ammo tab shows weapons."""
    h = J(spec)
    kind = savedit.weapon_label(spec)
    label = itemnames.ITEM_LABELS.get(h) or gamekits.LABELS.get(h) or gamelabels.QUALIFIER_LABELS.get(h)
    if not label:
        return kind, ''
    return label, ('' if kind.split(' ')[0].lower() in label.lower().replace(' ', '') else kind)


def _label_hash(h):
    """(label, kind, spec or None) for a weapon hash; label is '' when the weapon isn't identified."""
    spec = _ITEMS_BY_HASH.get(h)
    if spec:
        label, kind = _label(spec)
        return label, kind, spec
    return itemnames.ITEM_LABELS.get(h, ''), '', None


# ---------------------------------------------------------------- legendary weapons (reward and ex-con kits)
_LEGEND = re.compile(r'_(?:reward|excon)_')


def _legendary_table():
    """{kit hash: {gun, slot, label, edition, game, seen}} for the reward and ex-con finishes (weaponkit_*_reward_* and
    weaponkit_*_excon_*, the "legendary" weapons the player finds or is given) of the guns gunvariants knows a kit slot
    for. game: the catalogue saw it in a game-written save (tag game); seen: a save holds it under that gun (VARIANTS),
    else the game only names it (NAMED_VARIANTS); edition: tagged edition (the game may only honour it on that edition)."""
    import itemcatalog
    cat = {int(e['id'], 16): e for e in itemcatalog.ITEMS if e.get('k') == 'weapon_kit'}
    out = {}
    for gun in sorted(set(gunvariants.VARIANTS) | set(gunvariants.NAMED_VARIANTS)):
        ks = gunvariants.KIT_SLOT.get(gun)
        if ks is None:
            continue
        seen = tuple(gunvariants.VARIANTS.get(gun, (None, ()))[1])
        for k in seen + tuple(gunvariants.NAMED_VARIANTS.get(gun, ())):
            e = cat.get(k)
            if not e or k in out or not _LEGEND.search(e.get('n') or ''):
                continue
            tags = e.get('tg') or []
            out[k] = {'gun': gun, 'slot': ks, 'label': e.get('t') or gamelabels.QUALIFIER_LABELS.get(k) or e.get('n'),
                      'edition': 'edition' in tags, 'game': 'game' in tags, 'seen': k in seen}
    return out


# the award catalogue names each kit's gun (weaponawards); a kit it puts under another gun isn't offered as legendary
# (the Soldier's Combat Knife: the Combat Knife's, not the Hunting Knife's)
LEGENDARY = {k: e for k, e in _legendary_table().items() if k not in weaponawards.AWARDS or weaponawards.AWARDS[k][1] == e['gun']}
ADD_WORKING = True                  # 1.53.0: an added gun works, from the car's trunk (WHERE ADDED GUNS GO)
ADDED_TO = 'trunk'                  # where the game keeps an owned gun a character doesn't carry
LEGENDARY_WORKING = True            # 1.53.1: back, written equipped (vyriith's PS5 test, LEGENDARY WEAPONS EQUIPPED); withdrawn in 1.52.0
# legendary / standout weapons seen in the game on a PS5 after Save Garage wrote them: kit -> who tested it
PS5_TESTED = {0x555e2464: 'vyriith', 0xb45b016e: 'vyriith'}     # the Little Friend W-10 and Lyle's H&L .38 (7 Dec 2026)
STANDOUT = weaponawards.AWARDS      # 1.53.1: kit -> (award id, gun, kit slot), from the game's award catalogue (STANDOUT WEAPONS)
# 1.56.0: the story kits among them (STORY WEAPONS AS STANDOUTS, tools/gen_weaponawards.py STORY_KITS): the story gives them
STORY_STANDOUT = frozenset({0x64572c77})                         # Gil's Kalinga .50 (GitHub #194)


def held_weapons(b):
    """Every row a character holds under its weapon container (weapon rows, their kits, parts and camos):
    {who: {guid: (list, item, slot, parent guid, quantity, equipped)}}. A character whose inventory can't be read is left
    out (the edits that need it refuse it themselves)."""
    try:
        _, invs = _inventories(fl.Save(b).text(SEC))
    except (money.SaveError, savedit.SaveError, ValueError, KeyError, TypeError, IndexError):   # no inventory section, or not one we read
        return {}
    out = {}
    for who, _, nth in CHARACTERS:
        try:
            view = _view(invs[nth], who)
        except (money.SaveError, savedit.SaveError, ValueError, KeyError, TypeError, IndexError):
            continue
        inv = invs[nth]
        by_parent = {}
        for r in view['rows']:
            by_parent.setdefault(r['parent_guid'], []).append(r)
        rows, queue, seen = {}, [view['container']], set()
        while queue:
            g = queue.pop()
            for r in by_parent.get(g, ()):
                if r['guid'] in seen or r['guid'] == g:
                    continue
                seen.add(r['guid'])
                L = inv[LISTS[r['list'] - 1]]
                qty, flag = L[Q], L[F]
                qty = qty if isinstance(qty, list) else qty.get('$data', [])
                flag = flag if isinstance(flag, list) else flag.get('$data', [])
                rows[r['guid']] = (r['list'], r['item'], r['slot'], r['parent_guid'], qty[r['pos']], flag[r['pos']])
                queue.append(r['guid'])
        out[who] = rows
    return out


def check_kept(before, after, strict=True):
    """Refuse (FeatureError weapons_lost) when a weapon, kit, part or camo a character held before the edit isn't held
    after it in the same place: the same row (Guid) with the same item under the same parent and, strict, the same slot,
    quantity and equipped flag. A character readable before and not after is refused too."""
    for who, rows in before.items():
        now = after.get(who)
        if now is None:
            raise fl.FeatureError('weapons_lost', "%s's weapons can't be read after the edit" % NAME[who])
        for guid, old in rows.items():
            new = now.get(guid)
            same = new is not None and (new == old if strict else (new[0], new[1], new[3]) == (old[0], old[1], old[3]))
            if not same:
                raise fl.FeatureError('weapons_lost', '%s (%s) would be lost or changed' % (_what(old[1]), NAME[who]))


# ---------------------------------------------------------------- reading and checking one inventory
def _column(x, bools):
    """The values of one list column: a typed array {"$content": ..., "$data": [...]} or, for true/false, a bare list."""
    if bools:
        if not isinstance(x, list) or not all(isinstance(v, bool) for v in x):
            raise fl.FeatureError('guns_layout')
        return x
    if not isinstance(x, dict) or set(x) - {'$content', '$data'} or not isinstance(x.get('$data', []), list):
        raise fl.FeatureError('guns_layout')
    vals = x.get('$data', [])
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
        raise fl.FeatureError('guns_layout')
    return vals


def _view(inv, who):
    """Everything the edit needs from one character's inventory, after checking it. Raises FeatureError."""
    if not isinstance(inv, dict) or any(k not in inv for k in (K_INV_ID, money.K_ITEMS, money.K_PARENTS, K_HISTORY) + LISTS):
        raise fl.FeatureError('guns_layout')
    if not isinstance(inv[K_INV_ID], int) or inv[K_INV_ID] & M32 != INVENTORY_ID[who]:
        raise fl.FeatureError('guns_layout')
    rows = []
    for li, L in enumerate(LISTS, 1):
        obj = inv[L]
        if not isinstance(obj, dict) or any(k not in obj for k in MAIN_COLUMNS):
            raise fl.FeatureError('guns_layout')
        if (li == 1 and tuple(obj) != MAIN_COLUMNS) or (li == 3 and tuple(obj) != WEAPON_COLUMNS):
            raise fl.FeatureError('guns_layout')
        cols = {}
        for k, v in obj.items():
            if k in (G, P, I, S, Q) or li in (1, 3):    # the columns this edit reads or writes: their types too
                cols[k] = _column(v, k in BOOL_COLUMNS)
            elif isinstance(v, list):                   # other lists' own columns (names, flags): only their length
                cols[k] = v
            elif isinstance(v, dict) and isinstance(v.get('$data', []), list):
                cols[k] = v.get('$data', [])
            else:
                raise fl.FeatureError('guns_layout')
        n = len(cols[G])
        if any(len(v) != n for v in cols.values()):
            raise fl.FeatureError('guns_layout')
        for i in range(n):
            rows.append({'list': li, 'pos': i, 'guid': cols[G][i], 'parent': cols[P][i], 'item': cols[I][i] & M32, 'slot': cols[S][i] & M32})
    items = _column(inv[money.K_ITEMS], False)
    parents = _column(inv[money.K_PARENTS], False)
    guids = [r['guid'] for r in rows]
    if len(set(guids)) != len(guids) or len(set(parents)) != len(parents):
        raise fl.FeatureError('inventory_damaged')
    if Counter(items) != Counter((r['pos'] << 4) | r['list'] for r in rows):   # a long Items array is over the usual size, not damage
        raise fl.FeatureError('inventory_damaged')
    known = set(guids)
    used = Counter()
    for r in rows:
        if not 0 <= r['parent'] < len(parents) or parents[r['parent']] not in known:
            raise fl.FeatureError('inventory_damaged')
        used[r['parent']] += 1
    if len(used) != len(parents):
        raise fl.FeatureError('inventory_damaged')               # a ParentGuids entry with nothing under it
    by_guid = {r['guid']: r for r in rows}
    for r in rows:
        r['parent_guid'] = parents[r['parent']]
    roots = [r for r in rows if r['list'] == 5 and r['item'] == ROOT_ITEM and r['slot'] == ROOT_SLOT[who]]
    if len(roots) != 1:
        raise fl.FeatureError('guns_layout')
    conts = [r for r in rows if r['list'] == 1 and r['item'] == CONTAINER and r['slot'] == CONTAINER_SLOT]
    if len(conts) != 1 or conts[0]['parent_guid'] != roots[0]['guid']:
        raise fl.FeatureError('guns_layout')
    hist = inv[K_HISTORY]
    if not isinstance(hist, list) or not all(isinstance(x, dict) and set(x) == {'$data'} and isinstance(x['$data'], str)
                                             and _HIST.fullmatch(x['$data']) for x in hist):
        raise fl.FeatureError('guns_layout')
    history = [int(x['$data'], 16) for x in hist]
    if history != sorted(set(history)):
        raise fl.FeatureError('guns_layout')
    weapons = {r['item'] for r in rows if r['list'] == 3}
    ammo = {r['item'] for r in rows if r['list'] == 1 and r['slot'] == AMMO_SLOT and r['parent_guid'] == roots[0]['guid']}
    return {'rows': rows, 'by_guid': by_guid, 'items': items, 'parents': parents, 'history': history, 'weapons': weapons,
            'ammo': ammo, 'root': roots[0]['guid'], 'container': conts[0]['guid']}


def _state(spec, view):
    """'owned' (the character has it), 'can_add', or 'ammo_only' (a thrown weapon's ammo row without its weapon row,
    which no save shows; left alone)."""
    if J(spec) in view['weapons']:
        return 'owned'
    if spec in gundata.THROWN and J(gundata.THROWN[spec][0]) in view['ammo']:
        return 'ammo_only'
    return 'can_add'


def _plan_state(wp, view):
    if wp['item'] in view['weapons']:
        return 'owned'
    if wp['thrown'] and wp['ammo'][0] in view['ammo']:
        return 'ammo_only'
    return 'can_add'


def _gun_spec_for(gun, who):
    """(spec, bucket) to add a gun a character doesn't carry: 'verified' when offered, 'experimental' when a recipe of
    the More guns list has it; (None, None) when it can't be added."""
    spec = _ITEMS_BY_HASH.get(gun)
    if spec in OFFERED[who]:
        return spec, 'verified'
    if spec in EXPERIMENTAL[who] and spec not in gundata.THROWN:
        return spec, 'experimental'
    return None, None


def _legendary_states(view, who):
    """{kit: state} for every LEGENDARY kit: 'owned' (a row of it under any of the character's weapons), 'add' (the
    character's own gun at slotid_owned_weapons_0 takes it: every row under the gun is in the gun's kit slot), 'with_gun'
    (the character has no row of that gun, which can be added by recipe first), or None (can't be added here)."""
    by_parent = {}
    for r in view['rows']:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    held, owned = set(), {}
    for r in view['rows']:
        if r['list'] == 3:
            held |= {c['item'] for c in by_parent.get(r['guid'], ())}
            if r['parent_guid'] == view['container'] and r['slot'] == OWNED_SLOT:
                owned.setdefault(r['item'], r)
    out = {}
    for k, e in LEGENDARY.items():
        if k in held:
            out[k] = 'owned'
        elif e['gun'] in owned:
            kids = [c for c in by_parent.get(owned[e['gun']]['guid'], ()) if c['list'] == 1]
            out[k] = 'add' if all(c['slot'] == e['slot'] for c in kids) else None
        elif e['gun'] not in view['weapons'] and _gun_spec_for(e['gun'], who)[0]:
            out[k] = 'with_gun'
        else:
            out[k] = None
    return out


_SHOP_KITS = {J(n): n for n in gamekits.RECIPES}


def _finish_only(view):
    """Guns the character holds (its row at slotid_owned_weapons_0) that the shop sells with a default kit (gamekits.RECIPES)
    but that have kits and none of them is that default kit: the shape Save Garage's More guns wrote before 1.53.0 (one
    finish, no parts), which didn't show in the game on a PS5 (gamekits.py). Only read, never changed here:
    [{'id', 'label', 'kind', 'name', 'finish'}], 'finish' the finish's hash when it is the one the old recipe wrote."""
    by_parent = {}
    for r in view['rows']:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    out = []
    for r in view['rows']:
        if r['list'] != 3 or r['parent_guid'] != view['container'] or r['slot'] != OWNED_SLOT:
            continue
        spec = _SHOP_KITS.get(r['item'])
        if spec is None or r['item'] not in gamekits.FINISH_ONLY_BEFORE:      # 1.55.0: the story's GPMG is the game's shape
            continue
        kits = {c['item'] for c in by_parent.get(r['guid'], ()) if c['list'] == 1}
        if not kits or _h(gamekits.RECIPES[spec][0]) in kits:
            continue
        label, kind = _label(spec)
        old = gamekits.FINISH_ONLY_BEFORE.get(r['item'])
        out.append({'id': fl.hexid(r['item']), 'label': label, 'kind': kind, 'name': spec, 'type': _type(r['item']),
                    'finish': fl.hexid(old) if old in kits else None})
    out.sort(key=lambda x: (x['label'].lower(), x['id']))
    return out


def _legendary_entry(k, state, who):
    e = LEGENDARY[k]
    spec = _ITEMS_BY_HASH.get(e['gun'])
    glabel = _label_hash(e['gun'])[0]
    extra = rows_of(_gun_spec_for(e['gun'], who)[0]) if state == 'with_gun' else 0
    return {'id': fl.hexid(k), 'label': e['label'], 'gun': fl.hexid(e['gun']), 'gunLabel': glabel, 'name': spec,
            'type': _type(k, e['gun']), 'words': weapontypes.words(k), 'kind': glabel, 'edition': e['edition'], 'gameWritten': e['game'], 'seen': e['seen'],
            'withGun': state == 'with_gun', 'rows': 1 + extra, 'experimental': k not in PS5_TESTED, 'ps5Tested': k in PS5_TESTED}


def _recipe_plan(spec, mode):
    """Uniform planned-weapon dict from a gundata recipe (verified or experimental)."""
    label, kind = _label(spec)
    if spec in gundata.THROWN:
        ammo, amount = gundata.THROWN[spec]
        return {'item': J(spec), 'name': spec, 'label': label, 'kind': kind, 'thrown': True,
                'ammo': (J(ammo), amount), 'tree': (), 'rows': 2, 'parts': 0, 'mode': mode}
    kit, kit_slot, mods = ALL_RECIPES[spec]
    if kit is None:                                      # a bare weapon row, as the game writes a tool or a plain melee weapon
        return {'item': J(spec), 'name': spec, 'label': label, 'kind': kind, 'thrown': False,
                'ammo': None, 'tree': (), 'rows': 1, 'parts': 0, 'mode': mode}
    tree = [(-1, _h(kit), _h(kit_slot), 1, True)] + [(0, _h(m), _h(sl), 1, True) for m, sl in mods]
    return {'item': J(spec), 'name': spec, 'label': label, 'kind': kind, 'thrown': False,
            'ammo': None, 'tree': tuple(tree), 'rows': 1 + len(tree), 'parts': len(mods), 'mode': mode}


def _copy_sources(inv, view):
    """Weapons carried under this character's weapon container that can be copied to the other character:
    {weapon hash: planned-weapon dict}, preserving each weapon's kit(s) and main-list parts/attachments."""
    by_parent = {}
    for r in view['rows']:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    qty_col = _column(inv[money.K_MAIN][Q], False)
    flag_col = _column(inv[money.K_MAIN][F], True)

    def subtree(guid):
        """BFS walk of main-list descendants -> list of (parent_idx, item, slot, qty, eq), or None if non-main/bad."""
        tree = []
        queue = [(-1, c) for c in by_parent.get(guid, ())]
        while queue:
            pidx, node = queue.pop(0)
            if node['list'] != 1:
                return None
            q = qty_col[node['pos']]
            if q < 1:
                return None
            idx = len(tree)
            tree.append((pidx, node['item'], node['slot'], q, flag_col[node['pos']]))
            for ch in by_parent.get(node['guid'], ()):
                queue.append((idx, ch))
        return tree

    grouped = {}
    for wr in view['rows']:
        if wr['list'] == 3 and wr['parent_guid'] == view['container'] and wr['item'] != UNARMED:
            grouped.setdefault(wr['item'], []).append(wr)
    out = {}
    for h, rows in grouped.items():
        # Prefer the character's owned row over a trunk/locker copy, then the row with the most attachments/parts.
        candidates = []
        for wr in rows:
            if wr['slot'] == UNOWNED_SLOT:
                if h not in THROWN_BY_HASH:
                    continue
                sp, ammo, amount = THROWN_BY_HASH[h]
                label, kind = _label(sp)
                candidates.append((1, 0, -wr['pos'], {
                    'item': h, 'name': sp, 'label': label, 'kind': kind, 'thrown': True,
                    'ammo': (J(ammo), amount), 'tree': (), 'rows': 2, 'parts': 0, 'mode': 'copy'}))
                continue
            label, kind, spec = _label_hash(h)
            if not label:
                continue                                 # keep unidentified hex-only weapons off the UI
            tree = subtree(wr['guid'])
            if tree is None:
                continue
            parts = sum(1 for p, *_ in tree if p >= 0)
            candidates.append((2 if wr['slot'] == OWNED_SLOT else 1, len(tree), -wr['pos'], {
                'item': h, 'name': spec, 'label': label, 'kind': kind, 'thrown': False,
                'ammo': None, 'tree': tuple(tree), 'rows': 1 + len(tree), 'parts': parts, 'mode': 'copy'}))
        if candidates:
            candidates.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
            out[h] = candidates[0][3]
    return out


def _inventories(t):
    p = fl.payload(t, SEC)
    invs = p.get(K_INVS) if isinstance(p, dict) else None
    if not isinstance(invs, list) or len(invs) < 2:
        raise fl.FeatureError('guns_layout')
    return p, invs


# ---------------------------------------------------------------- read
def _arrival(spec):
    """Where an added weapon is found in the game ('wheel': thrown weapons, written carried; 'trunk': every gun, written
    stored, WHERE ADDED GUNS GO) and whether it is new in 1.55.0 (not tested on a PS5)."""
    return {'arrives': 'wheel' if spec in gundata.THROWN else ADDED_TO, 'new': spec in NEW_155}


def _weapon_candidates():
    """{hash: 'seen' | 'named-finish'} for the weapon entries 'discover' can add (never the guns no save shows)."""
    import compendium
    out = {}
    for c in compendium.CANDIDATES[compendium.T_WEAPONS]:
        if c['grade'] == 'seen':
            out[c['hash']] = 'seen'
        elif (c['name'] or '').startswith('weaponkit_') and not c['name'].endswith('_001'):
            out[c['hash']] = 'named-finish'
    return out


def read(b):
    s = fl.Save(b)
    t = s.text(SEC)
    try:
        _, invs = _inventories(t)
    except (fl.FeatureError, ValueError, KeyError, TypeError):
        invs = None
    try:
        import compendium
        found = {h for h, _ in compendium._lists(s.text(compendium.SEC)).get(compendium.T_WEAPONS, [])}
    except Exception:
        found = None
    views, problems = {}, {}
    for who, _, nth in CHARACTERS:
        try:
            if invs is None:
                raise fl.FeatureError('guns_layout')
            views[who] = _view(invs[nth], who)
        except fl.FeatureError as e:
            problems[who] = str(e)
    sources = {who: _copy_sources(invs[NTH[who]], views[who]) for who in views}
    chars = []
    for who, name, nth in CHARACTERS:
        c = {'key': who, 'name': name, 'problem': problems.get(who), 'offered': [], 'owned': [], 'left': [],
             'experimental': [], 'experimentalOwned': [], 'experimentalLeft': [], 'copyable': [], 'legendary': [], 'legendaryOwned': [],
             'finishOnly': [], 'variants': [], 'variantsOwned': None,
             'items': None, 'itemsFree': None}
        if who not in views:
            chars.append(c)
            continue
        view = views[who]
        c['items'] = len(view['items'])
        c['itemsFree'] = money.item_cap(len(view['items']), ITEM_MAX, ITEM_HEADROOM) - len(view['items'])
        full = _ext_plan(view, who, 'all', 'all', True)             # what finishes and parts could still go under the guns it has
        plain = _ext_plan(view, who, 'all', 'all', False)
        c['finishes'] = {'guns': len(plain['guns']), 'variants': len(plain['seen']), 'named': len(full['named']),
                         'mods': sum(1 for r in plain['rows'] if r[3] == 'mod'), 'rows': len(plain['rows']),
                         'rowsWithNamed': len(full['rows'])}
        for spec in OFFERED[who]:
            label, kind = _label(spec)
            entry = {'id': fl.hexid(J(spec)), 'name': spec, 'label': label, 'kind': kind, 'type': _type(spec), 'rows': rows_of(spec),
                     'thrown': spec in gundata.THROWN, 'ammo': gundata.THROWN.get(spec, (None, None))[1],
                     'discovered': None if found is None else J(spec) in found, **_arrival(spec)}
            state = _state(spec, view)
            c['offered' if state == 'can_add' else 'owned' if state == 'owned' else 'left'].append(entry)
        for spec in EXPERIMENTAL[who]:
            label, kind = _label(spec)
            entry = {'id': fl.hexid(J(spec)), 'name': spec, 'label': label, 'kind': kind, 'type': _type(spec), 'rows': rows_of(spec),
                     'thrown': spec in gundata.THROWN, 'ammo': gundata.THROWN.get(spec, (None, None))[1],
                     'discovered': None if found is None else J(spec) in found, 'experimental': True, **_arrival(spec)}
            state = _state(spec, view)
            c['experimental' if state == 'can_add' else 'experimentalOwned' if state == 'owned' else 'experimentalLeft'].append(entry)
        c['finishOnly'] = _finish_only(view)
        leg = _legendary_states(view, who)
        c['legendary'] = sorted((_legendary_entry(k, st, who) for k, st in leg.items() if st in ('add', 'with_gun')),
                                key=lambda x: (x['gunLabel'].lower(), x['label'].lower())) if LEGENDARY_WORKING else []
        c['legendaryOwned'] = sorted((_legendary_entry(k, st, who) for k, st in leg.items() if st == 'owned'),
                                     key=lambda x: (x['gunLabel'].lower(), x['label'].lower()))
        other = OTHER[who]
        if other in sources:
            copy_list = []
            for h, wp in sources[other].items():
                if _plan_state(wp, view) != 'can_add':
                    continue
                copy_list.append({
                    'id': fl.hexid(h), 'name': wp['name'], 'label': wp['label'], 'kind': wp['kind'], 'type': _type(h),
                    'rows': wp['rows'], 'parts': wp['parts'], 'thrown': wp['thrown'],
                    'ammo': wp['ammo'][1] if wp['thrown'] else None,
                    'from': other, 'fromName': NAME[other],
                    'discovered': None if found is None else h in found, 'experimental': True,
                    'arrives': 'wheel' if wp['thrown'] else ADDED_TO, 'new': False})
            copy_list.sort(key=lambda x: (x['label'].lower(), x['id']))
            c['copyable'] = copy_list
        try:                                                        # 1.57.0: the weapon variants (items.variant_offers)
            import items
            c['variants'], c['variantsOwned'] = items.variant_offers(invs[nth], who)
            # 1.57.0 (GitHub #271): the reward, ex-con and story weapons are in the one Standout weapons list
            # (standoutList), so each weapon is offered once on the Guns tab; Weapon parts still has them all
            c['variants'] = [v for v in c['variants'] if int(v['id'], 16) not in STANDOUT_KITS]
        except fl.FeatureError:
            c['variants'], c['variantsOwned'] = [], None
        chars.append(c)
    so = _standout_read(b, views, invs)
    cands = _weapon_candidates()
    disc = None if found is None else {'missing': sum(1 for h, g in cands.items() if g == 'seen' and h not in found),
                                       'missingNamedFinishes': sum(1 for h, g in cands.items() if g == 'named-finish' and h not in found)}
    return {'feature': FEATURE, 'characters': chars, 'discover': disc, 'itemLimit': ITEM_LIMIT, 'itemReserve': ITEM_RESERVE, 'itemMax': ITEM_MAX,
            'itemSeen': money.ITEM_SEEN, 'itemHeadroom': ITEM_HEADROOM,
            'notOffered': {who: [dict(zip(('label', 'kind'), _label(sp)), id=fl.hexid(J(sp)), name=sp, type=_type(sp)) for sp in gundata.NOT_OFFERED[who]]
                           for who, _, _ in CHARACTERS},
            'legendaryWorking': LEGENDARY_WORKING, 'addWorking': ADD_WORKING, 'addedTo': ADDED_TO, 'risk': 'experimental',
            'standout': so, 'standoutList': _standout_list(views, chars, so)}


# ---------------------------------------------------------------- one Standout weapons list (1.57.0, GitHub #271)
STANDOUT_WAYS = ('both', 'lucia', 'jason', 'pickup')
STANDOUT_KITS = frozenset(STANDOUT) | frozenset(LEGENDARY)      # every weapon of the one list


def _held_kits(view):
    """Every kit under any of a character's weapons (a found reward or ex-con weapon is one, wherever its gun is)."""
    guids = {r['guid'] for r in view['rows'] if r['list'] == 3}
    return {r['item'] for r in view['rows'] if r['parent_guid'] in guids}


def _standout_list(views, chars, so):
    """read()'s 'standoutList' (1.57.0, GitHub #271, LukaJanky): the Guns tab showed the same reward and ex-con weapons
    twice, as Standout weapons (STANDOUT WEAPONS) and Legendary weapons (LEGENDARY WEAPONS EQUIPPED), added two ways.
    This is one list of them, each weapon once, with the ways it can be added in this save. It is only read: every way
    is a choice apply() already took in 1.56.0, so a way writes exactly the bytes that choice wrote.
      'both', 'lucia', 'jason': legendary {who: [kit]} for those characters, the PS5-tested write (vyriith: in use on
        that gun, the gun brought along when the character has none). Preferred, so a tick picks it first.
      'pickup': standout [kit], as the game's pickup writes it (STANDOUT WEAPONS, an Xbox save, not tested on a PS5).
        Offered only where the legendary write can't give the weapon to everyone without it: Gil's Kalinga .50 and the
        Soldier's Combat Knife, which aren't in LEGENDARY, or a character the legendary write can't take it.
    {'weapons': [{id, label, gun, gunLabel, ..., 'ways', 'way' (the first way), 'rows' {way: inventory rows}}],
     'left': [the weapons no way can add yet, with 'state' needs_gun or layout], 'owned': how many both characters have,
     'other': how many no way can add for another reason (the pickup way needs what the save doesn't say)}."""
    out = {'weapons': [], 'left': [], 'owned': 0, 'other': 0}
    ok = [w for w in NTH if w in views]
    if not ok:
        return out
    held = {w: _held_kits(views[w]) for w in ok}
    by = {c['key']: c for c in chars if c['key'] in views}
    leg = {w: {e['id']: e for e in by[w].get('legendary') or ()} for w in ok}
    pick = {} if so.get('problem') else {e['id']: e for e in so.get('weapons') or ()}
    for k in sorted(STANDOUT_KITS):
        kid = fl.hexid(k)
        lacking = [w for w in ok if k not in held[w]]
        if not lacking:
            out['owned'] += 1
            continue
        ways = ['both'] if len(lacking) == 2 and all(kid in leg[w] for w in lacking) else []
        ways += [w for w in lacking if kid in leg[w]]
        p = pick.get(kid)
        if p and p['state'] == 'ready' and p['rows'] and not all(kid in leg[w] for w in lacking):
            ways.append('pickup')
        gun = STANDOUT[k][1] if k in STANDOUT else LEGENDARY[k]['gun']
        e = LEGENDARY.get(k) or {}
        glabel = _label_hash(gun)[0] or _catalog_label(gun)
        rows = {w: leg[w][kid]['rows'] for w in lacking if kid in leg[w]}
        if 'both' in ways:
            rows['both'] = rows['lucia'] + rows['jason']
        if 'pickup' in ways:
            rows['pickup'] = p['rows']
        row = {'id': kid, 'label': _standout_label(k), 'gun': fl.hexid(gun), 'gunLabel': glabel, 'name': _ITEMS_BY_HASH.get(gun),
               'type': _type(k, gun), 'words': weapontypes.words(k), 'story': k in STORY_STANDOUT, 'edition': bool(e.get('edition')),
               'gameWritten': e.get('game') if e else None, 'ps5Tested': k in PS5_TESTED,
               'withGun': [w for w in lacking if leg[w].get(kid, {}).get('withGun')], 'has': [w for w in ok if k in held[w]],
               'ways': ways, 'way': ways[0] if ways else None, 'rows': rows}
        if ways:
            out['weapons'].append(row)
        elif p and p['state'] in ('needs_gun', 'layout'):
            out['left'].append(dict(row, state=p['state'], needs=p['needs']))
        else:
            out['other'] += 1
    out['weapons'].sort(key=lambda x: (x['label'].lower(), x['id']))
    out['left'].sort(key=lambda x: (x['label'].lower(), x['id']))
    return out


# ---------------------------------------------------------------- standout weapons (1.53.1): written the way a pickup is
K_AWARDS, K_AWARD_IDS, K_AWARD_COUNTS = '$0x767f4a33', '$0x1234eb01', '$0x1085b437'


def _catalog_label(h):
    """The game's name for an item from the Wardrobe catalogue, or ''."""
    import itemcatalog
    return next((e.get('t') or '' for e in itemcatalog.ITEMS if int(e['id'], 16) == h), '')


def _standout_label(k):
    return (LEGENDARY.get(k) or {}).get('label') or _catalog_label(k) or _what(k)


def _award_ids(inv, missing_ok=False):
    """(ids, counts) of one inventory's AwardIds, each a list of ints; FeatureError guns_layout when it isn't the
    two typed arrays of equal length the game writes (missing_ok: None when the inventory has no AwardIds at all)."""
    if missing_ok and isinstance(inv, dict) and K_AWARDS not in inv:
        return None
    aw = inv.get(K_AWARDS) if isinstance(inv, dict) else None
    if not isinstance(aw, dict) or set(aw) != {K_AWARD_IDS, K_AWARD_COUNTS}:
        raise fl.FeatureError('guns_layout')
    ids, counts = _column(aw[K_AWARD_IDS], False), _column(aw[K_AWARD_COUNTS], False)
    if len(ids) != len(counts):
        raise fl.FeatureError('guns_layout')
    return [x & M32 for x in ids], counts


def _active_character(b):
    """'lucia' or 'jason': the character the save was made as (PlayerPed's model, the same as ScriptInitialSpawn's
    LastPlayerCharacter, as teleport.py reads it). FeatureError standout_character when the save doesn't say."""
    import teleport
    try:
        return teleport._state(fl.Save(b))['character']
    except (fl.FeatureError, money.SaveError, savedit.SaveError, ValueError, KeyError, TypeError):   # no PlayerPed section, or no player
        raise fl.FeatureError('standout_character')


def _standout_char(view, inv, k):
    """One character's side of a standout kit: {'gun': its gun row or None, 'kits': its kit rows under that gun, 'have':
    the kit is under any of its weapons, 'award': the award id is in its AwardIds, 'fits': the gun row only holds kits
    in the kit's slot (the shape a pickup goes into)}."""
    award, gun, slot = STANDOUT[k]
    by_parent = {}
    for r in view['rows']:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    row = next((r for r in view['rows'] if r['list'] == 3 and r['item'] == gun and r['parent_guid'] == view['container']
                and r['slot'] == OWNED_SLOT), None)
    kids = [c for c in by_parent.get(row['guid'], ())] if row else []
    have = any(c['item'] == k for r in view['rows'] if r['list'] == 3 for c in by_parent.get(r['guid'], ()))
    return {'gun': row, 'kits': [c for c in kids if c['list'] == 1], 'have': have,
            'fits': row is not None and all(c['list'] == 1 and c['slot'] == slot for c in kids),
            'award': award in _award_ids(inv)[0]}


def _standout_states(views, invs):
    """{kit: (state, {who: side})}: 'owned' (both characters hold the kit and the award), 'ready' (whatever is missing
    can be written: each character without the kit has the gun, in the shape a pickup goes into), 'needs_gun' (a
    character without the kit has no row of the gun at slotid_owned_weapons_0), 'layout' (its gun row holds something
    other than kits in the kit's slot)."""
    out = {}
    for k in STANDOUT:
        sides = {who: _standout_char(views[who], invs[NTH[who]], k) for who in NTH}
        if all(s['have'] and s['award'] for s in sides.values()):
            st = 'owned'
        elif any(not s['have'] and s['gun'] is None for s in sides.values()):
            st = 'needs_gun'
        elif any(not s['have'] and not s['fits'] for s in sides.values()):
            st = 'layout'
        else:
            st = 'ready'
        out[k] = (st, sides)
    return out


def _standout_read(b, views, invs):
    """read()'s 'standout': the standout weapons and what adding each would need."""
    out = {'active': None, 'problem': None, 'weapons': [], 'owned': 0}
    try:
        out['active'] = _active_character(b)
    except fl.FeatureError as e:
        out['problem'] = str(e)
    if invs is None or set(views) != set(NTH):
        out['problem'] = out['problem'] or 'guns_layout'
        return out
    try:
        states = _standout_states(views, invs)
    except fl.FeatureError as e:
        out['problem'] = out['problem'] or str(e)
        return out
    for k, (st, sides) in states.items():
        if st == 'owned':
            out['owned'] += 1
            continue
        award, gun, _ = STANDOUT[k]
        glabel = _label_hash(gun)[0] or _catalog_label(gun)
        out['weapons'].append({'id': fl.hexid(k), 'label': _standout_label(k), 'gun': fl.hexid(gun), 'gunLabel': glabel,
                               'name': _ITEMS_BY_HASH.get(gun), 'type': _type(k, gun), 'words': weapontypes.words(k),
                               'award': fl.hexid(award), 'state': st, 'ps5Tested': k in PS5_TESTED,
                               'story': k in STORY_STANDOUT,
                               'needs': [NAME[w] for w, s in sides.items() if not s['have'] and s['gun'] is None],
                               'rows': sum(1 for s in sides.values() if not s['have'])})
    out['weapons'].sort(key=lambda x: (x['label'].lower(), x['id']))
    return out


def _parse_standout(want):
    """'all' or [kit hashes] from the choice's 'standout'."""
    if want is None or want == 'all':
        return want
    if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
        raise fl.FeatureError('bad_request')
    out = []
    for x in want:
        m = _HEX.fullmatch(x)
        if not m:
            raise fl.FeatureError('bad_request')
        h = int(m.group(1), 16)
        if h not in out:
            out.append(h)
    return out


def _flag_span(txt, nth):
    e = money._array_end(txt, nth, F)
    return txt.rindex(b'[', 0, e) + 1, e


def _award_obj(txt, nth, key):
    """Start of the nth inventory's AwardIds typed array `key` in the section text."""
    s, _ = fl.walk(txt, fl.CODE, fl.key(SEC), K_INVS)
    inv = fl.elements(txt, s)[nth][0]
    aw, _ = fl.member(txt, inv, K_AWARDS)
    return fl.member(txt, aw, key)[0]


def _standout(b, want):
    """Standout weapons written the way picking one up in the world writes it (vyriith's saves, #156): for both
    characters the kit under the gun and the award id in AwardIds, the kit equipped on the character the save was made
    as (the kit it had equipped on that gun unequipped). (new bytes, log, kits added, {who: {guid of an unequipped kit}}).
    A weapon both characters already have is skipped, so applying the result again changes nothing."""
    if not want:
        return b, [], [], {}
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = _inventories(t)
    views = {who: _view(invs[NTH[who]], who) for who in NTH}
    states = _standout_states(views, invs)
    if want == 'all':
        kits = [k for k in sorted(STANDOUT) if states[k][0] == 'ready']
    else:
        kits = []
        for k in want:
            if k not in STANDOUT:
                raise fl.FeatureError('not_offered', '%s is not a standout weapon' % _what(k))
            st, sides = states[k]
            if st == 'needs_gun':
                gl = _label_hash(STANDOUT[k][1])[0] or _catalog_label(STANDOUT[k][1]) or _what(STANDOUT[k][1])
                raise fl.FeatureError('not_offered', '%s needs the %s for %s first' % (
                    _standout_label(k), gl, ' and '.join(NAME[w] for w, sd in sides.items() if not sd['have'] and sd['gun'] is None)))
            if st == 'layout':
                raise fl.FeatureError('not_offered', "%s: the gun it goes under isn't laid out the way the game writes it" % _standout_label(k))
            if st == 'ready':
                kits.append(k)
    if not kits:
        return b, [], [], {}
    active = _active_character(b)
    plans = {who: {'rows': [], 'off': [], 'awards': []} for who in NTH}
    last = {}                                       # several for one gun: the last one is the one in use, as if picked up in turn
    for k in kits:
        if not states[k][1][active]['have']:
            last[STANDOUT[k][1]] = k
    for k in kits:
        award, gun, slot = STANDOUT[k]
        for who, side in states[k][1].items():
            p = plans[who]
            if not side['have']:
                on = who == active and last.get(gun) == k
                p['rows'].append((side['gun']['guid'], k, slot, on))
                if on:
                    p['off'] += [c for c in side['kits'] if c not in p['off']]
            if not side['award']:
                p['awards'].append(award)
    t2, unequipped = _write_kits(t, invs, views, plans)
    s.set_text(SEC, t2)
    log = []
    for who, p in plans.items():
        if p['rows'] or p['awards']:
            log.append({'what': 'guns', 'label': 'Standout weapons added (%s)' % NAME[who], 'from': '', 'to': len(p['rows']),
                        'character': who, 'standout': len(p['rows']), 'awards': len(p['awards']),
                        'equipped': who == active and bool(p['rows']),
                        'names': [_standout_label(r[1]) for r in p['rows']],
                        'rows': len(p['rows']), 'items': [len(views[who]['items']), len(views[who]['items']) + len(p['rows'])]})
    return s.build(), log, kits, unequipped


def _legendary(b, picks):
    """The legendary kits picked ({who: set of kits}, resolved by _legendary_picks; their guns are there by now), each
    written for that character the way vyriith's PS5 test (Discord, 7 Dec 2026) showed works: the kit row under the gun
    in the gun's kit slot, 1, EQUIPPED, the kit in use on that gun unequipped (several for one gun: the last one is in
    use), and its award id appended to the character's AwardIds when the award catalogue knows it and it isn't there
    (STANDOUT; a pickup writes it, and it is harmless). (new bytes, log, {who: {guid of an unequipped kit}})."""
    picks = {who: kits for who, kits in picks.items() if kits}
    if not picks:
        return b, [], {}
    s = fl.Save(b)
    t = s.text(SEC)
    _, invs = _inventories(t)
    views, plans = {}, {}
    for who in sorted(picks, key=NTH.get):
        view = views[who] = _view(invs[NTH[who]], who)
        by_parent = {}
        for r in view['rows']:
            by_parent.setdefault(r['parent_guid'], []).append(r)
        held = {c['item'] for r in view['rows'] if r['list'] == 3 for c in by_parent.get(r['guid'], ())}
        owned = {}
        for r in view['rows']:
            if r['list'] == 3 and r['parent_guid'] == view['container'] and r['slot'] == OWNED_SLOT:
                owned.setdefault(r['item'], r)
        aw = _award_ids(invs[NTH[who]], missing_ok=True)   # None: no AwardIds to write to (the award is left out)
        have_awards = None if aw is None else set(aw[0])
        kits = sorted(k for k in picks[who] if k not in held)
        last = {LEGENDARY[k]['gun']: k for k in kits}
        p = plans[who] = {'rows': [], 'off': [], 'awards': []}
        for k in kits:
            e = LEGENDARY[k]
            row = owned.get(e['gun'])
            kids = [c for c in by_parent.get(row['guid'], ()) if c['list'] == 1] if row else None
            if row is None or not all(c['slot'] == e['slot'] for c in kids):
                raise fl.FeatureError('verify_failed')
            on = last[e['gun']] == k
            p['rows'].append((row['guid'], k, e['slot'], on))
            if on:
                p['off'] += [c for c in kids if c not in p['off']]
            award = STANDOUT.get(k)
            if award and have_awards is not None and award[1] == e['gun'] and award[0] not in have_awards and award[0] not in p['awards']:
                p['awards'].append(award[0])
        if not p['rows']:
            del plans[who]
    if not plans:
        return b, [], {}
    t2, unequipped = _write_kits(t, invs, views, plans)
    s.set_text(SEC, t2)
    # 1.57.0 (GitHub #271): one Standout weapons list on the Guns tab, so the log says standout too
    log = [{'what': 'guns', 'label': 'Standout weapons added (%s)' % NAME[who], 'from': '', 'to': len(p['rows']),
            'character': who, 'legendary': len(p['rows']), 'awards': len(p['awards']), 'equipped': True,
            'names': [LEGENDARY[r[1]]['label'] for r in p['rows']],
            'rows': len(p['rows']), 'items': [len(views[who]['items']), len(views[who]['items']) + len(p['rows'])]}
           for who, p in plans.items()]
    return s.build(), log, unequipped


def _write_kits(t, invs, views, plans):
    """Writes plans {who: {'rows': [(gun row guid, kit, slot, equipped)], 'off': [kit rows to unequip], 'awards': [award
    ids]}} into the inventory section text t: the kit rows (1, equipped as planned), the planned kits unequipped, the
    award ids appended to AwardIds with a count of 1, then checks that nothing else changed. (new text, {who: {guid of
    an unequipped kit}})."""
    for who, p in plans.items():
        _item_check(who, len(views[who]['items']), len(p['rows']))
    t2 = t
    unequipped = {}
    for who, p in plans.items():
        nth = NTH[who]
        inv = invs[nth]
        flags = _column(inv[money.K_MAIN][F], True)
        for c in p['off']:
            if flags[c['pos']]:
                t2 = money._set(t2, _flag_span(t2, nth), c['pos'], 'true', 'false')
                unequipped.setdefault(who, set()).add(c['guid'])
        if p['rows']:
            batch = money.RowBatch(t2, nth)
            for parent_guid, item, slot, on in p['rows']:
                batch.add_row(batch.parent_index(parent_guid), item, slot, 1, equipped=on)
            t2 = batch.flush()
        if p['awards']:
            t2 = fl.typed_append(t2, _award_obj(t2, nth, K_AWARD_COUNTS), [b'1'] * len(p['awards']))
            t2 = fl.typed_append(t2, _award_obj(t2, nth, K_AWARD_IDS), [b'%d' % a for a in p['awards']])
    _verify_standout(t, t2, invs, views, plans, unequipped)
    return t2, unequipped


def _verify_standout(t, t2, invs, views, plans, unequipped):
    """The new inventory section is the old one plus exactly the planned kit rows (with their Items and ParentGuids
    entries), the planned flags turned off and the planned award ids appended (with a count of 1); nothing else."""
    top, invs2 = _inventories(t2)
    top0, _ = _inventories(t)
    if len(invs2) != len(invs) or {k: v for k, v in top.items() if k != K_INVS} != {k: v for k, v in top0.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who is None:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        p, view = plans[who], views[who]
        if K_AWARDS in a or p['awards']:
            ids0, cnt0 = _award_ids(a)
            ids1, cnt1 = _award_ids(z)
            if ids1 != ids0 + p['awards'] or cnt1 != cnt0 + [1] * len(p['awards']):
                raise fl.FeatureError('verify_failed')
        elif K_AWARDS in z:
            raise fl.FeatureError('verify_failed')
        a2, z2 = dict(a), dict(z)
        a2.pop(K_AWARDS, None), z2.pop(K_AWARDS, None)
        if list(a) != list(z):
            raise fl.FeatureError('verify_failed')
        off = {c['pos'] for c in p['off'] if c['guid'] in unequipped.get(who, ())}
        if off:                                              # the flags turned off: compare as if they hadn't been
            m = dict(a2[money.K_MAIN])
            flags = list(_column(m[F], True))
            for pos in off:
                flags[pos] = False
            m[F] = flags
            a2[money.K_MAIN] = m
        if not p['rows']:
            if a2 != z2:
                raise fl.FeatureError('verify_failed')
            continue
        plan = {'rows': [(g, k, sl, 'standout') for g, k, sl, _ in p['rows']]}
        _verify_rows(a2, z2, view, who, plan, {r[1]: r[3] for r in p['rows']})


def _verify_rows(old_inv, new_inv, old_view, who, plan, equipped):
    """_verify_ext for kit rows that may be added equipped: equipped {kit: flag} gives each added row's flag."""
    nv = _view(new_inv, who)
    for k in new_inv:
        if k not in (money.K_MAIN, money.K_ITEMS, money.K_PARENTS) and new_inv[k] != old_inv[k]:
            raise fl.FeatureError('verify_failed')
    for k, v in old_inv[money.K_MAIN].items():
        nvals = new_inv[money.K_MAIN][k] if isinstance(v, list) else new_inv[money.K_MAIN][k].get('$data', [])
        ovals = v if isinstance(v, list) else v.get('$data', [])
        if nvals[:len(ovals)] != ovals or (isinstance(v, dict) and v.get('$content') != new_inv[money.K_MAIN][k].get('$content')):
            raise fl.FeatureError('verify_failed')
    if nv['items'][:len(old_view['items'])] != old_view['items'] or nv['parents'][:len(old_view['parents'])] != old_view['parents']:
        raise fl.FeatureError('verify_failed')
    old_rows = {(r['list'], r['pos']) for r in old_view['rows']}
    added = [r for r in nv['rows'] if (r['list'], r['pos']) not in old_rows]
    if len(added) != len(plan['rows']) or any(r['list'] != 1 for r in added):
        raise fl.FeatureError('verify_failed')
    qty = _column(new_inv[money.K_MAIN][Q], False)
    flag = _column(new_inv[money.K_MAIN][F], True)
    if any(qty[r['pos']] != 1 or flag[r['pos']] is not equipped[r['item']] for r in added):
        raise fl.FeatureError('verify_failed')
    want = Counter((p, i, sl) for p, i, sl, _ in plan['rows'])
    got = Counter((r['parent_guid'], r['item'], r['slot']) for r in added)
    if want != got:
        raise fl.FeatureError('verify_failed')


# ---------------------------------------------------------------- apply
def _what(h):
    """A weapon as a refusal's detail names it: its label where it has one, and its hash."""
    label = _label_hash(h)[0]
    if not label:                                   # the Wardrobe catalogue names more weapons
        import itemcatalog
        label = next((e.get('t') for e in itemcatalog.ITEMS if int(e['id'], 16) == h), None)
    return ("Weapon '%s' (0x%08X)" % (label, h)) if label else 'Weapon 0x%08X' % h


def _parse_specs(want, allowed):
    """([specs], named) from 'all' or [hex ids] restricted to allowed."""
    by_id = {J(sp): sp for sp in allowed}
    if want == 'all':
        return list(allowed), False
    if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
        raise fl.FeatureError('bad_request')
    specs = []
    for x in want:
        m = _HEX.fullmatch(x)
        if not m:
            raise fl.FeatureError('bad_request')
        sp = by_id.get(int(m.group(1), 16))
        if sp is None:
            raise fl.FeatureError('not_offered', '%s is not offered here' % _what(int(m.group(1), 16)))
        if sp not in specs:
            specs.append(sp)
    return [sp for sp in allowed if sp in specs], True


def _parse_copy(want):
    """('all' | [uint32 hashes], named) from 'all' or [hex ids]."""
    if want == 'all':
        return 'all', False
    if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
        raise fl.FeatureError('bad_request')
    hashes = []
    for x in want:
        m = _HEX.fullmatch(x)
        if not m:
            raise fl.FeatureError('bad_request')
        h = int(m.group(1), 16)
        if h not in hashes:
            hashes.append(h)
    return hashes, True


def _choice(choice):
    """{'verified': {who: ([specs], named)}, 'experimental': {who: ([specs], named)},
    'copy': {who: ('all' | [hashes], named)}} from {'lucia': ..., 'jason': ..., 'experimental': {...}, 'copy': {...}}."""
    if not isinstance(choice, dict) or set(choice) - (set(NTH) | {'experimental', 'copy'}):
        raise fl.FeatureError('bad_request')
    out = {'verified': {}, 'experimental': {}, 'copy': {}}
    for who in NTH:
        if choice.get(who) is not None:
            out['verified'][who] = _parse_specs(choice[who], OFFERED[who])
    for key, parser in (('experimental', lambda w, who: _parse_specs(w, EXPERIMENTAL[who])),
                        ('copy', lambda w, who: _parse_copy(w))):
        sub = choice.get(key)
        if sub is None:
            continue
        if not isinstance(sub, dict) or set(sub) - set(NTH):
            raise fl.FeatureError('bad_request')
        for who in NTH:
            if sub.get(who) is not None:
                out[key][who] = parser(sub[who], who)
    # Refuse explicit duplicate weapon IDs requested in more than one mode for the same target character.
    for who in NTH:
        seen = set()
        for bucket in ('verified', 'experimental', 'copy'):
            if who not in out[bucket]:
                continue
            items_, named = out[bucket][who]
            if not named:
                continue
            hashes = {J(x) if isinstance(x, str) else x for x in items_}
            if seen & hashes:
                raise fl.FeatureError('bad_request')
            seen |= hashes
    return out


def _token(v):
    return b'true' if v is True else b'false' if v is False else b'%d' % v


def _member_span(t, nth, key):
    """(start, end) of one key's value in the nth inventory, found the way money.py finds its columns: the first such
    key after that inventory's main list (the key order is checked by _view, and the result by _verify)."""
    k = b'"%s":' % key.encode()
    vs = t.index(k, money._main(t, nth)) + len(k)
    if t[vs] not in b'{[':
        raise fl.FeatureError('guns_layout')
    return vs, fl.value_end(t, vs)


def _append_weapon_row(t, nth, values):
    """Append one row to the weapons list (all 14 columns) and register it in Items; returns (text, row)."""
    ws, _ = _member_span(t, nth, K_WEAPONS)
    mem = fl.members(t, ws)
    if tuple(k for k, _, _ in mem) != WEAPON_COLUMNS:
        raise fl.FeatureError('guns_layout')
    row = len(fl.typed_values(t, mem[0][1])[1])
    for k, vs, ve in reversed(mem):                     # the last column first, so the earlier spans stay where they are
        tok = _token(values[k])
        if t[vs] == ord('['):                           # a bare true/false list
            t = t[:ve - 1] + (b',' if ve - vs > 2 else b'') + tok + t[ve - 1:]
        else:
            t = fl.typed_append(t, vs, [tok])
    return money._append(t, nth, money.K_ITEMS, b'%d' % ((row << 4) | 3)), row


def _add_history(t, nth, specs):
    """Insert weapons into OwnedWeaponsHistory in their sorted places; the old entries stay byte for byte."""
    for h in sorted(specs):
        hs, he = _member_span(t, nth, K_HISTORY)
        els = fl.elements(t, hs)
        tok = b'{"$data":"0x%08x"}' % h
        pos = next((a for a, z in els if int(json.loads(t[a:z])['$data'], 16) > h), None)
        if pos is None:
            t = t[:he - 1] + (b',' if els else b'') + tok + t[he - 1:]
        else:
            t = t[:pos] + tok + b',' + t[pos:]
    return t


def _add_planned(batch, who, wp, view):
    """Append one planned gun's rows (verified recipe, experimental recipe, or copy from the other character) through
    batch (money.RowBatch of the character's inventory: the rows, Guids and order of _parent_index and _add_row)."""
    cidx = batch.parent_index(view['container'])
    g = money._fresh_guid(batch.v)
    thrown = wp['thrown']
    t = batch.flush()                                   # the weapon row is spliced into the text itself
    damage, x73 = THROWN_COLUMNS.get(wp['item'], (0, 0)) if thrown else (0, 0)
    batch.txt, _ = _append_weapon_row(t, batch.nth, {
        G: g, P: cidx, I: wp['item'], S: UNOWNED_SLOT if thrown else OWNED_SLOT, Q: 1, F: False, DAMAGE: damage, ATTACH: M32, X73: x73,
        LOCATIONS: INVENTORY_ID[who] if thrown else 0, SOURCES: 0 if thrown else INVENTORY_ID[who],
        FAVOURITE: True, X08: True, X59: False})
    batch.v['items_n'] += 1                             # its Items entry (its Guid is in .v's used already)
    if thrown:                                          # the grenades or sticky bombs themselves, under the character
        ammo_h, amount = wp['ammo']
        ridx = batch.parent_index(view['root'])
        batch.add_row(ridx, ammo_h, AMMO_SLOT, amount)
        return
    node_guids = []
    for pidx, item_h, slot_h, qty, eq in wp['tree']:
        parent_guid = g if pidx < 0 else node_guids[pidx]
        pi = batch.parent_index(parent_guid)
        _, ng = batch.add_row(pi, item_h, slot_h, qty, equipped=eq)
        node_guids.append(ng)


def _tree_sig_planned(tree):
    """Canonical sorted signature of a planned weapon's main-list child tree."""
    children = {}
    for i, (pidx, item_h, slot_h, qty, eq) in enumerate(tree):
        children.setdefault(pidx, []).append((i, item_h, slot_h, qty, eq))

    def sig(parent):
        out = []
        for i, item_h, slot_h, qty, eq in children.get(parent, ()):
            out.append((item_h, slot_h, qty, eq, sig(i)))
        return tuple(sorted(out))
    return sig(-1)


def _tree_sig_actual(parent_guid, by_parent, main_qty, main_flag):
    """Canonical sorted signature of the actual added main-list child tree under parent_guid."""
    out = []
    for r in by_parent.get(parent_guid, ()):
        if r['list'] != 1:
            raise fl.FeatureError('verify_failed')
        out.append((r['item'], r['slot'], main_qty[r['pos']], main_flag[r['pos']],
                    _tree_sig_actual(r['guid'], by_parent, main_qty, main_flag)))
    return tuple(sorted(out))


def _verify(old_inv, new_inv, old_view, who, planned, history_add):
    """The new inventory is the old one plus exactly the new rows, Items entries, ParentGuids and history entries."""
    nv = _view(new_inv, who)                            # every rule still holds
    if set(new_inv) != set(old_inv) or list(new_inv) != list(old_inv):
        raise fl.FeatureError('verify_failed')
    for k in new_inv:
        if k not in LISTS + (money.K_ITEMS, money.K_PARENTS, K_HISTORY) and new_inv[k] != old_inv[k]:
            raise fl.FeatureError('verify_failed')
    old_rows = {(r['list'], r['pos']): r for r in old_view['rows']}
    added = []
    for r in nv['rows']:
        o = old_rows.get((r['list'], r['pos']))
        if o is None:
            added.append(r)
            continue
        if any(r[k] != o[k] for k in ('guid', 'parent', 'item', 'slot')):
            raise fl.FeatureError('verify_failed')
    for li, L in enumerate(LISTS, 1):                   # every old value of every column, and the old columns' types
        for k, v in old_inv[L].items():
            nvals = new_inv[L][k] if isinstance(v, list) else new_inv[L][k].get('$data', [])
            ovals = v if isinstance(v, list) else v.get('$data', [])
            if nvals[:len(ovals)] != ovals or (isinstance(v, dict) and v.get('$content') != new_inv[L][k].get('$content')):
                raise fl.FeatureError('verify_failed')
    if nv['items'][:len(old_view['items'])] != old_view['items'] or nv['parents'][:len(old_view['parents'])] != old_view['parents']:
        raise fl.FeatureError('verify_failed')
    if len(added) != sum(wp['rows'] for wp in planned):
        raise fl.FeatureError('verify_failed')
    added_w = [r for r in added if r['list'] == 3]
    if len(added_w) != len(planned):
        raise fl.FeatureError('verify_failed')
    by_parent = {}
    for r in added:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    main_qty = _column(new_inv[money.K_MAIN][Q], False)
    main_flag = _column(new_inv[money.K_MAIN][F], True)
    w_by_item = {r['item']: r for r in added_w}
    if len(w_by_item) != len(planned):
        raise fl.FeatureError('verify_failed')
    root_ammo_actual = []
    for r in by_parent.get(old_view['root'], ()):
        if r['list'] != 1 or r['slot'] != AMMO_SLOT:
            raise fl.FeatureError('verify_failed')
        root_ammo_actual.append((r['item'], main_qty[r['pos']], main_flag[r['pos']]))
    root_ammo_expected = []
    W = new_inv[K_WEAPONS]
    for wp in planned:
        wr = w_by_item.get(wp['item'])
        if wr is None or wr['parent_guid'] != old_view['container']:
            raise fl.FeatureError('verify_failed')
        thrown = wp['thrown']
        if wr['slot'] != (UNOWNED_SLOT if thrown else OWNED_SLOT):
            raise fl.FeatureError('verify_failed')
        val = {k: (v if isinstance(v, list) else v['$data'])[wr['pos']] for k, v in W.items()}
        damage, x73 = THROWN_COLUMNS.get(wp['item'], (0, 0)) if thrown else (0, 0)
        want = {Q: 1, F: False, DAMAGE: damage, ATTACH: M32, X73: x73, LOCATIONS: INVENTORY_ID[who] if thrown else 0,
                SOURCES: 0 if thrown else INVENTORY_ID[who], FAVOURITE: True, X08: True, X59: False}
        if any(val[k] != v for k, v in want.items()):
            raise fl.FeatureError('verify_failed')
        if thrown:
            if by_parent.get(wr['guid']):
                raise fl.FeatureError('verify_failed')
            root_ammo_expected.append((wp['ammo'][0], wp['ammo'][1], False))
        else:
            if _tree_sig_actual(wr['guid'], by_parent, main_qty, main_flag) != _tree_sig_planned(wp['tree']):
                raise fl.FeatureError('verify_failed')
    if sorted(root_ammo_actual) != sorted(root_ammo_expected):
        raise fl.FeatureError('verify_failed')
    if nv['history'] != sorted(set(old_view['history']) | set(history_add)) or len(nv['history']) != len(old_view['history']) + len(history_add):
        raise fl.FeatureError('verify_failed')
    return nv


def _add_guns(b, want):
    """The guns of 'want' ({'verified': ..., 'experimental': ..., 'copy': ...}) added to the characters:
    (new bytes, log, discovered weapon hashes, whether any is experimental). Nothing to add: (b, [], [], False)."""
    targets = {w for bucket in want.values() for w in bucket}
    if not targets:
        return b, [], [], False
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = _inventories(t)
    need_views = set(targets) | {OTHER[w] for w in want['copy']}
    views = {who: _view(invs[NTH[who]], who) for who in need_views}
    sources = {OTHER[w]: _copy_sources(invs[NTH[OTHER[w]]], views[OTHER[w]]) for w in want['copy']}
    log, discovered, any_experimental = [], [], False
    plan = {}
    for who in sorted(targets, key=lambda w: NTH[w]):
        view = views[who]
        add, seen = [], set()
        # 1. Copies from the other character first (preserves their customized kit/parts if 'all' overlaps recipes)
        if who in want['copy']:
            req, named = want['copy'][who]
            src = sources[OTHER[who]]
            hashes = sorted(src, key=lambda h: (src[h]['label'].lower(), h)) if req == 'all' else req
            for h in hashes:
                if h in view['weapons']:
                    continue
                wp = src.get(h)
                if wp is None:
                    if named:
                        raise fl.FeatureError('not_offered', "%s can't be copied: %s doesn't carry it" % (_what(h), NAME[OTHER[who]]))
                    continue
                state = _plan_state(wp, view)
                if state == 'ammo_only' and named:
                    raise fl.FeatureError('not_offered', '%s: %s has its ammo only, so it is left alone' % (_what(h), NAME[who]))
                if state == 'can_add' and h not in seen:
                    add.append(wp); seen.add(h); any_experimental = True
        # 2. Verified recipes, then experimental recipes
        for bucket, mode in (('verified', 'verified'), ('experimental', 'experimental')):
            if who not in want[bucket]:
                continue
            specs, named = want[bucket][who]
            for spec in specs:
                h = J(spec)
                if h in seen:
                    continue
                state = _state(spec, view)
                if state == 'ammo_only' and named:          # 'all' leaves it alone, as read() shows
                    raise fl.FeatureError('not_offered', '%s: %s has its ammo only, so it is left alone' % (_what(h), NAME[who]))
                if state == 'can_add':
                    add.append(_recipe_plan(spec, mode)); seen.add(h)
                    if mode == 'experimental':
                        any_experimental = True
        if not add:
            continue
        _item_check(who, len(view['items']), sum(wp['rows'] for wp in add))
        plan[who] = (view, add)
    if not plan:
        return b, [], [], False
    t2 = t
    history = {}
    for who, (view, add) in plan.items():
        nth = NTH[who]
        batch = money.RowBatch(t2, nth)
        for wp in add:
            _add_planned(batch, who, wp, view)
        t2 = batch.flush()
        history[who] = [wp['item'] for wp in add if not wp['thrown'] and wp['item'] not in view['history']]
        if history[who]:
            t2 = _add_history(t2, nth, history[who])
    # read back: every inventory but the edited ones as it was, and those exactly the old one plus the new rows
    top2, invs2 = _inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plan:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        view, add = plan[who]
        hist = history[who]
        _verify(a, z, view, who, add, hist)
        added_recipes = [wp for wp in add if wp['mode'] != 'copy']
        copied = [wp for wp in add if wp['mode'] == 'copy']
        n_before = len(view['items'])
        n_after = n_before + sum(wp['rows'] for wp in add)
        if added_recipes:
            log.append({'what': 'guns', 'label': 'Guns added (%s)' % NAME[who], 'from': '', 'to': len(added_recipes),
                        'character': who, 'guns': [fl.hexid(wp['item']) for wp in added_recipes],
                        'names': [wp['label'] for wp in added_recipes],
                        'rows': sum(wp['rows'] for wp in added_recipes), 'items': [n_before, n_after],
                        'history': len([wp for wp in added_recipes if wp['item'] in hist])})
        if copied:
            log.append({'what': 'guns', 'label': 'Guns copied to %s' % NAME[who], 'from': NAME[OTHER[who]],
                        'to': len(copied), 'character': who, 'guns': [fl.hexid(wp['item']) for wp in copied],
                        'names': [wp['label'] for wp in copied],
                        'rows': sum(wp['rows'] for wp in copied), 'items': [n_before, n_after],
                        'history': len([wp for wp in copied if wp['item'] in hist])})
        discovered += [wp['item'] for wp in add if wp['item'] not in discovered]
    s.set_text(SEC, t2)
    return s.build(), log, discovered, any_experimental


# ---------------------------------------------------------------- finishes (variants) and extra parts, on guns a character has
EXTRA_KEYS = ('variants', 'mods', 'named', 'discover', 'complete', 'legendary', 'standout')


def _parse_owned(want):
    """'all' or the set of weapon hashes from [hex ids]; the guns are then matched against what the character has."""
    if want == 'all':
        return 'all'
    if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
        raise fl.FeatureError('bad_request')
    out = set()
    for x in want:
        m = _HEX.fullmatch(x)
        if not m:
            raise fl.FeatureError('bad_request')
        out.add(int(m.group(1), 16))
    return out


def _extras(choice):
    """{'variants': {who: 'all' | {hashes}}, 'mods': {...}, 'named': bool, 'discover': bool} from the choice's extra keys.
    'complete': true is all of it for both characters (every gun, every finish, every extra part, everything discovered);
    'named': true also adds the finishes the game names that no save shows yet (not seen in any save)."""
    out = {'variants': {}, 'mods': {}, 'named': False, 'discover': False, 'legendary': {}}
    if not isinstance(choice, dict):
        raise fl.FeatureError('bad_request')
    for k in ('named', 'discover', 'complete'):
        if k in choice and not isinstance(choice[k], bool):
            raise fl.FeatureError('bad_request')
    for key in ('variants', 'mods', 'legendary'):
        sub = choice.get(key)
        if sub is None:
            continue
        if not isinstance(sub, dict) or set(sub) - set(NTH):
            raise fl.FeatureError('bad_request')
        for who in NTH:
            if sub.get(who) is not None:
                out[key][who] = _parse_owned(sub[who])
    out['named'] = bool(choice.get('named'))
    out['discover'] = bool(choice.get('discover'))
    if choice.get('complete'):
        for who in NTH:
            out['variants'][who] = out['mods'][who] = 'all'
        out['discover'] = True
    return out


def _ext_plan(view, who, variants, mods, named, legendary=None, eq=None):
    """Rows to add under guns the character already has (its weapons-list row at slotid_owned_weapons_0):
    the finishes missing under the weapon row (kit rows in the gun's kit slot, 1, not equipped) and the extra parts
    missing under the gun's default kit (1, not equipped, but for the first in a slot with nothing fitted: eq is the set
    of GUIDs fitted now, 1.56.0, GitHub #199). {'rows': [(parent guid, item, slot, kind)], 'fit': {row index}, 'guns': [...]}."""
    by_parent = {}
    for r in view['rows']:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    owned = {}
    for r in view['rows']:
        if r['list'] == 3 and r['parent_guid'] == view['container'] and r['slot'] == OWNED_SLOT:
            owned.setdefault(r['item'], r)
    rows, touched, kits_seen, kits_named, fit = [], set(), [], [], set()
    for h, wr in sorted(owned.items()):
        kids = [c for c in by_parent.get(wr['guid'], ()) if c['list'] == 1]
        have = {c['item'] for c in kids}
        ks = gunvariants.KIT_SLOT.get(h)
        if variants is not None and (variants == 'all' or h in variants) and ks is not None and all(c['slot'] == ks for c in kids):
            seen_k = gunvariants.VARIANTS.get(h, (None, ()))[1]
            named_k = gunvariants.NAMED_VARIANTS.get(h, ()) if named else ()
            for k in tuple(seen_k) + tuple(named_k):
                if k not in have:
                    have.add(k)
                    rows.append((wr['guid'], k, ks, 'variant'))
                    touched.add(h)
                    (kits_seen if k in seen_k else kits_named).append(k)
        em = gunvariants.EXTRA_MODS.get(h)
        if mods is not None and (mods == 'all' or h in mods) and em:
            kit_row = next((c for c in kids if c['item'] == em[0]), None)
            if kit_row is not None:
                mhave = {c['item'] for c in by_parent.get(kit_row['guid'], ())}
                fitted = {c['slot'] for c in by_parent.get(kit_row['guid'], ()) if c['guid'] in (eq or ())}
                for m, sl in em[1]:
                    if m not in mhave:
                        mhave.add(m)
                        rows.append((kit_row['guid'], m, sl, 'mod'))
                        if sl not in fitted:            # ONE FITTED PER SLOT (items.py): the first part in a slot
                            fitted.add(sl)              # with nothing fitted is fitted, as the game fits one you buy
                            fit.add(len(rows) - 1)
                        touched.add(h)
        if legendary and ks is not None and all(c['slot'] == ks for c in kids):
            for k in sorted(legendary):
                if LEGENDARY[k]['gun'] == h and k not in have:      # a reward or ex-con kit, beside the kits the gun has
                    have.add(k)
                    rows.append((wr['guid'], k, ks, 'legendary'))
                    touched.add(h)
    return {'rows': rows, 'fit': fit, 'guns': sorted(touched), 'seen': kits_seen, 'named': kits_named}


def _verify_ext(old_inv, new_inv, old_view, who, plan):
    """The new inventory is the old one plus exactly the planned kit and part rows (and their Items and ParentGuids entries)."""
    nv = _view(new_inv, who)
    if list(new_inv) != list(old_inv):
        raise fl.FeatureError('verify_failed')
    for k in new_inv:
        if k not in (money.K_MAIN, money.K_ITEMS, money.K_PARENTS) and new_inv[k] != old_inv[k]:
            raise fl.FeatureError('verify_failed')          # every other list, the weapons list and the history, untouched
    for k, v in old_inv[money.K_MAIN].items():              # the main list: every old value and its column type
        nvals = new_inv[money.K_MAIN][k] if isinstance(v, list) else new_inv[money.K_MAIN][k].get('$data', [])
        ovals = v if isinstance(v, list) else v.get('$data', [])
        if nvals[:len(ovals)] != ovals or (isinstance(v, dict) and v.get('$content') != new_inv[money.K_MAIN][k].get('$content')):
            raise fl.FeatureError('verify_failed')
    if nv['items'][:len(old_view['items'])] != old_view['items'] or nv['parents'][:len(old_view['parents'])] != old_view['parents']:
        raise fl.FeatureError('verify_failed')
    old_rows = {(r['list'], r['pos']) for r in old_view['rows']}
    added = [r for r in nv['rows'] if (r['list'], r['pos']) not in old_rows]
    if len(added) != len(plan['rows']) or any(r['list'] != 1 for r in added):
        raise fl.FeatureError('verify_failed')
    qty = _column(new_inv[money.K_MAIN][Q], False)
    flag = _column(new_inv[money.K_MAIN][F], True)
    if any(qty[r['pos']] != 1 for r in added):
        raise fl.FeatureError('verify_failed')
    fit = plan.get('fit') or set()
    want = Counter((p, i, sl, n in fit) for n, (p, i, sl, _) in enumerate(plan['rows']))
    got = Counter((r['parent_guid'], r['item'], r['slot'], flag[r['pos']]) for r in added)
    if want != got:
        raise fl.FeatureError('verify_failed')
    if fit:                                             # never two fitted in one slot under one kit
        on = Counter((r['parent_guid'], r['slot']) for r in nv['rows'] if r['list'] == 1 and flag[r['pos']] is True)
        if any(on[(r['parent_guid'], r['slot'])] != 1 for r in added if flag[r['pos']] is True):
            raise fl.FeatureError('verify_failed')
    return nv


def _extend(b, extra):
    """Finishes and extra parts under the guns the characters have: (new bytes, log, finishes seen, named finishes added)."""
    who_list = sorted(set(extra['variants']) | set(extra['mods']) | set(extra['legendary']), key=NTH.get)
    if not who_list:
        return b, [], [], []
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = _inventories(t)
    plans = {}
    for who in who_list:
        view = _view(invs[NTH[who]], who)
        flags = _column(invs[NTH[who]][money.K_MAIN][F], True)
        fitted = {r['guid'] for r in view['rows'] if r['list'] == 1 and flags[r['pos']] is True}
        plan = _ext_plan(view, who, extra['variants'].get(who), extra['mods'].get(who), extra['named'], extra['legendary'].get(who), fitted)
        if not plan['rows']:
            continue
        _item_check(who, len(view['items']), len(plan['rows']))
        plans[who] = (view, plan)
    if not plans:
        return b, [], [], []
    t2 = t
    for who, (view, plan) in plans.items():
        batch = money.RowBatch(t2, NTH[who])            # the rows _parent_index and _add_row would add, one read of the inventory
        for n, (parent_guid, item, slot, _) in enumerate(plan['rows']):
            batch.add_row(batch.parent_index(parent_guid), item, slot, 1, equipped=n in plan['fit'])
        t2 = batch.flush()
    top2, invs2 = _inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    log, seen, named = [], [], []
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        view, plan = plans[who]
        _verify_ext(a, z, view, who, plan)
        nv = sum(1 for r in plan['rows'] if r[3] == 'variant')
        nl = sum(1 for r in plan['rows'] if r[3] == 'legendary')
        log.append({'what': 'guns', 'label': 'Gun finishes and parts added (%s)' % NAME[who], 'from': '', 'to': len(plan['rows']),
                    'character': who, 'variants': nv, 'mods': len(plan['rows']) - nv - nl, 'legendary': nl,
                    'names': [LEGENDARY[r[1]]['label'] for r in plan['rows'] if r[3] == 'legendary'],
                    'guns': [fl.hexid(h) for h in plan['guns']],
                    'rows': len(plan['rows']), 'items': [len(view['items']), len(view['items']) + len(plan['rows'])]})
        seen += plan['seen']
        named += plan['named']
    s.set_text(SEC, t2)
    return s.build(), log, seen, named


def _discover(out, log, hashes, everything, named_kits):
    """The compendium: every weapon the characters have is discovered, so add what it lacks (and, with 'everything', every
    weapon and finish the saves list as discovered); the 100% figure is worked out again."""
    if not hashes and not everything:
        return out, log
    import checklist
    import compendium
    found = {h for h, _ in compendium._lists(fl.Save(out).text(compendium.SEC)).get(compendium.T_WEAPONS, [])}
    cands = {c['hash']: c for c in compendium.CANDIDATES[compendium.T_WEAPONS]}
    ids = set(hashes) - UNLISTED
    if everything:
        ids |= {h for h, c in cands.items() if c['grade'] == 'seen'}
        if named_kits:                                   # the finishes the game names but no save shows (never the unseen guns)
            ids |= {h for h, c in cands.items() if (c['name'] or '').startswith('weaponkit_') and not c['name'].endswith('_001')}
    missing = sorted(h for h in ids if h not in found and h in cands)
    if not missing:
        return out, log
    req = {'groups': ['weapons'], 'ids': [fl.hexid(h) for h in missing]}
    if any(cands[h]['grade'] != 'seen' for h in missing):
        req['unverified_ok'] = True
    out, clog = compendium.apply(out, req)
    if not any(x.get('what') == 'compendium' and x.get('added') == len(missing) for x in clog):
        raise fl.FeatureError('verify_failed')
    log += [dict(x, what='completion', step=x.get('what')) if x.get('what') == 'compendium' else x for x in clog]
    out, klog = checklist.apply(out, {'overall': 'recompute'})
    log += [dict(x, what='completion', step=x.get('what'), label='100% completion') for x in klog]
    return out, log


def _legendary_picks(b, extra, want):
    """The legendary kits of the choice resolved against the save: extra['legendary'][who] becomes the set of kits to
    add, and a gun a kit needs that the character doesn't carry is added to want (verified, else experimental) so the
    kit has a gun to go under. A kit asked for by id that can't be added refuses with not_offered; one the character
    already has is skipped, so applying the result again changes nothing."""
    if not extra['legendary']:
        return
    if not LEGENDARY_WORKING:                       # withdrawn: 'all' adds nothing, a kit named by id isn't offered
        for who, req in list(extra['legendary'].items()):
            if req != 'all' and req:
                raise fl.FeatureError('not_offered', 'Legendary weapons are not working yet (%s)' % _what(sorted(req)[0]))
            extra['legendary'][who] = set()
        return
    _, invs = _inventories(fl.Save(b).text(SEC))
    for who, req in list(extra['legendary'].items()):
        states = _legendary_states(_view(invs[NTH[who]], who), who)
        if req == 'all':
            kits = {k for k, st in states.items() if st in ('add', 'with_gun')}
        else:
            kits = set()
            for k in req:
                st = states.get(k, None)
                if k not in LEGENDARY or st is None:
                    raise fl.FeatureError('not_offered', '%s is not offered to %s' % (_what(k), NAME[who]))
                if st != 'owned':
                    kits.add(k)
        for k in sorted(kits):
            if states[k] != 'with_gun':
                continue
            spec, bucket = _gun_spec_for(LEGENDARY[k]['gun'], who)
            specs, named = want[bucket].get(who, ([], True))
            if spec not in specs:
                want[bucket][who] = (list(specs) + [spec], named)
        extra['legendary'][who] = kits


def apply(b, choice):
    """choice: {'lucia': [verified ids] | 'all', 'jason': ..., 'experimental': {'lucia': ...}, 'copy': {'lucia': ...},
    'variants': {'lucia': 'all' | [gun ids]}, 'mods': {...}, 'named': bool, 'discover': bool, 'complete': bool}
    -> (new bytes, log). Guns a character already has are skipped, so applying the result again changes nothing.
    legendary: {'lucia': 'all' | [kit ids]} adds reward and ex-con finishes (LEGENDARY), with the gun when missing;
    standout: 'all' | [kit ids] writes standout weapons the way picking one up does, for both characters (STANDOUT WEAPONS);
    variants / mods add the missing finishes / extra parts under guns the character has (after the guns above are added);
    discover marks every weapon and finish the reference saves list as discovered in the compendium; complete is all of it
    for both characters (every gun with a recipe, as experimental, every finish, every extra part, everything discovered)."""
    extra = _extras(choice)
    want = _choice({k: v for k, v in choice.items() if k not in EXTRA_KEYS})
    if choice.get('complete'):
        for who in NTH:
            want['verified'][who] = _parse_specs('all', OFFERED[who])
            want['experimental'][who] = _parse_specs('all', EXPERIMENTAL[who])
    standout = _parse_standout(choice.get('standout'))
    before = held_weapons(b)                        # every weapon, kit and part the characters hold, checked again at the end
    _legendary_picks(b, extra, want)
    out, log, discovered, _ = _add_guns(b, want)
    out, llog, unequipped = _legendary(out, extra['legendary'])     # before the finishes, so a legendary kit is the one in use
    log += llog
    out, xlog, seen, named = _extend(out, dict(extra, legendary={}))
    log += xlog
    out, slog, picked_up, s_off = _standout(out, standout)          # after the guns above, so a gun added here can take one
    log += slog
    for who, guids in s_off.items():
        unequipped.setdefault(who, set()).update(guids)
    legend = sorted({k for kits in extra['legendary'].values() for k in kits})
    out, log = _discover(out, log, list(discovered) + list(seen) + list(named) + legend + picked_up, extra['discover'], extra['named'])
    if out is not b:                                # the unlock lists: every variant owned at the state of an owned one
        import weaponunlocks                        # (weaponunlocks.py imports this module)
        out, ulog = weaponunlocks.after_edit(out)
        log += ulog
    if legend:                                      # every legendary kit asked for is now under its gun
        _, invs = _inventories(fl.Save(out).text(SEC))
        for who, kits in extra['legendary'].items():
            states = _legendary_states(_view(invs[NTH[who]], who), who)
            if any(states.get(k) != 'owned' for k in kits):
                raise fl.FeatureError('verify_failed')
    for who, guids in unequipped.items():           # a legendary or standout weapon is equipped in place of the kit in use:
        for g in guids:                             # exactly those kits may change, and only their equipped flag
            if g in before.get(who, {}):
                before[who][g] = before[who][g][:5] + (False,)
    check_kept(before, held_weapons(out))           # nothing a character held is lost, moved, re-slotted or re-equipped
    return out, log
