# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Give Lucia one of her story hairstyles, and optionally her story hair colour (Save Garage feature module, the
Wardrobe and gear section's "Story hairstyles (Lucia)" block).

WHERE HER HAIR IS (PlayerAppearance section 9653b39d)
  CodeSaveBlock / $0x9653b39d / PlayerSavedOutfits $0x32fe6867: Lucia's entry ($key joaat 'player_lucia', 0xd058819f)
  holds SavedOutfits $0x05d6ce7c, 31 records, each listing IncludedKits $0xfb5bb20d as
    {"$0x65121749":{"$data":"0x<kit>"},"$0x3eaddcd7":{"$data":"0x<state>"}}      (KitName, StateName)
  Her hair is two of those kits: the hair STYLE, a kit at catalogue slot 68146fbf, and the hair COLOUR, a kit at slot
  c428c925, both at StateName BASE 0x44e21c90. Her base look record 3db5f65a has them, and so do other game records of
  hers (13cbed55, 2750d0b2, a714bf1a in the owner's saves; one to four records in the 35 saves surveyed). The game
  keeps the same two kits in each of them.
  A kit is her hair style when its KitName is a catalogue hair item at slot 68146fbf (the barber's styles, items.py
  kind 'hair'), one of the story styles below, which no shop sells and the catalogue doesn't list, or one of the game's
  hair styles in hairdata.STYLES; her hair colour when it is a catalogue hair item at slot c428c925, the story colour
  b9691420 or one of the game's hair colours in hairdata.COLOURS. The catalogue alone isn't enough (1.48.0 used only
  it): later in the story the game gives her hair the barber doesn't sell, such as 'Hair Ponytail 000 Wavy L08 000'
  a6beb8f3 with 'Brown Light 000' fc48b3fd, so a save past Chapter 1 showed no hair at all, or showed another record's
  hair and changed only that one. With hairdata every one of the 63 game-written saves surveyed (4 Dec 2026, Prologue
  to post-story) shows her hair, a style and a colour in each of her look records. The 11 saved-outfit slots
  (outfitdata.OUTFIT_SLOTS) are never read or written here: a saved outfit doesn't carry hair (PS5-tested, a bundled
  outfit that lists a hair kit leaves her hair as it is), and they belong to the Saved outfits part.

THE STORY STYLES (STYLES; the game's names for the kits aren't known, the models are from the PS5's menu captures)
  a187dec1  Chapter 2 waves      hairlob_fr1_016_wavy_l07 (a wavy lob)     tested on a PS5
  6680f06e  Long braid           (a long French braid)                     tested on a PS5
  15a16cb0  Curly side ponytail  hairponytail_fr1_014_wavy_l08             tested on a PS5 (story colour)
  45cbd48b  Sleek high ponytail  hairponytail_fr1_012_straight_l08         tested on a PS5 (her colour kept)
  f7d5f3de  Mid-length wavy ponytail  hairponytail_fr1_013_wavy_l08    not tested yet (its ready outfit: colour b9691420)
  a1d959d6  Curly low ponytail   player_story000_00_hairponytail_fr1_001_wavy_l08, her own story ponytail model
                                                                          not tested yet
  afbc682d  Messy curly loose bun  hairbun_fr1_006_wavy_l06 ("Prologue hood down")  not tested yet
  1b4a8b04  Braided high bun     hairtopknot_fr1_008_wavy_l06              not tested yet (its ready outfit: colour afa8b4c2)
  c3705dc9  Default ponytail     her default story ponytail, to switch back not tested yet
  The last four were captured from the menu's ready outfits on 4 Dec 2026 and named from GTA VI Explorer's models.
  1.55.0 adds 26 more (not tested yet): the Tourist Trap bob wigs 09ceab10 and 44cb5cfa (Chapter 1, looks 20, 113 and
  130), and the other hair kits her story looks wear that no barber sells (Dutch braids, ponytails, top knots, lobs,
  buns, her story bob and buzz cut), named from the hair model. JASON_STYLES, BEARDS, BROWS and LASHES are the same kind
  of story kits for Jason (his prison buzz cut, faux hawk and mullets, his story stubbles and beards) and for Lucia's
  brows and lashes; barber.py (the Barber) offers them, this module reads them as hair only.
  The model of Chapter 2 waves is GTA VI Explorer's too (its outfit lists link a187dec1 to hairlob_fr1_016_wavy_l07).
  The story colour is b9691420 (dark; the barber's nearest is afa8b4c2 "Brown Dark 001").

WHAT IT CHANGES ({'lucia': {'style': '<hex>', 'colour': 'story' | 'keep'}})
  In every one of Lucia's game records that has a hair-style kit, the 8 hex digits of that kit's KitName become the
  chosen style; with colour 'story', the KitName of each of those records' hair-colour kit becomes b9691420 too. That
  is all: the StateName stays BASE, no kit is added or taken out, no other record, character or section changes, and
  the inventory is left alone (a story style needs no inventory row). An 8-digit token for an 8-digit token, so the
  section keeps its length. A record already holding the chosen kits isn't rewritten, so the same edit again changes
  nothing. Afterwards the section is read back: every byte that differs must lie in a planned KitName token, the
  section must still parse, and each record must now hold the chosen kits, or nothing is written (verify_failed).

THE SAVE SHAPES (1.51.0, presidentsdaughter: "Lucia's hair in this save doesn't look the way Save Garage expects")
  Every save on the development machine was read (86 distinct, backups, saves, research_scratch, save-garage/data, the
  issue #116 save; tools: a scan outside the repository): 83 as above; two players' saves (saves/SARC0005 (1),
  robinguy-fixed) where her look a714bf1a holds the story ponytail a6beb8f3 at StateName 5981c47e (not BASE) with the
  story colour, which 1.50.0 refused as a whole (hair_layout); and one (saves/SARC0002) with a hair colour (1121b4aa
  'Brown Copper 001') and no hairstyle any table here knows, in two looks, beside five kits no other save, game file or
  name search has (a modded or newer hairstyle).
  The Discord reports add: one irregular look blocked the whole picker (1.50.0), and a piercing read as hair. So:
  * a look whose hair kit isn't at BASE (a story look worn a special way) gets the new style with its StateName kept,
    and its colour is left as the game wrote it; read() lists it under 'otherState' (not tested on a PS5 yet);
  * a look that can't be read safely (record_layout: not an object with a key and a list of kits; kit_layout: a hair
    kit that can't be read in the game's form; two_styles: two hairstyles in one look, so which one the game wears isn't
    known) is skipped and left byte for byte as it was; the other looks are changed. read() lists each under 'skipped'
    with its record and reason, and the page shows them under Show details;
  * (1.58.0) a look with one hairstyle and two hair colours (My Mods' Character glitches adds a kit beside the one a
    look has; no game-written save holds two) gets the new style, and its colours are left as they are, whichever
    colour was asked for (which one the game wears isn't known): read() lists it under 'twoColours' with its colour
    kits, and the page shows it under Show details. Until 1.58.0 such a look was skipped (two_colours), so a save with
    every look like that couldn't have its hair changed. The Barber's hair colour (barber.py) leaves one colour;
  * a kit written with other members or another member order is read when its KitName and StateName are each there
    once in the game's form (the 8 digits found, so the same token swap); a kit that isn't hair is never looked at more
    closely, and only hair kits count as hair (a piercing, catalogue kind 'piercing', is never a style or a colour,
    whatever slot it sits at);
  * one to four looks with hair, in any order of kits, as before.
  Left alone as a whole, with the reason named (read()'s 'problemReason' and 'problemRecord', the refusal's detail):
  entry_missing (no Lucia entry), entry_twice (two), records_layout (her looks aren't a list), style_unknown (a colour
  and no known hairstyle: which kit to swap isn't known), or every look with hair skipped (its reason).

ONLY HAIR (1.51.0, after "I changed my hair and ... there's one floating [piercing] on my head")
  The 1.48.0 to 1.50.0 write, run again on 68 game-written saves, replaced only hair kits (lookrepair.py says what was
  found). Now no kit is a style or a colour when _never_hair rules it out (another kind of catalogue item, a catalogue
  hair item at another slot such as Jason's beard colour, a garment the hash search named), whatever table lists it, and
  the read-back refuses any replaced token that isn't a hair kit of the same kind. 'repair' (lookrepair.py) takes out
  piercings left in her hair looks that she isn't wearing, and (1.52.0) stray piercings she doesn't own from her outfits
  (the saved-outfit slots too: that part is lookrepair's, never the hair swap's).

REFUSED (FeatureError, nothing written)
  no_hair (no game record of Lucia's has a hair-style kit, or colour 'story' and none has a colour kit; detail
  style_unknown, or the first skipped look's reason and record), hair_layout (with the reason above as its detail),
  not_offered (a style that isn't one of STYLES, or a character other than Lucia),
  bad_request, verify_failed.

RISK: Chapter 2 waves and Long braid tested on the owner's PS5 (3-4 Dec 2026): with the colour b9691420 they loaded,
stayed through a save and reload, and the barber still worked. Curly side ponytail (with the story colour) and Sleek
high ponytail (colour 'keep': her blonde colour stayed) the same way on 4 Dec 2026 (the two manual test saves):
both loaded, stayed through a save and reload, and the barber still changed her hair. The other five styles are the
same swap and are expected to work, but haven't been loaded on a console yet. A late-story save (hair from hairdata) gets
the same swap on other kits; not yet loaded on a console. Changing hair at a salon later replaces it.
"""
import json
import re

import featurelib as fl
import gamenames
import garmentdata
import hairdata
import items
import outfitdata as D
import player as P

FEATURE = 'storyhair'
LOOKS, K_OUTFITS, K_SAVED, K_KITS = P.LOOKS, P.K_OUTFITS, P.K_SAVED, P.K_KITS
BASE = P.KIT_BASE                                            # StateName BASE: the state every hair kit has
STYLE_SLOT, COLOUR_SLOT = 0x68146fbf, 0xc428c925             # the catalogue slots of a hair style and a hair colour
BASE_RECORD = 0x3db5f65a                                     # her base look: the record whose hair is "current"
OUTFIT_SLOTS = frozenset(int(x, 16) for x in D.OUTFIT_SLOTS)  # saved outfits: never read or written here
WHO = ('lucia',)                                             # whose story hair this offers (Lucia only for now)
# (id, name, the model the menu captures show, tested on a PS5): the order the page lists them in
STYLES = (('a187dec1', 'Chapter 2 waves', 'hairlob_fr1_016_wavy_l07', True),
          ('6680f06e', 'Long braid', 'long French braid', True),
          ('15a16cb0', 'Curly side ponytail', 'hairponytail_fr1_014_wavy_l08', True),
          ('45cbd48b', 'Sleek high ponytail', 'hairponytail_fr1_012_straight_l08', True),
          ('f7d5f3de', 'Mid-length wavy ponytail', 'hairponytail_fr1_013_wavy_l08', False),
          ('a1d959d6', 'Curly low ponytail', 'player_story000_00_hairponytail_fr1_001_wavy_l08', False),
          ('afbc682d', 'Messy curly loose bun', 'hairbun_fr1_006_wavy_l06', False),
          ('1b4a8b04', 'Braided high bun', 'hairtopknot_fr1_008_wavy_l06', False),
          ('c3705dc9', 'Default ponytail', 'her default story ponytail', False),
          # 1.55.0 (dev_scratch/findings/wearables.md items 5 and 7): the Tourist Trap bob wigs and the other hair kits
          # her own story looks wear (clothing_story_outfit_parts.tsv, the web3d manifest's looks), none sold by a barber
          ('09ceab10', 'Disguise bob wig 1', 'wigsbob_fr1_000_straight_l05 (Tourist Trap)', False),
          ('44cb5cfa', 'Disguise bob wig 2', 'wigsbob_fr1_001_straight_l05 (Tourist Trap)', False),
          ('050c999f', 'Story bob', 'player_story000_00_hairbob_fr1_000_straight_l06', False),
          ('a5b42fb1', 'Straight bob', 'hairbob_fr1_002_straight_l05', False),
          ('4d8422af', 'Buzz cut', 'player_story000_00_hairbuzzcut_fr1_000_straight_l01', False),
          ('02b84ee7', 'Wavy story ponytail', 'player_story000_00_hairponytail_fr1_002_wavy_l08', False),
          ('ffcbd49f', 'Wavy story ponytail, pulled back', 'player_story000_00_hairponytail_fr1_002_wavy_l08 (p)', False),
          ('c7b76657', 'Default ponytail, loose', 'player_story000_00_hairponytail_fr1_000_wavy_l08', False),
          ('8833040c', 'Long straight ponytail', 'hairponytail_fr1_033_straight_l08', False),
          ('9ee358b2', 'Long wavy ponytail', 'hairponytail_fr1_041_wavy_l08', False),
          ('9bd7726a', 'Wavy top knot', 'hairtopknot_fr1_000_wavy_l08 (Dealer\'s Choice)', False),
          ('df8014a3', 'Wavy top knot, tight', 'hairtopknot_fr1_000_wavy_l08', False),
          ('979f39ea', 'Straight top knot', 'hairtopknot_fr1_005_straight_l07', False),
          ('291da2db', 'Sleek low bun', 'hairbun_fr1_015_straight_l08', False),
          ('c1795585', 'Sleek bun', 'hairbun_fr1_016_straight_l08 (VCIA Takedown)', False),
          ('6e3c12fe', 'Wavy half bun', 'hairhalfbun_fr1_004_wavy_l05', False),
          ('c9a9a5c6', 'Long Dutch braids', 'hairdutchbraid_fr1_000_wavy_l09', False),
          ('07bac6e5', 'Dutch braid', 'hairdutchbraid_fr1_001_wavy_l08 (Bird in the Hand)', False),
          ('b28999cf', 'Braided Dutch braids', 'hairdutchbraid_fr1_002_braided_l08', False),
          ('c1b05a8b', 'Short Dutch braids', 'hairdutchbraid_fr1_003_wavy_l06', False),
          ('d3f83be7', 'Mid-length Dutch braids', 'hairdutchbraid_fr1_004_wavy_l07', False),
          ('334ba74a', 'Wavy Dutch braids', 'hairdutchbraid_fr1_005_wavy_l08', False),
          ('79c71a69', 'Braided cornrows', 'haircornrows_fr1_004_braided_l07 (Cooties)', False),
          ('1fb2996c', 'Long wavy lob', 'hairlob_fr1_035_wavy_l08', False),
          ('b8ac9d96', 'Straight lob', 'hairlob_fr1_020_straight_l07', False),
          ('50c92797', 'Wavy shoulder lob', 'cs_lori_heder_hairlob_fr1_000_wavy_l07', False))
STYLE_IDS = {int(i, 16) for i, _, _, _ in STYLES}
# 1.55.0, read and written by barber.py (the Barber part of Wardrobe and gear), kits only as for her story styles above:
# Jason's story hairstyles and beards, and Lucia's story brows and lashes, from their own story looks
# (dev_scratch/findings/wearables.md items 6 and 7). (id, name, model, tested on a PS5)
JASON_STYLES = (('8e45b3e6', 'Prison buzz cut', 'player_story000_01_hairbuzzcut_mr1_000_straight_l01', False),
                ('f9b3548c', 'Faux hawk', 'player_story000_01_hairfohawk_mr1_001_wavy_l03', False),
                ('d03f4354', 'Story mullet', 'player_story000_01_hairmullet_mr1_000_wavy_l05', False),
                ('84bd05a4', 'Wavy mullet', 'hairmullet_mr1_013_wavy_l05', False),
                ('ee6f675b', 'Short straight bob', 'hairbob_mr1_022_straight_l03', False))
BEARDS = (('8580b9d6', 'Prologue stubble', 'player_story000_01_beardstubble_mr1_000_straight_l02', False),
          ('1f9f4954', 'Short stubble', 'beardstubble_mr1_003_straight_l01', False),
          ('6bfbdc1a', 'Story stubble', 'cs_jason_beardstubble_mr1_000_straight_l02', False),
          ('aa650a4e', 'Grown-out story stubble', 'cs_jason_beardstubble_mr1_000_straight_l04', False),
          ('f96ef537', 'Medium stubble', 'beardstubble_mr1_005_straight_l03', False),
          ('61eede34', 'Heavy stubble', 'beardstubble_mr1_006_straight_l04', False),
          ('a5d7a767', 'Goatee', 'beardgoatee_mr1_003_straight_l05', False),
          ('dd236196', 'Full beard', 'beardfull_mr1_008_straight_l05', False))
BROWS = (('2e50b2e8', 'Her own brows', 'player_story000_00_browsangle_fr1_000_medium', False),
         ('ed030e9a', 'Angled brows', 'browsangle_fr1_000_medium', False),
         ('20eaffa6', 'Rounded long brows', 'browsround_fr1_002_long', False))
LASHES = (('5305781b', 'Her own lashes', 'player_story000_00_lashesnatural_fr1_000', False),
          ('dc8c5595', 'Natural lashes', 'lashesnatural_fr1_000', False),
          ('da4d2c04', 'Cat-eye lashes', 'lashescat_fr1_000', False),
          ('6fc9c623', 'Open lashes', 'lashesopen_fr1_002', False))
# 1.57.0 (Discord, thread 1580334021597069403: "is there a hash code for the long straight NPC hair to use on Lucia?"):
# long straight hair that other characters on Lucia's body (fr1) wear, read and written by barber.py as kits only,
# exactly as her story styles (the Barber's "Other characters" styles, experimental). The kit ids are the ones the
# game's ped data gives each character's hair (gamefiles/work/npc152/<character>/parts.json, kind 'hair', slot 'hair'):
# the same kind of kit as her story styles, several of which other characters wear too (b8ac9d96 is Briana's hair and
# her own Straight lob; f7d5f3de and 8833040c are Mandy's). Each is a hair model for Lucia's body (fr1), straight,
# length L08 or L09 (the longest), worn loose; none is sold by a barber, in her story looks, or seen in a player's save.
# The parting is the drawable's word after the fringe, as the barber's own styles show it: sm a centre part (Straight
# Classic, Long High-Volume Center Part), sl or sr a side part, sb swept back (Short Slick Back), sf with bangs (High
# Top Knot & Bangs). Left out: hairlob_fr1_044_straight_l08 (Cellerica Jenna's 5facfc93), the model of the barber's
# Straight Middle Part Clipped 59a05b59, which Lucia can buy; and the shorter ones (L07 and below).
# (id, name, model: the drawable without its _full, who wears it in the game)
NPC_STYLES = (('d0ca3df5', 'Very long straight, centre part', 'hairlob_fr1_040_straight_l09_non_sm_n',
               ('Camila Fuentes', 'Gator Trainer')),
              ('9e2dd625', 'Very long straight, centre part, second style', 'hairlob_fr1_041_straight_l09_non_sm_n', ('Gator Trainer',)),
              ('f8a00219', 'Very long straight, swept back', 'hairlob_fr1_023_straight_l09_non_sb_m', ('Blair',)),
              ('9b3c1601', 'Very long straight, like Jojo’s', 'cs_jojo_hairbob_fr1_000_straight_l09_non_sm_m', ('Jojo',)),
              ('274607d2', 'Long straight, side part', 'hairlob_fr1_013_straight_l08_non_sl_n', ('Andrea',)),
              ('1e21faa6', 'Long straight with bangs, like Vicki’s', 'cs_vicki_hairlob_fr1_000_straight_l08_non_sf_n', ('Vicki',)))
NPC_STYLE_IDS = {int(i, 16) for i, _, _, _ in NPC_STYLES}
STORY_STYLE_IDS = STYLE_IDS | {int(i, 16) for i, _, _, _ in JASON_STYLES} | NPC_STYLE_IDS
STORY_COLOUR = 0xb9691420
BARBER_COLOUR = 0xafa8b4c2                                   # "Brown Dark 001", the barber's nearest to the story colour
COLOUR_NAMES = {STORY_COLOUR: 'Story dark', BARBER_COLOUR: 'Brown Dark 001'}
COLOURS = ('story', 'keep')
KIT = re.compile(rb'\{"\$0x65121749":\{"\$data":"0x([0-9a-f]{8})"\},"\$0x3eaddcd7":\{"\$data":"0x([0-9a-f]{8})"\}\}')
TOKEN_AT = len(b'{"$0x65121749":{"$data":"0x')               # where a kit's 8 KitName digits start in its text


def _catalogue_slot(h):
    """The catalogue slot of a hair item (items.py kind 'hair'), else None."""
    e = items.ITEMS.get(h)
    return int(e['s'], 16) if e and e['k'] == 'hair' else None


def _never_hair(h, slot):
    """1.51.0: a kit that is never hair, whatever table lists it: an item-catalogue item of another kind (a piercing, a
    garment, make-up) or a catalogue hair item at another slot (Jason's facial hair), or a garment whose internal name
    the hash search found (garmentdata.FOUND: piercings, garments). So the write only ever touches the hair style
    (68146fbf) and hair colour (c428c925) kits."""
    e = items.ITEMS.get(h)
    if e:
        return e['k'] != 'hair' or int(e['s'], 16) != slot
    return '%08x' % h in garmentdata.FOUND


def is_style(h):
    """Whether a KitName is a hair style: a catalogue hair item at the style slot, one of the story styles (1.57.0: and
    the other characters' hair, NPC_STYLES), or one of the game's hair styles (hairdata.STYLES); never a kit _never_hair
    rules out."""
    return (h in STORY_STYLE_IDS or h in hairdata.STYLES or _catalogue_slot(h) == STYLE_SLOT) and not _never_hair(h, STYLE_SLOT)


def is_colour(h):
    """Whether a KitName is a hair colour: a catalogue hair item at the colour slot, the story colour, or one of the
    game's hair colours (hairdata.COLOURS)."""
    return (h == STORY_COLOUR or h in hairdata.COLOURS or _catalogue_slot(h) == COLOUR_SLOT) and not _never_hair(h, COLOUR_SLOT)


def name(h):
    """A hair kit's readable name: a story style's own, the game's own name from its item database (gamenames.py, 1.52.0:
    the barber's "Intense Dark Brown", "Long Straight Ponytail"), the story or barber colour's, else hairdata.NAMES
    (the hair model's name, made readable), else None. Display only: nothing that finds or writes a kit reads it."""
    hair = '%08x' % h in hairdata.NAMES or _catalogue_slot(h) is not None or h in COLOUR_NAMES
    return (next((n for i, n, _, _ in STYLES + JASON_STYLES + BEARDS + BROWS + LASHES + NPC_STYLES if int(i, 16) == h), None)
            or (gamenames.text(h) if hair else None)
            or COLOUR_NAMES.get(h) or hairdata.NAMES.get('%08x' % h))


def _named(hs):
    """'name; name' for a log line: each kit's name, or its 8 hex digits when it has none."""
    return '; '.join(sorted({name(h) or '%08x' % h for h in hs}))


# ---------------------------------------------------------------- finding the kits
REASONS = ('entry_missing', 'entry_twice', 'records_layout', 'record_layout', 'kit_layout', 'two_styles', 'two_colours')
KIT_NAME = re.compile(rb'"\$0x65121749":\{"\$data":"0x([0-9a-f]{8})"\}')
KIT_STATE = re.compile(rb'"\$0x3eaddcd7":\{"\$data":"0x([0-9a-f]{8})"\}')


def _layout(reason=None):
    """hair_layout, with what is different as its detail (one of REASONS): the page says it in words."""
    return fl.FeatureError('hair_layout', reason)


def _kit(t, ka, kz):
    """(KitName, StateName, start of the KitName's 8 digits in t) of one kit, or None when it isn't a hair kit. The
    game's layout ({KitName, StateName}, KIT) first; else (1.51.0) a kit object with other members or another member
    order, as long as its KitName and StateName are each written once the way the game writes them, so the 8 digits
    can be found; a kit that can't be read that way is kit_layout only when it is a hair kit (one that isn't a hair kit
    is never touched)."""
    k = KIT.fullmatch(t[ka:kz])
    if k:
        return int(k.group(1), 16), int(k.group(2), 16), ka + TOKEN_AT
    try:
        o = json.loads(t[ka:kz])
        name_ = int(o[P.K_KIT]['$data'], 16)
    except (ValueError, KeyError, TypeError, IndexError):
        o, name_ = None, None
    if name_ is not None and not (is_style(name_) or is_colour(name_)):
        return None                                        # not hair: left alone, whatever its shape
    names, states = list(KIT_NAME.finditer(t, ka, kz)), list(KIT_STATE.finditer(t, ka, kz))
    if o is None or len(names) != 1 or len(states) != 1 or int(names[0].group(1), 16) != name_:
        raise _layout('kit_layout')
    return name_, int(states[0].group(1), 16), names[0].start(1)


def _hair(t, who, notes=None):
    """[(record slot, style kit, colour kit)] of one character's game records that hold a hair-style or hair-colour kit,
    in the save's order; a kit is (KitName, start of its 8 digits in t) or None. In a look whose hair kit is in a state
    other than BASE (a look the game gives for a part of the story, such as a mission ponytail, 1.51.0) only the style is
    listed (its colour is None: kept), and notes['other'] (when notes is given) gets (slot, KitName, StateName). A look
    that can't be read safely is skipped, with notes['skipped'] += (slot or None, reason). hair_layout (with a REASONS
    detail) only when her entry itself can't be found or read (see the docstring)."""
    try:
        s, _ = fl.walk(t, fl.CODE, fl.key(LOOKS), K_OUTFITS)
        entries = fl.elements(t, s)
    except (fl.FeatureError, ValueError, IndexError, KeyError, TypeError) as e:
        raise _layout('entry_missing') from e
    mine = []
    for a, _ in entries:
        if t[a] != ord('{'):
            continue
        m = {k: (vs, ve) for k, vs, ve in fl.members(t, a)}
        if '$key' in m and t[slice(*m['$key'])] == b'"0x%08x"' % P.OUTFIT_KEY[who]:
            mine.append(m)
    if not mine:
        raise _layout('entry_missing')
    if len(mine) > 1:
        raise _layout('entry_twice')
    if K_SAVED not in mine[0] or t[mine[0][K_SAVED][0]] != ord('['):
        raise _layout('records_layout')
    out = []
    for ra, _ in fl.elements(t, mine[0][K_SAVED][0]):
        twoc = []
        try:
            rec = _record(t, ra, twoc)
        except fl.FeatureError as e:                       # one irregular look: skipped, the others still changed
            if notes is not None:
                notes.setdefault('skipped', []).append((e.slot, e.detail))
            continue
        if rec is None:
            continue
        slot, style, colour, other = rec
        if other and notes is not None:
            notes.setdefault('other', []).append((slot,) + other)
        if twoc and style and notes is not None:
            notes.setdefault('twoColours', []).append((slot, twoc))
        if style or colour:
            out.append((slot, style, None if other else colour))
    return out


def _record(t, ra, twoc=None):
    """One look of hers -> (slot, style kit, colour kit, (KitName, StateName) of a hair kit not at BASE or None), None
    for a saved outfit; a look this module can't read safely raises hair_layout with its reason and the slot as
    e.slot (None when the look has no readable key). twoc (1.58.0): a list; when given, a look with two hair colours
    isn't refused: its colour is None (left as it is) and twoc gets its colour kits."""
    def bad(reason, slot=None):
        e = _layout(reason)
        e.slot = slot
        return e
    if t[ra] != ord('{'):
        raise bad('record_layout')
    rm = {k: (vs, ve) for k, vs, ve in fl.members(t, ra)}
    key = re.fullmatch(rb'"0x([0-9a-f]{8})"', t[slice(*rm.get('$key', (0, 0)))])
    if not key:
        raise bad('record_layout')
    slot = int(key.group(1), 16)
    if slot in OUTFIT_SLOTS:
        return None                                        # a saved outfit: not hers to change here
    if K_KITS not in rm or t[rm[K_KITS][0]] != ord('['):
        raise bad('record_layout', slot)
    style = colour = other = None
    colours = []
    for ka, kz in fl.elements(t, rm[K_KITS][0]):
        try:
            k = _kit(t, ka, kz)
        except fl.FeatureError:
            raise bad('kit_layout', slot) from None
        if k is None:
            continue
        h, state, at = k
        kind = 'style' if is_style(h) else 'colour' if is_colour(h) else None
        if kind is None:
            continue
        if kind == 'colour':
            colours.append(h)
        if (style if kind == 'style' else colour) is not None and not (kind == 'colour' and twoc is not None):
            raise bad('two_styles' if kind == 'style' else 'two_colours', slot)
        if state != BASE and other is None:
            other = (h, state)
        if kind == 'style':
            style = (h, at)
        elif colour is None:
            colour = (h, at)
    if len(colours) > 1:                                   # two colours: which one the game wears isn't known
        twoc[:] = colours
        colour = None
    return slot, style, colour, other


def _current(recs, i):
    """The kit (style i=1, colour i=2) her base look record holds, else the first record's that has one, else None."""
    for slot, *kits in sorted(recs, key=lambda r: r[0] != BASE_RECORD):
        if kits[i - 1]:
            return kits[i - 1][0]
    return None


# ---------------------------------------------------------------- read
def read(b):
    """What the page shows: per character its current hair style and colour (hex, with a name when known: styleName,
    colourName), how many of its records hold hair and the distinct kits among them ('names': hex -> name for those
    that have one), or the refusal ('problem') that would stop an edit; and the story styles on offer."""
    t = fl.Save(b).text(LOOKS)
    chars = []
    for who in WHO:
        c = {'key': who, 'name': P.NAME[who], 'style': None, 'colour': None, 'records': 0, 'styles': [], 'colours': [],
             'problem': None, 'problemReason': None, 'problemRecord': None, 'otherState': [], 'skipped': [], 'twoColours': []}
        notes = {}
        try:
            recs = _hair(t, who, notes)
        except fl.FeatureError as e:
            c['problem'] = str(e)
            c['problemReason'] = getattr(e, 'detail', None)
            chars.append(c)
            continue
        other, skipped = notes.get('other', []), notes.get('skipped', [])
        styles = [r[1][0] for r in recs if r[1]]
        colours = [r[2][0] for r in recs if r[2]]
        st, co = _current(recs, 1), _current(recs, 2)
        c.update(style='%08x' % st if st is not None else None, colour='%08x' % co if co is not None else None,
                 styleName=name(st) if st is not None else None, colourName=name(co) if co is not None else None,
                 records=len(styles), styles=sorted({'%08x' % h for h in styles}), colours=sorted({'%08x' % h for h in colours}),
                 names={'%08x' % h: name(h) for h in set(styles) | set(colours) | {x[1] for x in other} if name(h)},
                 problem=None if styles else 'no_hair',
                 otherState=[{'record': '%08x' % sl, 'kit': '%08x' % h, 'state': '%08x' % stt} for sl, h, stt in other],
                 skipped=[{'record': '%08x' % sl if sl is not None else None, 'reason': why} for sl, why in skipped],
                 twoColours=[{'record': '%08x' % sl, 'kits': ['%08x' % h for h in hs]} for sl, hs in notes.get('twoColours', [])])
        if not styles:                     # what is different, for the page: looks skipped, or a colour and no style
            c['problemReason'] = skipped[0][1] if skipped else 'style_unknown' if colours else None
            c['problemRecord'] = '%08x' % skipped[0][0] if skipped and skipped[0][0] is not None else None
        chars.append(c)
    import lookrepair                                    # what "Fix Lucia's look after a story hairstyle" would change
    try:
        repair = lookrepair.read(b)
    except (fl.FeatureError, ValueError, KeyError, TypeError, IndexError):
        repair = {'problem': 'look_layout', 'detail': None, 'lucia': []}
    return {'characters': chars, 'repair': repair, 'storyColour': '%08x' % STORY_COLOUR, 'barberColour': '%08x' % BARBER_COLOUR,
            'styles': [{'id': i, 'name': n, 'model': m, 'tested': tested} for i, n, m, tested in STYLES]}


# ---------------------------------------------------------------- apply
def _norm(edit):
    """{who: (style int, colour 'story'|'keep')} from the request, or bad_request / not_offered."""
    if not isinstance(edit, dict):
        raise fl.FeatureError('bad_request')
    out = {}
    for who, v in edit.items():
        if who not in WHO:
            raise fl.FeatureError('not_offered', 'Story hairstyles are for Lucia only, not %s' % who)
        if not isinstance(v, dict) or not isinstance(v.get('style'), str):
            raise fl.FeatureError('bad_request')
        colour = v.get('colour', 'keep')
        if colour not in COLOURS:
            raise fl.FeatureError('bad_request')
        g = re.fullmatch(r'(?:0x)?([0-9a-fA-F]{8})', v['style'])
        if not g or int(g.group(1), 16) not in STYLE_IDS:
            raise fl.FeatureError('not_offered', 'Story hairstyle %s is not one this version offers' % v['style'])
        out[who] = (int(g.group(1), 16), colour)
    return out


def _plan(t, who, style, colour):
    """[(start of a KitName's digits, old kit, new kit)] for one character, only the tokens that change; no_hair when
    there is nothing to put the style (or the story colour) on."""
    notes = {}
    recs = _hair(t, who, notes)
    if not any(r[1] for r in recs):
        sk = notes.get('skipped')
        raise fl.FeatureError('no_hair', ('%s (record %s)' % (sk[0][1], '%08x' % sk[0][0] if sk[0][0] is not None else '?')) if sk
                              else 'style_unknown' if any(r[2] for r in recs) else None)
    if colour == 'story' and not any(r[2] for r in recs if r[1]) and not notes.get('other') and not notes.get('twoColours'):
        raise fl.FeatureError('no_hair')                  # (a look in another state keeps its colour: no colour line then)
    out = []
    for _slot, st, co in recs:
        if not st:
            continue                                       # a record with a colour kit only: no style to change
        if st[0] != style:
            out.append((st[1], st[0], style))
        if colour == 'story' and co and co[0] != STORY_COLOUR:
            out.append((co[1], co[0], STORY_COLOUR))
    return out


def _verify(t0, t, plan, who, style, colour):
    """The section read back: the same length, every differing byte inside a planned token, valid JSON, and every
    record that had a style kit now holding the chosen style (and colour). verify_failed otherwise."""
    if len(t) != len(t0):
        raise fl.FeatureError('verify_failed')
    for _, old, new in plan:                             # only a hair kit is ever replaced, and only by a hair kit of its kind
        if not ((is_style(old) and is_style(new)) or (is_colour(old) and is_colour(new))):
            raise fl.FeatureError('verify_failed')
    at = 0
    for p in sorted(p for p, _, _ in plan) + [len(t)]:   # the text between the planned tokens, byte for byte as it was
        if t0[at:p] != t[at:p]:
            raise fl.FeatureError('verify_failed')
        at = p + 8
    try:
        json.loads(t)
        recs = _hair(t, who)
    except (ValueError, fl.FeatureError) as e:
        raise fl.FeatureError('verify_failed') from e
    for _slot, st, co in recs:
        if st and st[0] != style:
            raise fl.FeatureError('verify_failed')
        if st and co and colour == 'story' and co[0] != STORY_COLOUR:
            raise fl.FeatureError('verify_failed')


def preview(b, edit):
    """What apply would change, nothing written: {who: {'records': n, 'changes': [(old hex, new hex)]}}."""
    t = fl.Save(b).text(LOOKS)
    return {who: {'records': sum(1 for r in _hair(t, who) if r[1]),
                  'changes': [('%08x' % o, '%08x' % n) for _, o, n in _plan(t, who, style, colour)]}
            for who, (style, colour) in _norm(edit).items()}


def apply(b, edit):
    """{'lucia': {'style': '<hex>', 'colour': 'story' | 'keep', 'repair': bool}} -> (bytes, log). 'repair' (1.51.0,
    lookrepair.py, tested on a PS5 by presidentsdaughter on a manual save) runs first: "Fix Lucia's look after a story hairstyle"; a request may hold it alone,
    without a style. Then the style: only the planned KitName tokens change (see the docstring); nothing is written
    unless every check passes. The same edit again returns the bytes unchanged."""
    if not isinstance(edit, dict):
        raise fl.FeatureError('bad_request')
    styles, log = {}, []
    for who, v in edit.items():
        if who not in WHO:
            raise fl.FeatureError('not_offered', 'Story hairstyles are for Lucia only, not %s' % who)
        if not isinstance(v, dict) or not isinstance(v.get('repair', False), bool):
            raise fl.FeatureError('bad_request')
        if v.get('repair'):
            import lookrepair
            b, rlog = lookrepair.apply(b, who)
            log += rlog
        rest = {k: x for k, x in v.items() if k != 'repair'}
        if rest or not v.get('repair'):
            styles[who] = rest
    if not styles:
        return b, log
    out, slog = _apply_style(b, styles)
    return out, log + slog


def _apply_style(b, edit):
    plans = _norm(edit)
    s = fl.Save(b)
    t0 = s.text(LOOKS)
    t = bytearray(t0)
    log = []
    for who, (style, colour) in plans.items():
        before = bytes(t)
        plan = _plan(before, who, style, colour)
        for pos, old, new in plan:
            if t[pos:pos + 8] != b'%08x' % old:
                raise fl.FeatureError('verify_failed')
            t[pos:pos + 8] = b'%08x' % new
        _verify(before, bytes(t), plan, who, style, colour)
        to = name(style)
        notes = {}
        recs = sum(1 for r in _hair(bytes(t), who, notes) if r[1])
        olds = {o for _, o, n in plan if n == style}
        if olds:
            log.append({'what': FEATURE, 'feature': FEATURE, 'character': who,
                        'label': 'Story hairstyle (%s)' % P.NAME[who], 'from': _named(olds), 'to': to, 'records': recs,
                        'otherState': ['%08x' % x[0] for x in notes.get('other', [])],       # style swapped, its state kept
                        'skipped': ['%s %s' % ('%08x' % sl if sl is not None else '?', why) for sl, why in notes.get('skipped', [])],
                        'twoColours': ['%08x' % sl for sl, _ in notes.get('twoColours', [])]})   # style swapped, colours kept
        cols = {o for _, o, n in plan if n == STORY_COLOUR}
        if cols:
            log.append({'what': FEATURE, 'feature': FEATURE, 'character': who,
                        'label': 'Story hair colour (%s)' % P.NAME[who], 'from': _named(cols), 'to': COLOUR_NAMES[STORY_COLOUR],
                        'records': recs})
    if bytes(t) == t0:
        return b, log
    s.set_text(LOOKS, bytes(t))
    out = s.build()
    # the rest of the file as it was: every other section byte for byte
    s2, s0 = fl.Save(out), fl.Save(b)
    if len(s2.secs) != len(s0.secs) or any(x != y for i, (x, y) in enumerate(zip(s0.secs, s2.secs)) if i != s0.index(LOOKS)) \
            or s2.text(LOOKS) != bytes(t):
        raise fl.FeatureError('verify_failed')
    return out, log
