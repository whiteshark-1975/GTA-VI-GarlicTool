# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Add items from the item catalogue (itemcatalog.py) to Lucia's or Jason's inventory: clothing and accessories in every
colour, cosmetics, piercings, hair and tattoos, phone cases and mods, weapons with their editions, weapon parts, camos
and metal finishes (Save Garage feature module, the Edit step's Wardrobe and gear section).

THE CATALOGUE (dev_scratch/gen_itemcatalog.py, from research_scratch/megasave/notes/item-catalogue.tsv)
  Every item seen in the owner's game-written saves, the "100%" save and the mega save (thanks to slaysohard on Discord
  for the mega save), except tools and fists, weapons only ever seen stored elsewhere (no recipe), armour vests (they
  stack in the locker) and the wardrobe entries every save already has (the body, the phone, the saved-outfit slots).
  Each item carries the tags the page shows: game (seen in a game-written save) or edited (only seen in edited saves:
  the game may drop it), plus edition (an edition, bonus or possibly paid item) and story (a story or mission edition:
  adding it before its mission may clash). Female garments go to Lucia only, male ones to Jason only, and the other
  appearance items to whoever the catalogue names; gear (weapons, kits, parts, camos, finishes) to either. Plus 1,466
  garments (dev_scratch/gen_itemcatalog_ps5.py) found by joaat and captured with the Leonida mod menu, tagged game:
  the game kept each in the inventory after a load and save on the owner's PS5 (2 Dec 2026); the 934 it dropped are
  left out (research_scratch/leonida/notes/garments-rejected.json).

WHAT IT CHANGES (inventory section d3f59a5e, Lucia's inventory 0 and Jason's inventory 1 only), per item, as
research_scratch/megasave/notes/inventory.md section 9 describes it:
  * clothing, accessories and the game's own piercings: one wardrobe-list row (list 4) under the wardrobe container:
    Quantities 1, EquippedFlags false, WearStatusHashes 0;
  * makeup, nail polish, toenails, grillz, the other piercings, hair and tattoos: one main-list row under the wardrobe;
  * phone cases, tints, wallpapers and ringtones: one main-list row under the phone mod container;
  * a weapon: guns.py's method, row for row: the weapons-list row (14 columns) under the weapon container, its base
    kit under it (equipped) and the kit's factory parts under the kit (fitted), each holding 1 (itemcatalog.GUNS: the
    recipe, gundata.RECIPES where it has one); a thrown weapon at the unowned slot with the ammo row it comes with; the
    weapon in OwnedWeaponsHistory, in its sorted place (not for thrown weapons, as the game leaves them out);
  * an edition kit: one main-list row under the gun, not equipped (the kit in use stays as it is); a gun's base kit
    the gun lacks: the kit with its factory parts, equipped only when the gun has no kit in use;
  * a part, camo or metal finish: one main-list row under the gun's base kit, not equipped (the part fitted stays),
    except the first one for a slot the kit has nothing fitted in, which is fitted (ONE FITTED PER SLOT below);
  * the unlock lists (weaponunlocks.py): every weapon variant (a kit that isn't the gun's base kit) the characters own,
    the ones added here and any added before, at the state the game gives an owned one, 15, so the weapon locker
    equips it (PS5-confirmed by Necrul); every garment the characters own that is listed at 0 (hidden in the
    wardrobe) at 15, as the game hands one out; the state of anything else is left as it is.
  Every new row holds 1 (thrown ammo excepted) and is registered in Items as (row << 4) | list; a new parent (a new gun,
  a new kit) goes into ParentGuids with its first child. GUIDs follow the game's pattern: the console's high 32 bits
  (those of Lucia's root row, sp_player) and the low bits counting up from the highest GUID of that console in any
  inventory, skipping any value in use, so new guns get the consecutive GUIDs the game gives a bought gun; refused
  (guid_overflow) when the low bits would run out. Weapons and edition kits the compendium knows and lacks are added
  to it (compendium.py, with its counters), and the 100% figure is worked out again (checklist.py), as guns.py does.
  Anything the character already has is skipped: a garment or appearance item anywhere in the inventory, a weapon in
  any weapons-list row, a kit on that gun, a part under that gun's base kit; so applying the same edit again changes
  nothing. A part, camo, finish or kit needs its gun: owned, or added in the same edit (gun_not_owned otherwise); a
  part, camo or finish also the gun's base kit, owned or added (else left out: NO STANDARD KIT below). The rows are
  appended column by column in
  the section's own text, never re-serialised; the inventory is checked before and after, and the edit is refused
  when it isn't exactly the old one plus the new rows.

NO STANDARD KIT (1.52.1; corepanic, 100ip, muzzylord and 0_cbz on Discord, 6 Dec 2026)
  A part, camo or finish goes under the gun's standard (base) kit. Some guns have none: one the save holds with only a
  reward or story kit (the Little Friend W-10's micro SMG), one another tool wrote, or one an earlier Save Garage's More
  guns list added with only a finish (Kozlov KVGA-12 with the Final Chapter kit, Hillinger Heathen, Goodwin Comshot 12,
  ...; since 1.53.0 the Guns tab gives those seven the shop's standard kit, gamekits.py, so their parts fit). Until
  1.52.0 such a part refused the whole save (no_base_kit), so the
  Guns tab's Everything together with the gear picks for those guns could never be saved. Now that one part is left
  out (never written: the game holds no part without a kit to go under), the rest of the edit is written, and the log
  gets a line naming the guns ('step': 'no_base_kit', 'leftOut', 'parts'). Picking the gun's standard kit in the same
  edit (the page does that for a gun the save holds) fits the parts as before.

ONE FITTED PER SLOT (1.56.0, GitHub #199: louieuser's game crashed after everything was given for one gun)
  In every game-written save on the development machine (about 900 gun rows, gungear.py WHAT THE GAME WRITES) each
  slot under a kit that holds rows has exactly one row fitted, and the camo slot one camo, fitted. Until 1.55.0 every
  added part was written not fitted, so a slot the gun had nothing in (an optic, a muzzle, the camo slot) could hold
  dozens of rows with none fitted, a shape no game-written save has. Now the first part added to such a slot is fitted
  (as the game fits a part you buy) and the rest are owned, not fitted; a slot that has a part fitted keeps it. Never two
  fitted in one slot (_verify checks it). The page's Add all for one gun leaves out the 122 any-gun camos, as Add
  everything does; gungear.py lists what a gun holds, with a Remove per item and Reset to the standard kit.

WHAT ONE GUN HOLDS (1.57.0; zymdog on Discord, 10 Dec 2026: the game crashed after Add all in this category for
  several guns, and the page said "Not as the game writes it")
  ONE FITTED PER SLOT fixed the fitted flags, but Add all for one gun still wrote more rows than the game ever keeps
  for a gun (gungear.py WHAT THE GAME WRITES: at most 3 kits on a gun, 34 rows under a kit and 5 in one slot): the
  Fairview Kalinga .50 got its standard kit and all three of its variants (Gil's, Convict, Black Eagle Import: 4 kits,
  where no game-written save has more than 2 variants on a gun), and guns with many parts got 6 to 13 rows in one
  slot. Now a kit past the gun's 3rd, or a part past the kit's 34th row or a slot's 5th, is left out (never written,
  'gun_full'), and the log names the guns, as NO STANDARD KIT does. The page's Add all for one gun picks within the
  same bounds, with at most one camo and no character or story variant (wdGearBulk).

WORN NOW (1.58.0; olireed on Discord, PS5, 1.57.0: after "add all clothes" the game's wardrobe ticked a T-shirt as worn
  while Jason wore a Hawaiian shirt, and picking the T-shirt left him shirtless, "because the game thinks it's already on")
  The game marks a worn garment twice (equip.py): EquippedFlags true on its wardrobe row (with its StateName in
  WearStatusHashes) and its kit among the IncludedKits of the outfit the character has on. Over the distinct saves on
  the development machine (98, read only, 11 Dec 2026) 604 of the 630 kits of an outfit being worn that the character
  owns have both marks; the others are in saves another tool edited, plus one pair of earrings. But the outfit being worn
  can also hold a garment the character doesn't own yet: the story dresses Jason in an undershirt it gives him later
  (saves/SARC0002: 'Regular Ringer Tank (White)' 31747345, a story garment, under an open 'Short Sleeve Shirt' at state
  d0e9dcbf); 15 of the 98 saves hold such a garment for one character or both (shoes, a bracelet, a pendant, a
  flight helmet, a diving mask, swimwear and underwear). A bulk add then gave that garment a row with EquippedFlags
  false: the outfit says it is on, the row says it isn't, a pair the game never writes. The game's wardrobe ticks it
  (its kit is worn), and picking it takes it off, which is what olireed saw. Likely, not proven on a PS5: in the
  game-written saves a Hawaiian shirt is worn open (state d0e9dcbf, slot f3c4b861) over a T-shirt or tank (slot
  025dd593), saves/SARC0009 among them, so a Hawaiian shirt outfit holds a T-shirt kit the player may never have owned.
  So the Wardrobe's own adds (worn_guard, from savedit) leave out such a garment: no row is written, the log says which
  ('worn_piece', 'leftOut'), and the save keeps the shape the game wrote. Once the character wears something else in
  the game, the same add gives it. removeclothes.py's 'wornFix' takes out such a row an earlier add wrote.

ONE BEARD ROW (1.58.0; olireed again: after adding a beard to Jason, the beard couldn't be changed in the game)
  Every game-written save holds exactly one row at each barber slot (SHOP_SLOTS below); more than one is the state that
  sticks the barber (players' PS5 reports, fixed by the Remove button). A beard or beard colour picked in the Hair
  category or by item code went in beside the one Jason has, so the next barber visit found two. Now a facial hair item
  (BEARD_SLOTS: facial hair, its colour, chest hair) is left out when Jason already holds a row at that slot or the same
  edit adds one ('barber_slot', 'leftOut'); the Barber (barber.py) replaces his row and the beard in his looks instead.

SIZE
  Items may go up to money.item_cap: money.ITEM_HEADROOM (300) past money.ITEM_MAX (5,492, the most the game itself
  has written for one character, so the most known to load on a PS5; see money.py), or what the character has now
  when that is more, so a save is never refused for the items it has already. Past ITEM_MAX the page marks the edit Experimental;
  past money.ITEM_LIMIT (4,095) it warns. The Autosave's size is checked for every edit in app.py (savedit.AUTOSAVE_MAX).

CHECKED BEFORE AND AFTER (refused with FeatureError, nothing written)
  inventory_damaged (guns._view's rules), items_layout (guns._view's layout checks, the wardrobe list's columns, or a
  container an item goes under, aren't as the game writes them), item_limit, not_offered (not in the catalogue, not for
  that character or not for that gun), gun_not_owned, guid_overflow, bad_request, verify_failed. (no_base_kit is
  only a skip reason now: classify() reports it, apply() leaves the part out.)

RISK: experimental. On a PS5 after title update 930.087.001 (30 Nov 2026) the clothing "Add everything" gives showed in
the wardrobe once the save loaded, with 4,273 Items entries for Lucia. The 1,466 PS5-kept garments stayed after the
game loaded and saved again (2 Dec 2026). The other items, and whether they stay after the game saves and loads again,
aren't tested yet. Removing the shop cosmetics (remove()) is tested on a PS5 by players: the shops worked again (albi,
shadowrx_, WWRRRYYYYY, Spiker; see removing shop cosmetics below).
"""
import json
from collections import Counter, defaultdict

import featurelib as fl
import gamenames
import garmentnames
import guns
import itemcatalog
import money
import weapontypes
import weaponunlocks

FEATURE = 'items'
SEC = money.SEC_INV
J = money.joaat
M32 = fl.M32
U64 = (1 << 64) - 1
G, P, I, S, Q, F = money.K_GUID, money.K_PARENT, money.K_ITEM, money.K_SLOT, money.K_QTY, money.K_FLAG
K_WEAR = '$0x9dac6294'                                          # WearStatusHashes
K_INVS, K_HISTORY = guns.K_INVS, guns.K_HISTORY
LISTS = guns.LISTS                                              # list numbers 1 to 5
K_WEAPONS, K_WARDROBE = money.K_SUBLISTS[1], money.K_SUBLISTS[2]
WARDROBE_COLUMNS = (G, P, I, S, Q, F, K_WEAR)
CHARACTERS, NTH, NAME, INVENTORY_ID = guns.CHARACTERS, guns.NTH, guns.NAME, guns.INVENTORY_ID
WHO_CODE = {'lucia': 'L', 'jason': 'J'}
OWNED, UNOWNED, AMMO_SLOT = guns.OWNED_SLOT, guns.UNOWNED_SLOT, guns.AMMO_SLOT
WARDROBE, WARDROBE_SLOT = J('wardrobe'), J('slotid_wardrobe')
PHONE, PHONE_SLOT = J('phone_mod_container'), J('slotid_phone_mods')
ITEM_LIMIT, ITEM_MAX, ITEM_HEADROOM = money.ITEM_LIMIT, money.ITEM_MAX, money.ITEM_HEADROOM


def item_over(n, add, who=None):
    """money.item_over with this module's ITEM_MAX and ITEM_HEADROOM (barber.py and tattoos.py use these too); who: the
    character, for what it had when the edit began (money.edit_start)."""
    return money.item_over(n, add, ITEM_MAX, ITEM_HEADROOM, who)


def item_limit(who, n, add):
    """FeatureError('item_limit') saying who has how many, how many the edit adds and the most it may leave."""
    return fl.FeatureError('item_limit', money.item_detail(who, n, add, ITEM_MAX, ITEM_HEADROOM))

# what the game itself writes for one gun (WHAT ONE GUN HOLDS; gungear.py WHAT THE GAME WRITES): adds stop there
GAME_MAX_KITS, GAME_MAX_PARTS, GAME_MAX_PER_SLOT = 3, 34, 5

ITEMS = {int(e['id'], 16): e for e in itemcatalog.ITEMS}
GUNS = {int(w, 16): g for w, g in itemcatalog.GUNS.items()}
PART_KINDS = ('attachment', 'camo', 'finish')
PHONE_KINDS = ('phone_case', 'phone_tint', 'phone_wallpaper', 'phone_ringtone')
# the order entries are worked through: a gun before its kits, a base kit before the parts that go under it
ORDER = {'weapon': 0, 'weapon_kit': 1, 'attachment': 2, 'camo': 2, 'finish': 2}
# Jason's facial hair, its colour and his chest hair: the barber's slots where he holds one row each (ONE BEARD ROW)
BEARD_SLOTS = frozenset({0x1eeeb258, 0x104ddb0a, 0xda736954})


def _h(x):
    return int(x, 16) if isinstance(x, str) else x


def _hex(x):
    """An item or gun id: 8 hex digits, with or without 0x. -> int, or bad_request."""
    if not isinstance(x, str):
        raise fl.FeatureError('bad_request')
    s = x[2:] if x[:2].lower() == '0x' else x
    if len(s) != 8 or any(c not in '0123456789abcdefABCDEF' for c in s):
        raise fl.FeatureError('bad_request')
    return int(s, 16)


GEAR_KINDS = ('weapon', 'weapon_kit') + PART_KINDS
# The catalogue's items as the page shows them: a weapon, kit or part with no game text ('t') gets the game's own name
# from its item database (gamenames.py, 1.50.0), for display only; nothing else changes, and itemcatalog stays as it is.
SHOWN_ITEMS = [dict(e, t=gamenames.text(e['id'])) if e['k'] in GEAR_KINDS and not e.get('t') and gamenames.text(e['id']) else e
               for e in itemcatalog.ITEMS]
# 1.57.0 (Discord: "Donnie's revolver" wasn't found): a weapon's or weapon variant's type ('wt', weapontypes.TYPES: a
# variant has its gun's) and the game's own words for it ('ww': "Double Action Revolver", "Donnie's H&L .38 Revolver"),
# for the page's type tags and search only.


def _typed(e):
    if e['k'] not in ('weapon', 'weapon_kit'):
        return e
    h = int(e['id'], 16)
    t = weapontypes.type_of(h, [int(g, 16) for g in e.get('g') or ()])
    w = weapontypes.words(h)
    return dict(e, **({'wt': t} if t else {}), **({'ww': w} if w else {})) if t or w else e


SHOWN_ITEMS = [_typed(e) for e in SHOWN_ITEMS]
# 1.52.0, "Worn by other characters": who else wears a catalogue garment (npcgarments.py, from the game's ped data), for
# the page only: 'wb' the characters wearing exactly this item, 'wm' those wearing the same garment model in a colour
# that can't be owned. Nothing that checks or writes reads these.
import npcgarments  # noqa: E402
import garmentfamilies  # noqa: E402

FAMILIES_PAGE = garmentfamilies.for_page()
SHOWN_ITEMS = [dict(e, **({'wb': npcgarments.WORN_BY[e['id']]} if e['id'] in npcgarments.WORN_BY else {}),
                    **({'wm': npcgarments.SAME_MODEL[e['id']]} if e['id'] in npcgarments.SAME_MODEL else {}))
               if e['id'] in npcgarments.WORN_BY or e['id'] in npcgarments.SAME_MODEL else e for e in SHOWN_ITEMS]

# 1.53.1, pieces of other characters' clothes the Outfit editor offers to try on, for the page only (added by hand):
# id -> who may try it, the picker's category ('full': Full outfits), and extra words its search finds it by. None is a
# catalogue item, so nothing here is ever added to a wardrobe, and the bulk adds never see them. An outfit holding one
# is written only as any piece added by code is: through the outfit's "Allow pieces the game hasn't given"
# (outfiteditor.py, allowUnwritten, experimental); outfiteditor also refuses one for the other character
# (not_compatible), as its model is made for one body.
#   c98f25b5  "Costume Bondage", drawable costumebondage_mr1_000_compression_ws00_full (Jason's body, mr1; joaat a47dda01
#             in NotHGM/gta6-hash-database): a black one-piece suit covering the head (eye and mouth openings), hands and
#             feet. Its item id and colour (#0b0b0b, one colour) from GTA VI Explorer (six.mics.dev), which lists it for
#             other characters only, none in Jason's wardrobe; the game drops ids from other characters' wardrobes, so it
#             may not stay on him. Players asked to try it (Dec 2026). No Lucia (fr1) version in the hash data. Not tested
#             on a PS5.
TRY_ON = {
    'c98f25b5': {'who': 'jason', 'cat': 'full',
                 'words': ['bondage', 'gimp', 'latex', 'bodysuit', 'body suit', 'full body', 'mask suit', 'mask', 'catsuit',
                           'one-piece', 'costume', 'black']},
}
# 1.54.0: the other characters' costume pieces to try on, Jason's and Lucia's (tryonpieces.py has each one's evidence:
# item ids from GTA VI Explorer, listed for other characters only, the internal names joaat-checked where known): the
# Mascot costume's other colours and heads, animal masks, a mermaid tail, uniforms. The same rules as the suit above.
# After 1.54.0: other characters' waist bags and air tank colours (tryonpieces.py BAGS, experimental), which carry 'sub':
# 'bags', the picker's subcategory (the page files the rest under "Other").
import tryonpieces  # noqa: E402
TRY_ON.update(tryonpieces.try_on())


def _only_in():
    """COSTUME PIECES (1.54.0, a player on Discord, 7 Dec 2026: "all Cartel Heist pieces are awarded with the story anyway, so
    why lock their pieces to the outfit system? I just want the body suit"): the garments of the families
    (garmentfamilies) that are no wardrobe item of the catalogue, with where they come from, for the search's words.
    Most are in no item database row at all (gamewardrobeitems.GAME_ITEMS: the Cartel Heist bodysuits 410a292f and
    c92ee3d2 among them), so the game has no wardrobe item to give and the story gives none: they exist only inside the
    game's own outfits (the outfitdata looks that hold them), and only an outfit can hold them. {item hex: {'in': [game
    outfit names], 'db': the item database's reason it isn't offered, or None}}. Display only."""
    import gamewardrobeitems
    import outfitdata
    where = {}
    for o in outfitdata.OUTFITS:
        n = o.get('mission') or o.get('name')
        for g, _ in o['kits']:
            if n and n not in where.setdefault(g, []):
                where[g].append(n)
    out = {}
    for k, f in garmentfamilies.FAMILIES.items():
        for h in f[6]:
            if int(h, 16) in ITEMS or h in TRY_ON or h in tryonpieces.BY_ID:    # 1.57.0: a piece no longer offered too
                continue
            nd = gamewardrobeitems.NOT_OFFERED.get(h)
            out[h] = {'in': sorted(where.get(h, []))[:4], 'db': nd[3] if nd else None}
    return out


ONLY_IN = _only_in()


def catalog():
    """The catalogue as the page uses it (GET /api/items/catalog). 'labels' are the readable names of the wardrobe items
    and outfit pieces (garmentnames.LABELS: hash -> [words, style, colour, variant, src]), for display only; gear the
    catalogue has no game text for carries the game's name as its 't' (SHOWN_ITEMS). 'families' (1.53.0) groups the
    garments by model and style, their colours as variants (garmentfamilies.for_page), for display only. 'tryOn' (1.53.1):
    TRY_ON, the other characters' pieces the Outfit editor's picker lists (experimental, display only). 'onlyIn' (1.54.0):
    ONLY_IN, the families' pieces no wardrobe item exists for, and the game outfits they come with (display only).
    'also' (1.57.0): garmentnames.ALSO, other names the game gives an item, which the wardrobe searches find it by
    (display only: "Tomás Pendant", Lucia's Boxing Glove Pendant)."""
    return {'tags': itemcatalog.TAGS, 'types': itemcatalog.TYPES, 'guns': itemcatalog.GUNS, 'items': SHOWN_ITEMS,
            'labels': garmentnames.LABELS, 'families': FAMILIES_PAGE, 'itemLimit': ITEM_LIMIT, 'itemMax': ITEM_MAX,
            'itemSeen': money.ITEM_SEEN, 'itemHeadroom': ITEM_HEADROOM, 'tryOn': TRY_ON, 'also': garmentnames.ALSO,
            'onlyIn': ONLY_IN}


def clothing_ids(who, story=True, watches=True):
    """Every garment the catalogue has for this character, in catalogue order: its wardrobe-list items (list 4: clothing,
    accessories and the game's own piercings); story=False leaves out the garments tagged 'story' (the story gives them;
    owning one before its mission can stop that mission, as Bird in the Hand's wardrobe step: the page's Add everything
    and Unlock all clothing for both leave them out unless "Include story items" is on); watches=False leaves out the
    luxury watches, tagged 'watch' (gang hideouts hand them out; issue #116, tools/gen_storyitems.py: the same two buttons
    leave them out unless "Include luxury watches" is on). Owning a garment is only this: a row for the item under the character's
    wardrobe container, as add puts it there, and, where the garment is in the unlock lists, a state other than 0: at 0
    the game doesn't show it (weaponunlocks.py raises an owned garment from 0 to 15 after every add, as the game hands
    one out; a garment in neither list needs nothing). The saves sold as clothing and outfit unlocks hold no more than
    the rows (127 to 408 of these for Lucia, 116 to 117 for Jason, plus the body rows every save has), and
    UnlocksMarkedNew only drives the "new" badge."""
    code = WHO_CODE[who]
    return [e['id'] for e in itemcatalog.ITEMS if e['l'] == 4 and code in e['c'] and (story or 'story' not in e['tg'])
            and (watches or 'watch' not in e['tg']) and 'itemdb' not in e['tg']]   # 1.52.0: untested item database rows: one at a time


def clothing_choice(who=None, story=True, watches=True):
    """The apply choice that gives one character (or both, who None) every catalogue garment: {'add': [{'owner', 'item'}]}
    (story=False: without the 'story' garments, watches=False: without the luxury watches, as the page's Unlock all
    clothing for both by default). apply skips what a character has, so this is safe on any save."""
    return {'add': [{'owner': w, 'item': i} for w, _, _ in CHARACTERS if who in (None, w)
                    for i in clothing_ids(w, story, watches)]}


def clothing_status(b):
    """What each character has of its catalogue garments in save b: {who: {'total', 'owned', 'missing'}}, or {'problem':
    code} for a character whose inventory can't be read. Read only."""
    try:
        _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {w: {'problem': 'items_layout'} for w, _, _ in CHARACTERS}
    out = {}
    for who, _, nth in CHARACTERS:
        try:
            have = _State(invs[nth], who).have
        except (fl.FeatureError, IndexError, KeyError, TypeError):
            out[who] = {'problem': 'items_layout'}
            continue
        ids = clothing_ids(who)
        owned = sum(1 for i in ids if int(i, 16) in have)
        out[who] = {'total': len(ids), 'owned': owned, 'missing': len(ids) - owned}
    return out


# ---------------------------------------------------------------- one character's inventory
def _column(x):
    return x if isinstance(x, list) else (x or {}).get('$data', [])


class _State:
    """What one character has, read from its inventory after guns._view's checks."""

    def __init__(self, inv, who):
        self.who = who
        try:
            self.view = guns._view(inv, who)                     # inventory_damaged, or guns_layout: here items_layout
        except fl.FeatureError as e:
            raise fl.FeatureError('items_layout' if str(e) == 'guns_layout' else str(e)) from e
        wl = inv[K_WARDROBE]
        if not isinstance(wl, dict) or tuple(wl) != WARDROBE_COLUMNS:
            raise fl.FeatureError('items_layout')
        for k in WARDROBE_COLUMNS:
            guns._column(wl[k], k == F)                          # the columns' types, as guns._view checks the others
        self.eq = {}                                             # GUID -> EquippedFlags
        for L in LISTS:
            cols = inv[L]
            for g, e in zip(_column(cols[G]), _column(cols[F])):
                self.eq[g] = e
        rows = self.view['rows']
        self.kids = defaultdict(list)
        for r in rows:
            if r['parent_guid'] != r['guid']:
                self.kids[r['parent_guid']].append(r)
        self.have = {r['item'] for r in rows}
        root = self.view['root']

        def container(item, slot):
            cs = [r for r in self.kids[root] if r['list'] == 1 and r['item'] == item and r['slot'] == slot]
            return cs[0]['guid'] if len(cs) == 1 else None
        self.wardrobe, self.phone = container(WARDROBE, WARDROBE_SLOT), container(PHONE, PHONE_SLOT)
        self.ammo = self.view['ammo']
        self.guns = {}                                           # weapon -> {'row', 'kits', 'base', 'parts', 'kitInUse'}
        by_weapon = defaultdict(list)
        for r in rows:
            if r['list'] == 3:
                by_weapon[r['item']].append(r)
        for w, rs in by_weapon.items():
            rs.sort(key=lambda r: (r['slot'] not in (OWNED, UNOWNED), r['pos']))
            want = _h(GUNS[w]['kit']) if w in GUNS and GUNS[w].get('kit') else None
            best = None
            for r in rs:
                ks = [k for k in self.kids[r['guid']] if k['list'] == 1]
                base = next((k for k in ks if k['item'] == want), None) or next((k for k in ks if self.kids[k['guid']]), None)
                if best is None or (base is not None and best[2] is None):
                    best = (r, ks, base)
                if base is not None:
                    break
            r, ks, base = best
            under = self.kids[base['guid']] if base else []
            self.guns[w] = {'row': ('old', r['guid']), 'kits': {k['item'] for k in ks}, 'kitRows': len(ks),
                            'baseRows': len(under), 'slotRows': Counter(c['slot'] for c in under),
                            'base': ('old', base['guid']) if base else None,
                            'parts': {c['item'] for c in self.kids[base['guid']]} if base else set(),
                            'fitted': {c['slot'] for c in self.kids[base['guid']] if self.eq.get(c['guid']) is True} if base else set(),
                            'kitInUse': any(self.eq.get(k['guid']) is True for k in ks)}


# ---------------------------------------------------------------- the choice
def _what(item, gun=None):
    """An item (and the gun it was for) as a refusal's detail names it: its name where the catalogue has one, and its
    hash, so a report says which pick it was (not garmentnames, which only the page views read)."""
    c = ITEMS.get(item) or {}
    name = c.get('t') or c.get('n')
    out = ("'%s' (0x%08X)" % (name, item)) if name else '0x%08X' % item
    if gun is not None:
        g = ITEMS.get(gun) or {}
        out += " for the gun %s" % (("'%s' (0x%08X)" % (g['t'], gun)) if g.get('t') else '0x%08X' % gun)
    return out


def _choice(choice):
    """[(who, item, gun or None)] from {'add': [{'owner', 'item', 'gun'}]}, each once, in the order given."""
    if not isinstance(choice, dict) or set(choice) - {'add'} or not isinstance(choice.get('add', []), list):
        raise fl.FeatureError('bad_request')
    out, seen = [], set()
    for e in choice.get('add') or []:
        if not isinstance(e, dict) or set(e) - {'owner', 'item', 'gun'} or e.get('owner') not in NTH:
            raise fl.FeatureError('bad_request')
        who, item = e['owner'], _hex(e.get('item'))
        gun = _hex(e['gun']) if e.get('gun') is not None else None
        c = ITEMS.get(item)
        if c is None:
            raise fl.FeatureError('not_offered', 'Item %s is not in the catalogue' % _what(item))
        if WHO_CODE[who] not in c['c']:
            raise fl.FeatureError('not_offered', "Item %s can't be given to %s" % (_what(item), NAME[who]))
        if c['k'] in PART_KINDS or c['k'] == 'weapon_kit':
            if gun is None and c['k'] == 'weapon_kit' and len(c['g']) == 1:
                gun = _h(c['g'][0])
            if gun is None:
                raise fl.FeatureError('bad_request')
            if '%08x' % gun not in c['g']:
                raise fl.FeatureError('not_offered', "Item %s doesn't fit that gun" % _what(item, gun))
        elif gun is not None:
            raise fl.FeatureError('bad_request')
        if (who, item, gun) not in seen:
            seen.add((who, item, gun))
            out.append((who, item, gun))
    return out


# ---------------------------------------------------------------- planning
class _Plan:
    """The rows one character gets, in the order they are written; a parent is ('old', guid) or ('new', row index)."""

    def __init__(self, who, state):
        self.who, self.st = who, state
        self.rows = []
        self.history = []
        self.compendium = []
        self.new_guns = {}
        self.new_items = set()
        self.done = Counter()                                    # kind -> entries added
        self.skipped = Counter()                                 # why -> entries skipped
        self.left_out = []                                       # (part, gun): no standard kit to fit it on, not written
        self.full = []                                           # (item, gun): past what the game keeps for a gun (WHAT ONE GUN HOLDS)
        self.worn = frozenset()                                  # garments the outfit the character has on holds (WORN NOW)
        self.worn_left = []                                      # garments left out for that (WORN NOW)
        self.beard_left = []                                     # facial hair items left out (ONE BEARD ROW)

    def add(self, li, item, slot, parent, qty=1, eq=False, extra=None):
        self.rows.append({'list': li, 'item': item, 'slot': slot, 'parent': parent, 'qty': qty, 'eq': eq, 'extra': extra or {}})
        return ('new', len(self.rows) - 1)

    def gun(self, w):
        return self.new_guns.get(w) or self.st.guns.get(w)

    def weapon(self, w):
        st, g = self.st, GUNS.get(w)
        if g is None:
            raise fl.FeatureError('not_offered', 'Weapon %s has no recipe to add it from' % _what(w))
        if w in st.guns or w in self.new_guns:
            return 'has'
        thrown = bool(g.get('u'))
        if thrown and g.get('ammo') and _h(g['ammo'][0]) in st.ammo:
            return 'has'                                         # its ammo without the weapon, which no save shows: left alone, as guns.py does
        inv_id = INVENTORY_ID[self.who]
        row = self.add(3, w, UNOWNED if thrown else OWNED, ('old', st.view['container']), extra={
            guns.DAMAGE: 0, guns.ATTACH: M32, guns.X73: 0, guns.LOCATIONS: inv_id if thrown else 0,
            guns.SOURCES: 0 if thrown else inv_id, guns.FAVOURITE: True, guns.X08: True, guns.X59: False})
        info = {'row': row, 'kits': set(), 'base': None, 'parts': set(), 'fitted': set(), 'kitInUse': False,
                'kitRows': 0, 'baseRows': 0, 'slotRows': Counter()}
        if g.get('kit'):
            kit = _h(g['kit'])
            info['base'] = self.add(1, kit, _h(g['ks']), row, eq=bool(g['keq']))
            info['kits'].add(kit)
            info['kitRows'] += 1
            info['kitInUse'] = bool(g['keq'])
            for part, slot in g['p']:
                self.add(1, _h(part), _h(slot), info['base'], eq=True)
                info['parts'].add(_h(part))
                info['fitted'].add(_h(slot))
                info['baseRows'] += 1
                info['slotRows'][_h(slot)] += 1
        if thrown and g.get('ammo'):
            self.add(1, _h(g['ammo'][0]), AMMO_SLOT, ('old', st.view['root']), qty=int(g['ammo'][1]))
        self.new_guns[w] = info
        if not thrown and w not in st.view['history']:
            self.history.append(w)
        self.compendium.append(w)
        return 'add'

    def kit(self, k, w):
        c, info = ITEMS[k], self.gun(w)
        if info is None:
            raise fl.FeatureError('gun_not_owned')
        if k in info['kits'] or (c.get('b') and info['base'] is not None):
            return 'has'
        if info['kitRows'] >= GAME_MAX_KITS:                     # WHAT ONE GUN HOLDS: left out, not refused
            self.full.append((k, w))
            return 'gun_full'
        slot = _h((c.get('gs') or {}).get('%08x' % w) or c['s'])
        info['kitRows'] += 1
        if c.get('b'):                                           # the gun's base kit, with its factory parts
            eq = not info['kitInUse']
            info['base'] = self.add(1, k, slot, info['row'], eq=eq)
            info['kitInUse'] = info['kitInUse'] or eq
            info['baseRows'], info['slotRows'] = 0, Counter()
            for part, pslot in (GUNS.get(w) or {}).get('p', []):
                self.add(1, _h(part), _h(pslot), info['base'], eq=True)
                info['parts'].add(_h(part))
                info['fitted'].add(_h(pslot))
                info['baseRows'] += 1
                info['slotRows'][_h(pslot)] += 1
        else:                                                    # an edition: owned, not in use
            self.add(1, k, slot, info['row'])
            self.compendium.append(k)
        info['kits'].add(k)
        return 'add'

    def part(self, x, w):
        c, info = ITEMS[x], self.gun(w)
        if info is None:
            raise fl.FeatureError('gun_not_owned')
        if info['base'] is None:                                 # 1.52.1: left out, not refused (see NO STANDARD KIT)
            self.left_out.append((x, w))
            return 'no_base_kit'
        if x in info['parts']:
            return 'has'
        slot = _h((c.get('gs') or {}).get('%08x' % w) or c['s'])
        if info['baseRows'] >= GAME_MAX_PARTS or info['slotRows'][slot] >= GAME_MAX_PER_SLOT:
            self.full.append((x, w))                             # WHAT ONE GUN HOLDS: left out, not refused
            return 'gun_full'
        info['baseRows'] += 1
        info['slotRows'][slot] += 1
        fit = slot not in info['fitted']                         # ONE FITTED PER SLOT: the first part in a slot with
        self.add(1, x, slot, info['base'], eq=fit)               # nothing fitted is fitted, as the game fits a part you buy
        info['parts'].add(x)
        if fit:
            info['fitted'].add(slot)
        return 'add'

    def held_slots(self):
        """The slots of the character's main-list rows under the wardrobe container (the barber's slots among them)."""
        st = self.st
        return {r['slot'] for r in st.view['rows'] if r['list'] == 1 and r['parent_guid'] == st.wardrobe}

    def wear(self, x):
        c, st = ITEMS[x], self.st
        if x in st.have or x in self.new_items:
            return 'has'
        if c['k'] == 'clothing' and x in self.worn:              # WORN NOW: a row the game would tick as worn, not marked worn
            self.worn_left.append(x)
            return 'worn_piece'
        slot = _h(c['s'])
        if self.who == 'jason' and c['l'] == 1 and slot in BEARD_SLOTS and (
                slot in self.held_slots() or any(r['list'] == 1 and r['slot'] == slot for r in self.rows)):
            self.beard_left.append(x)                            # ONE BEARD ROW: never a second row at a barber slot of his
            return 'barber_slot'
        parent = st.phone if c['k'] in PHONE_KINDS else st.wardrobe
        if parent is None:
            raise fl.FeatureError('items_layout')
        self.add(c['l'], x, _h(c['s']), ('old', parent), extra={K_WEAR: 0} if c['l'] == 4 else None)
        self.new_items.add(x)
        return 'add'

    def entry(self, item, gun):
        k = ITEMS[item]['k']
        if k == 'weapon':
            return self.weapon(item)
        if k == 'weapon_kit':
            return self.kit(item, gun)
        if k in PART_KINDS:
            return self.part(item, gun)
        return self.wear(item)


def worn_kits(b):
    """{who: frozenset of the KitNames of the outfit the character has on} (the SavedOutfits record whose $key is its
    ActiveOutfitSlot, player._active_outfit_kits); a character whose outfit can't be read gets an empty set. Read only."""
    import player
    try:
        lt = fl.Save(b).text(player.LOOKS)
    except (KeyError, ValueError, money.SaveError):
        return {w: frozenset() for w, _, _ in CHARACTERS}
    out = {}
    for who, _, _ in CHARACTERS:
        r = player._active_outfit_kits(lt, who)
        out[who] = frozenset(h for h in (r[2] if r else ()) if h is not None)
    return out


def _plans(t, entries, strict=True, worn=None):
    """{who: _Plan} and, per entry, what happens to it: 'add', 'has' or a refusal code (raised when strict). worn: {who:
    the kits of the outfit the character has on} (WORN NOW), or None to add those garments too."""
    _, invs = guns._inventories(t)
    order = sorted(range(len(entries)), key=lambda i: (ORDER.get(ITEMS[entries[i][1]]['k'], 3), i))
    plans, results = {}, {}
    for i in order:
        who, item, gun = entries[i]
        if who not in plans:
            plans[who] = _Plan(who, _State(invs[NTH[who]], who))
            if worn:
                plans[who].worn = worn.get(who) or frozenset()
        p = plans[who]
        try:
            r = p.entry(item, gun)
        except fl.FeatureError as e:
            if strict:
                raise
            r = str(e)
        results[i] = r
        if r == 'add':
            p.done[ITEMS[item]['k']] += 1
        else:
            p.skipped[r] += 1
    return plans, [results[i] for i in range(len(entries))]


def classify(b, choice):
    """What applying `choice` to save `b` would do with each entry ('add', 'has' or a refusal code), nothing written
    (copyedits.py keeps the entries another save can take)."""
    entries = _choice(choice)
    return entries, _plans(fl.Save(b).text(SEC), entries, strict=False)[1]


# ---------------------------------------------------------------- writing
def _console(invs):
    """(high 32 bits of the console's GUIDs, every GUID in use, the highest low part of that console's GUIDs)."""
    root = None
    for inv in invs[:2]:                                         # sp_player, its own parent: the same row in both inventories
        parents = _column(inv.get(money.K_PARENTS))
        for L in LISTS:
            cols = inv.get(L) or {}
            root = next((g for g, p in zip(_column(cols.get(G)), _column(cols.get(P))) if 0 <= p < len(parents) and parents[p] == g), None)
            if root is not None:
                break
        if root is not None:
            break
    if root is None:
        raise fl.FeatureError('items_layout')
    high = (root & U64) >> 32
    used, low = set(), 0
    for inv in invs:
        for L in LISTS:
            for g in _column((inv.get(L) or {}).get(G)):
                used.add(g & U64)
        for g in _column(inv.get(money.K_PARENTS)):
            used.add(g & U64)
    for u in used:
        if u >> 32 == high:
            low = max(low, u & M32)
    return high, used, low


def _signed(u):
    return u - (1 << 64) if u >= 1 << 63 else u


def _token(v):
    return b'true' if v is True else b'false' if v is False else b'%d' % v


def _append_column(t, vs, tokens):
    """Append tokens to the column whose value starts at vs: a typed array object, or a bare true/false list."""
    if not tokens:
        return t
    if t[vs] == ord('['):
        ve = fl.value_end(t, vs)
        return t[:ve - 1] + (b',' if ve - vs > 2 else b'') + b','.join(tokens) + t[ve - 1:]
    return fl.typed_append(t, vs, tokens)


def _insert_history(t, vs, add):
    """Put weapons into OwnedWeaponsHistory (the list at vs) in their sorted places; the old entries stay byte for byte."""
    for h in sorted(add):
        els = fl.elements(t, vs)
        tok = b'{"$data":"0x%08x"}' % h
        pos = next((a for a, z in els if int(json.loads(t[a:z])['$data'], 16) > h), None)
        if pos is None:
            ve = fl.value_end(t, vs)
            t = t[:ve - 1] + (b',' if els else b'') + tok + t[ve - 1:]
        else:
            t = t[:pos] + tok + b',' + t[pos:]
    return t


def _layout(plan, inv, next_guid):
    """GUIDs, ParentGuids indices, Items entries and every column's new values for one character's plan.
    -> (values {list: {column: [python values]}}, new ParentGuids, new Items entries, next_guid)."""
    parents = list(_column(inv[money.K_PARENTS]))
    index = {g: i for i, g in enumerate(parents)}
    counts = {li: len(_column(inv[L][G])) for li, L in enumerate(LISTS, 1)}
    new_parents, new_items, guids = [], [], []
    values = defaultdict(lambda: defaultdict(list))
    for r in plan.rows:
        guids.append(next_guid())
    for n, r in enumerate(plan.rows):
        kind, ref = r['parent']
        pg = ref if kind == 'old' else guids[ref]
        if pg not in index:
            index[pg] = len(parents) + len(new_parents)
            new_parents.append(pg)
        li = r['list']
        cols = values[li]
        for k, v in ((G, guids[n]), (P, index[pg]), (I, r['item']), (S, r['slot']), (Q, r['qty']), (F, r['eq'])):
            cols[k].append(v)
        for k, v in r['extra'].items():
            cols[k].append(v)
        new_items.append((counts[li] << 4) | li)
        counts[li] += 1
    return values, new_parents, new_items, guids


def _edit(t, nth, inv, values, new_parents, new_items, history):
    """Append the new values to the nth inventory's text, from its last member to its first so every span found stays put."""
    s, _ = fl.walk(t, fl.CODE, fl.key(SEC), K_INVS)
    a, _ = fl.elements(t, s)[nth]
    mem = fl.members(t, a)
    if [k for k, _, _ in mem] != list(inv):
        raise fl.FeatureError('items_layout')
    for k, vs, ve in reversed(mem):
        if k == K_HISTORY and history:
            t = _insert_history(t, vs, history)
        elif k == money.K_PARENTS and new_parents:
            t = fl.typed_append(t, vs, [b'%d' % g for g in new_parents])
        elif k == money.K_ITEMS and new_items:
            t = fl.typed_append(t, vs, [b'%d' % x for x in new_items])
        elif k in LISTS and values.get(LISTS.index(k) + 1):
            cols = values[LISTS.index(k) + 1]
            cm = fl.members(t, vs)
            if set(c for c, _, _ in cm) != set(cols):
                raise fl.FeatureError('items_layout')
            for ck, cvs, cve in reversed(cm):
                t = _append_column(t, cvs, [_token(v) for v in cols[ck]])
    return t


def _verify(old_inv, new_inv, who, values, new_parents, new_items, history, plan):
    """The new inventory is the old one plus exactly the planned rows, Items entries, ParentGuids and history entries."""
    guns._view(new_inv, who)                                     # every rule the game keeps still holds
    if list(new_inv) != list(old_inv):
        raise fl.FeatureError('verify_failed')
    for k in new_inv:
        if k not in LISTS + (money.K_ITEMS, money.K_PARENTS, K_HISTORY) and new_inv[k] != old_inv[k]:
            raise fl.FeatureError('verify_failed')
    for li, L in enumerate(LISTS, 1):
        o, n = old_inv[L], new_inv[L]
        if list(o) != list(n):
            raise fl.FeatureError('verify_failed')
        want = values.get(li, {})
        for k, v in o.items():
            ov, nv = _column(v), _column(n[k])
            if isinstance(v, dict) and v.get('$content') != n[k].get('$content'):
                raise fl.FeatureError('verify_failed')
            if nv[:len(ov)] != ov or nv[len(ov):] != list(want.get(k, [])):
                raise fl.FeatureError('verify_failed')
    for k, add in ((money.K_ITEMS, new_items), (money.K_PARENTS, new_parents)):
        ov, nv = _column(old_inv[k]), _column(new_inv[k])
        if nv != ov + add:
            raise fl.FeatureError('verify_failed')
    oh = [int(x['$data'], 16) for x in old_inv[K_HISTORY]]
    nh = [int(x['$data'], 16) for x in new_inv[K_HISTORY]]
    if nh != sorted(set(oh) | set(history)) or len(nh) != len(oh) + len(history):
        raise fl.FeatureError('verify_failed')
    # nothing equipped twice: each new equipped row is the only equipped row in its slot under its parent
    eq = Counter()
    pg = _column(new_inv[money.K_PARENTS])
    new_guids = set()
    for li, L in enumerate(LISTS, 1):
        cols = new_inv[L]
        gs, ps, ss, fs = (_column(cols[k]) for k in (G, P, S, F))
        new_guids |= set(gs[len(gs) - len(values.get(li, {}).get(G, [])):])
        for g, p, s, f in zip(gs, ps, ss, fs):
            if f is True:
                eq[(pg[p], s & M32)] += 1
    for li, L in enumerate(LISTS, 1):
        cols = new_inv[L]
        for g, p, s, f in zip(*(_column(cols[k]) for k in (G, P, S, F))):
            if g in new_guids and f is True and eq[(pg[p], s & M32)] != 1:
                raise fl.FeatureError('verify_failed')


def apply(b, choice, worn_guard=False):
    """choice: {'add': [{'owner': 'lucia' | 'jason', 'item': '<8 hex>', 'gun': '<8 hex>'}]} ('gun' for parts, camos,
    finishes and kits that fit several guns) -> (new bytes, log). What a character has already is skipped. worn_guard
    (the Wardrobe's own adds, savedit.py): a garment the outfit the character has on holds is left out (WORN NOW)."""
    entries = _choice(choice)
    if not entries:
        return b, []
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = guns._inventories(t)
    plans, _ = _plans(t, entries, worn=worn_kits(b) if worn_guard else None)
    left_log = _left_out_log(plans)                              # parts with no standard kit to go under: noted, not written
    plans = {w: p for w, p in plans.items() if p.rows}
    if not plans:
        return b, left_log
    high, used, low = _console(invs)

    def next_guid():
        nonlocal low
        while True:
            low += 1
            if low > M32:
                raise fl.FeatureError('guid_overflow')
            u = (high << 32) | low
            if u not in used:
                used.add(u)
                return _signed(u)
    laid = {}
    for who, nth in sorted(((w, NTH[w]) for w in plans), key=lambda x: x[1]):      # Lucia's GUIDs first, then Jason's
        p = plans[who]
        n_items = len(_column(invs[nth][money.K_ITEMS]))
        if item_over(n_items, len(p.rows), who):
            raise item_limit(who, n_items, len(p.rows))
        laid[who] = _layout(p, invs[nth], next_guid)
    t2 = t
    for who in sorted(plans, key=lambda w: -NTH[w]):            # Jason's inventory comes later in the text: it goes first
        values, new_parents, new_items, _ = laid[who]
        t2 = _edit(t2, NTH[who], invs[NTH[who]], values, new_parents, new_items, plans[who].history)
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    log = []
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        values, new_parents, new_items, _ = laid[who]
        p = plans[who]
        _verify(a, z, who, values, new_parents, new_items, p.history, p)
        n_old = len(_column(a[money.K_ITEMS]))
        log.append({'what': 'items', 'label': 'Items added (%s)' % NAME[who], 'from': '', 'to': sum(p.done.values()),
                    'character': who, 'added': dict(p.done), 'skipped': dict(p.skipped), 'rows': len(p.rows),
                    'items': [n_old, n_old + len(p.rows)], 'history': len(p.history)})
    s.set_text(SEC, t2)
    out = s.build()
    # the compendium: weapons and edition kits the character now owns are discovered, as in every game save
    import checklist
    import compendium
    found = {h for h, _ in compendium._lists(fl.Save(out).text(compendium.SEC)).get(compendium.T_WEAPONS, [])}
    known = {c['hash'] for c in compendium.CANDIDATES[compendium.T_WEAPONS]}
    missing = []
    for p in plans.values():
        missing += [h for h in p.compendium if h not in found and h in known and h not in missing]
    if missing:
        out, clog = compendium.apply(out, {'groups': ['weapons'], 'ids': ['%08x' % h for h in missing], 'unverified_ok': True})
        if not any(x.get('what') == 'compendium' and x.get('added') == len(missing) for x in clog):
            raise fl.FeatureError('verify_failed')
        log += [dict(x, what='completion', step=x.get('what')) if x.get('what') == 'compendium' else x for x in clog]
        out, klog = checklist.apply(out, {'overall': 'recompute'})
        log += [dict(x, what='completion', step=x.get('what'), label='100% completion') for x in klog]
    # the unlock lists: every weapon variant the characters own at the state the game gives an owned one (15), so
    # the weapon locker equips it (weaponunlocks.py; PS5-confirmed by Necrul), and every owned garment listed at 0
    # at 15, so the wardrobe shows it
    out, ulog = weaponunlocks.after_edit(out)
    log += ulog
    log[0]['bytes'] = len(out) - len(b)
    return out, log + left_log


# ---------------------------------------------------------------- pocket rows (1.55.0, collectible cards, GitHub #121)
POCKET = J('slotid_pocket')


def held_items(b, wanted):
    """The ids among wanted that any inventory of the save holds, in any list or slot: a lenient scan of the item column
    only, so an inventory guns._view would call damaged still counts (a card held there is held)."""
    t = fl.Save(b).text(SEC)
    _, invs = guns._inventories(t)
    wanted = {h & M32 for h in wanted}
    out = set()
    for inv in invs:
        for L in LISTS:
            col = (inv.get(L) or {}).get(I) if isinstance(inv, dict) else None
            if col is None:
                continue
            for x in _column(col):
                if x & M32 in wanted:
                    out.add(x & M32)
    return out


class _PocketRows:
    """New main-list rows under a character's own row at slotid_pocket, one per item, holding qty, not equipped (the shape
    a pickup writes: consumables.py, dev_notes/cards_121.md), in the form _layout takes."""

    def __init__(self, view, ids, qty):
        self.rows = [{'list': 1, 'item': h, 'slot': POCKET, 'parent': ('old', view['root']), 'qty': qty, 'eq': False,
                      'extra': {}} for h in ids]


def add_pocket_rows(b, who, ids, qty=1):
    """One pocket row per item in ids for who ('lucia' | 'jason'), as the game writes a picked-up collectible card: a
    main-list row under the character's row at slotid_pocket, Quantities qty, EquippedFlags false, its Items entry
    (row << 4) | 1 and a GUID of the console (_console). Appended column by column, then read back: the inventory must be
    the old one plus exactly these rows, and every other inventory and the rest of the section as they were.
    -> (new bytes, number of rows added). Refused: inventory_damaged, items_layout, item_limit, guid_overflow,
    verify_failed, bad_request."""
    if who not in NTH:
        raise fl.FeatureError('bad_request')
    ids = list(dict.fromkeys(h & M32 for h in ids))
    if not ids:
        return b, 0
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = guns._inventories(t)
    nth = NTH[who]
    try:
        view = guns._view(invs[nth], who)
    except fl.FeatureError as e:
        raise fl.FeatureError('items_layout' if str(e) == 'guns_layout' else str(e)) from e
    if item_over(len(view['items']), len(ids), who):
        raise item_limit(who, len(view['items']), len(ids))
    high, used, low = _console(invs)
    at = [low]

    def next_guid():
        while True:
            at[0] += 1
            if at[0] > M32:
                raise fl.FeatureError('guid_overflow')
            u = (high << 32) | at[0]
            if u not in used:
                used.add(u)
                return _signed(u)
    values, new_parents, new_items, _ = _layout(_PocketRows(view, ids, qty), invs[nth], next_guid)
    t2 = _edit(t, nth, invs[nth], values, new_parents, new_items, [])
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    for i, (a, z) in enumerate(zip(invs, invs2)):
        if i == nth:
            _verify(a, z, who, values, new_parents, new_items, [], None)
        elif a != z:
            raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t2)
    return s.build(), len(ids)


def _pocket_scan(inv, who, ids):
    """[(row, ok)] of the rows of one inventory holding an item in ids; ok when the row is the shape a pickup writes and
    drop_pocket_rows takes out: main list, slotid_pocket, under the character's own row, holding 1, no row under it.
    Raises inventory_damaged / items_layout when guns._view can't read the inventory."""
    if not any(x & M32 in ids for L in LISTS for x in _column(((inv.get(L) or {}) if isinstance(inv, dict) else {}).get(I))):
        return []
    try:
        v = guns._view(inv, who)
    except fl.FeatureError as e:
        raise fl.FeatureError('items_layout' if str(e) == 'guns_layout' else str(e)) from e
    qty = _column(inv[LISTS[0]].get(Q))
    parents = {r['parent_guid'] for r in v['rows'] if r['parent_guid'] != r['guid']}
    return [(r, r['list'] == 1 and r['slot'] == POCKET and r['parent_guid'] == v['root'] and r['guid'] not in parents
             and r['pos'] < len(qty) and qty[r['pos']] == 1) for r in v['rows'] if r['item'] in ids]


def pocket_rows(b, ids):
    """{item: [(who, ok)]} for every row holding an item in ids (_pocket_scan), read only; an inventory guns._view can't
    read gives (who, False) for each of its rows of those items."""
    ids = {h & M32 for h in ids}
    _, invs = guns._inventories(fl.Save(b).text(SEC))
    out = {}
    for who, _, nth in CHARACTERS:
        inv = invs[nth] if nth < len(invs) else {}
        try:
            rows = [(r['item'], ok) for r, ok in _pocket_scan(inv, who, ids)]
        except fl.FeatureError:
            rows = [(x & M32, False) for L in LISTS for x in _column(((inv.get(L) or {}) if isinstance(inv, dict) else {}).get(I))
                    if x & M32 in ids]
        for item, ok in rows:
            out.setdefault(item, []).append((who, ok))
    return out


def drop_pocket_rows(b, ids):
    """The reverse of add_pocket_rows (1.56.0, a card put back on the map, collectibles2 CARDS BACK): every row of an item
    in ids, in either character's inventory, comes out when it is the shape a pickup writes (_pocket_scan: slotid_pocket
    under the character's own row, holding 1, no row under it). A row of such an item in any other shape refuses the edit
    (items_layout), as does an inventory guns._view calls damaged (inventory_damaged). The rows go with _drop_edit (every
    kept token stays the bytes the game wrote) and each inventory is checked value by value after (_drop_verify); an
    inventory holding none of ids is left byte for byte. -> (new bytes, {who: [item ids taken out]})."""
    ids = {h & M32 for h in ids}
    if not ids:
        return b, {}
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = guns._inventories(t)
    plans = {}
    for who, _, nth in CHARACTERS:
        rows = _pocket_scan(invs[nth], who, ids)
        if any(not ok for _, ok in rows):
            raise fl.FeatureError('items_layout')
        if rows:
            plans[who] = (sorted(r['pos'] for r, _ in rows), [r['item'] for r, _ in rows])
    if not plans:
        return b, {}
    t2 = t
    for who in sorted(plans, key=lambda w: -NTH[w]):             # Jason's inventory comes later in the text: it goes first
        t2 = _drop_edit(t2, NTH[who], invs[NTH[who]], {1: set(plans[who][0])})
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who in plans:
            _drop_verify(a, z, who, {1: set(plans[who][0])})
        elif a != z:
            raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t2)
    return s.build(), {w: p[1] for w, p in plans.items()}


def _item_name(x):
    e = ITEMS.get(x) or {}
    return e.get('t') or gamenames.text('%08x' % x) or e.get('n') or '0x%08X' % x


def _gun_name(w):
    e = ITEMS.get(w) or {}
    return e.get('t') or gamenames.text('%08x' % w) or e.get('n') or '0x%08X' % w


def _left_out_log(plans):
    """One log line per character whose plan left parts out for want of a standard kit (NO STANDARD KIT): the guns by
    name and how many parts, so the page's list of changes says what wasn't added and why. The same for the garments
    the outfit the character has on holds (WORN NOW) and Jason's facial hair (ONE BEARD ROW)."""
    out = []
    for who in sorted(plans, key=NTH.get):
        p = plans[who]
        if p.worn_left:
            out.append({'what': 'items', 'label': 'Clothes left out (%s), part of the outfit %s has on: %s'
                        % (NAME[who], 'she' if who == 'lucia' else 'he', ', '.join(_item_name(x) for x in p.worn_left)),
                        'from': '', 'to': len(p.worn_left), 'character': who, 'step': 'worn_piece',
                        'leftOut': len(p.worn_left), 'items': ['%08x' % x for x in p.worn_left]})
        if p.beard_left:
            out.append({'what': 'items', 'label': 'Facial hair left out (%s), he has one already, pick it in the Barber: %s'
                        % (NAME[who], ', '.join(_item_name(x) for x in p.beard_left)),
                        'from': '', 'to': len(p.beard_left), 'character': who, 'step': 'barber_slot',
                        'leftOut': len(p.beard_left), 'items': ['%08x' % x for x in p.beard_left]})
    for who in sorted(plans, key=NTH.get):
        lo = plans[who].left_out
        if not lo:
            continue
        per_gun = Counter(w for _, w in lo)
        names = sorted({_gun_name(w) for w in per_gun}, key=str.lower)
        out.append({'what': 'items', 'label': 'Gun parts left out (%s), no standard kit to fit them on: %s' % (NAME[who], ', '.join(names)),
                    'from': '', 'to': len(lo), 'character': who, 'step': 'no_base_kit', 'leftOut': len(lo),
                    'guns': ['%08x' % w for w in sorted(per_gun)],
                    'parts': [{'item': '%08x' % x, 'gun': '%08x' % w} for x, w in lo]})
    for who in sorted(plans, key=NTH.get):                       # WHAT ONE GUN HOLDS
        full = plans[who].full
        if not full:
            continue
        per_gun = Counter(w for _, w in full)
        names = sorted({_gun_name(w) for w in per_gun}, key=str.lower)
        out.append({'what': 'items', 'label': 'Gun items left out (%s), past what the game keeps for one gun: %s' % (NAME[who], ', '.join(names)),
                    'from': '', 'to': len(full), 'character': who, 'step': 'gun_full', 'leftOut': len(full),
                    'guns': ['%08x' % w for w in sorted(per_gun)],
                    'parts': [{'item': '%08x' % x, 'gun': '%08x' % w} for x, w in full]})
    return out


# ---------------------------------------------------------------- removing shop cosmetics
# Hair, make-up, nail polish, grillz and tattoos are the game's own shop items (the barber, the salon and the tattoo
# parlour). "Add everything" used to fill a save with the whole catalogue of them, which stopped those shops working.
# These are the only kinds remove() will take out: they are leaf rows in the main list (list 1) under the wardrobe
# container, with no children of their own and no WearStatus column, so a row can be dropped without touching anything
# a gun, a kit or a garment needs. remove() takes out exactly the chosen rows, renumbers the main list's Items indices
# and leaves every other list, the ParentGuids and the history byte for byte, then checks all of that before it writes.
# Tested on a PS5 by players on Discord (1.43.4 to 1.49.0): albi and shadowrx_ (2-3 Dec 2026, the hair shops worked
# again), WWRRRYYYYY (4 Dec, the salon no longer stuck on one style) and Spiker (4 Dec, "i can finally change my tattoos
# and hair"). One report (Patch, 5 Dec, 1.50.0) of Lucia's tattoos still stuck after Add everything, unclear whether
# this remove was used.
# 1.57.0 (vitherenegade, Discord, 9 Dec 2026: Lucia's piercings back after the look fix and Remove both): piercings too,
# the catalogue's piercings in the main list only (the face piercings the shop sells, lookrepair.py SHOP PIERCINGS: an
# older "Add everything" put all 28 of Lucia's there, a form the game writes only for the ones bought). The game's own
# ear piercings are wardrobe-list rows and never one of these. A piercing's kits in the character's records go with its
# row (lookrepair.take_out), so none stays on with no row left; taking them out together isn't tested on a PS5 yet.
REMOVABLE_KINDS = frozenset({'hair', 'makeup', 'nail_polish', 'toenail_polish', 'grillz', 'tattoo', 'piercing'})


def _array_tokens(t, vs):
    """The element tokens of the array value at vs, whether it is a bare [..] list or a typed-array object."""
    if t[vs] == ord('['):
        ve = fl.value_end(t, vs)
        inner = t[vs + 1:ve - 1]
        return inner.split(b',') if inner.strip() else []
    _, toks = fl.typed_values(t, vs)
    return toks


def _rewrite_array(t, vs, tokens):
    """Replace the elements of the array value at vs with tokens (a non-empty list)."""
    if t[vs] == ord('['):
        ve = fl.value_end(t, vs)
        return t[:vs + 1] + b','.join(tokens) + t[ve - 1:]
    span, _ = fl.typed_values(t, vs)
    if span is None:
        return fl.typed_append(t, vs, tokens)
    s, e = span
    return t[:s] + b','.join(tokens) + t[e:]


def _items_after_drop(tokens, drop):
    """The Items tokens with the dropped rows' entries gone and the rest of each list's indices closed up. drop is
    {list number: set of row positions}; entries of a list nothing is dropped from keep their exact token."""
    import bisect
    order = {li: sorted(ps) for li, ps in drop.items()}
    out = []
    for tok in tokens:
        e = int(tok)
        ln, idx = e & 0xf, e >> 4
        if ln in drop:
            if idx in drop[ln]:
                continue
            out.append(b'%d' % (((idx - bisect.bisect_left(order[ln], idx)) << 4) | ln))
        else:
            out.append(tok)
    return out


def _items_after_removal(tokens, del_pos):
    """_items_after_drop for main-list rows only (the shop cosmetics)."""
    return _items_after_drop(tokens, {1: set(del_pos)})


def _drop_edit(t, nth, inv, drop, parent_drop=()):
    """Drop rows from the nth inventory's text. drop is {list number: set of row positions}: each column of those lists
    loses those positions, and Items loses their entries and renumbers the rest of each list. parent_drop is a set of
    ParentGuids indices left with no row under them: those entries go, and every list's ParentIndices above them move
    down to match (a ParentGuids entry with nothing under it is a layout no game save has). Each value is cut out of
    the text the game wrote and the rest joined again, so every kept token stays byte for byte; written from the last
    member to the first so every span found stays put."""
    import bisect
    s, _ = fl.walk(t, fl.CODE, fl.key(SEC), K_INVS)
    a, _ = fl.elements(t, s)[nth]
    mem = fl.members(t, a)
    if [k for k, _, _ in mem] != list(inv):
        raise fl.FeatureError('items_layout')
    pd = sorted(set(parent_drop))
    for k, vs, ve in reversed(mem):
        if k == money.K_ITEMS and drop:
            t = _rewrite_array(t, vs, _items_after_drop(_array_tokens(t, vs), drop))
        elif k == money.K_PARENTS and pd:
            t = _rewrite_array(t, vs, [tok for i, tok in enumerate(_array_tokens(t, vs)) if i not in pd])
        elif k in LISTS:
            dp = drop.get(LISTS.index(k) + 1, set())
            if not dp and not pd:
                continue
            for ck, cvs, cve in reversed(fl.members(t, vs)):
                if ck != P and not dp:
                    continue
                old_toks = _array_tokens(t, cvs)
                if not old_toks:
                    continue                                     # an empty column (a list with no rows): left as written
                toks = [tok for i, tok in enumerate(old_toks) if i not in dp]
                if ck == P and pd:                       # an index above a freed entry moves down; the rest keep their bytes
                    toks = [b'%d' % (int(x) - n) if (n := bisect.bisect_left(pd, int(x))) else x for x in toks]
                t = _rewrite_array(t, cvs, toks)
    return t


def _remove_edit(t, nth, inv, del_pos):
    """Drop the main-list rows at del_pos from the nth inventory (_drop_edit on the main list only)."""
    return _drop_edit(t, nth, inv, {1: set(del_pos)})


def _expected_after_drop(old_inv, drop, parent_drop=()):
    """The parsed inventory _drop_edit must produce, worked out from the parsed old one (not from the text the edit
    cuts), so the two are independent: the dropped rows gone from every column of their list, Items renumbered,
    ParentGuids without the freed entries and every list's ParentIndices moved down to match."""
    import bisect
    import copy
    exp = copy.deepcopy(old_inv)
    pd = sorted(set(parent_drop))
    for li, L in enumerate(LISTS, 1):
        dp = drop.get(li, set())
        if not dp and not pd:
            continue
        for ck, v in exp[L].items():
            if isinstance(v, dict) and '$data' not in v:
                continue                                         # an empty column, as the game writes one: nothing to move
            vals = [x for i, x in enumerate(_column(v)) if i not in dp]
            if ck == P:
                vals = [x - bisect.bisect_left(pd, x) for x in vals]
            if isinstance(v, list):
                exp[L][ck] = vals
            else:
                v['$data'] = vals
    def put(obj, k, vals):
        if isinstance(obj[k], list):
            obj[k] = vals
        else:
            obj[k]['$data'] = vals
    put(exp, money.K_ITEMS, [int(x) for x in _items_after_drop([b'%d' % e for e in _column(old_inv[money.K_ITEMS])], drop)])
    if pd:
        put(exp, money.K_PARENTS, [g for i, g in enumerate(_column(old_inv[money.K_PARENTS])) if i not in pd])
    return exp


def _drop_verify(old_inv, new_inv, who, drop, parent_drop=()):
    """The new inventory is exactly the old one with the dropped rows (and freed ParentGuids entries) gone: equal to
    _expected_after_drop value for value and key for key, in the same order, and every rule guns._view checks (no
    GUID twice, Items matching the rows, every row's parent there, every ParentGuids entry with a row under it) holds."""
    exp = _expected_after_drop(old_inv, drop, parent_drop)
    if new_inv != exp or list(new_inv) != list(exp):
        raise fl.FeatureError('verify_failed')
    for L in LISTS:
        if list(new_inv[L]) != list(exp[L]):
            raise fl.FeatureError('verify_failed')
    try:
        guns._view(new_inv, who)
    except fl.FeatureError as e:
        raise fl.FeatureError('verify_failed') from e


def _remove_verify(old_inv, new_inv, who, del_pos):
    """The new inventory is the old one with exactly the main-list rows at del_pos gone: Items renumbered, every other
    list, ParentGuids, history and column untouched, and the game's own rules still hold."""
    guns._view(new_inv, who)
    _drop_verify(old_inv, new_inv, who, {1: set(del_pos)})


# 1.52.0 (TPlatt, Discord 6 Dec 2026: "done it twice and still won't let my wife change Lucia hair or nails"): the
# button only knew the catalogue's cosmetics. The game keeps exactly ONE row at each of these slots per character (69
# distinct saves on the development machine: every game-written one has one hair style, one hair colour, one make-up and
# one nail polish row for Lucia, one facial hair, beard colour and chest hair row for Jason; only edited saves have more).
# A row at one of them that the catalogue doesn't list stayed behind: the game's own story hair (hairdata, such as
# Lucia's 'Wavy Ponytail' a6beb8f3 and 'Light Brown' fc48b3fd), item-database cosmetics Save Garage never offers
# (gamewardrobeitems.NOT_OFFERED, among them two 'Nails' items), and whatever another tool wrote. So two or more rows at
# a slot could survive the button, which is the state that sticks the salon. Now every main-list row at these slots
# under the wardrobe row comes out too, whichever item it is. Tattoos aren't here: a character owns many tattoos in a
# game-written save (story and reward tattoos the shops don't sell), so only the catalogue's are taken out, as before.
SHOP_SLOTS = {0x68146fbf: 'hair', 0xc428c925: 'hair',             # hair style, hair colour (both characters)
              0xd1845892: 'makeup', 0x908ce235: 'nail_polish', 0x6d815602: 'toenail_polish',
              0x6c67c3c3: 'grillz',
              0x1eeeb258: 'hair', 0x104ddb0a: 'hair', 0xda736954: 'hair'}   # Jason: facial hair, its colour, chest hair
SLOT_NAMES = {0x68146fbf: 'hair style', 0xc428c925: 'hair colour', 0xd1845892: 'make-up', 0x908ce235: 'nail polish',
              0x6d815602: 'toenail polish', 0x6c67c3c3: 'grillz', 0x1eeeb258: 'facial hair', 0x104ddb0a: 'facial hair colour',
              0xda736954: 'body hair', 0x1e13e02c: 'tattoos'}
TATTOO_SLOT = 0x1e13e02c


def _shop_kind(r, v):
    """The REMOVABLE_KINDS kind of a main-list row the Remove button takes out, else None: a catalogue hair, make-up,
    nail, grillz or tattoo item, or (1.52.0) any other item at one of SHOP_SLOTS whose parent is the wardrobe row,
    unless the catalogue lists it as something else. A row with rows under it is never one."""
    if r['list'] != 1:
        return None
    e = ITEMS.get(r['item'])
    if e is not None:
        return e['k'] if e['k'] in REMOVABLE_KINDS else None
    if r['slot'] not in SHOP_SLOTS:
        return None
    p = v['by_guid'].get(r['parent_guid'])
    if p is None or p['list'] != 1 or p['item'] != WARDROBE:
        return None
    return SHOP_SLOTS[r['slot']]


_TATTOO_LOOKS = [None, None]                            # the last save read and its _tattoo_looks (one GET reads it twice)


def _tattoo_looks(b):
    """{who: {id: {'owned', 'worn', 'listed'}}} of every tattoo each character has in a row or wears as a kit
    (tattoos.read), or {} where the looks can't be read that way. Read only; extra detail for the button and the report."""
    if _TATTOO_LOOKS[0] is b:
        return _TATTOO_LOOKS[1]
    try:
        import tattoos
        out = {}
        for who, c in tattoos.read(b)['characters'].items():
            if c.get('problem'):
                continue
            out[who] = {h: {'owned': v['owned'], 'worn': v['worn'], 'listed': (ITEMS.get(int(h, 16)) or {}).get('k') == 'tattoo'}
                        for part in ('have', 'otherHave') for h, v in (c.get(part) or {}).items()}
    except Exception:                                   # the inventory part stands alone
        out = {}
    _TATTOO_LOOKS[:] = [b, out]
    return out


def removable_status(b):
    """What each character has of the shop cosmetics remove() can take out: {who: {'items': [<8 hex>], 'count', 'byKind',
    'unlisted', 'wornOnly'}} or {'problem': code}; 'unlisted' counts the rows the catalogue doesn't list (1.52.0).
    'wornOnly' (after 1.54.0, tatfix-155): catalogue tattoos the character wears with no row left, what 1.54.0's button
    left behind when the game had written the tattoo's kit (the row went, the kit kept it on); remove() takes the kit
    out, so they are in 'items' and counted as tattoos. Read only."""
    looks = _tattoo_looks(b)
    try:
        _, invs = guns._inventories(fl.Save(b).text(SEC))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {w: {'problem': 'items_layout'} for w, _, _ in CHARACTERS}
    out = {}
    for who, _, nth in CHARACTERS:
        try:
            v = guns._view(invs[nth], who)
        except (fl.FeatureError, IndexError, KeyError, TypeError):
            out[who] = {'problem': 'items_layout'}
            continue
        rows = [(r, k) for r in v['rows'] if (k := _shop_kind(r, v))]
        ids = list(dict.fromkeys('%08x' % r['item'] for r, _ in rows))
        worn = [h for h, x in sorted((looks.get(who) or {}).items()) if x['listed'] and x['worn'] and not x['owned'] and h not in ids]
        kinds = Counter(k for _, k in rows) + Counter({'tattoo': len(worn)})
        out[who] = {'items': ids + worn, 'count': len(rows) + len(worn), 'byKind': dict(kinds),
                    'unlisted': sum(1 for r, _ in rows if r['item'] not in ITEMS), 'wornOnly': len(worn)}
    return out


def _shop_name(h):
    """A shop cosmetic's name for the report (display only): the catalogue's game text, the game's item database text, the
    hair tables' name or NOT_OFFERED's, else None."""
    import gamewardrobeitems
    import hairdata
    e = ITEMS.get(h) or {}
    no = gamewardrobeitems.NOT_OFFERED.get('%08x' % h)
    return e.get('t') or gamenames.text('%08x' % h) or hairdata.NAMES.get('%08x' % h) or (no[0] if no else None)


def salon_report(b):
    """Why the barber, salon or tattoo shop may still be stuck (1.52.0, Show details under the Remove button). Read only.
    Per character: each shop slot with the rows the inventory holds there ('rows': item, name, list, listed, removable),
    and 'flags', the things that don't look like a game-written save:
      several     more than one row at a slot where the game keeps one (the state that sticks the shop)
      unlisted    a row the catalogue doesn't list (taken out by the button since 1.52.0), at a hair, make-up, nail or
                  grillz slot
      tattoo_left a main-list tattoo row the catalogue doesn't list: the button leaves it, as it leaves every tattoo the
                  game wrote (a character owns many: story, reward and parlour tattoos). 1.54.0 called it 'unlisted' and
                  said the button takes it out, which it never did for a tattoo (ririlicious.png, Discord, 7 Dec 2026:
                  18 of Lucia's tattoos listed that way, and Remove left every one)
      kept        a row at a shop slot the button can't take out (not in the main list, not under the wardrobe row, or a
                  row with rows under it): the button leaves it, and it is named so a report can say which
      worn_not_owned  her current hair style or colour (storyhair) isn't one of her rows: normal after the button, until
                  she buys one; listed for the report only
      look_skipped    a look of hers that storyhair can't read (two styles, an odd kit), with its reason
      tattoo_worn a tattoo worn (its kit in a look) with no row: no game-written save has one; 'listed' when it is a
                  catalogue tattoo the button takes off (after 1.54.0), else the Tattoos list does
    {'characters': {who: {...}}, 'problem': code or None}."""
    try:
        _, invs = guns._inventories(fl.Save(b).text(SEC))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {'problem': 'items_layout', 'characters': {}}
    out = {}
    for who, _, nth in CHARACTERS:
        try:
            v = guns._view(invs[nth], who)
        except (fl.FeatureError, IndexError, KeyError, TypeError):
            out[who] = {'problem': 'items_layout'}
            continue
        parents = {r['parent_guid'] for r in v['rows'] if r['parent_guid'] != r['guid']}
        slots, flags = {}, []
        for r in v['rows']:
            if r['slot'] not in SHOP_SLOTS and r['slot'] != TATTOO_SLOT:
                continue
            e = ITEMS.get(r['item'])
            if e is not None and e['k'] not in REMOVABLE_KINDS:
                continue
            kind = _shop_kind(r, v)
            removable = bool(kind) and r['guid'] not in parents
            row = {'item': '%08x' % r['item'], 'name': _shop_name(r['item']),
                   'list': r['list'], 'listed': e is not None, 'removable': removable}
            slots.setdefault('%08x' % r['slot'], []).append(row)
            if not removable and (r['slot'] != TATTOO_SLOT or r['list'] != 1):  # the game's own tattoos: many is normal
                flags.append({'flag': 'kept', 'slot': '%08x' % r['slot'], 'item': row['item'], 'list': r['list']})
            elif r['slot'] == TATTOO_SLOT and not removable:     # never 'unlisted': the button doesn't take it out
                flags.append({'flag': 'tattoo_left', 'slot': '%08x' % r['slot'], 'item': row['item']})
            elif e is None:
                flags.append({'flag': 'unlisted', 'slot': '%08x' % r['slot'], 'item': row['item']})
        for sl, rows in slots.items():
            if int(sl, 16) != TATTOO_SLOT and len(rows) > 1:
                flags.append({'flag': 'several', 'slot': sl, 'count': len(rows)})
        out[who] = {'slots': slots, 'flags': flags}
    try:
        import storyhair
        for c in storyhair.read(b)['characters']:
            o = out.get(c['key'])
            if not o or 'slots' not in o:
                continue
            for part, sl in (('style', '68146fbf'), ('colour', 'c428c925')):
                if c.get(part) and c[part] not in {x['item'] for x in o['slots'].get(sl, [])}:
                    o['flags'].append({'flag': 'worn_not_owned', 'slot': sl, 'item': c[part]})
            for sk in c.get('skipped') or []:
                o['flags'].append({'flag': 'look_skipped', 'record': sk['record'], 'reason': sk['reason']})
    except Exception:                                   # the looks are only extra detail: the inventory part stands alone
        pass
    for who, have in _tattoo_looks(b).items():
        o = out.get(who)
        if not o or 'slots' not in o:
            continue
        for h, x in sorted(have.items()):
            if x['worn'] and not x['owned']:
                o['flags'].append({'flag': 'tattoo_worn', 'slot': '%08x' % TATTOO_SLOT, 'item': h, 'listed': x['listed']})
    return {'problem': None, 'characters': out}


def remove_choice(b, who=None):
    """The remove choice that takes out every shop cosmetic one character (or both, who None) has, read from save b."""
    st = removable_status(b)
    return {'remove': [{'owner': w, 'item': i} for w, info in st.items()
                       if who in (None, w) and 'items' in info for i in info['items']]}


def remove(b, choice):
    """choice: {'remove': [{'owner': 'lucia' | 'jason', 'item': '<8 hex>'}]} -> (new bytes, log). Only hair, make-up, nail
    polish, grillz, tattoos and (1.57.0) main-list piercings can be removed (REMOVABLE_KINDS); anything else is refused.
    The other character's cosmetics too: a "give everything" save can hold Jason's tattoos and hairstyles in Lucia's
    inventory (and the other way round), and removable_status lists every one a character has, so the Remove button
    stages them (Discord, 4 Dec 2026: Remove then save failed with save_not_offered while the catalogue's character
    check was here). A row the character doesn't have is skipped. Every change is checked against the row it removes before it is written.
    Tattoos (after 1.54.0, tatfix-155): a catalogue tattoo goes through tattoos.py, its rows and its kit in every look
    record together, as the game never holds one without the other. 1.54.0 took out the row only, and when the game had
    written the kit the tattoo stayed on (ririlicious.png, Discord, 7 Dec 2026). A save whose looks tattoos.py can't read
    (tattoo_layout: early in the Prologue, or laid out another way) still has the rows taken out, as before.
    Piercings (1.57.0): a catalogue piercing's main-list rows, and its kits in every record of the character
    (lookrepair.take_out), together; where the kits can't be taken out safely the piercings stay (_piercing_targets)."""
    if not isinstance(choice, dict) or set(choice) - {'remove'} or not isinstance(choice.get('remove', []), list):
        raise fl.FeatureError('bad_request')
    targets = defaultdict(set)
    for e in choice.get('remove') or []:
        if not isinstance(e, dict) or set(e) - {'owner', 'item'} or e.get('owner') not in NTH:
            raise fl.FeatureError('bad_request')
        item = _hex(e.get('item'))
        c = ITEMS.get(item)
        if c is not None and c['k'] not in REMOVABLE_KINDS:     # whichever character the catalogue has it for; an item the
            raise fl.FeatureError('not_offered', "Item %s isn't a hairstyle, make-up, nail, grillz, piercing or tattoo item, so it isn't removed"
                                  % _what(item))                # catalogue doesn't list: only its rows at SHOP_SLOTS go (_shop_kind)
        targets[e['owner']].add(item)
    if not any(targets.values()):
        return b, []
    b0, tlog = b, []
    pier, plog = _piercing_targets(b, targets)
    tat = [{'owner': w, 'item': '%08x' % h} for w in sorted(targets) for h in sorted(targets[w])
           if (ITEMS.get(h) or {}).get('k') == 'tattoo']
    if tat:
        import tattoos
        try:
            b, tlog = tattoos.apply(b, {'remove': tat})
        except fl.FeatureError as e:
            if str(e) != 'tattoo_layout':
                raise
        for x in tlog:
            x.pop('bytes', None)
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = guns._inventories(t)
    plans = {}                                                   # who -> (sorted del positions, kind counts)
    v_rows = {}                                                  # who -> the rows taken out
    for who, want in targets.items():
        inv = invs[NTH[who]]
        v = guns._view(inv, who)
        parents = {r['parent_guid'] for r in v['rows'] if r['parent_guid'] != r['guid']}
        del_pos, removed, del_rows = [], Counter(), []
        for r in v['rows']:
            if r['list'] == 1 and r['item'] in want and (kind := _shop_kind(r, v)) and (kind != 'piercing' or r['item'] in pier[who]):
                if r['guid'] in parents:                         # a cosmetic is a leaf; never pull one out from under a child
                    raise fl.FeatureError('items_layout')
                del_pos.append(r['pos'])
                del_rows.append(r)
                removed[kind] += 1
        if del_pos:
            # every ParentGuids entry must still have a row under it after the removal (never orphan the wardrobe
            # container). On a real save its body and clothing rows keep it; refuse rather than leave a damaged save.
            gone = {(r['list'], r['pos']) for r in del_rows}
            still = {r['parent'] for r in v['rows'] if (r['list'], r['pos']) not in gone}
            if len(still) != len(_column(inv[money.K_PARENTS])):
                raise fl.FeatureError('items_layout')
            plans[who] = (sorted(set(del_pos)), removed)
            v_rows[who] = del_rows
    if not plans:
        tlog = tlog + plog
        if tlog:
            tlog[0]['bytes'] = len(b) - len(b0)
        return b, tlog
    t2 = t
    for who in sorted(plans, key=lambda w: -NTH[w]):             # Jason's inventory comes later in the text: it goes first
        t2 = _remove_edit(t2, NTH[who], invs[NTH[who]], plans[who][0])
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    log = []
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        del_pos, removed = plans[who]
        _remove_verify(a, z, who, del_pos)
        n_old = len(_column(a[money.K_ITEMS]))
        log.append({'what': 'items', 'label': 'Items removed (%s)' % NAME[who], 'from': '', 'to': sum(removed.values()),
                    'character': who, 'removed': dict(removed), 'rows': len(del_pos), 'items': [n_old, n_old - len(del_pos)]})
    s.set_text(SEC, t2)
    out = s.build()
    for who in sorted(plans):                                    # 1.57.0: a piercing's kits go with its row (_piercing_targets)
        gone_rows = {r['item'] for r in v_rows[who] if (ITEMS.get(r['item']) or {}).get('k') == 'piercing'}
        if gone_rows:
            import lookrepair
            out, gone = lookrepair.take_out(out, who, gone_rows)
            if gone:
                plog.append({'what': 'items', 'step': 'piercings', 'label': 'Piercings taken off (%s)' % NAME[who],
                             'from': len(gone), 'to': 0, 'character': who, 'kits': sorted({'%08x' % h for _, h in gone}),
                             'records': sorted({'%08x' % sl for sl, _ in gone}), 'way': 'experimental', 'experimental': True})
    log = tlog + log + plog
    if log:
        log[0]['bytes'] = len(out) - len(b0)
    return out, log


def _piercing_targets(b, targets):
    """1.57.0 (vitherenegade): ({who: the catalogue piercings of targets[who] whose rows remove() may take out}, log).
    A piercing the shop sells is a main-list row at slotid_wardrobe_piercing plus its kit in each of the character's
    looks (lookrepair.py, SHOP PIERCINGS), so the row only goes when the kits can go too (lookrepair.take_out, tried on
    this save first): where a record holding one isn't written the game's way, that character's piercings stay, rows and
    kits, with a log line saying so, and the rest is removed as before."""
    import lookrepair
    out, log = {}, []
    for who in NTH:
        want = {h for h in targets.get(who, ()) if (ITEMS.get(h) or {}).get('k') == 'piercing'}
        if want:
            try:
                lookrepair.take_out(b, who, want)
            except fl.FeatureError as e:
                log.append({'what': 'items', 'step': 'piercings', 'label': 'Piercings left as they are (%s)' % NAME[who],
                            'from': len(want), 'to': len(want), 'character': who, 'reason': str(e),
                            'detail': getattr(e, 'detail', None)})
                want = set()
        out[who] = want
    return out, log


# ---------------------------------------------------------------- removing body armour (issue #95)
# The game treats the armour vest as a permanent wardrobe item, so a vest's colour can't be changed once it is owned
# (Reddit: "can't change body armor color"). Taking the vest rows out of a character's inventory puts the character
# back where a save from before the first vest is, so the player can get a new vest in the game and pick its colour.
#
# WHAT THE GAME WRITES (22 distinct game-written saves of the owner's, 44 character states: dev_scratch/testdata,
# backups/*/decrypted-original, research_scratch/leonida/saves-*/dec and research_scratch/timestamps; the scan
# scripts stay outside the repository, and nothing from a save is kept here):
#   * A vest is a row of the wardrobe list (list 4) and nowhere else, always the garment
#     garment_s01_armortorsomilitary_fr1_000_001 (0xaa9decef) for Lucia and ..._mr1_000_001 (0x63eebfa8) for Jason:
#     at most one row at slotid_wardrobe_armor_torso under the wardrobe container (EquippedFlags true when worn, with
#     WearStatusHashes BASE 0x44e21c90; off: false, with BASE or 0xeacfba90), and 0 to 3 more at slotid_locker_armor_01
#     to 03 under container_locker (EquippedFlags false, WearStatusHashes 0). Every vest row holds 1 and has no row
#     under it. A vest can be in the locker only (Jason in one save: one locker row, no wardrobe row).
#   * The vest rows' GUIDs appear nowhere else in the save; the vest garment's hash appears only in these rows, in
#     the IncludedKits of the outfit a character has on while the vest is worn (player.py handles that and the
#     armour), and in ScriptOutfits' "recently picked" garments per category, which in 21 of the 22 saves names
#     garments the character doesn't own: left as it is.
#   * A character without a vest (the second playthrough, 4 distinct saves, 8 character states) has no vest row at all
#     and armour 0 of 0. Its container_locker row is still there, in the main list, but with nothing under it, and
#     its GUID is NOT in ParentGuids: the game keeps no ParentGuids entry without a row under it (guns._view refuses
#     such an inventory as damaged). So taking out the last locker vest also takes container_locker's GUID out of
#     ParentGuids and moves every ParentIndices above it down by one, as garage.py's car removal does for its rows.
#   * Not seen: a save from just before and just after a vest is bought, so how a purchase writes its rows is read
#     from the states above, not watched. Vest variants 000_002 to 000_004 (and two unnamed hashes at the vest slot)
#     are only in edited saves; they are vests too and come out with the rest.
# remove_vests() takes out exactly those rows and nothing else (_drop_edit: every kept token stays the bytes the game
# wrote), checks the result value by value against the expected inventory (_drop_verify) and checks the bytes outside
# the edited inventories are unchanged. It refuses (armour_layout, nothing written) when a vest is anywhere unexpected.
VEST_GARMENTS = frozenset({J('garment_s01_armortorsomilitary_%s_000_%03d' % (g, v)) for g in ('fr1', 'mr1') for v in (1, 2, 3, 4)}
                          | {0xc07229a3, 0x6ef3077f})        # the two unnamed vests at slotid_wardrobe_armor_torso (edited saves)
# 1.57.0 (findings wearables.md #1): the shop's Body Armor in its other colours and the motocross chest guards, offered in
# the Wardrobe one at a time (tag itemdb, tools/gen_itemdbwardrobe.py ARMOUR) at the vest's own wardrobe row,
# slotid_wardrobe_armor_torso, as the game keeps a bought vest. They stay pieces only an owner wears in an outfit
# (outfits.owned_only): an outfit never adds one to the wardrobe (outfits.py, outfiteditor.py), as a vest Lucia hadn't
# bought hid her Cartel Heist (1.57.0). Remove body armour takes them out with the rest (VEST_GARMENTS).
OWNER_ONLY = VEST_GARMENTS
VEST_SLOTS = frozenset(J(n) for n in ('slotid_wardrobe_armor_torso', 'slotid_locker_armor_01', 'slotid_locker_armor_02',
                                      'slotid_locker_armor_03'))
VEST_WORN_SLOT = J('slotid_wardrobe_armor_torso')
LOCKER = J('container_locker')                                  # the locker the spare vests sit under (main list)


def _vest_plan(inv, who):
    """The vest rows of one character's inventory and what removing them takes: (drop {4: positions}, ParentGuids indices
    left with nothing under them, [the vest rows, each with 'equipped' and 'locker']). Raises armour_layout when the
    vests aren't laid out as the game writes them, or inventory_damaged (guns._view) for an inventory that already
    breaks the game's rules."""
    try:
        v = guns._view(inv, who)
    except fl.FeatureError as e:
        raise fl.FeatureError('armour_layout' if str(e) == 'guns_layout' else str(e)) from e
    wl = inv[K_WARDROBE]
    if not isinstance(wl, dict) or tuple(wl) != WARDROBE_COLUMNS:
        raise fl.FeatureError('armour_layout')
    try:
        for k in WARDROBE_COLUMNS:
            guns._column(wl[k], k == F)
    except fl.FeatureError as e:
        raise fl.FeatureError('armour_layout') from e
    flags = _column(wl[F])
    by = v['by_guid']
    parents_in_use = {r['parent_guid'] for r in v['rows'] if r['parent_guid'] != r['guid']}
    rows = []
    for r in v['rows']:
        vest = r['item'] in VEST_GARMENTS
        if not vest and r['slot'] not in VEST_SLOTS:
            continue
        if not vest or r['list'] != 4 or r['guid'] in parents_in_use:
            raise fl.FeatureError('armour_layout')              # something else at a vest slot, a vest out of the wardrobe list, or with rows under it
        parent = by.get(r['parent_guid'])
        if parent is None or parent['list'] != 1 or parent['item'] not in (WARDROBE, LOCKER):
            raise fl.FeatureError('armour_layout')              # a vest sits under the wardrobe or the locker, nowhere else
        rows.append(dict(r, equipped=flags[r['pos']] is True, locker=parent['item'] == LOCKER))
    if not rows:
        return {}, set(), []
    if len(_column(wl[G])) <= len(rows):
        raise fl.FeatureError('armour_layout')                  # the wardrobe list always keeps the body and saved-outfit rows
    gone = {(r['list'], r['pos']) for r in rows}
    still = {r['parent'] for r in v['rows'] if (r['list'], r['pos']) not in gone}
    freed = set(range(len(v['parents']))) - still
    if any(by[v['parents'][i]]['item'] != LOCKER for i in freed):
        raise fl.FeatureError('armour_layout')                  # only the locker may be left empty, as the game leaves it
    return {4: {r['pos'] for r in rows}}, freed, rows


def vest_status(inv_txt):
    """{who: {'vests', 'worn', 'locker', 'wardrobe'} | {'problem': code}} from the Inventory section's text: how many vest
    rows remove_vests would take out of each character's inventory. Read only."""
    try:
        _, invs = guns._inventories(inv_txt)
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {w: {'problem': 'armour_layout'} for w, _, _ in CHARACTERS}
    out = {}
    for who, _, nth in CHARACTERS:
        try:
            _, _, rows = _vest_plan(invs[nth], who)
        except fl.FeatureError as e:
            out[who] = {'problem': str(e)}
            continue
        except (IndexError, KeyError, TypeError):
            out[who] = {'problem': 'armour_layout'}
            continue
        out[who] = {'vests': len(rows), 'worn': sum(1 for r in rows if r['equipped']),
                    'locker': sum(1 for r in rows if r['locker']), 'wardrobe': sum(1 for r in rows if not r['locker'])}
    return out


def _outside_unchanged(t, t2, edited):
    """The Inventory section's text is byte for byte the same outside the inventories in `edited` (their indices in
    PlayerInventories): before the first inventory, between them, after the last, and every other inventory."""
    s1, _ = fl.walk(t, fl.CODE, fl.key(SEC), K_INVS)
    s2, _ = fl.walk(t2, fl.CODE, fl.key(SEC), K_INVS)
    e1, e2 = fl.elements(t, s1), fl.elements(t2, s2)
    if len(e1) != len(e2) or not e1 or t[:e1[0][0]] != t2[:e2[0][0]] or t[e1[-1][1]:] != t2[e2[-1][1]:]:
        return False
    for i, ((a1, z1), (a2, z2)) in enumerate(zip(e1, e2)):
        if i not in edited and t[a1:z1] != t2[a2:z2]:
            return False
        if i + 1 < len(e1) and t[z1:e1[i + 1][0]] != t2[z2:e2[i + 1][0]]:
            return False
    return True


def remove_vests(inv_txt, whos):
    """Take every armour vest row, worn or stored in the locker, out of the inventories of the characters in `whos`, in
    the Inventory section's text -> (new text, {who: {'vests', 'worn', 'locker', 'wardrobe'}}) for the characters that
    had any. A character with none is left alone, so a second run changes nothing. The armour the game keeps for the
    vest and the outfit the character has on live in another section: player.py clears those in the same edit.
    Refused (FeatureError, nothing changed): armour_layout, inventory_damaged, verify_failed."""
    top, invs = guns._inventories(inv_txt)
    plans = {}
    for who in whos:
        drop, freed, rows = _vest_plan(invs[NTH[who]], who)
        if rows:
            plans[who] = (drop, freed, rows)
    if not plans:
        return inv_txt, {}
    t2 = inv_txt
    for who in sorted(plans, key=lambda w: -NTH[w]):             # Jason's inventory comes later in the text: it goes first
        drop, freed, _ = plans[who]
        t2 = _drop_edit(t2, NTH[who], invs[NTH[who]], drop, freed)
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    if not _outside_unchanged(inv_txt, t2, {NTH[w] for w in plans}):
        raise fl.FeatureError('verify_failed')
    out = {}
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        drop, freed, rows = plans[who]
        _drop_verify(a, z, who, drop, freed)
        if _vest_plan(z, who)[2]:                                # nothing of the vest is left
            raise fl.FeatureError('verify_failed')
        out[who] = {'vests': len(rows), 'worn': sum(1 for r in rows if r['equipped']),
                    'locker': sum(1 for r in rows if r['locker']), 'wardrobe': sum(1 for r in rows if not r['locker']),
                    'items': [len(_column(a[money.K_ITEMS])), len(_column(z[money.K_ITEMS]))]}
    return t2, out


# ---------------------------------------------------------------- removing wardrobe garments (issue #116, luxury watches)
def _garment_plan(inv, who, garments):
    """The wardrobe rows of `garments` (item hashes) in one character's inventory: ({4: positions}, [rows]). Each row must
    be laid out as the game writes a luxury watch (wardrobe list 4, under the wardrobe container, no row under it, not
    worn) or the whole edit is refused: items_layout, or garment_worn for one the character has on."""
    v = guns._view(inv, who)
    wl = inv[K_WARDROBE]
    if not isinstance(wl, dict) or tuple(wl) != WARDROBE_COLUMNS:
        raise fl.FeatureError('items_layout')
    flags = _column(wl[F])
    parents_in_use = {r['parent_guid'] for r in v['rows'] if r['parent_guid'] != r['guid']}
    rows = []
    for r in v['rows']:
        if r['item'] not in garments:
            continue
        parent = v['by_guid'].get(r['parent_guid'])
        if r['list'] != 4 or r['guid'] in parents_in_use or parent is None or parent['item'] != WARDROBE:
            raise fl.FeatureError('items_layout')
        if r['pos'] >= len(flags) or flags[r['pos']] is not False:
            raise fl.FeatureError('garment_worn')
        rows.append(r)
    if not rows:
        return {}, []
    gone = {(r['list'], r['pos']) for r in rows}
    if {r['parent'] for r in v['rows'] if (r['list'], r['pos']) not in gone} != set(range(len(v['parents']))):
        raise fl.FeatureError('items_layout')                   # the wardrobe keeps its body and saved-outfit rows
    return {4: {r['pos'] for r in rows}}, rows


def remove_garments(inv_txt, want):
    """Take the wardrobe rows of the garments in want ({who: set of item hashes}) out of those characters' inventories,
    in the Inventory section's text -> (new text, {who: [item hashes removed]}). Only rows laid out as the game writes a
    luxury watch are taken (_garment_plan); a garment the character doesn't have is skipped, so a second run changes
    nothing. Every kept token stays the bytes the game wrote (_drop_edit), the result is checked value by value against
    the expected inventory (_drop_verify), and the text outside the edited inventories must be unchanged.
    Refused (FeatureError, nothing changed): items_layout, garment_worn, inventory_damaged, verify_failed."""
    top, invs = guns._inventories(inv_txt)
    plans = {}
    for who, garments in want.items():
        if garments:
            drop, rows = _garment_plan(invs[NTH[who]], who, set(garments))
            if rows:
                plans[who] = (drop, rows)
    if not plans:
        return inv_txt, {}
    t2 = inv_txt
    for who in sorted(plans, key=lambda w: -NTH[w]):             # Jason's inventory comes later in the text: it goes first
        t2 = _drop_edit(t2, NTH[who], invs[NTH[who]], plans[who][0])
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    if not _outside_unchanged(inv_txt, t2, {NTH[w] for w in plans}):
        raise fl.FeatureError('verify_failed')
    out = {}
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        drop, rows = plans[who]
        _drop_verify(a, z, who, drop)
        if _garment_plan(z, who, set(want[who]))[1]:             # nothing of them is left
            raise fl.FeatureError('verify_failed')
        out[who] = [r['item'] for r in rows]
    return t2, out


# ---------------------------------------------------------------- removing stored guns (1.58.0, storyblock.py)
# A gun the game keeps for a character is a weapons-list row (list 3) under the weapon container with its kits (main
# list) under it and the kits' parts under them (guns.py, items.py WHAT IT CHANGES). One it doesn't carry has Locations
# 0 and sits in the car's trunk (guns.py WHERE ADDED GUNS GO); one it carries has the character's InventoryId there.
# _gun_plan takes a stored gun out whole: its row, every row under it, and the ParentGuids entries of the gun and its
# kits, which then have nothing under them. A carried gun is never taken (left in 'carried'). OwnedWeaponsHistory, the
# compendium and the unlock lists aren't touched: the history keeps every weapon ever owned in a game-written save too.
def _gun_plan(inv, who, weapons):
    """({list: positions}, ParentGuids indices freed, [gun rows taken], [weapon hashes carried, kept]) for the guns in
    `weapons` (item hashes) one character holds. Raises items_layout when a row under a gun isn't in the main list, or
    a freed ParentGuids entry would still have a row under it."""
    v = guns._view(inv, who)
    wl = inv[K_WEAPONS]
    locs = _column(wl[guns.LOCATIONS])
    kids = defaultdict(list)
    for r in v['rows']:
        if r['parent_guid'] != r['guid']:
            kids[r['parent_guid']].append(r)
    take, carried, gone = [], [], []
    for r in v['rows']:
        if r['list'] != 3 or r['item'] not in weapons:
            continue
        if r['pos'] >= len(locs) or not isinstance(locs[r['pos']], int):
            raise fl.FeatureError('items_layout')
        if locs[r['pos']] != 0:
            carried.append(r['item'])
            continue
        take.append(r)
        stack = [r]
        while stack:
            x = stack.pop()
            gone.append(x)
            for k in kids[x['guid']]:
                if k['list'] != 1:
                    raise fl.FeatureError('items_layout')     # only kits and parts sit under a gun
                stack.append(k)
    if not take:
        return {}, set(), [], carried
    drop = defaultdict(set)
    for x in gone:
        drop[x['list']].add(x['pos'])
    gone_keys = {(x['list'], x['pos']) for x in gone}
    still = {r['parent'] for r in v['rows'] if (r['list'], r['pos']) not in gone_keys}
    freed = set(range(len(v['parents']))) - still
    gone_guids = {x['guid'] for x in gone}
    if any(v['parents'][i] not in gone_guids for i in freed):
        raise fl.FeatureError('items_layout')                   # the weapon container keeps the other guns and the ammo
    return dict(drop), freed, take, carried


def remove_guns(inv_txt, want):
    """Take the stored guns in want ({who: set of weapon hashes}) out of those characters' inventories, each with every
    row under it, in the Inventory section's text -> (new text, {who: {'removed': [weapon hashes], 'carried': [weapon
    hashes kept, being carried]}}). A gun the character doesn't hold is skipped, so a second run changes nothing. Cut
    out of the text the game wrote (_drop_edit), checked value by value (_drop_verify), the text outside the edited
    inventories unchanged. Refused (FeatureError, nothing changed): items_layout, inventory_damaged, verify_failed."""
    top, invs = guns._inventories(inv_txt)
    plans, out = {}, {}
    for who, weapons in want.items():
        if not weapons:
            continue
        drop, freed, take, carried = _gun_plan(invs[NTH[who]], who, set(weapons))
        if take:
            plans[who] = (drop, freed, take)
        if take or carried:
            out[who] = {'removed': [r['item'] for r in take], 'carried': carried}
    if not plans:
        return inv_txt, out
    t2 = inv_txt
    for who in sorted(plans, key=lambda w: -NTH[w]):             # Jason's inventory comes later in the text: it goes first
        drop, freed, _ = plans[who]
        t2 = _drop_edit(t2, NTH[who], invs[NTH[who]], drop, freed)
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    if not _outside_unchanged(inv_txt, t2, {NTH[w] for w in plans}):
        raise fl.FeatureError('verify_failed')
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        drop, freed, _ = plans[who]
        _drop_verify(a, z, who, drop, freed)
        if _gun_plan(z, who, set(want[who]))[2]:                 # no stored gun of them is left
            raise fl.FeatureError('verify_failed')
    return t2, out


# ---------------------------------------------------------------- read
def read(b):
    """What each character has of the catalogue, for the page (GET /api/items): per character the catalogue items it
    has anywhere ('have'), its guns with their kits and the parts under their base kits ('guns'), and the numbers the
    page works the size out from ('items', 'parents', 'rows', 'guidDigits')."""
    s = fl.Save(b)
    t = s.text(SEC)
    try:
        _, invs = guns._inventories(t)
    except (fl.FeatureError, ValueError, KeyError, TypeError):
        invs = None
    chars = []
    guid_digits = None
    if invs is not None:
        try:
            high, used, low = _console(invs)
            guid_digits = len(str(_signed((high << 32) | min(low + 1, M32))))
        except (fl.FeatureError, ValueError, KeyError, TypeError):
            guid_digits = None
    for who, name, nth in CHARACTERS:
        c = {'key': who, 'name': name, 'problem': None, 'items': None, 'have': [], 'guns': {}, 'parents': None, 'rows': None}
        try:
            if invs is None or guid_digits is None:
                raise fl.FeatureError('items_layout')
            st = _State(invs[nth], who)
        except fl.FeatureError as e:
            c['problem'] = str(e)
            chars.append(c)
            continue
        inv = invs[nth]
        c['items'] = len(st.view['items'])
        c['parents'] = len(st.view['parents'])
        c['rows'] = {li: len(_column(inv[L][G])) for li, L in enumerate(LISTS, 1) if li in (1, 3, 4)}
        c['have'] = sorted('%08x' % h for h in st.have if h in ITEMS and ITEMS[h]['k'] not in ('weapon_kit',) + PART_KINDS)
        for w, info in st.guns.items():
            c['guns']['%08x' % w] = {'base': info['base'] is not None, 'kitInUse': info['kitInUse'],
                                     'kits': sorted('%08x' % k for k in info['kits'] if k in ITEMS),
                                     'parts': sorted('%08x' % x for x in info['parts'] if x in ITEMS)}
        c['ammoOnly'] = sorted('%08x' % w for w, g in GUNS.items() if g.get('u') and g.get('ammo') and _h(g['ammo'][0]) in st.ammo
                               and w not in st.guns)
        c['containers'] = {'wardrobe': st.wardrobe is not None, 'phone': st.phone is not None}
        pidx = {g: i for i, g in enumerate(st.view['parents'])}
        c['indexDigits'] = {k: len(str(pidx[g])) if g in pidx else len(str(len(pidx)))       # what a new row's parent index takes
                            for k, g in (('wardrobe', st.wardrobe), ('phone', st.phone), ('container', st.view['container']),
                                         ('root', st.view['root']))}
        chars.append(c)
    return {'feature': FEATURE, 'characters': chars, 'guidDigits': guid_digits, 'itemLimit': ITEM_LIMIT, 'itemMax': ITEM_MAX,
            'itemSeen': money.ITEM_SEEN, 'itemHeadroom': ITEM_HEADROOM,
            'size': len(b), 'risk': 'experimental'}


# ---------------------------------------------------------------- weapon variants on the Guns tab (1.57.0)
# A player on Discord asked how to add "Donnie's revolver": Save Garage offered it, as Donnie's H&L .38, only under
# Wardrobe and gear, Weapon parts, after picking the H&L .38. The Guns tab now lists every weapon variant (an edition,
# character, reward or shop finish: a catalogue kit that isn't a gun's base kit) for each character, with its type, and
# a pick there is the same pick Weapon parts makes ({'owner', 'item', 'gun'} in this module's apply, which raises its
# unlock state as weaponunlocks does: PS5-confirmed by Necrul for Donnie's H&L .38 and DWNPLY's K17).
VARIANTS = [e for e in SHOWN_ITEMS if e['k'] == 'weapon_kit' and not e.get('b') and e.get('t') and e.get('g')]


def variant_offers(inv, who):
    """The weapon variants this character doesn't have, for the Guns tab: ([{'id', 'label', 'gun', 'gunLabel', 'name'
    (the gun's weaponspec, or None), 'type', 'words', 'kit' (the kit's own name), 'hasGun', 'story', 'edition',
    'gameWritten', 'ps5Tested'}], how many it has). The gun is the first of the variant's guns the character has, else
    its first gun (hasGun false: the gun has to be there first, as Weapon parts asks). FeatureError as _State."""
    st = _State(inv, who)
    code = WHO_CODE[who]
    out, have = [], 0
    for e in VARIANTS:
        if code not in e['c']:
            continue
        k = int(e['id'], 16)
        if k in st.have:
            have += 1
            continue
        gs = [int(g, 16) for g in e['g']]
        gun = next((g for g in gs if g in st.guns), gs[0])
        tg = e.get('tg') or []
        out.append({'id': e['id'], 'label': e['t'], 'gun': '%08x' % gun, 'gunLabel': _gun_name(gun),
                    'name': guns._ITEMS_BY_HASH.get(gun), 'type': e.get('wt'), 'words': e.get('ww', ''), 'kit': e.get('n') or '',
                    'hasGun': gun in st.guns, 'story': 'story' in tg, 'edition': 'edition' in tg, 'gameWritten': 'game' in tg,
                    'ps5Tested': k in weaponunlocks.PS5_CONFIRMED})
    out.sort(key=lambda x: (x['gunLabel'].lower(), x['label'].lower(), x['id']))
    return out, have
