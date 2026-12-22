# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Robbery lines of the 100% checklist: BANK JOBS / PAYDAY LOAN JOBS / SMASH 'N' GRABS / STICK UPS FULLY COMPLETED,
VAULTS HIT, and the Robberies page's CONVENIENCE STORES / LIQUOR STORES: LOCATIONS FULLY HIT (Save Garage feature
module). Fast food joints are read, not written (see LIMITS).

WHERE THE GAME KEEPS A LOCATION'S ROBBERY STATE (worked out from 20 saves; see research_notes/checklist-robberies.md)
  Per location: Discovery section 940e954d, list FlagState [{Name: location hash, StateFlags: int}]. Name is the same
  hash as the location's stats qualifier (robbed.<location>). For robbery locations the game uses these bits:
      0x80000  location hit (the first time anything there is robbed; set even without a hold-up)
      0x00080  location fully hit (everything robbable there taken)
      0x00200  cash registers taken      0x00400  safe taken      0x00800  vault taken
  Per type (stats 0635cbd9, owner story000, base 85209c63 = 'LOCATIONS FULLY HIT'):
      85209c63.<type qualifier>  = number of locations of the type whose flags have 0x80       (20 / 20 saves, 10 types)
      robbedtillsunique.<type>   = number with 0x200, robbedsafesunique.<type> = number with 0x400,
      robbedvaultsunique.<type>  = number with 0x800                                            (20 / 20 saves)
      85209c63 (no qualifier)    = number of locations with 0x80000, plus (from A1 on) 2 shops robbed in the story's
                                   stick-up montage that have no robbery bits (Hank's Waffles, Hamlet Thrift)  (20 / 20)
  The checklist counters (85209c63, owner story000):
      bankrobbery        = fleecabanklocations + lombankbankrobberylocations + shorefrontbankrobberylocations
                           + otherbankrobberylocations                      BANK JOBS FULLY COMPLETED  x / 22
      paydayloanrobbery  = paydayloanrobberylocations                       PAYDAY LOAN JOBS ...       x / 7
      smashngrabsrobbery = jewelrystorerobberylocations + pawnstorerobberylocations
                                                                            SMASH 'N' GRABS ...        x / 34
      holdupsrobbery     = stick ups: convenience, liquor, fast food count  STICK UPS ...              x / 50
      robbedvaultsunique (no qualifier) = sum of robbedvaultsunique.<type>  VAULTS HIT                 x / 8
      conveniencestorerobberylocations                  Robberies page, CONVENIENCE STORES: LOCATIONS FULLY HIT x / 72
      liquorstorerobberylocations                       Robberies page, liquor stores fully hit                 x / 14
      fastfoodjointrobberylocations                     Robberies page, fast food joints (read only here)       x / 23
  (The totals 14 and 23 and the fact that the page reads these counters come from a German PS5 screen: 'Spirituosen-
  laeden 13 von 14' with all 14 liquor stores flagged 0x80 but the counter at 13, 'Fastfood-Laeden 1 von 23'. The
  English wording of these two lines is not known; the labels below follow the convenience line.)
  The first three sums hold in all 20 saves. Each line's cached percentage totalprogressmade.<line> is
  float32(min(n, total) / total) * 100 (checklist.py), and the overall figure is their weighted sum.

WHAT IT CHANGES (apply)
  For every chosen location (the default: all locations of the types behind the chosen lines):
    * Discovery FlagState: StateFlags |= 0x80080 (hit + fully hit), and | 0x800 for a chosen vault. A location with
      no FlagState entry gets one appended: {"Name": "0x<hash>", "StateFlags": 0x80080} (the exact value the game
      wrote for Jim's Mini Mart, a fully hit store with no register or safe bit). Existing bits are kept.
    * Banks and payday loan stores get 0x80680 instead (hit, fully hit, registers 0x200 and safe 0x400): every one the
      game fully hit itself has both bits (see TILLS AND SAFES). A bank or store marked fully hit without them, as
      1.45.0 and earlier wrote it (0x80080, or 0x80880 with its vault), gets them when its line is chosen again.
  Stats, by what changed (counters move by the number of locations newly flagged, so values edited earlier are kept):
    * 85209c63 (no qualifier) += locations newly given 0x80000;
    * 85209c63.<type> and its line counter (bankrobbery / paydayloanrobbery / smashngrabsrobbery / holdupsrobbery)
      += locations of that type newly given 0x80;
    * robbedvaultsunique.<bank type>, robbedvaultsunique, robbedvaults.<bank type>, robbedvaults += vaults newly
      given 0x800 (a vault hit is also a vault robbery: robbedvaults never falls below robbedvaultsunique in the saves);
    * robbedtillsunique.<type> / robbedsafesunique.<type> and their totals += locations newly given 0x200 / 0x400;
      robbedtills / robbedsafes (repeats included) are raised only where they would fall below the unique count;
    * totalprogressmade.bankrobbery / paydayloanrobbery / smashngrabsrobbery / holdupsrobbery / bankvaultrobbed =
      pct32(counter, total), then the overall figure through checklist.refresh_overall.
  Not changed: robbed.<location> and robbed.<type> (TOTAL ROBBERIES / ROBBERIES COMMITTED count hold-ups, and the
  game itself fully hit Globe Oil Food Center - Hamlet without one), cash (CASH STOLEN, TOTAL ROBBERY TAKE, the bank
  balance), the register/safe bits of other types, the Robbery section 3a4cbf5d (History, LocationRecords,
  KeyCodes), wanted level, heat and cooldowns, ScriptFlow, ScriptHeist, contacts and every other section.

EVIDENCE (game-written before -> after; the rules above hold in A0..A6c_as, B7as_a..B7b and the five edited saves)
  * A0 -> A1: Leonida Truck Stop FlagState - -> 0x80680, Jim's Mini Mart - -> 0x80080, Globe Oil Food Center - Hamlet
    - -> 0x80280 (robbed stays 0): CONVENIENCE STORES fully hit 2 -> 5. Fleeca - Ocean Beach (small) - -> 0x80680:
    fleeca 0 -> 1, BANK JOBS 0 -> 1; the other three banks got 0x80200 / 0x80200 / 0x80600 and no count. Donovan Banks
    & Co. - -> 0x80480 and Legendary Custom Jewelry - -> 0x80680 (Richardson - -> 0x80400 does not count): jewelry
    0 -> 2, SMASH 'N' GRABS 0 -> 2. 16 locations newly 0x80000 + the 2 montage shops: 85209c63 5 -> 23.
  * A1 -> A2: Peacock - -> 0x80680 (SMASH 2 -> 3), Quick Buck - Hamlet - -> 0x80680 (PAYDAY 0 -> 1); 23 -> 25.
  * A3 -> A4: two Payday Loans Stores - -> 0x80680 (PAYDAY 1 -> 3); 247 - Emerald Springs 0x80200 -> 0x80600 is a
    safe, not a full hit (convenience stays 5, robbedsafesunique.convenience 1 -> 2); 25 -> 27.
  * A4 -> A5: Lombank - Ocean Beach - -> 0x80e80: lombank 0 -> 1, BANK JOBS 1 -> 2, robbedvaultsunique(.lombank)
    0 -> 1 (VAULTS HIT 0 -> 1), robbedvaults(.lombank) +1; Fleeca - Downtown - -> 0x80400 and ICEGEM - -> 0x80000 are
    partial hits (no fully-hit count); 27 -> 30.
  * A5as -> A6as: ShoreFront - Rockridge - -> 0x80680 (BANK JOBS 2 -> 3), Fast Cash - -> 0x80480 (pawn 0 -> 1,
    SMASH 3 -> 4), Payday Loans Store - Little Cuba - -> 0x80680 (PAYDAY 3 -> 4); 30 -> 33.
  * Totals: the location table below has exactly 22 banks (the 22 'Large/Small bank ... dye pack jammer' locations)
    and 7 payday loan stores, matching the checklist; jewelry 20 + pawn 15 = 35 for SMASH 'N' GRABS x / 34 (which one
    the game leaves out is unknown); convenience 70 by description + Sugar Shack (robbery-only, type 'inferred') = 71
    of the Robberies page's 72 (the 72nd is not known; until 1.45.0 Dutch Courage filled it, see liquor stores).
  * Liquor stores: 14. The Discovery category 'liquor' (f2d189b2) has 14 places; the table had 13 and listed Dutch
    Courage (0xcbcf59dd) as an inferred convenience store. meowdb.com/gta6/stick-ups lists Dutch Courage under
    'Liquor store', and a save edited with 1.44.1 (all 13 table liquor stores and Dutch Courage flagged 0x80080, Dutch
    Courage counted on the convenience counter) showed 'liquor stores 13 / 14' in game. So Dutch Courage is the 14th.
    Saves marked by 1.45.0 or earlier have that one count on the convenience stores: apply() moves it back when
    Dutch Courage is among the locations chosen (the liquor stores line, stickups 'convenience_liquor', its id).
    Checked on the owner's saves: a save an earlier Save Garage marked has Dutch Courage 0x80080, the convenience
    counter at 72 (71 table stores + Dutch Courage) and the liquor counter at 13 with 14 flagged, exactly this miscount;
    every game-written save has each counter equal to its flagged stores.
  * Fast food joints: 23 on the Robberies page. 21 are the places of the Discovery categories 'fastfood' (a3855b81, 5)
    and 'fastfooddrivethru' (e69efb52, 16); their qualifier names are cracked (fastfood_<area>_<nn>_sg<id> /
    fastfooddrivethru_..., listed below), each has a robbed.<location> row and they match the fast food maps of
    powerpyx and mapmaster. The 22nd is Hank's Waffles (0x04ceda3c), robbed in the story's stick-up montage: the
    game counts it on fastfoodjointrobberylocations without a FlagState entry (robbed.<Hank's Waffles> 2 =
    robbed.fastfoodjointrobberylocations 2 with no fast food flags set). The 23rd is not known: no other robbed.<x>
    row cracks to the fast food name patterns (meet-in-the-middle over all known <area>_<nn> blocks, sg ids up to
    130000; the 21 came back, nothing else above the expected chance hits). The module reads them and doesn't mark
    them (LIMITS). In the owner's game-written saves the counter is 1 with no fast food flag set and robbed.<Hank's
    Waffles> 1 = robbed.fastfoodjointrobberylocations 1, as the montage rule says.
  * Stick ups: holdupsrobbery = convenience + liquor + fast food. A0 had holdupsrobbery 3 = convenience 2 + liquor 1;
    in A0 -> A1 holdups went 3 -> 7 (+4) while convenience +3, clothing +1 and fast food +1 (Hank's Waffles) were
    newly fully hit, so one of clothing / fast food counts. A player's save outside the 20 with
    clothingstorerobberylocations 3 (clothing never edited; convenience and liquor stores marked with this module,
    which raises holdupsrobbery by the same amount) has holdupsrobbery = convenience + liquor + fast food exactly
    (77 = 74 + 2 + 1, later 88 = 74 + 13 + 1), never + clothing (79 / 90): fast food counts, clothing does not.
    (The owner's game-written saves agree, 7 = 5 + 1 + 1, but there clothing and fast food are both 1, so they don't
    decide it on their own.)
    (Hamlet Thrift is still counted on clothingstorerobberylocations and in 85209c63.) This module adds the
    convenience and liquor stores it marks to holdupsrobbery.
  * The 100% save (VIC, see VAULTS) has five hit locations of types the table did not have, now listed read only:
    Vice City Gun & Pawn 0x80280 and Pawn & Gun - Port Gellhorn 0x80200 (gun shops,
    85209c63.ammunationrobberylocations 1), Asian Fusion and La Madre Cafeteria 0x80280 (delis,
    delistorerobberylocations 2) and the kiosk Brodies Snack Bar - Waning Sands 0x80080: its
    conveniencestorerobberylocations is 5 for 4 table stores fully hit, so the game counts a fully hit kiosk with the
    convenience stores. Kiosks are still not among the line's 72 (about 80 kiosk locations exist by name), so the
    module never marks one and its convenience line stays the 72 table stores.

TILLS AND SAFES (banks and payday loan stores)
  * Every bank and payday loan store the game fully hit itself has registers and safe taken: Fleeca - Ocean Beach and
    ShoreFront - Rockridge 0x80680, Lombank - Ocean Beach 0x80e80, Quick Buck - Hamlet and three Payday Loans Stores
    0x80680 (A1..A6as), and two Fleeca banks 0x80680 in another game-written save (story 97 %). No game-written save
    has a fully hit bank or payday store without them, and in all of them robbedtillsunique.<type> /
    robbedsafesunique.<type> equal the flagged bits, and robbedtills.<type> / robbedsafes.<type> (repeats included)
    are never below them for these five types.
  * Checked on merge (pull request #99) against the owner's 28 distinct saves: in every game-written one (and the VIC
    100% save) each fully hit bank and payday store is 0x80680 or 0x80e80, with the unique counters equal to the bits
    per type (for example payday 4 registers / 4 safes, Fleeca 3 unique registers and 9 plain). The rule is only for
    these types: a convenience store's plain counters can be below its unique ones (6 unique registers, 4 plain, in
    the same saves), so other types keep 0x80080 and their register and safe counters aren't touched.
  * 1.45.0 and earlier wrote 0x80080. A player's save edited that way got 0x600 on its fully hit banks with the
    counters raised to match; the game kept the bits and counters through later loads and saves on a PS5 (the
    contributor's test). read()
    shows such locations per type as fullWithoutRegisters, and registersConsistent compares bits and counters.

LINE CHECKS (read: lines[*].typesMin / typesMax / typesConsistent, locationsConsistent, itemsAgree)
  * Each checklist line against its per-type counters: bankrobbery = the four bank types, paydayloanrobbery = payday,
    smashngrabsrobbery = jewelry + pawn, robbedvaultsunique = the four banks' robbedvaultsunique; STICK UPS between
    convenience + liquor + fast food and that plus the types that are 0 in every game-written save (delis, gun shops,
    electronics, bars, barbers, tattoo parlours, ATMs). All of them
    hold in the owner's 25 distinct saves (game-written and Save Garage edits), the 20 research saves and the mega
    save. (Up to 1.45.0 the STICK UPS range allowed clothing instead of fast food; the narrower range is checked on
    a 62% game-written save and the saves of one player, not yet on the research saves.) The 100% save fails four
    (22 for 2, 7 for 2, 34 for 4, 50 for 8 to 11) and VAULTS HIT (8 for 5): its lines
    were set without the locations behind them.
  * locationsConsistent: the line's per-type counters against the flagged table locations (FlagState bit 0x80, 0x800
    for vaults; kiosks with the convenience stores). A hit location of these types missing from the table would show
    as a counter above its flags.

LIMITS / UNCERTAIN
  * VAULTS: only 8 banks have a vault ('Some banks have vaults ... which can't be accessed yet'; vault jobs come as
    tips from Yasmani). The save does not say which. Five are known from game-written saves: the 100% save's five
    vault jobs, each 0x80800 (hit + vault, no fully-hit bit: a vault job alone does not complete the bank), on
    Fleeca - Downtown, Fleeca - Tequesta, Fleeca - VCIA and both large Lombanks - Ocean Beach; one of the two
    Lombanks is also playthrough A's fully completed vault bank, 0x80e80. Fleeca - Tequesta is a small bank, so size
    does not decide it. ShoreFront - Ocean Beach (large) had registers and safe taken and is still not fully hit (A6b),
    so it most likely has one. The default ('likely') marks the five and every other large bank, 13 in all, so VAULTS
    HIT reads 13 and the screen should show 8 / 8 (it capped STANDARD ISSUE WEAPONS 54 at 50 / 50); 5 to 8 of those
    vault bits are then on banks without a vault. 'known' marks only the five (5 / 8). Pass choice['vaults'] =
    [bank ids] once the map's vault icons show the right 8.
  * Flags: a vault on its own is written 0x80800, the value of the game's vault jobs. With BANK JOBS also chosen the
    bank gets the fully-hit mark too, 0x80880 (the module's 0x80080 plus the vault; on a bank the player fully hit
    already, 0x80680, it becomes 0x80e80, the value the game wrote for its fully completed vault bank).
  * Counters above the total: STICK UPS reads 86 (71 convenience + 14 liquor + Hank's Waffles; more with fast food
    joints the player robbed) and SMASH 'N' GRABS 35 after the default edit;
    the percentage rows cap at 100 and the screen is expected to cap the counter as it did for weapons.
  * FlagState grows by up to 136 entries (447 -> 555 in A6b with the defaults). The game's limit, if any, is unknown;
    a full playthrough must hold most of them.
  * Fast food joints are read only (OTHER_TYPES; changed on merge of pull request #102). No game-written save has a
    fully hit fast food joint with a FlagState entry (Hank's Waffles has none), so the value the game writes for one
    isn't known. The contributor's test wrote the 21 at 0x80080 (the convenience stores' value) with the counter at
    22: the PS5 kept the counter but removed 3 of the 21 entries (fastfood_sb_27_sg5511, fastfood_ky_28_sg8563,
    fastfood_ds_11_sg11640) on its next save, so 0x80080 isn't how the game records them and the counter would no
    longer match the map. Their counter and row are still read, and STICK UPS counts them.
  * No reward or loot: no cash, marked bills or jewelry is added, robbery counts and CASH STOLEN stay as they were,
    and the bank balance is untouched.

RISK: medium. Two sections, values the game itself writes; no story, mission, heist or Robbery-history state is touched.
Content gated on these counters (contact tips, Yasmani's bank jobs) might unlock at once; nothing here completes them.
"""
import json

import checklist
import featurelib as fl

FEATURE = 'robberies'
SEC_DISC = 0x940e954d                    # Discovery
K_FLAGSTATE, K_NAME, K_FLAGS = fl.key('FlagState'), fl.key('Name'), fl.key('StateFlags')
FULLYHIT = 0x85209c63                    # stats base behind 'LOCATIONS FULLY HIT' (name not cracked)
TP = 'totalprogressmade'
HIT, FULL, TILLS, SAFE, VAULT = 0x80000, 0x80, 0x200, 0x400, 0x800
NEW_FLAGS = HIT | FULL                   # 0x80080
JOB_FLAGS = HIT | FULL | TILLS | SAFE     # 0x80680: banks and payday loan stores, as the game fully hits them

# type: (stats qualifier, line counter qualifier, label)
TYPES = {
    'fleeca': ('fleecabanklocations', 'bankrobbery', 'Fleeca banks'),
    'lombank': ('lombankbankrobberylocations', 'bankrobbery', 'Lombanks'),
    'shorefront': ('shorefrontbankrobberylocations', 'bankrobbery', 'ShoreFront banks'),
    'otherbank': ('otherbankrobberylocations', 'bankrobbery', 'Other banks'),
    'payday': ('paydayloanrobberylocations', 'paydayloanrobbery', 'Payday loan stores'),
    'jewelry': ('jewelrystorerobberylocations', 'smashngrabsrobbery', 'Jewelry stores'),
    'pawn': ('pawnstorerobberylocations', 'smashngrabsrobbery', 'Pawn shops'),
    'convenience': ('conveniencestorerobberylocations', 'holdupsrobbery', 'Convenience stores'),
    'liquor': ('liquorstorerobberylocations', 'holdupsrobbery', 'Liquor stores'),
}
BANK_TYPES = ('fleeca', 'lombank', 'shorefront', 'otherbank')
JOB_TYPES = BANK_TYPES + ('payday',)        # fully hit with registers and safe taken (JOB_FLAGS)
# Counted by the game without a FlagState entry (the story's stick-up montage): type -> (location, label). The type's
# counter may then be one above its flagged locations.
MONTAGE = {'fastfood': (0x04ceda3c, "Hank's Waffles")}
# Up to 1.45.0 Dutch Courage was an inferred convenience store, so marking it raised the convenience stores' counter
# instead of the liquor stores'. apply() moves that one count back when it marks liquor stores (see _dc_miscounted).
DUTCH_COURAGE = 0xcbcf59dd
# Types read but never written: no checklist line is known to count them (STICK UPS may count delis and gun shops,
# see LINE CHECKS). A fully hit kiosk is counted on the convenience stores' counter (VIC: 5 = 4 stores + Brodies
# Snack Bar), but there are about 80 kiosk locations, so kiosks are not among the line's 72 stores and are never marked.
OTHER_TYPES = {
    'deli': ('delistorerobberylocations', None, 'Delis'),
    'ammunation': ('ammunationrobberylocations', None, 'Gun shops'),
    'kiosk': ('conveniencestorerobberylocations', None, 'Kiosks'),
    # counted on STICK UPS, but the game's value for a fully hit joint isn't known (see LIMITS)
    'fastfood': ('fastfoodjointrobberylocations', 'holdupsrobbery', 'Fast food joints'),
}
ALL_TYPES = dict(TYPES, **OTHER_TYPES)

# checklist line -> (counter base, the per-type qualifiers it is the sum of)
_BANK_QUALS = tuple(TYPES[t][0] for t in BANK_TYPES)
LINE_SUMS = {
    'bankjobs': (FULLYHIT, _BANK_QUALS),
    'paydayloans': (FULLYHIT, (TYPES['payday'][0],)),
    'smashngrabs': (FULLYHIT, (TYPES['jewelry'][0], TYPES['pawn'][0])),
    'vaults': ('robbedvaultsunique', _BANK_QUALS),
}
# STICK UPS: convenience + liquor + fast food (Hank's Waffles from the story's montage included; clothing is not
# counted, see the docstring), and possibly the types that are 0 in every game-written save. So it is checked as a range.
STICKUP_TYPES = ('convenience', 'liquor', 'fastfood')
STICKUP_SURE = tuple(ALL_TYPES[t][0] for t in STICKUP_TYPES)
STICKUP_MAYBE = ('delistorerobberylocations', 'ammunationrobberylocations', 'electronicsstorerobberylocations',
                 'barrobberylocations', 'barberrobberylocations', 'tattoorobberylocations', 'atmrobberylocations')

# key: (label, total, counter (base, qualifier), percent qualifier or None, types, where it is shown)
LINES = {
    'bankjobs': ('BANK JOBS FULLY COMPLETED', 22, (FULLYHIT, 'bankrobbery'), 'bankrobbery', BANK_TYPES, '100% checklist'),
    'paydayloans': ('PAYDAY LOAN JOBS FULLY COMPLETED', 7, (FULLYHIT, 'paydayloanrobbery'), 'paydayloanrobbery', ('payday',), '100% checklist'),
    'smashngrabs': ("SMASH 'N' GRABS FULLY COMPLETED", 34, (FULLYHIT, 'smashngrabsrobbery'), 'smashngrabsrobbery', ('jewelry', 'pawn'), '100% checklist'),
    'stickups': ('STICK UPS FULLY COMPLETED', 50, (FULLYHIT, 'holdupsrobbery'), 'holdupsrobbery', ('convenience',), '100% checklist'),
    'vaults': ('VAULTS HIT', 8, ('robbedvaultsunique', 0), 'bankvaultrobbed', (), '100% checklist'),
    'convenience': ('CONVENIENCE STORES: LOCATIONS FULLY HIT', 72, (FULLYHIT, 'conveniencestorerobberylocations'), None, ('convenience',), 'Robberies page'),
    'liquor': ('LIQUOR STORES: LOCATIONS FULLY HIT', 14, (FULLYHIT, 'liquorstorerobberylocations'), None, ('liquor',), 'Robberies page'),
}
LINE_ORDER = ('bankjobs', 'paydayloans', 'smashngrabs', 'stickups', 'vaults', 'convenience', 'liquor')

# (location hash = stats qualifier = FlagState Name, type, label, cracked qualifier name or None, flags)
# 'large' / 'small' from the game's own description of each bank; 'inferred' = type taken from the total (see above).
LOCATIONS = (
    (0xf11a988d, 'fleeca', 'Fleeca - Downtown', 'bank_dn_20_sg10608', ('large',)),
    (0x7766a407, 'fleeca', 'Fleeca - Key Lento', None, ('small',)),
    (0x2b180578, 'fleeca', 'Fleeca - Ocean Beach', 'bank_sb_17_sg8334', ('small',)),
    (0x6f955edd, 'fleeca', 'Fleeca - Ocean Beach', 'bank_sb_32_sg8335', ('large',)),
    (0x0c2f516b, 'fleeca', 'Fleeca - Peacock Bay', 'bank_ds_22_sg10610', ('large',)),
    (0x22c7ce5a, 'fleeca', 'Fleeca - Tequesta', 'bank_ds_09_sg8333', ('small',)),
    (0xb23735cd, 'fleeca', 'Fleeca - VCIA', 'bank_ss_29_sg10611', ('large',)),
    (0x1566072a, 'fleeca', 'Fleeca - Washington Beach', 'bank_nb_23_sg10606', ('large',)),
    (0x7e8e1a62, 'lombank', 'Lombank - Bayside', None, ('large',)),
    (0xc55cca6c, 'lombank', 'Lombank - Downtown', 'bank_dn_27_sg10875', ('large',)),
    (0x1dcac6d7, 'lombank', 'Lombank - Ocean Beach', 'bank_sb_47_sg11215', ('small',)),
    (0x4e0ef11d, 'lombank', 'Lombank - Ocean Beach', 'bank_sb_31_sg11197', ('large',)),
    (0xe9f95df9, 'lombank', 'Lombank - Ocean Beach', None, ('large',)),
    (0x9daaa2f6, 'lombank', 'Lombank - Peacock Bay', 'bank_ds_26_sg10927', ('small',)),
    (0xa1eac464, 'shorefront', 'ShoreFront - Ambrosia', 'bank_tw3_12_sg10616', ('small',)),
    (0x07b6e194, 'shorefront', 'ShoreFront - Downtown', 'bank_dn_25_sg10867', ('small',)),
    (0x03aa7058, 'shorefront', 'ShoreFront - Ocean Beach', 'bank_sb_47_sg10615', ('large',)),
    (0xe5ca5fc6, 'shorefront', 'ShoreFront - Ocean Beach', 'bank_sb_27_sg5522', ('small',)),
    (0x2b79e9b6, 'shorefront', 'ShoreFront - Rockridge', 'bank_sn_36_sg10609', ('small',)),
    (0xed362a35, 'shorefront', 'ShoreFront - Watson Bay', 'bank_tw7_12_sg10607', ('small',)),
    (0xa973392d, 'otherbank', 'Druthers State Bank', None, ('large',)),
    (0x9b0e2588, 'otherbank', 'Gibson Brothers Bank', None, ('large',)),
    (0xb0246bc1, 'payday', 'Cash Flow', 'loan_tw10_05e_sg10566', ()),
    (0xd5b94534, 'payday', 'Payday Loans Store - Little Cuba', 'loan_ss_10_sg11289', ()),
    (0xedde6d45, 'payday', 'Payday Loans Store - Rockridge', 'loan_sn_29_sg11266', ()),
    (0xbf67d280, 'payday', 'Payday Loans Store - Southside', 'loan_ss_60_sg11340', ()),
    (0x0f8eecb0, 'payday', 'Payline Loans 247', None, ()),
    (0xf81da5ed, 'payday', 'Quick Buck - Hamlet', 'loan_tw2_24_sg11419', ()),
    (0xc3119f9e, 'payday', 'Quick Buck - La Perle', 'loan_sn_08_sg11241', ()),
    (0xbecb39d8, 'jewelry', 'All That Glitters', 'jewelry_dn_05b_sg10829', ()),
    (0x58cf004b, 'jewelry', 'Ayoka Jewelers', None, ()),
    (0x0179139d, 'jewelry', 'Blanc & Giroux', 'jewelry_nm_01b_sg11097', ()),
    (0xffb6d4a4, 'jewelry', 'Brilliant Cuts', 'jewelry_tw5_06_sg11463', ()),
    (0x89602855, 'jewelry', 'Covgari', 'jewelry_nm_02_sg11100', ()),
    (0x47cc4c94, 'jewelry', 'Crown Jewels', 'jewelry_id_23c_sg79859', ()),
    (0xcbac4a98, 'jewelry', 'Donovan Banks & Co.', 'jewelry_ds_23_sg10926', ()),
    (0xb349f375, 'jewelry', 'ICEGEM Diamonds & Watches', 'jewelry_dn_21_sg10862', ()),
    (0x16ac21b3, 'jewelry', 'Kowalski', 'jewelry_nb_lel_02_sg11049', ()),
    (0x32ebec61, 'jewelry', 'Legendary Custom Jewelry', 'jewelry_sb_27_sg5515', ()),
    (0x66a032cd, 'jewelry', "Marshal's", 'jewelry_nb_57_sg11089', ()),
    (0xcaa6518e, 'jewelry', 'Peacock', 'jewelry_dn_05b_sg10828', ()),
    (0xbc9492c2, 'jewelry', 'Plush', 'jewelry_ds_09_sg10905', ()),
    (0x6a9ef610, 'jewelry', 'Richardson Jewelry & Diamonds', 'jewelry_dn_20_sg10855', ()),
    (0xf9dbbf07, 'jewelry', 'Rococo Rich', 'jewelry_sb_11_sg11168', ()),
    (0x428c8127, 'jewelry', 'Roval Jewelry', 'jewelry_nm_02_sg11099', ()),
    (0x827f773c, 'jewelry', 'Skala', 'jewelry_nb_lel_02_sg11063', ()),
    (0xdf2db5c7, 'jewelry', 'The Jewelry Place', 'jewelry_id_23c_sg79910', ()),
    (0xa392952e, 'jewelry', "The Siren's Chest", 'jewelry_ky_24_sg10996', ()),
    (0xf96c2437, 'jewelry', 'Victoria Lee Jeweler', 'jewelry_tw4_21_sg11453', ()),
    (0x623f0093, 'pawn', 'Avery Pawn', 'pawn_tw10_05e_sg10560', ()),
    (0xb57115fe, 'pawn', "Buck's Jewelry & Pawn", 'pawn_tw10_02c_sg10564', ()),
    (0x76ec4459, 'pawn', 'Casa de Empeño', 'pawn_sb_03_sg11161', ()),
    (0x37e744ca, 'pawn', 'Dorado Pawn Shop', 'pawn_sn_44_sg11279', ()),
    (0x2d638f9a, 'pawn', 'Down Town Pawn', 'pawn_nm_24_sg11138', ()),
    (0xe5454bee, 'pawn', "Ernesto's Pawn", 'pawn_ss_60_sg11341', ()),
    (0xd28cd5fa, 'pawn', 'Fast Cash', None, ()),
    (0xb2660dd9, 'pawn', 'Florence & Co.', None, ()),
    (0x21d99007, 'pawn', 'Hamlet Pawn', 'pawn_tw2_24_sg11420', ()),
    (0xe88ce2b2, 'pawn', 'Joyeria Empeños', 'pawn_ss_67_sg11345', ()),
    (0x77f44c32, 'pawn', 'Pawn City', 'pawn_ss_31_sg11310', ()),
    (0x3f25767f, 'pawn', 'Pawn Stash', 'pawn_sn_08_sg11240', ()),
    (0x20d8b5db, 'pawn', 'Timeless Peculiars', 'pawn_tw7_19_sg11491', ()),
    (0xffe1c6ce, 'pawn', 'Vice City Pawn', 'pawn_nm_19_sg11134', ()),
    (0x4d08abbc, 'pawn', 'White Sand Jewelry Pawn', 'pawn_sn_27_sg11265', ()),
    (0x59124834, 'convenience', '247 - Bayside', 'convenience_nm_08_sg11118', ()),
    (0xe60a0b3d, 'convenience', '247 - Belville', 'convenience_lo_spl_07_sg81513', ()),
    (0x0bab32ce, 'convenience', '247 - Downtown', 'convenience_dn_11_sg10842', ()),
    (0x45bb24f9, 'convenience', '247 - Emerald Springs', 'convenience_lo_orc_02_sg10713', ()),
    (0x31211e9a, 'convenience', '247 - Hamlet', 'convenience_tw2_10_sg10711', ()),
    (0xaee411c4, 'convenience', '247 - Key Lento', 'convenience_ky_28_sg10999', ()),
    (0x02ac6134, 'convenience', '247 - Millport', 'convenience_nb_tpk_05_sg70889', ()),
    (0x6b1d9c99, 'convenience', '247 - Ocean Beach', None, ()),
    (0xffb926cb, 'convenience', '247 - Port Gellhorn', 'convenience_tw10_04_sg10553', ()),
    (0xcb1a5297, 'convenience', '247 - Waning Sands', 'convenience_nb_lel_01_sg81524', ()),
    (0xb250c982, 'convenience', '247 - Washington Beach', 'convenience_nb_02_sg11066', ()),
    (0x2b95adf0, 'convenience', '247 - West Kalaga', 'convenience_fh_shl_05_sg84236', ()),
    (0xfaec63b5, 'convenience', '247 - West Vice-Dale County', 'convenience_ma_cnw_02_sg10715', ()),
    (0x779f8d42, 'convenience', 'Alpha Convenience Store - Belville', 'convenience_tw5_12b_sg81520', ()),
    (0xb1b87b00, 'convenience', 'Alpha Convenience Store - Gellhorn', 'convenience_lo_int1_02_sg13176', ()),
    (0xf2f92fff, 'convenience', 'Blessed Food Market', 'convenience_sn_20_sg11257', ()),
    (0xd62ec2ce, 'convenience', 'Bunch Farms Country Store', None, ()),
    (0x22a6e5a1, 'convenience', 'Cane Grocery', 'convenience_tw3_12_sg10712', ()),
    (0xd146b65b, 'convenience', "Dale's Shopwell", None, ()),
    (0xd8e7cb0b, 'convenience', 'Delgado & Sons', 'convenience_id_20_sg10959', ()),
    (0x69fddb54, 'convenience', 'Eager Beaver Express', None, ()),
    (0x90c3765c, 'convenience', 'Emerald Springs Country Store', None, ()),
    (0x9adfda57, 'convenience', "Emilio's Auto Center Food Store", 'convenience_sn_44_sg11278', ()),
    (0x975d27c5, 'convenience', 'Globe Oil Food Center - Crosstown', 'convenience_nm_36_sg10719', ()),
    (0xd55baccd, 'convenience', 'Globe Oil Food Center - Hamlet', 'convenience_tw2_11_sg10726', ()),
    (0x4ce53748, 'convenience', "Huck's Pump N Go", 'convenience_fh_shl_01_sg70901', ()),
    (0xc79987f5, 'convenience', "Hugo's Quick-Mart", 'convenience_sn_35_sg11270', ()),
    (0x63149819, 'convenience', "Jim's Mini Mart", 'convenience_tw7_08_sg11479', ()),
    (0x4647837b, 'convenience', 'LTD Food Mart - Capri', 'convenience_tw4_14_sg10727', ()),
    (0x9b4c698d, 'convenience', 'LTD Food Mart - Hamlet', 'convenience_tw2_05_sg10725', ()),
    (0x6f2e2636, 'convenience', 'LTD Food Mart - Ocean Beach', 'convenience_sb_31_sg11198', ()),
    (0x5ff9fcd3, 'convenience', 'Leonida Key Lento Mini Mart', 'convenience_ky_46_sg11013', ()),
    (0x9d630954, 'convenience', 'Leonida Truck Stop', 'convenience_tw2_03_sg10724', ()),
    (0x7f6f79ad, 'convenience', 'Poppers Convenience Store', 'convenience_tw7_18_sg11487', ()),
    (0x440c291e, 'convenience', 'Quick Picks Mini Mart', 'convenience_dn_25_sg10870', ()),
    (0x4b7f9792, 'convenience', "RON Stop'N'Snack - Balsero", 'convenience_id_25_sg10971', ()),
    (0xa8f78a48, 'convenience', "RON Stop'N'Snack - Balsero", 'convenience_id_23e_sg10970', ()),
    (0x59e19801, 'convenience', "RON Stop'N'Snack - Bayside", 'convenience_nm_06b_sg10717', ()),
    (0xc7abe44a, 'convenience', "RON Stop'N'Snack - Little Cuba", 'convenience_ss_16_sg11293', ()),
    (0xdeaf37ba, 'convenience', "RON Stop'N'Snack - Salton", 'convenience_ss_03_sg10722', ()),
    (0x79eca914, 'convenience', "RON Stop'N'Snack - Southside", 'convenience_ss_56_sg10723', ()),
    (0xd9e40fe7, 'convenience', "RON Stop'N'Snack - Washington Beach", 'convenience_nb_25_sg11082', ()),
    (0x590f5f17, 'convenience', "Ramon's Groceries", 'convenience_tw2_06_sg11397', ()),
    (0xaa369fcc, 'convenience', "Randy's Big Gas Mart", 'convenience_tw7_19_sg11489', ()),
    (0xb4138891, 'convenience', "Redshaw's General Store", None, ()),
    (0x2e364eaa, 'convenience', "Rico's Convenience Store", 'convenience_sn_37_sg11274', ()),
    (0x863e76c7, 'convenience', 'Righto Cash & Carry', None, ()),
    (0xef5c3bd1, 'convenience', "Trotman's Supermarket", 'convenience_nb_nrb_01_sg70898', ()),
    (0x73d254b9, 'convenience', "Tucker's Citrus Farms", 'convenience_lo_orc_01_sg13770', ()),
    (0xaa24df40, 'convenience', 'Vetiver Minimarket', 'convenience_sn_17_sg11250', ()),
    (0x76e8aa7a, 'convenience', 'Wells Rosa', 'convenience_ds_27_sg10928', ()),
    (0x65689e79, 'convenience', 'XYZ Market', 'convenience_nm_24_sg11137', ()),
    (0x59e0db98, 'convenience', 'Xero Food Mart - Ambrosia', 'convenience_tw3_14_sg11435', ()),
    (0xf3c726b7, 'convenience', 'Xero Food Mart - Belville', 'convenience_lo_spl_07_sg81512', ()),
    (0x7563e914, 'convenience', 'Xero Food Mart - Buckskin Swamp', None, ()),
    (0xcf3fa435, 'convenience', 'Xero Food Mart - Buckskin Swamp', None, ()),
    (0x1bbcb6f3, 'convenience', 'Xero Food Mart - Capri', 'convenience_tw4_31_sg11460', ()),
    (0xba991f38, 'convenience', 'Xero Food Mart - Crosstown', 'convenience_nm_19_sg10718', ()),
    (0x1d4eb308, 'convenience', 'Xero Food Mart - Grassrivers', 'convenience_ma_mar_05_sg11031', ()),
    (0xb36c8845, 'convenience', 'Xero Food Mart - Grassrivers', 'convenience_ma_mar_04_sg10716', ()),
    (0x16942e4a, 'convenience', 'Xero Food Mart - La Perle', 'convenience_sn_02_sg10720', ()),
    (0xd1c33c01, 'convenience', 'Xero Food Mart - Millport', 'convenience_nb_nrb_01_sg80004', ()),
    (0x242b298c, 'convenience', 'Xero Food Mart - Rockridge', 'convenience_sn_28_sg10721', ()),
    (0x83fed7a1, 'convenience', 'Xero Food Mart - Salton', 'convenience_ss_18_sg11294', ()),
    (0x8c147a96, 'convenience', 'Xero Food Mart - South Kelly County', 'convenience_ma_cfm_02_sg10714', ()),
    (0xd6034104, 'convenience', 'Xero Food Mart - Southside', None, ()),
    (0x5dbc7382, 'convenience', 'Xero Food Mart - Southwind', 'convenience_tr_abi_02_sg94026', ()),
    (0xec919f83, 'convenience', 'Xero Food Mart - Tequesta', 'convenience_ds_01_sg10888', ()),
    (0xdfb782a4, 'convenience', 'Xero Food Mart - Waning Sands', None, ()),
    (0x16703b0b, 'convenience', '¡Superprecios! Market', 'convenience_sb_33_sg11200', ()),
    (0xed282625, 'convenience', 'Sugar Shack', None, ('inferred',)),
    (0xe84c867e, 'liquor', 'Ambrosia Liquors', 'liquor_tw3_06_sg10730', ()),
    (0xc36b9e22, 'liquor', 'Corked Wine Bank', 'liquor_sb_49_sg11220', ()),
    (0xada38d42, 'liquor', 'Discount Liquors', 'liquor_ss_68_sg11347', ()),
    (0xcbcf59dd, 'liquor', 'Dutch Courage', None, ()),          # was an inferred convenience store up to 1.45.0
    (0x66766cdb, 'liquor', 'Liquor Store', None, ()),
    (0x7927fc97, 'liquor', 'Ocean Beach Liquor', None, ()),
    (0x7ce0aade, 'liquor', 'One Stop Liquor - Key Lento', 'liquor_ky_23_sg10994', ()),
    (0x03040242, 'liquor', 'One Stop Liquor - Ocean Beach', 'liquor_sb_47_sg11217', ()),
    (0x74b5f13b, 'liquor', 'Palmis Liquor', None, ()),
    (0xa6bc8c2f, 'liquor', 'Three Sheets Liquor', None, ()),
    (0xd51cefaa, 'liquor', "Uncle Jack's Liquor - Bayside", None, ()),
    (0x6f11c9d9, 'liquor', "Uncle Jack's Liquor - Port Gellhorn", 'liquor_tw10_05e_sg10601', ()),
    (0x75489175, 'liquor', "Uncle Jack's Liquor - Tequesta", 'liquor_ds_05_sg10896', ()),
    (0xd8d1e843, 'liquor', "Zak's Liquor", 'liquor_sn_05_sg11236', ()),
    # fast food joints, read only (OTHER_TYPES): the 21 places of the Discovery categories 'fastfood' and
    # 'fastfooddrivethru' (Hank's Waffles, the 22nd, is counted by the story without a FlagState entry: MONTAGE; the
    # 23rd is not known)
    (0xe94367ce, 'fastfood', "Frank's Waffles", 'fastfood_ds_11_sg11640', ()),
    (0xbc291d78, 'fastfood', 'Marbles - Key Lento', 'fastfood_ky_28_sg8563', ()),
    (0xfea7bb55, 'fastfood', 'Burger Shot - Ocean Beach', 'fastfood_sb_27_sg10617', ()),
    (0xebde8fce, 'fastfood', "Chacey's - Ocean Beach", 'fastfood_sb_27_sg5508', ()),
    (0xb11f8471, 'fastfood', 'Pollo Diablo - Ocean Beach', 'fastfood_sb_27_sg5511', ()),
    (0xd6237945, 'fastfood', 'Taco Bomb - West Kalaga', 'fastfooddrivethru_fh_shl_05_sg84234', ()),
    (0x4cb2501f, 'fastfood', 'Taco Bomb - Gellhorn', 'fastfooddrivethru_lo_int1_02_sg13191', ()),
    (0x1a6ee210, 'fastfood', 'Marbles - West Vice-Dale County', 'fastfooddrivethru_ma_cnw_02_sg11912', ()),
    (0x973c2c49, 'fastfood', 'Pollo Diablo - Waning Sands', 'fastfooddrivethru_nb_lel01_sg81522', ()),
    (0xb6f080e3, 'fastfood', 'Taco Bomb - Waning Sands', 'fastfooddrivethru_nb_lel_01_sg94031', ()),
    (0x09a89abc, 'fastfood', 'Pollo Diablo - Millport', 'fastfooddrivethru_nb_tpk_05_sg64454', ()),
    (0x677722e1, 'fastfood', 'Peewees - Rockridge', 'fastfooddrivethru_sn_47_sg10621', ()),
    (0xd4764cc9, 'fastfood', "Chacey's - Salton", 'fastfooddrivethru_ss_01_sg24008', ()),
    (0xc6160d96, 'fastfood', 'Pollo Diablo - VCIA', 'fastfooddrivethru_ss_30_sg12395', ()),
    (0x40133175, 'fastfood', 'Marbles - Salton', 'fastfooddrivethru_ss_43_sg11951', ()),
    (0x3ab1ff72, 'fastfood', 'Peewees - Southside', 'fastfooddrivethru_ss_72_sg24053', ()),
    (0x6376511e, 'fastfood', "Chacey's - Southside", 'fastfooddrivethru_ss_72_sg24054', ()),
    (0x69f05d99, 'fastfood', 'Pollo Diablo - Hamlet', 'fastfooddrivethru_tw2_08_sg11398', ()),
    (0x3f25a897, 'fastfood', 'Marbles - Ambrosia', 'fastfooddrivethru_tw3_06_sg11429', ()),
    (0x91475d35, 'fastfood', 'Peewees - Belville', 'fastfooddrivethru_tw5_05_sg24168', ()),
    (0xb2d46cfc, 'fastfood', 'Taco Bomb - Belville', 'fastfooddrivethru_tw5_11_sg81020', ()),
    # hit in the 100% save (VIC) and missing before: read only (OTHER_TYPES); they explain its deli 2, gun shop 1 and
    # convenience 5 counters
    (0xb489bb73, 'ammunation', 'Vice City Gun & Pawn', 'ammunation_sn_45_sg11284', ()),
    (0x685c3489, 'ammunation', 'Pawn & Gun - Port Gellhorn', 'ammunation_tw10_04b_sg8692', ()),
    (0x9da91dea, 'deli', 'Asian Fusion', 'deli_tw10_03_sg10597', ()),
    (0x155acc78, 'deli', 'La Madre Cafeteria', 'deli_sn_44_sg71492', ()),
    (0x4694facc, 'kiosk', 'Brodies Snack Bar - Waning Sands', 'kiosk_nb_lel_02_sg97716', ()),
)
BY_ID = {x[0]: x for x in LOCATIONS}
WRITABLE_IDS = {x[0]: x for x in LOCATIONS if x[1] in TYPES}
BANK_IDS = tuple(x[0] for x in LOCATIONS if x[1] in BANK_TYPES)
LARGE_BANKS = tuple(x[0] for x in LOCATIONS if x[1] in BANK_TYPES and 'large' in x[4])
# Banks whose vault the game itself marked: the 100% save's five vault jobs (0x80800 each: hit + vault, not fully hit)
# on Fleeca - Downtown, Fleeca - Tequesta (a small bank), Fleeca - VCIA and both large Lombanks - Ocean Beach (one of
# them playthrough A's fully completed vault bank, 0x80e80). Three of the eight are still unknown.
VAULT_BANKS = (0xf11a988d, 0x22c7ce5a, 0xb23735cd, 0x4e0ef11d, 0xe9f95df9)
LIKELY_VAULTS = tuple(h for h in BANK_IDS if h in VAULT_BANKS or h in LARGE_BANKS)   # the default: 13 banks
VAULT_SETS = {'likely': LIKELY_VAULTS, 'large': LIKELY_VAULTS, 'known': VAULT_BANKS}   # 'large': the old name


# ---------------------------------------------------------------- FlagState (Discovery section)
def _hex_data(t, s):
    for k, a, z in fl.members(t, s):
        if k == '$data':
            return int(t[a + 1:z - 1], 16) & fl.M32
    raise fl.FeatureError('layout_changed')


def _flagstate(t):
    """(array_start, array_end, {name hash: (flags_start, flags_end, value)}) of Discovery FlagState."""
    s, e = fl.walk(t, fl.CODE, fl.key(SEC_DISC), K_FLAGSTATE)
    if t[s] != ord('['):
        raise fl.FeatureError('layout_changed')
    out = {}
    for a, z in fl.elements(t, s):
        mem = {k: (x, y) for k, x, y in fl.members(t, a)}
        if K_NAME not in mem or K_FLAGS not in mem or t[mem[K_NAME][0]] != ord('{'):
            raise fl.FeatureError('layout_changed')
        name = _hex_data(t, mem[K_NAME][0])
        fs, fe = mem[K_FLAGS]
        tok = t[fs:fe]
        if not tok.isdigit() or name in out:
            raise fl.FeatureError('layout_changed')
        out[name] = (fs, fe, int(tok))
    return s, e, out


def _entry(h, flags):
    return b'{"%s":{"$data":"0x%08x"},"%s":%d}' % (K_NAME.encode(), h, K_FLAGS.encode(), flags)


def _dc_miscounted(st, fs):
    """True when Dutch Courage is fully hit but its count sits on the convenience stores' counter, as 1.45.0 and
    earlier wrote it: the liquor stores' counter is exactly one below its fully hit locations (Dutch Courage among them)
    and the convenience stores' counter is not 0. The game counts a liquor store it records fully hit on the liquor
    counter, so a game-written save never reads like this."""
    f = fs.get(DUTCH_COURAGE)
    if not f or not f[2] & FULL:
        return False
    liq, conv = st.value(FULLYHIT, TYPES['liquor'][0]), st.value(FULLYHIT, TYPES['convenience'][0])
    full = sum(1 for x in LOCATIONS if x[1] == 'liquor' and x[0] in fs and fs[x[0]][2] & FULL)
    return liq is not None and conv is not None and conv >= 1 and liq == full - 1


# ---------------------------------------------------------------- read
def _line_state(st, key):
    label, total, (base, qual), pq, _, where = LINES[key]
    value = st.value(base, qual)
    pct = st.value(TP, pq) if pq else None
    return {'key': key, 'label': label, 'value': value, 'of': total, 'shown': None if value is None else min(value, total),
            'percent': pct, 'percentRow': ('%s.%s' % (TP, pq)) if pq else None,
            'percentConsistent': None if pq is None or pct is None or value is None else abs(pct - fl.pct32(value, total)) <= 2e-6,
            'done': value is not None and value >= total, 'where': where}


def _types_range(st, key):
    """(min, max) the line counter may be, from its per-type counters; None when a counter is missing."""
    if key in LINE_SUMS:
        base, quals = LINE_SUMS[key]
        vals = [st.value(base, q) for q in quals]
        if None in vals:
            return None
        return sum(vals), sum(vals)
    if key == 'stickups':
        sure = [st.value(FULLYHIT, q) for q in STICKUP_SURE]
        maybe = [st.value(FULLYHIT, q) for q in STICKUP_MAYBE]
        if None in sure + maybe:
            return None
        return sum(sure), sum(sure) + sum(maybe)
    return None                                             # the Robberies page lines are per-type counters themselves


def _line_checks(line, key, st, rows):
    """Add typesMin/typesMax/typesConsistent (the line against its per-type counters), locationsConsistent (those
    per-type counters against the flagged locations) and itemsAgree (both) to a line state."""
    rng = _types_range(st, key)
    v = line['value']
    line['typesMin'], line['typesMax'] = (None, None) if rng is None else rng
    line['typesConsistent'] = None if rng is None or v is None else rng[0] <= v <= rng[1]
    if key == 'vaults':
        checks = [rows[t]['vaultConsistent'] for t in BANK_TYPES]
    else:
        checks = [rows[t]['consistent'] for t in (STICKUP_TYPES if key == 'stickups' else LINES[key][4])]
    line['locationsConsistent'] = all(checks) if checks else None
    known = [x for x in (line['typesConsistent'], line['locationsConsistent']) if x is not None]
    line['itemsAgree'] = all(known) if known else None
    return line


def read(b):
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    _, _, fs = _flagstate(s.text(SEC_DISC))
    locs = []
    for h, typ, label, name, flags in LOCATIONS:
        f = fs.get(h)
        locs.append({'id': fl.hexid(h), 'label': label, 'type': typ, 'name': name, 'inferred': 'inferred' in flags,
                     'size': 'large' if 'large' in flags else 'small' if 'small' in flags else None,
                     'flags': None if f is None else '0x%x' % f[2], 'hit': bool(f and f[2] & HIT), 'fullyHit': bool(f and f[2] & FULL),
                     'registers': bool(f and f[2] & TILLS), 'safe': bool(f and f[2] & SAFE), 'vault': bool(f and f[2] & VAULT),
                     'robberies': st.value('robbed', h), 'writable': typ in TYPES})
    full_of = {t: sum(1 for x in locs if x['type'] == t and x['fullyHit']) for t in ALL_TYPES}
    types, rows = [], {}
    for typ, (q, line_q, label) in ALL_TYPES.items():
        if typ == 'kiosk':
            continue                                        # counted on the convenience stores' row
        mine = [x for x in locs if x['type'] == typ]
        full = full_of[typ]
        counter = st.value(FULLYHIT, q)
        row = {'type': typ, 'label': label, 'locations': len(mine), 'fullyHit': full, 'counter': counter,
               'consistent': counter == full, 'lineCounter': line_q, 'writable': typ in TYPES}
        if typ == 'convenience':                            # the game counts a fully hit kiosk here too
            kiosks = full_of['kiosk']
            row.update({'kiosks': sum(1 for x in locs if x['type'] == 'kiosk'), 'kiosksFullyHit': kiosks,
                        'consistent': counter == full + kiosks})
        if typ in MONTAGE:                                  # counted by the story without a FlagState entry
            h, mlabel = MONTAGE[typ]
            row.update({'montage': mlabel, 'montageRobberies': st.value('robbed', h),
                        'consistent': counter is not None and counter - full in (0, 1)})
        if typ == 'liquor':                                 # marked by 1.45.0 or earlier: counted as a convenience store
            row['dutchCourageOnConvenience'] = _dc_miscounted(st, fs)
        if typ in BANK_TYPES:
            vb = sum(1 for x in mine if x['vault'])
            vc = st.value('robbedvaultsunique', q)
            row.update({'vaultsHit': vb, 'vaultCounter': vc, 'vaultConsistent': vc == vb})
        if typ in JOB_TYPES:                                # registers and safe: taken with every full hit of these
            th, sh = sum(1 for x in mine if x['registers']), sum(1 for x in mine if x['safe'])
            tc, sc = st.value('robbedtillsunique', q), st.value('robbedsafesunique', q)
            bare = sum(1 for x in mine if x['fullyHit'] and not (x['registers'] and x['safe']))
            row.update({'registersTaken': th, 'registersCounter': tc, 'safesTaken': sh, 'safesCounter': sc,
                        'registersConsistent': tc == th and sc == sh, 'fullWithoutRegisters': bare})
        types.append(row)
        rows[typ] = row
    hit_bits = sum(1 for _, _, v in fs.values() if v & HIT)
    all_counter = st.value(FULLYHIT, 0)
    lines = [_line_checks(_line_state(st, k), k, st, rows) for k in LINE_ORDER]
    agree = [x['itemsAgree'] for x in lines if x['itemsAgree'] is not None]
    return {'feature': FEATURE, 'lines': lines, 'types': types,
            'locationsHit': {'counter': all_counter, 'flagged': hit_bits,
                             'offset': None if all_counter is None else all_counter - hit_bits},
            'locations': locs, 'largeBanks': [fl.hexid(h) for h in LARGE_BANKS],
            'vaultBanks': [fl.hexid(h) for h in VAULT_BANKS], 'likelyVaults': [fl.hexid(h) for h in LIKELY_VAULTS],
            'itemsAgree': all(agree) if agree else None,
            'flagStateEntries': len(fs), 'overall': st.value(*checklist.OVERALL),
            'possible': [x['key'] for x in lines if not x['done']],
            'risk': 'medium',
            'notes': ['Marks robbery locations fully hit the way the game records it (Discovery FlagState bits 0x80000 and 0x80) '
                      'and moves the per-type and checklist counters, the 100% rows and the overall figure by the same amount.',
                      'No cash, loot, robbery count or CASH STOLEN is added; wanted level, heat and cooldowns are not touched.',
                      'Only 8 banks have a vault and the save does not say which. Five are known from game-written saves, one of '
                      'them a small bank (Fleeca - Tequesta); by default those five and the other large banks get their vault '
                      'marked, 13 in all (VAULTS HIT then reads 13 and should show 8 / 8). A vault alone is written as the game '
                      'writes a vault job: hit and vault, not fully hit.',
                      'Each line is checked against the sum of its per-type counters (itemsAgree); a line set on its own, '
                      'without the locations behind it, reads false.',
                      'Kiosks, delis and gun shops are read only: a kiosk counts on the convenience stores\' counter, but it is '
                      'not one of the 72 stores.',
                      'Liquor stores: 14 with Dutch Courage (listed as a convenience store up to 1.45.0; completing the liquor '
                      'stores moves its count from the convenience stores if 1.45.0 or earlier marked it). Fast food joints are '
                      'read only: the value the game writes for a fully hit one isn\'t known yet.',
                      'STICK UPS (convenience + liquor + fast food) and SMASH \'N\' GRABS end above their totals (86 / 50, '
                      '35 / 34); the percentages cap at 100.']}


# ---------------------------------------------------------------- apply
def _ids(x, allowed, code):
    if isinstance(x, (str, bytes)) or not hasattr(x, '__iter__'):
        raise fl.FeatureError('bad_request')
    out = []
    for v in x:
        h = fl.h(v if isinstance(v, int) else ('0x' + v if not str(v).lower().startswith('0x') else v))
        if h not in allowed:
            raise fl.FeatureError('not_offered' if code == 'unknown_location' and h in BY_ID else code)
        out.append(h)
    return list(dict.fromkeys(out))


def _vaults(v):
    """Banks to mark vault hit for a choice['vaults'] value: a VAULT_SETS name or a list of bank ids."""
    if isinstance(v, str):
        if v not in VAULT_SETS:
            raise fl.FeatureError('bad_request')
        return list(VAULT_SETS[v])
    return _ids(v, BANK_IDS, 'unknown_bank')


def targets(choice):
    """(locations to mark fully hit, banks to mark vault hit) for a choice; see apply()."""
    choice = choice or {}
    if 'locations' in choice:
        full = _ids(choice['locations'], WRITABLE_IDS, 'unknown_location')
        v = choice.get('vaults', 'none')
        vault = [] if v in (None, 'none') else _vaults(v)
        return full, vault
    vaults = choice.get('vaults', 'likely')
    lines = choice.get('lines', 'all')
    if lines == 'all':
        lines = list(LINE_ORDER)
    elif isinstance(lines, (str, bytes)) or not hasattr(lines, '__iter__') or set(lines) - set(LINE_ORDER):
        raise fl.FeatureError('unknown_line')
    stick = choice.get('stickups', 'convenience')
    if stick not in ('convenience', 'convenience_liquor'):
        raise fl.FeatureError('bad_request')
    types = set()
    for k in lines:
        types |= set(LINES[k][4])
    if 'stickups' in lines and stick == 'convenience_liquor':
        types.add('liquor')
    full = [x[0] for x in LOCATIONS if x[1] in types]
    vault = []
    if 'vaults' in lines:
        if vaults in (None, 'none'):
            raise fl.FeatureError('bad_request')            # the VAULTS HIT line was asked for with no vaults
        vault = _vaults(vaults)
    return full, vault


def apply(b, choice=None):
    """choice (all optional):
         'lines':     'all' (default) or a list of 'bankjobs', 'paydayloans', 'smashngrabs', 'stickups', 'vaults', 'convenience',
                      'liquor';
         'stickups':  'convenience' (default) or 'convenience_liquor' (also mark the 14 liquor stores);
         'vaults':    'likely' (default: the five known vault banks and the other large banks, 13), 'known' (the five),
                      'large' (the name 1.36 and earlier used, now the same as 'likely'), 'none', or a list of bank ids;
         'locations': a list of location ids to mark fully hit instead of whole lines (vaults only if 'vaults' is given);
                      kiosks, delis, gun shops and fast food joints are read only ('not_offered').
       -> (new bytes, log). Unchanged bytes when everything chosen is already marked.
    A vault on a bank not otherwise marked is written 0x80800 (hit + vault), the value of the game's own vault jobs.
    When Dutch Courage is chosen and was marked by 1.45.0 or earlier (counted on the convenience stores, see
    _dc_miscounted), that count is moved to the liquor stores; the log then has a 'counter' entry."""
    full, vault = targets(choice)
    s = fl.Save(b)
    t = s.text(SEC_DISC)
    _, arr_e, fs = _flagstate(t)
    want = {}
    for h in full:
        want[h] = want.get(h, 0) | (JOB_FLAGS if BY_ID[h][1] in JOB_TYPES else NEW_FLAGS)
    for h in vault:
        want[h] = want.get(h, 0) | HIT | VAULT
    st = fl.Stats(s.text(fl.STATS))
    new_hit, new_full, new_vault, edits, appends, log = 0, {}, {}, [], [], []
    new_tills, new_safes = {}, {}
    for h, typ, label, _, _ in LOCATIONS:              # table order keeps the output deterministic
        if h not in want:
            continue
        old = fs[h][2] if h in fs else None
        cur = old or 0
        nv = cur | want[h]
        if nv == cur and old is not None:
            continue
        if not cur & HIT:
            new_hit += 1
        if nv & FULL and not cur & FULL:
            new_full[typ] = new_full.get(typ, 0) + 1
        if nv & VAULT and not cur & VAULT:
            new_vault[typ] = new_vault.get(typ, 0) + 1
        if nv & TILLS and not cur & TILLS:
            new_tills[typ] = new_tills.get(typ, 0) + 1
        if nv & SAFE and not cur & SAFE:
            new_safes[typ] = new_safes.get(typ, 0) + 1
        if old is None:
            appends.append(_entry(h, nv))
        else:
            edits.append((fs[h][0], fs[h][1], b'%d' % nv))
        log.append({'what': 'location', 'id': fl.hexid(h), 'label': label, 'type': typ,
                    'from': None if old is None else '0x%x' % old, 'to': '0x%x' % nv})
    dc_fix = DUTCH_COURAGE in want and _dc_miscounted(st, fs)       # read before any counter moves
    if not log and not dc_fix and not (choice or {}).get('stats'):
        return b, []

    def bump(base, qual, n, label):
        cur = st.value(base, qual)
        if cur is None:
            raise fl.FeatureError('layout_changed')
        st.set(base, qual, cur + n, label)
        return cur + n

    if new_hit:
        bump(FULLYHIT, 0, new_hit, 'Robbery locations hit')
    line_n = {}
    for typ, n in new_full.items():
        q, line_q, label = TYPES[typ]
        bump(FULLYHIT, q, n, '%s: locations fully hit' % label)
        line_n[line_q] = line_n.get(line_q, 0) + n
    for line_q, n in line_n.items():
        bump(FULLYHIT, line_q, n, 'Locations fully hit: %s' % line_q)
    if dc_fix:                                              # both count on STICK UPS, so that line stays as it is
        bump(FULLYHIT, TYPES['convenience'][0], -1, 'Convenience stores: locations fully hit (Dutch Courage moved out)')
        bump(FULLYHIT, TYPES['liquor'][0], 1, 'Liquor stores: locations fully hit (Dutch Courage moved in)')
        log.append({'what': 'counter', 'id': fl.hexid(DUTCH_COURAGE), 'label': 'Dutch Courage', 'type': 'liquor',
                    'from': 'counted as a convenience store', 'to': 'counted as a liquor store'})
    if new_vault:
        for typ, n in new_vault.items():
            q = TYPES[typ][0]
            bump('robbedvaultsunique', q, n, '%s: vaults hit' % TYPES[typ][2])
            bump('robbedvaults', q, n, '%s: vaults robbed' % TYPES[typ][2])
        total = sum(new_vault.values())
        bump('robbedvaultsunique', 0, total, 'Vaults hit')
        bump('robbedvaults', 0, total, 'Vaults robbed')
    for added, uniq, plain, what in ((new_tills, 'robbedtillsunique', 'robbedtills', 'registers'),
                                     (new_safes, 'robbedsafesunique', 'robbedsafes', 'safes')):
        if not added:
            continue
        raised = 0
        for typ, n in added.items():
            q, label = TYPES[typ][0], TYPES[typ][2]
            u = bump(uniq, q, n, '%s: %s taken' % (label, what))
            p = st.value(plain, q)
            if p is None:
                raise fl.FeatureError('layout_changed')
            if p < u:                                       # repeats included, so never below the unique count
                st.set(plain, q, u, '%s: %s robbed' % (label, what))
                raised += u - p
        bump(uniq, 0, sum(added.values()), 'Locations with %s taken' % what)
        if raised:
            bump(plain, 0, raised, '%s robbed' % what.capitalize())
    for key in LINE_ORDER:                                  # cached 100% rows of the checklist lines
        label, of, (base, qual), pq, _, _ = LINES[key]
        if pq is None:
            continue
        cnt = st.value(base, qual)
        if st.row(TP, pq) is None or cnt is None:
            raise fl.FeatureError('layout_changed')
        st.set(TP, pq, fl.pct32(cnt, of), '%s, part of 100%% completion' % label.capitalize())
    checklist.refresh_overall(st)
    if (choice or {}).get('stats'):
        _robbery_stats(st, choice['stats'], log)

    # Discovery text: flag tokens in place, new entries appended; applied from the end backwards
    if appends:
        close = arr_e - 1                                   # index of ']'
        joined = b','.join(appends)
        edits.append((close, close, (b',' + joined) if fs else joined))
    edits.sort(key=lambda x: -x[0])
    last = len(t) + 1
    for a, z, new in edits:
        if z > last:
            raise fl.FeatureError('layout_changed')
        t = t[:a] + new + t[z:]
        last = a
    json.loads(t)
    txt, slog = st.apply()
    if not edits and not appends and not slog:
        return b, log
    s.set_text(SEC_DISC, t)
    if slog:
        s.set_text(fl.STATS, txt)
    return s.build(), log + slog


def _robbery_stats(st, stats, log):
    """Cash stolen, total take, and the fast-food counter, on rows the save already has.
    Fast-food FlagState is not written: a PS5 load removed entries stored as 0x80080."""
    if not isinstance(stats, dict) or set(stats) - {'cash', 'take', 'fastfood'}:
        raise fl.FeatureError('bad_request')
    if 'cash' in stats:
        cash = stats['cash']
        if isinstance(cash, bool) or not isinstance(cash, (int, float)):
            if not isinstance(cash, dict):
                raise fl.FeatureError('bad_request')
            pairs = []
            for typ, amount in cash.items():
                if typ not in TYPES or isinstance(amount, bool) or not isinstance(amount, (int, float)):
                    raise fl.FeatureError('bad_request')
                pairs.append((TYPES[typ][0], TYPES[typ][2], amount))
        else:
            pairs = [(TYPES[t][0], TYPES[t][2], cash) for t in TYPES]
        for qual, label, amount in pairs:
            if st.set('robbedcashvalue', qual, amount, '%s: cash stolen' % label):
                log.append({'what': 'cash_stolen', 'type': label, 'to': amount})
            else:
                log.append({'what': 'cash_stolen_missing', 'type': label})
    if 'take' in stats:
        take = stats['take']
        if isinstance(take, bool) or not isinstance(take, (int, float)):
            raise fl.FeatureError('bad_request')
        if st.set('lifetimemoneyearned', 'robberies', take, 'Total robbery take'):
            log.append({'what': 'robbery_take', 'to': take})
        else:
            log.append({'what': 'robbery_take_missing'})
    if 'fastfood' in stats:
        n = stats['fastfood']
        if isinstance(n, bool) or not isinstance(n, int):
            raise fl.FeatureError('bad_request')
        qual = OTHER_TYPES['fastfood'][0]
        if st.set(FULLYHIT, qual, n, 'Fast food joints fully hit'):
            log.append({'what': 'fastfood_counter', 'to': n})
        else:
            log.append({'what': 'fastfood_counter_missing'})
        log.append({'what': 'fastfood_flags_not_written',
                    'note': 'A PS5 load removed fast-food FlagState entries written as 0x80080. The counter is set. The flags are not.'})
