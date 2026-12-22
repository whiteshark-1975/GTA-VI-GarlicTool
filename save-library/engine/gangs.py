# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Gang operations: the 100% checklist line 'GANG OPERATIONS CLEARED x / 39' and the PROGRESS / GANGS pages
(Save Garage feature module; apply() is a COUNTER-ONLY experiment, and since 1.51.0 the experimental 'Clear gang
operations already found').

Clearing gang operations in general is not offered (see WHY NOT EDITABLE). Since 1.51.0 one safe subset is (THE SAFE
SUBSET, from pull request #128 by NexusRisen, tested on a PS5 by him): an operation the game has registered and the
player has found, with nothing seen there left to take, cleared in all three places. apply()'s counter_only only sets
the counter and the percentage, as the 100% saves show.
read() maps every operation, what is done and what is left, so they can be played, and which ones the clear offers.

WHERE IT LIVES (three sections that agree in every one of the 20 saves)
  * Stats 0635cbd9, one owner per location (44 owners: 35 compound*, 6 front*, bankdruthers, bankfleecavcia):
    ganglocationdiscovered, ganglocationcleared (bool), successfulhits, uniqueitemsfound, and per item slot
    (qualifiers 1a4b1e08, 28c1baf5, 76fb5767, 8544f3fa) 0e3a164e = item taken and 6112a557 = the item's label hash
    ('Safe', 'Custom weapon', 'Crowex Watch', 'Custom vehicle'..., set when the item is seen).
    Per gang (qualifier) and allgangs: ganglocationsdiscovered, ganglocationscleared, successfulhits, uniquehits,
    uniqueitemsfound, valuestolen ('OPERATION GOODS STOLEN'), uniqueencounters ('ENCOUNTERS'), kills ('MEMBERS
    KILLED'); successfulhits.allgangs/withpartner is 'GANG OPERATIONS HIT TOGETHER'. totalprogressmade.allgangs =
    pct32(cleared, 39), weight 3 in the 100% figure. The checklist line reads ganglocationscleared.allgangs.
    In all 20 saves every per-gang and allgangs counter equals the sum of its locations (1,000 checks).
  * Enterprises dee848ca Data[]: one record per location the game has registered (21 of the 44 in the 67.5% save,
    plus a record 932cc5e2 that is no stats owner), Id = the owner hash. Status bits: 0x10 discovered, 0x80 hit,
    0x800 cleared (each equals the stats row in all 20 saves; the 100% save has one location cleared everywhere with
    0x80 but no successful hit, so a cleared location's 0x80 is not checked against successfulhits), 0x04 = tip
    received (TipId set); 0x400 is set only in
    the save right after a location was discovered or cleared. TasksUnlocked = discovered; Tasks[] {Id, Progress,
    IsResolved}; Visit/Engaged/Attacked/Robbed/Cooldown/Recovery/Restock timestamps. GangsData[15] {Id, IsKnown}:
    the 9 known gangs are the 9 on the GANGS page.
  * Discovery 940e954d: FlagState per location (0x100 tip marker, 0x200 discovered, 0x80 cleared; 0x400 and 0x800
    only right after a change), and one map category per gang whose bits are the gang's known locations (tipped or
    discovered); a complete category moves to the Discovered list (Guardia Brothers at A1).
  The Kingfishers page of the 67.5% save is reproduced row for row: OPERATIONS DISCOVERED 2 / 3 (stats 2, map
  category size 3), OPERATIONS CLEARED 1 / 3, OPERATION GOODS STOLEN $1,122, ENCOUNTERS 10, MEMBERS KILLED 47.

WHAT THE GAME WRITES WHEN AN OPERATION IS CLEARED (A3 -> A4, the Emerald Springs gas station meth front, found
and cleared in one visit; A0 -> A1 the Kolt bowling alley is the same)
  * stats: ganglocationdiscovered and ganglocationcleared false -> true, successfulhits 0 -> 1, uniqueitemsfound
    0 -> 1, 0e3a164e.28c1baf5 true and 6112a557.28c1baf5 = 'Safe'; criminal and allgangs: discovered +1, cleared
    +1, successfulhits +1, uniquehits +1, uniqueitemsfound +1, valuestolen +8,369; uniqueencounters and kills;
    totalprogressmade.allgangs 7.692308 -> 10.256411 and the overall figure.
  * Enterprises: a new Data record, Status 3262 (0xcbe; 2238 = 0x8be at the next save), TipId c9e1fd05, one Task
    92fca29d resolved, all timestamps.
  * Discovery: FlagState 1920 (0x780; 0x380 later) and the 'fronts' category bit.
  * Cooldowns (749dffa7): the location id joins CooldownGroups.Names with an expiry time (also seen for the Kolt
    docks at A0, the car theft ring at A3 and the Kingfishers breeding camp in B7b, each right after a visit).
  * What the location held: at the bowling alley the three items were a Crowex watch, a custom weapon (the kit
    weaponkit_shotgun_pumpaction_reward_kolt_01 was collected in the same interval) and an office safe.
  What exactly makes a location 'cleared' is game logic. The four cleared ones have every seen item taken and every
  Task resolved; the clubhouse, staging point and fish warehouse each have an item or Task left. The Kolt stash
  house has its one seen item taken and its one Task resolved and is still not cleared. The guides say a location is
  cleared when all of its key valuables are looted, so the stash house holds a valuable not found yet. The staging
  point's custom vehicle is 'taken' while its Task (Progress 1) is unresolved, so a custom vehicle probably has to be
  driven away or delivered (weak).

WHY NOT EDITABLE
  * 23 of the 44 locations have no Enterprises record at all; their TipId, Task ids, item slots and item types are
    not in the save. A clear would have to invent them.
  * Setting only the stats would break the three-way agreement that holds in every game-written save: the map and
    the operation itself would still be active, the unique items (custom weapons, custom vehicles, watches, safe
    cash) would never be given, and clearing it later for real would count it again (allgangs past 39, a gang past
    its total).
  * Gang operations feed other things the save cannot show: the 'Pest Control' trophy (rob an operation of each
    gang), the partner photo filter (tracker b0f97f25 in Challenges, 'Clear 25 gang operations with your partner'),
    and the tips that come from contacts.
  A counter-only edit of ganglocationscleared.allgangs is possible through the stats editor and changes the screen,
  but completes nothing and would be pushed past 39 by later real clears.

THE SAFE SUBSET (1.51.0, 'Clear gang operations already found'; experimental)
  Pull request #128's follow-up (NexusRisen, commit 138ed4c) syncs a clear across Enterprises, the map flags and the
  stats for the operations that have an Enterprises record, and he tested it on a PS5 (Dec 2026): the save loads,
  read() reads every location in step, and a second write changes nothing. Checked here against the game-written saves
  (41 saves, 9 players): every cleared record holds Status 0x8be (tip received) or 0x8ba (0x83e once, no hit) with
  TasksUnlocked, map flags 0x380 or 0x280, stats discovered and cleared, and every item seen there taken; a resolved
  Task always has Progress 1. Each objection above has an answer for that subset only:
  * the record and its TipId, Tasks and item slots are the game's own (a record is never made up), so nothing is
    invented;
  * the three places are written together and read back in step (inSync), and the per-gang and allgangs counters are
    raised to the recount of the locations (never lowered: a counter an earlier counter-only pick filled stays), so a
    later real clear has nothing left to count;
  * only operations the player has found are offered: discovered in all three places (stats, Status 0x10 with
    TasksUnlocked, map flag 0x200), and every item seen there already taken, so no seen item is lost. Valuables not
    found yet there are not given.
  Written: Status | 0x8ba without 0x400 (the tip bit kept), every Task IsResolved with Progress 1, map flags | 0x80
  without 0x400 and 0x800 (the settled 0x380 / 0x280), stats ganglocationcleared true and successfulhits at least 1,
  the counters recounted, totalprogressmade.allgangs = pct32(cleared, 39) and the overall figure. Nothing else: no
  record, map flag or category is added, IsKnown, Cooldowns and the gang's map category stay as they are (a category's
  bits are the gang's known locations, set when one is tipped or found, and a found location's gang is known in every
  save checked).
  Refused (clearWhy): not one of the 39 (not_counted), no Enterprises record (no_record: the 23 above), not found
  (not_found: a tip or a record the game made before the player got there), any of the three places out of step
  (out_of_step), or an item seen there not taken (items_left: pick it up). Not taken from the pull request: records
  that are only tipped or registered (his write cleared any registered record and appended map flags for those without
  one; NexusRisen's own PS5 reload found the game prunes Discovery.FlagState entries written ahead of the story),
  completing gang map categories, and setting IsKnown.
  Issue #116: a hideout stuck on a luxury watch already owned (hideoutwatches.py, LOCATION_GARMENT, the character owns
  that garment) is offered too, as the only item left; its clear also marks the watch slot taken (0e3a164e) and counts
  it (uniqueitemsfound for the location, the gang and allgangs), as the pickup records it. It is the other way out of
  that bug: the watch is kept in the wardrobe, and the hideout watch repair has nothing left to do there.
  1.52.1: also a hideout whose watch garment isn't mapped (Watson Bay Safehouse) when both characters own every
  game-written watch of its brand (hideoutwatches.py UNMAPPED HIDEOUTS; watch116Basis 'brand', else 'known').
  1.55.0, KEY MARKED (watch116Basis 'key'): also a hideout whose one item left is its luxury watch while that watch's
  collectible key is already marked found (collectibles2 HIDEOUT WATCHES: in 115 game-written saves the key is found
  exactly when the hideout's watch slot is taken, and a key marked first stops the pickup registering). The clear takes
  the slot as for the others, which puts the pair back the way the game writes it; the watch garment isn't added (the
  player may have removed it following the watch repair). lulu1125088's Southside Trap House (#116, 7 Dec 2026) is
  this case: after she removed the watches the repair listed, neither the garment nor the brand rule could offer it.
  ROBBED AND RECOVERING (1.55.0, the same save): her Southside Trap House record holds Status 0x23e, the hit bit 0x80
  gone while successfulhits is 1, with RobbedTimestamp and RecoveryTimestamp set. Five game-written records in five other
  saves (an import garage, a recording studio, the gas station meth front twice, the sneaker front) hold the same:
  robbed, not cleared, an item left, recovery set, the bit dropped. So that pairing is in step (hit_in_step) instead of
  out_of_step, which had kept the hideout out of the clear (1.54.0 too). 0x200 is in no other record of the 87 saves
  checked (1,670 records) and on no cleared one, so the clear drops it with 0x400 and writes the settled 0x8be.
  Not tested: what the map icons show afterwards, whether a custom weapon or vehicle a cleared location would have given
  is still given, the Pest Control trophy and the partner filter.

PALMER (1.57.0, Discord 'crowex octane elite', PS5, Save Garage 1.56.0): a player's Palmer Fishing Warehouse Crowex Octane
'Elite' never registered after picking it up, the hideout watch page said the watch wasn't in the wardrobe, and the clear
didn't offer the hideout. The tables were right: the owner compoundlapolillanegrafishwarehouse (11, Palmer Fishing
Warehouse), its watch slot 28c1baf5 ('Crowex Watch', 0368ccbe), the garment Lucia's garment_s01_watchcrowex_fr1_002_001
(147077f4, Crowex Octane 'Elite' (Gold & Black)) and its key crowex009 hold in all 51 distinct saves checked that have
the slot taken, and A4 -> A5 shows the pickup: the slot taken, uniqueitemsfound +1, the garment and the key found together.
(The ten Crowex try-on colours of 1.57.0 are other items, never in a hideout: no save holds them.) What kept it out:
  * neither old basis fits a mapped hideout whose garment isn't owned and whose key isn't found, so nothing offered it;
  * Palmer also holds a Safe that 43 of those saves leave untaken, and with any other item left the clear refuses it
    (items_left), while the page gave the brand advice, which is only for an unmapped hideout.
So: a basis 'give' (_watch_basis): a mapped hideout, its one watch the only item left, the garment not owned and the key
held not found. The clear then also writes what the pickup writes besides the slot: the garment (items.apply) and the key
(collectibles2 'watches', with its counters). It is never part of 'all': only picked on its own, since the save can't
tell a pickup that didn't register from one not tried yet. Every hideout whose watch the clear takes also gets its key
marked when the save holds it not found (the pairing above; 115 game-written saves). A location with a watch and other
items left gets watchAfter, the basis it will have once the others are taken, and watchMapped, so the page says which.
Not tested on a PS5: the garment and key written by the clear.

WHICH 39 COUNT (settled in round 16)
  PowerPyx lists the 39 by gang in the game's menu order, with their map names: Kingfishers 3, Kolt & Associates 5,
  M7 2, La Polilla Negra 2, Final Chapter 4, San4San 5, PTT Youngin$ 2, Guardia Brothers 3, Other criminals 13 (TOTALS).
  Every map name is in the game text, and the game's own descriptions tie each one to a stats owner (MAP_NAMES), e.g.
  'Kolt & Associates move prescription meds through the Brooks Boatworks docks' for compoundkoltandassociatesdocks,
  'A criminal group use the Chatfield Storage & Logistics dock to move high-end, stolen vehicles' for the car theft ring.
  The five owners that do not count (NOT_COUNTED): the Kingfishers stilt house (only a label in the game text, no
  description; the Kingfishers map category holds 3), e6902700 (no name; the five Kolt operations map one to one onto
  the five named Kolt owners), the PTT Illegal Goods Store (Ultimate Edition bonus; PowerPyx: 'not needed for the 100%
  completion', 'the in-game progress gangs menu only tracks 2'), and the two banks.
  The map categories hold 41 locations (Other criminals 10, Fronts 5, Kolt 5, Final Chapter 4, San4San 4, Kingfishers 3,
  PTT Youngin$ 3, Guardia Brothers 3, La Polilla Negra 2, M7 2): fronts sit in their own category except the Final
  Chapter biker bar, the PTT category includes the bonus store, and Other criminals has one map location that is not
  among the 39. So the GANGS page totals ('of') come from TOTALS, not from the category sizes, which differ for San4San
  (4), Other criminals (10) and PTT (3). Kingfishers 3 is on screen at 67.5%; the other totals are the guide's.
  'Cleared' means every key valuable of the location looted (PowerPyx, GTABase: the map icon shows how many it holds).
  In the save each found valuable becomes an Enterprises Task; the four cleared locations have all of theirs resolved.

NAMES
  7fc09fac = frontcriminalbarbershopdrugs (brute force, then confirmed in 1.50.0: someasshole's TwistIt research names the
  owner FrontCriminalBarberShopDrugs, and it hashes to 7fc09fac). Its location is confirmed as one of the 39: PowerPyx's
  'Backroom Weed Front', and the game text has 'Barbershop Weed Front' and the internal-style 'Front Barbershop Weed'
  (like 'Criminal Gas Station Meth' for frontcriminalgasstationmeth). e6902700 has no name: the earlier weak crack
  'compoundkoltarmadillotycoon' was rejected in round 16 (no 'Tycoon' anywhere in the game text; a rerun of the grammar
  hit the hash with two different strings). Its gang is unknown. Qualifier 9386ea4c is M7 (its category and counter
  moved with the M7 junkyard) and 0f9c45d3 is PTT Youngin$ (its category got both PTT compounds when they were tipped).
  Hints come from the game's own descriptions, matched by place words; check them in game.

WATCHES (1.50.0, issue #116; research only, nothing written)
  Hideouts hold luxury watches as loot: item labels 6a3946ae, 0368ccbe, b0f0574a and 9654ebf3 "Crowex Watch",
  cf04c5b9 "Blanc & Giroux Watch" and b92fdddb "Novak Watch" (game text table 0898). The issue's save: the player
  picked up the watch on the second floor of a small Guardia Brothers hideout, yet Casa Guardia
  (compoundguardiabrothersstagingpoint) has its watch slot 76fb5767 (b0f0574a) not taken, its other three items taken
  ("Upstairs Safe" among them), 3 of 4 Tasks resolved, Status 190 (0xbe: discovered and hit, not cleared) and map flags
  0x300, all three places in step. So the save records no pickup. Both characters already owned the luxury watches
  (Lucia 10 of her 14 garment_s01_watch* garments, Jason 9 of 12, several only ever seen in edited saves), the
  Crowex fr1_000_001 among them, which Lucia holds in every save checked with Casa Guardia's watch taken (four
  playthroughs) and in no game-written save without it. In
  game-written saves the watches a character owns come with the hideout watches taken; no save shows a pickup while
  the watch was already owned, so whether owning it first stops the pickup counting is not proven. A repair would
  have to take the item (0e3a164e), count it (uniqueitemsfound for the location, the gang and allgangs), resolve its
  Task and then clear the location in all three places, which WHY NOT EDITABLE rules out without a game-written
  before and after of that pickup. The bulk adds leave the watches out by default since 1.50.0 (tag 'watch').
  1.51.0: hideoutwatches.py offers the other repair, (a) on board card gta-main-58: take the owned watch garment
  out of the wardrobe so the pickup can give it again (which hideout gives which garment is mapped there). Nothing
  here is written by it.

RISK: read() none; apply() counter_only experimental; clear_found experimental (tested on a PS5 by NexusRisen).
"""
import json

import featurelib as fl
import gangloot

FEATURE = 'gangs'
SEC_ENTERPRISES = 0xdee848ca
SEC_DISCOVERY = 0x940e954d
OF = 39
STORY = 'story000'
K_DATA, K_GANGS, K_ID, K_STATUS = fl.key('Data'), fl.key('GangsData'), fl.key('Id'), fl.key('Status')
K_TASKS, K_TASK_RESOLVED, K_TASK_PROGRESS, K_TIP = fl.key('Tasks'), fl.key('IsResolved'), fl.key('Progress'), fl.key('TipId')
K_KNOWN = fl.key('IsKnown')
K_DISCOVERED, K_CATS, K_NAME, K_BITS = fl.key('Discovered'), '$0x713b0597', fl.key('Name'), fl.key('Discovered')
K_FLAGSTATE, K_STATEFLAGS = fl.key('FlagState'), fl.key('StateFlags')
K_ROBBED, K_RECOVERY = fl.key('RobbedTimestamp'), fl.key('RecoveryTimestamp')

ST_TIP, ST_DISCOVERED, ST_HIT, ST_CLEARED = 0x04, 0x10, 0x80, 0x800
FS_CLEARED, FS_TIP, FS_DISCOVERED = 0x80, 0x100, 0x200

# key, stats qualifier, name on the GANGS page / in the game text, Discovery map category
GANGS = (
    ('kingfishers', fl.joaat('kingfishers'), 'Kingfishers', fl.joaat('kingfishers')),
    ('koltandassociates', fl.joaat('koltandassociates'), 'Kolt & Associates', fl.joaat('koltandassociates')),
    ('finalchapter', fl.joaat('finalchapter'), 'Final Chapter', fl.joaat('finalchapter')),
    ('san4san', fl.joaat('san4san'), 'San4San', fl.joaat('san4san')),
    ('guardiabrothers', fl.joaat('guardiabrothers'), 'Guardia Brothers', fl.joaat('guardiabrothers')),
    ('lapolillanegra', fl.joaat('lapolillanegra'), 'La Polilla Negra', fl.joaat('lapolillanegra')),
    ('m7', 0x9386ea4c, 'M7', 0x9386ea4c),
    ('ptty', 0x0f9c45d3, 'PTT Youngin$', 0x0f9c45d3),
    ('criminal', fl.joaat('criminal'), 'Other criminals', fl.joaat('othercriminals')),
)
FRONTS_CATEGORY = fl.joaat('fronts')
ALL = fl.joaat('allgangs')
# Map category sizes ($bits) seen in this console's saves, for saves where a category has no record yet. Guardia
# Brothers' record was already complete (moved to Discovered) in every save that has it: 3 = its three locations,
# all tipped in the interval in which the category completed.
CATEGORY_SIZES = {fl.joaat('kingfishers'): 3, fl.joaat('koltandassociates'): 5, fl.joaat('finalchapter'): 4,
                  fl.joaat('san4san'): 4, fl.joaat('guardiabrothers'): 3, fl.joaat('lapolillanegra'): 2, 0x9386ea4c: 2,
                  0x0f9c45d3: 3, fl.joaat('othercriminals'): 10, FRONTS_CATEGORY: 5}

# owner name (stats), gang key or None, kind, label, hint from the game text (None when no description matched)
LOCATIONS = (
    ('compoundkingfishersbreedingcamp', 'kingfishers', 'compound', 'Breeding Camp', 'lakeside RV park (Sunrise RV Park) on Cottonmouth Lake'),
    ('compoundkingfishersfishingshacks', 'kingfishers', 'compound', 'Fishing Shacks', 'island shacks receiving cocaine by seaplane'),
    ('compoundkingfishersseedymotel', 'kingfishers', 'compound', 'Seedy Motel', 'dilapidated motel on the edge of the wildlife preserve (Pelican Valley)'),
    ('compoundkingfishersstilthouse', 'kingfishers', 'compound', 'Stilt House', None),
    ('compoundkoltabandonedhotel', 'koltandassociates', 'compound', 'Abandoned Hotel', 'derelict hotel in Port Gellhorn'),
    ('compoundkoltandassociatesdocks', 'koltandassociates', 'compound', 'Docks', 'docks in Port Gellhorn'),
    ('compoundkoltbowlingalley', 'koltandassociates', 'compound', 'Bowling Alley', 'abandoned Kingpin Bowling alley'),
    ('compoundkoltstashhouse', 'koltandassociates', 'compound', 'Stash House', 'small house in Port Gellhorn'),
    ('compoundkoltworkvangarage', 'koltandassociates', 'compound', 'Work Van Garage', 'June Warehouse, where the pill vans are kept (Port Gellhorn)'),
    (0xe6902700, None, 'compound', 'Unnamed location', None),
    ('compoundfinalchaptercarwash', 'finalchapter', 'compound', 'Car Wash', "Hog Stars garage behind Big Joe's Car Wash, Ambrosia"),
    ('compoundfinalchapterclubhouse', 'finalchapter', 'compound', 'Clubhouse', 'large compound beyond a vehicle graveyard'),
    ('compoundfinalchaptermethfacility', 'finalchapter', 'compound', 'Meth Facility', 'rural meth facility near Bellville'),
    ('frontfinalchapterbikerbar', 'finalchapter', 'front', 'Biker Bar (front)', 'biker bar near Ambrosia / Lake Leonida'),
    ('compoundsan4sandrughouse', 'san4san', 'compound', 'Drug House', 'house in La Perle'),
    ('compoundsan4sanimportgarage', 'san4san', 'compound', 'Import Garage', 'old auto body shop in La Perle'),
    ('compoundsan4sanrecordingstudio', 'san4san', 'compound', 'Recording Studio', 'run-down recording studio in Stockyard'),
    ('compoundsan4santowerblock', 'san4san', 'compound', 'Tower Block', 'apartment complex in Rockridge'),
    ('frontsan4sanrareshoes', 'san4san', 'front', 'Rare Shoes (front)', None),
    ('compoundguardiabrothersboatyard', 'guardiabrothers', 'compound', 'Boatyard', 'boatyard on Northbrook Drive, Little Cuba'),
    ('compoundguardiabrothersdistributioncenter', 'guardiabrothers', 'compound', 'Distribution Center', 'Saber Shipping yard / industrial facility in Balsero'),
    ('compoundguardiabrothersstagingpoint', 'guardiabrothers', 'compound', 'Staging Point', 'run-down building in Little Cuba'),
    ('compoundlapolillanegrafishwarehouse', 'lapolillanegra', 'compound', 'Fish Warehouse', None),
    ('compoundlapolillanegrasafehouse', 'lapolillanegra', 'compound', 'Safe House', 'secluded, heavily fortified compound'),
    ('compoundm7junkyard', 'm7', 'compound', 'Junkyard', 'Nova Auto junkyard on the edge of Hamlet'),
    ('compoundm7weedgrow', 'm7', 'compound', 'Weed Grow', 'hydroponic tents in the woods outside Millport'),
    ('compoundpttyabandonedcommunitycenter', 'ptty', 'compound', 'Abandoned Community Center', 'Kamar Devon community center, Southside'),
    ('compoundpttyhouselockup', 'ptty', 'compound', 'House Lockup', None),
    ('compoundpttyillegalgoodsstore', 'ptty', 'compound', 'Illegal Goods Store', None),
    ('compoundcriminalcartheftring', 'criminal', 'compound', 'Car Theft Ring', None),
    ('compoundcriminaldrugkingpin', 'criminal', 'compound', 'Drug Kingpin', None),
    ('compoundcriminalecstasygarage', 'criminal', 'compound', 'Ecstasy Garage', 'ecstasy lab behind a garage door in Ocean Beach'),
    ('compoundcriminalgraffitilab', 'criminal', 'compound', 'Graffiti Lab', None),
    ('compoundcriminalindustrialweedgrow', 'criminal', 'compound', 'Industrial Weed Grow', 'factory in North Mariana County'),
    ('compoundcriminalmushroomgrow', 'criminal', 'compound', 'Mushroom Grow', 'remote farm in Frogswater'),
    ('compoundcriminalnarcoboatrunner', 'criminal', 'compound', 'Narco Boat Runner', None),
    ('compoundcriminalvehiclechopshop', 'criminal', 'compound', 'Vehicle Chop Shop', 'chop shop in a towing lot in Salton'),
    ('compoundcriminalweaponsexport', 'criminal', 'compound', 'Weapons Export', 'secure storage compound in Balsero'),
    ('frontcriminalcigarimport', 'criminal', 'front', 'Cigar Import (front)', 'back room of a liquor store in La Perle'),
    ('frontcriminalexoticanimals', 'criminal', 'front', 'Exotic Animals (front)', 'liquor store in Key Lento'),
    ('frontcriminalgasstationmeth', 'criminal', 'front', 'Gas Station Meth (front)', 'gas station in Emerald Springs'),
    (0x7fc09fac, 'criminal', 'front', 'Barbershop Drugs (front)', 'the game text has a "Barbershop Weed Front"'),
    ('bankdruthers', None, 'bank', 'Bank (Druthers)', None),
    ('bankfleecavcia', None, 'bank', 'Bank (Fleeca VCIA)', None),
)
CRACKED = {0x7fc09fac: ('frontcriminalbarbershopdrugs', 'confirmed')}
# operations per gang on the GANGS pages (PowerPyx's 39; they sum to the checklist's 39)
TOTALS = {'kingfishers': 3, 'koltandassociates': 5, 'm7': 2, 'lapolillanegra': 2, 'finalchapter': 4, 'san4san': 5, 'ptty': 2,
          'guardiabrothers': 3, 'criminal': 13}
# owner -> (number in the game's menu order as PowerPyx lists it, name on the map), for the 39 that count
MAP_NAMES = {
    'compoundkingfishersfishingshacks': (1, 'Fishing Shacks'), 'compoundkingfishersbreedingcamp': (2, 'Sunrise RV Park'),
    'compoundkingfishersseedymotel': (3, 'Manatee Motel'), 'compoundkoltbowlingalley': (4, 'Kingpin Bowling'),
    'compoundkoltworkvangarage': (5, 'June Warehouse'), 'compoundkoltabandonedhotel': (6, 'La Cascara Motel'),
    'compoundkoltandassociatesdocks': (7, 'Brooks Boatworks'), 'compoundkoltstashhouse': (8, 'Stash House'),
    'compoundm7junkyard': (9, 'M7 Compound'), 'compoundm7weedgrow': (10, 'Weed Grow'),
    'compoundlapolillanegrafishwarehouse': (11, 'Palmer Fishing Warehouse'), 'compoundlapolillanegrasafehouse': (12, 'Watson Bay Safehouse'),
    'compoundfinalchaptermethfacility': (13, 'Farm Fix Meth Lab'), 'frontfinalchapterbikerbar': (14, 'Biker Hideout'),
    'compoundfinalchaptercarwash': (15, 'Hog Stars Garage'), 'compoundfinalchapterclubhouse': (16, 'Irons Building Supply'),
    'compoundsan4sanrecordingstudio': (17, 'Sound4Sound Studio'), 'compoundsan4sandrughouse': (18, 'La Perle Trap House'),
    'frontsan4sanrareshoes': (19, 'Illegal Sneaker Trade'), 'compoundsan4sanimportgarage': (20, "JanJak's Garage"),
    'compoundsan4santowerblock': (21, 'Parlor Apartments'), 'compoundpttyhouselockup': (22, 'Southside Trap House'),
    'compoundpttyabandonedcommunitycenter': (23, 'Kamar Devon Community Center'), 'compoundguardiabrothersboatyard': (24, 'Saber Shipping Yard'),
    'compoundguardiabrothersstagingpoint': (25, 'Casa Guardia'), 'compoundguardiabrothersdistributioncenter': (26, 'Saber Shipping Facility'),
    'frontcriminalexoticanimals': (27, 'Exotic Animals Front'), 'compoundcriminalgraffitilab': (28, 'Mill Station Radar Base'),
    'compoundcriminalindustrialweedgrow': (29, 'Industrial Weed Grow'), 'compoundcriminalvehiclechopshop': (30, 'Slator Towing Inc'),
    'compoundcriminalweaponsexport': (31, 'Leonida Carrier Warehouse'), 'frontcriminalcigarimport': (32, 'Cigar Import Front'),
    'compoundcriminalcartheftring': (33, 'Chatfield Storage & Logistics'), 'compoundcriminalecstasygarage': (34, 'Ocean Beach Lab'),
    'compoundcriminaldrugkingpin': (35, 'Vespucci Mansion'), 'frontcriminalgasstationmeth': (36, 'Gas Station Meth Front'),
    'compoundcriminalmushroomgrow': (37, 'Walker Farm'), 0x7fc09fac: (38, 'Backroom Weed Front'),
    'compoundcriminalnarcoboatrunner': (39, 'Carter Mining Boathouse'),
}
# the five stats owners that are not among the 39: (name to show, why)
NOT_COUNTED = {
    'compoundkingfishersstilthouse': ('Kingfishers Stilt House', 'Not one of the 39: no description in the game text, probably cut.'),
    0xe6902700: ('Unnamed location', 'Not one of the 39: no name in the game text.'),
    'compoundpttyillegalgoodsstore': ('Illegal Goods Store', 'Not one of the 39: Ultimate Edition bonus, not needed for 100%.'),
    'bankdruthers': ('Bank (Druthers)', 'Not a gang operation.'),
    'bankfleecavcia': ('Bank (Fleeca VCIA)', 'Not a gang operation.'),
}
_MAP = {(k if isinstance(k, int) else fl.joaat(k)): v for k, v in MAP_NAMES.items()}
_NOT = {(k if isinstance(k, int) else fl.joaat(k)): v for k, v in NOT_COUNTED.items()}

SLOTS = (0x1a4b1e08, 0x28c1baf5, 0x76fb5767, 0x8544f3fa)
B_SLOT_TAKEN, B_SLOT_ITEM = 0x0e3a164e, 0x6112a557
ITEM_LABELS = {0x6a3946ae: 'Crowex Watch', 0x0368ccbe: 'Crowex Watch', 0x15c91700: 'Custom weapon', 0x06986915: 'Custom vehicle',
               0xe5b9646b: 'Unique Variant', 0xc8134591: 'Office Safe', 0x3825210a: 'Safe', 0x15475845: 'Safe', 0x4397cd0d: 'Safe',
               0x83e256d7: 'Locked Safe', 0x5a21ff87: 'Closet Safe', 0x128d726e: 'Upstairs Safe',
               # 1.50.0 (issue #116): the other labels the issue's save holds, from the game text (table 0898)
               0xb0f0574a: 'Crowex Watch', 0x9654ebf3: 'Crowex Watch', 0xcf04c5b9: 'Blanc & Giroux Watch', 0xb92fdddb: 'Novak Watch',
               0x39929752: 'Office Safe', 0x691bceb2: 'Office Safe', 0x81ea3213: 'Office Safe', 0xf01ba75c: 'Office Safe',
               0x14992ded: 'Office Safe', 0x6cec4ead: 'Office Safe', 0xaf92fd7c: 'Dock Warehouse Safe',
               0xa39646d3: 'Lieutenant Room Safe', 0x03e1b604: 'Warehouse Safe', 0xb394172f: 'Garage Safe',
               0x4f219949: 'Locked Safe', 0x216552c8: 'Locked Safe', 0x214f74f7: 'Unique Truck', 0xf9b9ccb4: 'Custom vehicle',
               0x883fe265: 'Unique Variant',
               # 1.51.0 (issue #116): the other watch labels in the game text (table 0898), Watson Bay Safehouse's among them
               0x415c4713: 'Blanc & Giroux Watch', 0xee789964: 'Blanc & Giroux Watch', 0xf68c21a0: 'Crowex Watch',
               0x7966aa6a: 'Novak Watch'}
ITEM_LABELS.update(gangloot.TEXT_LABELS)
PER_GANG = (('discovered', 'ganglocationsdiscovered'), ('cleared', 'ganglocationscleared'), ('goodsStolen', 'valuestolen'),
            ('encounters', 'uniqueencounters'), ('membersKilled', 'kills'), ('hits', 'successfulhits'),
            ('uniqueHits', 'uniquehits'), ('itemsFound', 'uniqueitemsfound'))


def _owner(x):
    return x if isinstance(x, int) else fl.joaat(x)


def _hash(v):
    return int(v['$data'], 16) & fl.M32 if isinstance(v, dict) else v & fl.M32


def _bits(rec):
    d = rec[K_BITS]
    words = [int(w, 16) for w in d.get('$data') or []]
    v = sum(w << (32 * i) for i, w in enumerate(words))
    return bin(v).count('1'), d['$bits']


def _state(cleared, looted, discovered, tipped, registered):
    if cleared:
        return 'cleared'
    if looted:
        return 'partly looted, valuables left'
    if discovered:
        return 'discovered'
    if tipped:
        return 'tip on the map'
    if registered:
        return 'registered by the game, not discovered'
    return 'not found yet'


def hit_in_step(rec, hits, cleared):
    """Whether an Enterprises record's hit bit (0x80) agrees with the location's successfulhits stat. They are equal in
    every owner save; a location cleared in all three places may still have no successful hit counted (the 100% save's
    PTT Abandoned Community Center: 0x8be, both Tasks resolved, 2 items, map 0x380, successfulhits 0), so only a hit
    counted without the bit, or the bit on an uncleared location without a hit, is out of step.
    1.55.0 (issue #116, ROBBED AND RECOVERING): the game itself drops the bit from an uncleared location it has robbed
    and set recovering (RobbedTimestamp and RecoveryTimestamp both set), keeping successfulhits; that is in step too."""
    return (rec['hit'] == bool(hits) or (rec['hit'] and rec['cleared'] and bool(cleared))
            or (bool(hits) and not rec['hit'] and not rec['cleared'] and not cleared and bool(rec.get('recovering'))))


CLEAR_TESTED = ('NexusRisen, PS5, Dec 2026 (pull request #128): the save loads, the three places stay in step, and a '
                'second write changes nothing. Not tested: the map icons, rewards and trophies.')
TS_DISCOVERED, TS_CLEARED = 0x10, 0x800
ST_CLEAR_SET = 0x8ba                    # what every game-written cleared record holds besides its tip bit (0x8ba / 0x8be)
ST_TRANSIENT = 0x400                    # only in the save right after a change; settled saves never keep it on a clear
ST_UNSEEN_CLEARED = 0x200               # never on a cleared record (only on #116's robbed and recovering one): dropped
FS_TRANSIENT = 0xc00                    # the same for the map flags (0x780 -> 0x380)
K_TASKS_UNLOCKED = fl.key('TasksUnlocked')
WATCH_LABELS = ('Crowex Watch', 'Blanc & Giroux Watch', 'Novak Watch')


def _clear_why(counted, cleared, discovered, rec, e, f, sync, slots):
    """Why 'Clear gang operations already found' can't clear this location, or None (see WHY NOT EDITABLE, THE SAFE
    SUBSET). An item seen and not taken gives 'items_left'; read() turns it into an offer when it is only the luxury
    watch of issue #116, already owned."""
    if cleared:
        return 'cleared'
    if not counted:
        return 'not_counted'
    if e is None:
        return 'no_record'
    if not (discovered and rec['discovered'] and e.get(K_TASKS_UNLOCKED) is True and f is not None and f & FS_DISCOVERED):
        return 'not_found'
    if not sync:
        return 'out_of_step'
    if any(sl['item'] and not sl['taken'] for sl in slots):
        return 'items_left'
    return None


def _watch_keys(b):
    """{hideout stats owner: its luxury-watch collectible key (collectibles2 HIDEOUT_WATCHES) marked found (bool)} for the
    hideouts whose key the save holds, or an empty dict when that section can't be read."""
    import collectibles2 as c2                        # here: collectibles2 imports this module
    import money
    try:
        tabs = c2._tables(fl.Save(b).text(c2.SEC))
        out = {}
        for owner, w in c2.HIDEOUT_WATCHES:
            ps = tabs['U']['pos'].get(c2.WATCHES[w] & fl.M32)
            if ps:
                out[owner] = c2._entry(tabs, 'U', ps[0])[1] in (c2.DONE, c2.RETURNED)
        return out
    except (fl.FeatureError, money.SaveError, KeyError, ValueError, IndexError, TypeError):
        return {}


def _watch_keys_found(b):
    """The hideouts (stats owner names) whose luxury-watch collectible key (collectibles2 HIDEOUT_WATCHES) is marked
    found, or an empty set when that section can't be read."""
    return {o for o, found in _watch_keys(b).items() if found}


def _watch_basis(hw, owner, left, owned, keys):
    """How the clear can take this hideout's watches left (left: the slots not taken, every one a luxury watch), or None:
    'known' (its mapped garment owned), 'brand' (unmapped, both own every game-written watch of its brand), 'key' (its one
    watch's collectible key already found) or, 1.57.0 (PALMER, gangs.py), 'give' (mapped, the garment not owned and the
    key not found: the clear gives the garment and marks the key, as the game's pickup records them)."""
    if owned is not None and owner in hw.LOCATION_GARMENT:
        who, name = hw.LOCATION_GARMENT[owner]
        if hw.J(name) in owned.get(who, ()):
            return 'known'
    brands = {hw.BRANDS.get(sl['item']) for sl in left}
    if owned is not None and owner not in hw.LOCATION_GARMENT and None not in brands \
            and all(hw.brand_owned(owned, br) for br in brands):
        return 'brand'
    if len(left) == 1 and keys.get(owner) is True:
        return 'key'
    if owned is not None and owner in hw.LOCATION_GARMENT and len(left) == 1 and keys.get(owner) is False:
        return 'give'
    return None


def _watch116(b, locations):
    """Locations held back only by a luxury watch seen and not taken (issue #116, hideoutwatches.py; see _watch_basis):
    offered, and the clear takes the watch the way the pickup records it. {owner: ([slot], basis)}. A location whose
    other items left are also still there gets x['watchAfter'] = the basis it would have once they are taken (PALMER)."""
    stuck = [x for x in locations if x['clearWhy'] == 'items_left'
             and any(sl['item'] in WATCH_LABELS and not sl['taken'] for sl in x['items'] if sl['item'])]
    if not stuck:
        return {}
    import hideoutwatches as hw                       # here: hideoutwatches imports this module
    try:
        owned, _ = hw._owned(b)
    except (fl.FeatureError, KeyError, ValueError, IndexError, TypeError):
        owned = None
    keys = _watch_keys(b)
    out = {}
    for x in stuck:
        left = [sl for sl in x['items'] if sl['item'] and not sl['taken']]
        watches = [sl for sl in left if sl['item'] in WATCH_LABELS]
        basis = _watch_basis(hw, x['owner'], watches, owned, keys)
        x['watchMapped'] = x['owner'] in hw.LOCATION_GARMENT        # which watch its pickup gives is known
        if len(watches) < len(left):                  # something else seen there is left too (Palmer's safe)
            x['watchAfter'] = basis
        elif basis is not None:
            out[x['owner']] = ([sl['slot'] for sl in left], basis)
    return out


def read(b):
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    ent = fl.payload(s.text(SEC_ENTERPRISES), SEC_ENTERPRISES)
    data = {e[K_ID] & fl.M32: e for e in ent[K_DATA]}
    known = {e[K_ID] & fl.M32: bool(e[K_KNOWN]) for e in ent[K_GANGS]}
    dis = fl.payload(s.text(SEC_DISCOVERY), SEC_DISCOVERY)
    done_cats = {_hash(x) for x in dis[K_DISCOVERED]}
    cats = {_hash(r[K_NAME]): r for r in dis[K_CATS]}
    flags = {_hash(e[K_NAME]): e[K_STATEFLAGS] for e in dis[K_FLAGSTATE]}

    def stat(base, qual=0, owner=STORY):
        return st.value(base, qual, owner)

    locations, sums, in_sync = [], {}, True
    for name, gang, kind, label, hint in LOCATIONS:
        o = _owner(name)
        own = name if isinstance(name, str) else (CRACKED[o][0] if o in CRACKED else fl.hexid(o))
        counted = o in _MAP
        if counted:
            order, map_name = _MAP[o]
            why = None
        else:
            order = None
            map_name, why = _NOT[o]
            hint = why + (' ' + hint if hint else '')
        discovered, cleared = stat('ganglocationdiscovered', 0, o), stat('ganglocationcleared', 0, o)
        hits, items = stat('successfulhits', 0, o), stat('uniqueitemsfound', 0, o)
        if discovered is None or cleared is None:
            raise fl.FeatureError('layout_changed')
        slots = []
        for q in SLOTS:
            taken, item = stat(B_SLOT_TAKEN, q, o), stat(B_SLOT_ITEM, q, o)
            if taken or item:
                slots.append({'slot': fl.hexid(q), 'item': ITEM_LABELS.get(item & fl.M32, fl.hexid(item)) if item else None,
                              'taken': bool(taken)})
        e = data.get(o)
        f = flags.get(o)
        status = e[K_STATUS] if e else None
        tipped = bool((status or 0) & ST_TIP) or bool((f or 0) & FS_TIP)
        rec = None
        if e:
            tasks = e.get(K_TASKS) or []
            rec = {'status': status, 'discovered': bool(status & ST_DISCOVERED), 'hit': bool(status & ST_HIT),
                   'cleared': bool(status & ST_CLEARED), 'tip': bool(status & ST_TIP),
                   'recovering': bool(e.get(K_ROBBED)) and bool(e.get(K_RECOVERY)),
                   'tasks': {'resolved': sum(1 for t in tasks if t[K_TASK_RESOLVED]), 'of': len(tasks)}}
        sync = (rec is None and not (discovered or cleared or hits)) or (
            rec is not None and rec['discovered'] == bool(discovered) and rec['cleared'] == bool(cleared)
            and hit_in_step(rec, hits, cleared))
        if f is not None:
            sync = sync and bool(f & FS_DISCOVERED) == bool(discovered) and bool(f & FS_CLEARED) == bool(cleared)
        in_sync = in_sync and sync
        why_not = _clear_why(counted, cleared, discovered, rec, e, f, sync, slots)
        locations.append({'id': fl.hexid(o), 'owner': own,
                          'nameConfidence': CRACKED[o][1] if o in CRACKED else ('known' if isinstance(name, str) else 'unknown'),
                          'gang': gang, 'kind': kind, 'label': map_name, 'mapName': map_name if counted else None,
                          'operation': label, 'counted': counted, 'countedWhy': why, 'menuOrder': order, 'hint': hint,
                          'state': _state(cleared, hits or items, discovered, tipped, e is not None),
                          'discovered': bool(discovered), 'cleared': bool(cleared), 'hits': hits, 'itemsFound': items,
                          'items': slots, 'enterprise': rec, 'mapFlags': None if f is None else '0x%x' % f, 'inSync': sync,
                          'canClear': why_not is None, 'clearWhy': why_not})
        if gang:
            g = sums.setdefault(gang, {'discovered': 0, 'cleared': 0, 'hits': 0, 'itemsFound': 0, 'uniqueHits': 0})
            g['discovered'] += bool(discovered)
            g['cleared'] += bool(cleared)
            g['hits'] += hits
            g['itemsFound'] += items
            g['uniqueHits'] += bool(hits)

    for o, (slots_left, basis) in _watch116(b, locations).items():
        x = next(x for x in locations if x['owner'] == o)
        x.update(canClear=True, clearWhy=None, watch116=slots_left, watch116Basis=basis)
    gangs = []
    for key, q, display, cat in GANGS:
        counters = {k: stat(base, q) for k, base in PER_GANG}
        if cat in cats:
            n, size = _bits(cats[cat])
            category = {'known': n, 'size': size, 'complete': False}
        elif cat in done_cats:
            category = {'known': None, 'size': None, 'complete': True}
        else:
            category = {'known': 0, 'size': None, 'complete': False}
        mine = [x for x in locations if x['gang'] == key]
        sm = sums.get(key, {})
        if category['size'] is None:
            category['sizeSeenElsewhere'] = CATEGORY_SIZES.get(cat)
        gangs.append({'key': key, 'name': display, 'qualifier': fl.hexid(q), 'known': known.get(q),
                      'counters': counters, 'mapCategory': category,
                      'page': {'OPERATIONS DISCOVERED': counters['discovered'], 'OPERATIONS CLEARED': counters['cleared'],
                               'of': TOTALS[key], 'ofSource': "the guide's 39 (PowerPyx; Kingfishers 3 seen on screen)",
                               'OPERATION GOODS STOLEN': counters['goodsStolen'],
                               'ENCOUNTERS': counters['encounters'], 'MEMBERS KILLED': counters['membersKilled']},
                      'countersMatchLocations': all(counters[k] == sm.get(k, 0) for k in ('discovered', 'cleared', 'hits', 'itemsFound', 'uniqueHits')),
                      'locations': [x['owner'] for x in mine if x['counted']],
                      'notCounted': [x['owner'] for x in mine if not x['counted']],
                      'left': [{'label': x['label'], 'state': x['state'], 'hint': x['hint']} for x in mine if x['counted'] and not x['cleared']]})
    fronts = {'known': 0, 'size': CATEGORY_SIZES[FRONTS_CATEGORY], 'complete': FRONTS_CATEGORY in done_cats}
    if FRONTS_CATEGORY in cats:
        fronts['known'], fronts['size'] = _bits(cats[FRONTS_CATEGORY])

    total = {k: stat(base, ALL) for k, base in PER_GANG}
    all_sum = {k: sum(g.get(k, 0) for g in sums.values()) for k in ('discovered', 'cleared', 'hits', 'itemsFound', 'uniqueHits')}
    cleared = total['cleared']
    pct = stat('totalprogressmade', 'allgangs')
    expected = fl.pct32(cleared or 0, OF)
    return {'feature': FEATURE,
            'checklist': {'label': 'GANG OPERATIONS CLEARED', 'value': cleared, 'of': OF, 'shown': min(cleared or 0, OF),
                          'percent': pct, 'percentExpected': expected,
                          'percentConsistent': pct is not None and abs(pct - expected) <= max(2e-6, abs(pct) * 2e-7), 'weight': 3},
            'allGangs': dict(total, hitTogether=stat('successfulhits', ALL, 'withpartner'),
                             countersMatchLocations=all(total[k] == all_sum[k] for k in all_sum)),
            'gangs': gangs,
            'frontsCategory': fronts,
            'locations': sorted(locations, key=lambda x: (not x['counted'], x['menuOrder'] or 0)),
            'counted': {'operations': sum(1 for x in locations if x['counted']),
                        'cleared': sum(1 for x in locations if x['counted'] and x['cleared']),
                        'notCounted': [{'id': x['id'], 'label': x['label'], 'why': x['countedWhy'], 'cleared': x['cleared']}
                                       for x in locations if not x['counted']]},
            'sectionsInSync': in_sync,
            'left': OF - min(cleared or 0, OF),
            'editable': False,
            'risk': 'not offered',
            'clearFound': {'risk': 'experimental', 'tested': CLEAR_TESTED,
                           'offered': [x['id'] for x in locations if x['canClear']]},
            'why': ['A clear is written in three places (stats, Enterprises, the map), and they agree in every game-written save.',
                    '23 of 44 locations have no Enterprises record; their tip, tasks and unique items are not in the save.',
                    'The unique items (custom weapons, vehicles, watches, safe cash) would never be given, and a later real '
                    'clear would count the location again.'],
            'notes': ['Each gang page reads its stats counters; the "of" total is the gang\'s number of operations among the 39 '
                      '(PowerPyx: Kingfishers 3, Kolt 5, M7 2, La Polilla Negra 2, Final Chapter 4, San4San 5, PTT 2, Guardia 3, '
                      'Other criminals 13). Kingfishers 3 is on screen at 67.5%.',
                      'Locations are listed in the game\'s menu order under their map names; the five stats owners that are '
                      'not among the 39 come last, with the reason in their hint.',
                      'Hints are from the game\'s own descriptions, matched by place words; check them in game.']}


def _clear_found(b, want):
    """'Clear gang operations already found' (THE SAFE SUBSET in WHY NOT EDITABLE): -> (new bytes, log)."""
    import checklist
    r = read(b)
    offered = {x['id']: x for x in r['locations'] if x['canClear']}
    if want == 'all':                                   # a 'give' hideout only when picked by itself (PALMER)
        ids = sorted(i for i, x in offered.items() if x.get('watch116Basis') != 'give')
    else:
        if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
            raise fl.FeatureError('bad_request')
        ids = list(dict.fromkeys(x.lower().removeprefix('0x') for x in want))
        known = {x['id']: x for x in r['locations']}
        for i in ids:
            if i not in offered:
                x = known.get(i)
                if x is not None and x['cleared']:
                    continue                                    # cleared meanwhile: nothing to do
                raise fl.FeatureError('gang_not_offered', (x['label'] if x else i) + (': ' + x['clearWhy'] if x else ''))
        ids = [i for i in ids if i in offered]
    if not ids:
        return b, []
    todo = {int(i, 16): offered[i] for i in ids}
    s = fl.Save(b)

    # Enterprises: Status | 0x8ba without 0x400 (tip bit kept), every Task resolved with Progress 1
    et = s.text(SEC_ENTERPRISES)
    exp_ent = json.loads(et)
    arr = fl.walk(et, fl.CODE, fl.key(SEC_ENTERPRISES), K_DATA)[0]
    edits = []
    for (x, _), rec in zip(fl.elements(et, arr), exp_ent[fl.CODE][fl.key(SEC_ENTERPRISES)][K_DATA]):
        o = rec[K_ID] & fl.M32
        if o not in todo:
            continue
        new_st = (rec[K_STATUS] & ~(ST_TRANSIENT | ST_UNSEEN_CLEARED)) | ST_CLEAR_SET
        if new_st != rec[K_STATUS]:
            edits.append((*fl.member(et, x, K_STATUS), b'%d' % new_st))
            rec[K_STATUS] = new_st
        tasks = rec.get(K_TASKS) or []
        if tasks:
            tarr = fl.member(et, x, K_TASKS)[0]
            for (y, _), t in zip(fl.elements(et, tarr), tasks):
                if t[K_TASK_RESOLVED] is not True:
                    edits.append((*fl.member(et, y, K_TASK_RESOLVED), b'true'))
                    t[K_TASK_RESOLVED] = True
                if K_TASK_PROGRESS not in t:
                    raise fl.FeatureError('layout_changed')
                if t[K_TASK_PROGRESS] < 1:
                    edits.append((*fl.member(et, y, K_TASK_PROGRESS), b'1'))
                    t[K_TASK_PROGRESS] = 1
    for a, z, tok in sorted(edits, key=lambda e: -e[0]):
        et = et[:a] + tok + et[z:]

    # Discovery: the location's map flags 0x200 (| 0x100 tipped) -> | 0x80, without 0x400 / 0x800
    dt = s.text(SEC_DISCOVERY)
    exp_dis = json.loads(dt)
    arr = fl.walk(dt, fl.CODE, fl.key(SEC_DISCOVERY), K_FLAGSTATE)[0]
    edits = []
    for (x, _), e in zip(fl.elements(dt, arr), exp_dis[fl.CODE][fl.key(SEC_DISCOVERY)][K_FLAGSTATE]):
        if _hash(e[K_NAME]) in todo:
            new_f = (e[K_STATEFLAGS] & ~FS_TRANSIENT) | FS_CLEARED
            if new_f != e[K_STATEFLAGS]:
                edits.append((*fl.member(dt, x, K_STATEFLAGS), b'%d' % new_f))
                e[K_STATEFLAGS] = new_f
    for a, z, tok in sorted(edits, key=lambda e: -e[0]):
        dt = dt[:a] + tok + dt[z:]

    # Stats: cleared, one successful hit, the #116 watch taken and counted; per-gang and allgangs counters recounted
    st = fl.Stats(s.text(fl.STATS))
    for o, x in todo.items():
        lab = x['label']
        if not st.set('ganglocationcleared', 0, True, lab + ': cleared', o):
            raise fl.FeatureError('layout_changed')
        if (st.value('successfulhits', 0, o) or 0) < 1:
            st.set('successfulhits', 0, 1, lab + ': successful hits', o)
        for slot in x.get('watch116') or []:
            q = int(slot, 16)
            if not st.set(B_SLOT_TAKEN, q, True, lab + ': watch picked up', o):
                raise fl.FeatureError('layout_changed')
            st.set('uniqueitemsfound', 0, (st.value('uniqueitemsfound', 0, o) or 0) + 1, lab + ': items found', o)
    sums = {}
    for name, gang, *_ in LOCATIONS:
        if gang is None:
            continue
        o = _owner(name)
        g = sums.setdefault(gang, {'ganglocationsdiscovered': 0, 'ganglocationscleared': 0, 'successfulhits': 0,
                                   'uniquehits': 0, 'uniqueitemsfound': 0})
        hits = st.value('successfulhits', 0, o) or 0
        g['ganglocationsdiscovered'] += bool(st.value('ganglocationdiscovered', 0, o))
        g['ganglocationscleared'] += bool(st.value('ganglocationcleared', 0, o))
        g['successfulhits'] += hits
        g['uniquehits'] += bool(hits)
        g['uniqueitemsfound'] += st.value('uniqueitemsfound', 0, o) or 0
    total = {}
    for key, q, display, _ in GANGS:
        for base, n in sums.get(key, {}).items():
            total[base] = total.get(base, 0) + n
            cur = st.value(base, q)
            if cur is not None and cur < n:                 # raised to the recount, never lowered
                st.set(base, q, n, '%s: %s' % (display, base))
    for base, n in total.items():
        cur = st.value(base, ALL)
        if cur is not None and cur < n:
            st.set(base, ALL, n, 'All gangs: ' + base)
    st.set('totalprogressmade', ALL, fl.pct32(st.value('ganglocationscleared', ALL) or 0, OF),
           'Gang operations, part of 100% completion')
    if checklist.refresh_overall(st) is None:
        raise fl.FeatureError('layout_changed')
    stxt, slog = st.apply()

    s.set_text(SEC_ENTERPRISES, et)
    s.set_text(SEC_DISCOVERY, dt)
    s.set_text(fl.STATS, stxt)
    out = s.build()

    # checked: only the three sections changed, the two JSON ones exactly as worked out on the parsed original, and
    # every location cleared reads cleared and in step in all three places
    s0, s1 = fl.Save(b), fl.Save(out)
    for sec in range(len(s0.secs)):
        if s0.ents[sec][0] not in (SEC_ENTERPRISES, SEC_DISCOVERY, fl.STATS) and s0.secs[sec] != s1.secs[sec]:
            raise fl.FeatureError('verify_failed')
    if json.loads(s1.text(SEC_ENTERPRISES)) != exp_ent or json.loads(s1.text(SEC_DISCOVERY)) != exp_dis:
        raise fl.FeatureError('verify_failed')
    after = {x['id']: x for x in read(out)['locations']}
    for i in ids:
        x = after[i]
        if not (x['cleared'] and x['discovered'] and x['inSync'] and x['enterprise']['cleared']
                and x['enterprise']['tasks']['resolved'] == x['enterprise']['tasks']['of']
                and not any(sl['item'] and not sl['taken'] for sl in x['items'])):
            raise fl.FeatureError('verify_failed')
    # PALMER: what the game's pickup also records with the watch slot (A4 -> A5): the watch garment for a 'give' hideout,
    # and for every hideout whose watch this took, its luxury-watch collectible key when the save holds it not found
    import collectibles2 as c2
    import hideoutwatches as hw
    keys = _watch_keys(b)
    given, marked, extra = {}, {}, []
    for o, x in todo.items():
        if x.get('watch116Basis') == 'give':
            who, name = hw.LOCATION_GARMENT[x['owner']]
            given[o] = (who, name)
        if x.get('watch116') and keys.get(x['owner']) is False:
            marked[o] = dict(c2.HIDEOUT_WATCHES)[x['owner']]
    if given:
        import items
        out, ilog = items.apply(out, {'add': [{'owner': w, 'item': '%08x' % hw.J(n)} for w, n in given.values()]})
        extra += ilog
    if marked:
        out, clog = c2.apply(out, {'categories': ['watches'], 'watches': sorted(set(marked.values())), 'watch_items': 'skip'})
        extra += [e for e in clog if e.get('what') != 'watch_items_not_added']     # the garment is owned or given here
    if given or marked:
        after = {x['id']: x for x in read(out)['locations']}
        owned, _ = hw._owned(out)
        found = _watch_keys(out)
        if any(not after[fl.hexid(o)]['cleared'] for o in todo) \
                or any(hw.J(n) not in owned[w] for w, n in given.values()) \
                or any(found.get(todo[o]['owner']) is not True for o in marked):
            raise fl.FeatureError('verify_failed')
    log = [{'what': 'gang_clear', 'label': 'Gang operation cleared: ' + todo[int(i, 16)]['label'], 'from': '', 'to': 'cleared',
            'id': i, 'watch116': bool(todo[int(i, 16)].get('watch116')), 'confidence': 'experimental',
            **({'watchGiven': given[int(i, 16)]} if int(i, 16) in given else {}),
            **({'watchKeyMarked': marked[int(i, 16)]} if int(i, 16) in marked else {})} for i in ids]
    return out, log + slog + extra


GANG_STAT = (('goodsStolen', 'valuestolen'), ('encounters', 'uniqueencounters'), ('membersKilled', 'kills'))


def _gang_stats(b, stats):
    """Write goods stolen, encounters and members killed on gang rows the save already has.
    A flat dict applies to every gang and allgangs gets the sum. A per-gang dict writes that gang.
    0 writes 0. A missing row is left missing. -> (bytes, log)."""
    if not isinstance(stats, dict) or not stats:
        raise fl.FeatureError('bad_request')
    names = {a: base for a, base in GANG_STAT}
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    gangs = [(key, q, display) for key, q, display, _ in GANGS]
    known = {key: (q, display) for key, q, display in gangs}
    if any(k in names for k in stats):
        raw = {k: stats[k] for k in stats if k in names}
        if set(stats) - set(names):
            raise fl.FeatureError('bad_request')
        jobs = [(q, display, raw) for _, q, display in gangs]
        jobs.append((ALL, 'All gangs', None))
    else:
        jobs = []
        for key, raw in stats.items():
            if key not in known or not isinstance(raw, dict) or set(raw) - set(names):
                raise fl.FeatureError('bad_request')
            q, display = known[key]
            jobs.append((q, display, raw))
        jobs.append((ALL, 'All gangs', None))
    n = 0
    for qual, display, raw in jobs:
        fields = names if raw is None else {a: names[a] for a in raw}
        for label, base in fields.items():
            if st.row(base, qual, STORY) is None:
                continue
            new = raw[label] if raw is not None else sum(st.value(base, q, STORY) or 0 for _, q, _ in gangs)
            if isinstance(new, bool) or not isinstance(new, int):
                raise fl.FeatureError('bad_request')
            if st.set(base, qual, new, '%s: %s' % (display, label), STORY):
                n += 1
    if not n:
        return b, []
    txt, slog = st.apply()
    if not slog:
        return b, []
    s.set_text(fl.STATS, txt)
    return s.build(), slog + [{'what': 'gang_stats', 'rows': n}]


def apply(b, choice=None):
    """choice = {'counter_only': True} and/or {'clear_found': 'all' | [location ids], 'experimental': True}
    and/or {'stats': {'goodsStolen', 'encounters', 'membersKilled'} or {gang key: that dict}}
    -> (new bytes, log). 'clear_found' is the experimental 'Clear gang operations already found' (WHY NOT EDITABLE, THE
    SAFE SUBSET): only the locations read() offers (canClear), each cleared in all three places; any other location
    asked for is FeatureError('gang_not_offered'), and without experimental True FeatureError('gang_experimental_off').
    It runs first, so a counter-only pick in the same choice adds nothing a clear already counted.
    'stats' writes valuestolen, uniqueencounters and kills on rows that already exist. 0 writes 0. Omitting it
    leaves those children as they are. No Enterprises record is invented.

    counter_only: COUNTER-ONLY, EXPERIMENTAL: sets ganglocationscleared.allgangs/story000 to 39 and
    totalprogressmade.allgangs to 100, then recomputes the overall figure.

    counter_only does not change the per-gang counters, the 44 locations' stats, Enterprises or the map. stats does
    write goods stolen, encounters and members killed. The checklist line
    and its 3 points read complete; the operations are not cleared (no items are given, the map still shows them) and a
    real clear later would count again. The 100% saves show the same thing (allgangs 39 with 15 locations flagged in stats
    only), kept by the game through later saves. read() reports the mismatch (sectionsInSync / countersMatchLocations).
    Needs choice['counter_only'] = True, 'clear_found', or 'stats', otherwise FeatureError('counter_only_required'). A counter
    already >= 39 stays."""
    choice = choice or {}
    if not isinstance(choice, dict) or set(choice) - {'counter_only', 'clear_found', 'experimental', 'stats'}:
        raise fl.FeatureError('bad_request')
    log = []
    if choice.get('clear_found') is not None:
        if choice.get('experimental') is not True:
            raise fl.FeatureError('gang_experimental_off', 'clearing gang operations is experimental')
        b, log = _clear_found(b, choice['clear_found'])
    if choice.get('stats') is not None:
        b, slog = _gang_stats(b, choice['stats'])
        log += slog
    if choice.get('counter_only') is not True:
        if log:
            return b, log
        raise fl.FeatureError('counter_only_required')
    import checklist
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    cur = st.value('ganglocationscleared', 'allgangs', STORY)
    if cur is None or st.value('totalprogressmade', 'allgangs') is None:
        raise fl.FeatureError('layout_changed')
    if cur < OF:
        st.set('ganglocationscleared', 'allgangs', OF, 'Gang operations cleared (counter only)')
    st.set('totalprogressmade', 'allgangs', fl.pct32(OF, OF), 'Gang operations, part of 100% completion')
    if checklist.refresh_overall(st) is None:
        raise fl.FeatureError('layout_changed')
    txt, clog = st.apply()
    if not clog:
        return b, log
    s.set_text(fl.STATS, txt)
    return s.build(), log + clog + [{'what': 'counter_only', 'note': 'no location was cleared; only the counter and the percentage'}]
