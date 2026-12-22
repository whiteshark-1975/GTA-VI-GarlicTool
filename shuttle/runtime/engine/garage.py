# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Add vehicles to garages and give garages and properties, written the way the game writes them (Save Garage feature
module, engine only). Data: garagedata.py (generated). Thanks to slaysohard on Discord for the mega save and the 100%
save, which much of the catalogue comes from.

WHAT IT CHANGES (Lucia's inventory 0 in section d3f59a5e holds every vehicle and property of both characters)
  Giving a property (properties.give):
  * the main list: the property item at slotid_property under property_storage (impound lots: property_storage_impound),
    each of its garage containers under it (slotid_garage_container, or slotid_garage_container_ambient for a story
    safehouse's parking) and each container's garage_0N at slotid_garage, Quantity 1, not equipped, with consecutive
    GUIDs at the offsets every save that has the property shows (property g, container g+1, garage g+2, a second
    container g+3 and its garage g+4, ...);
  * Items: (row << 4) | 1 for each row; ParentGuids: the property and each container (a garage only once a car is in it);
  * the unlock lists (6df5d2cf / 7f587594): the property's state set to the one the game gives it while owned (15; the
    stockyard 14, the GTA+ garage 6); story safehouses and the Vintage Vice City garage are not listed there;
  * stats: propertiesowned + 1 for a garage, an edition garage or an unavailable garage (the game leaves impound lots,
    story safehouses and 398a64a7 out of that count, in every game-written save);
  * the checking ledger: for a garage Vice City Real Estate sells, the entry the game writes for a purchase (BusinessLabel
    bde010d8 "Vice City Real Estate", owner Lucia, the label's fixed 64-bit value, the next EntryId, the running balance)
    with the amount 0, since nothing is paid; the oldest entry goes when the list holds 100, as the game keeps it. The
    game writes none for the garages the story gives (82398b06, 72254fb4, the stockyard, Vanessa's Del Rio Boulevard
    Garage 03a8c82a and the 1010 quest's Southside Storage 6a1e2fa5) or for edition garages.
  Adding a car to a garage spot (add):
  * the vehicles list (list 2, 19 columns): one row under the garage_0N row, at slotid_vehicle_<k>: ItemIds
    vehiclespec_<model>_base_spec_item, Quantities 1, not equipped, impound lot 0, ParkingSpots = SlotIds,
    SerialNumbers a fresh value no row or tracked vehicle has (never a configuration hash, which no game-written row
    uses), SaveKeys the record id (0 without a record), VehicleBitSets 32 with a record (PARKED_BITS, what the game
    writes for its own parked cars; RED TAG below) or 0 without one, Owners 0, Properties the property, RepairCosts 0,
    OriginalPresets the build's preset or 0, $0x953769aa true, LastRadioStations 0; Items (row << 4) | 2; signed and
    unsigned columns as the game writes them;
  * its child rows under it (main list): the five base wear rows (bodywork, engine, interior, wheels, tires at
    slotid_vmod_<model>_base_wear_<kind>, not equipped) for four-wheeled civilian road vehicles, and its trunk
    (vehicle_trunk_storage_<n> at slotid_trunk, not equipped) with the model's size, or an estimate for a car model
    the game's data doesn't size (TRUNKS OF ADDED CARS below; garagedata.MODELS trunk before 1.57.0); a police look
    of the Tempesta gets the rows of a game-made Tempesta instead (POLICE LOOK below), less its tracker row. No registration row: the game writes one only under edition cars (RED TAG below);
    no tracker row (TRACKERS below);
  * the record (Vehicles section 7e56d644): a complete garage-form vehicle record built from garagestock.STOCK (native
    stock part lists from the SaveRift catalog, or shared community builds), a police look (garagepolice) or a donor
    record of the same model from garagedata.DONORS, without any tracker word (TRACKERS below), written as {id,
    version 1, crc = zlib CRC-32 of the bytes, bytes}, with the plate the add names ("plate") or else Save Garage's own, "SAV  GAR" (see PLATES below), or none:
    SaveKey 0 when no build exists or none is asked for. A record built here carries a number in its bytes 24-25
    (_record_number), as every record the game wrote does; a donor record keeps the game's;
  * stats: ownednow.<model>_base_spec true (every owned model reads true in game-written saves; nothing is bought, so
    the purchase counters stay); the compendium lists the model when it doesn't yet (vehicles_compendium.py, with its
    page counters), and the 100% figure is worked out again.
  Adding an edition car (add with "edition": true; the GTA+ Elegy, the Ultimate Edition Dominator Buggy, the Vintage
  Vice City '55 Stanier): the row in vehicle_storage_exclusive at the car's own slot, ParkingSpots slotid_vehicle_0 and
  Properties its edition garage, its fixed serial, with its kit (slotid_vmod_<model>_base_kits), registration and trunk
  under it (GUIDs g+1, g+2, g+3, all equipped). Without a record it is the car before delivery (SaveKey 0,
  VehicleBitSets 0), exactly as the game writes it; with the donor record it is the delivered car (the game's bits
  and preset), and its edition garage is given with it when the save lacks it, as the game delivers them together.
  The GTA+ Elegy is added only with "experimental": true (edition_not_delivered; GTA+ ELEGY below says why).
  Changing a parked car's plate (plates; built on NexusRisen's pull request #38 and HelloMoon-1's pull request #41,
  written for this module): the 8 bytes of the record's plate TLV (tag 7) and the record's CRC-32, nothing else. Every
  one of the 839 records of the owner's game-written saves has exactly one plate TLV of 8 bytes. Only a car parked in
  a garage spot whose record is in the garage form (the plate TLV alone) is changed: that record holds the car's plate
  and keeps it from save to save (Chavos XS, '72 Tulip, Comet S2 through A1-A6). A street record (tags 2-9) swaps
  between the plate and the placeholder "BOB  RU" from one save to the next (the Baller ST-D, A2-A6), and a car the game
  parked while its street record held the placeholder keeps the placeholder in the garage form (the '80 Impaler,
  A5-A6): the save holds no plate for those. Since 1.51.0 (NeoK182: most cars showed no plate, and Customize didn't
  open a plate editor on the ones that did) both can be given a plate too, the same 8 bytes and CRC-32 written the same
  way, but not tested on a PS5 yet (read() says plateTested false): the game may pick its own plate for a placeholder
  car, and may swap a street record's plate for the placeholder again when it next saves. read() gives every car the
  plate its record holds (plate), whether it can be changed or not, and plateState: 'set', 'placeholder' or 'none' (no
  record yet: the game gives the car a plate when it first comes out). Edition cars, impounded cars, personal cars and
  the story cars of a safehouse's parking are left alone. The plate goes in as the game lays its plates out (PLATES).
  Removing a car (remove) is the exact inverse of adding one: only that car's own rows go -- its vehicle row and, under
  it, the parts the game (or an add) put there, its whole subtree -- together with its vehicle record. The main and
  vehicle lists lose exactly those rows; the Items array and ParentGuids are re-numbered and a ParentGuids entry no row
  points to any more is dropped (the garage the car stood in, once it is empty, the car's own row once its trunk is
  gone); every value that stays keeps the exact bytes the game wrote. Nothing else -- no stat, no compendium entry, no
  unlock, no ledger line -- is touched: the model stays "owned" and the 100% count unchanged even when its last car
  goes, so removing a car never lowers completion, and adding a car then removing it returns the inventory and the
  records to the original bytes (the stats and compendium the add touched stay as it left them). A car named by a
  record id it doesn't have, or a spot that holds no car, is a clean no-op.
  Removing a car outside the garages (pull request #86, NexusRisen): a phone-list car (under vehicle_storage_pool), a
  personal car, an impounded car or an edition car is named by its row GUID ("guid:<16 hex>"), as it has no spot and
  may have no record (SaveKey 0, or a SaveKey whose record is gone: nothing to drop then). The rows go as above; and
  where ScriptVehicleTracking (39f9d084) names the car's SerialNumber (the car a character drives or last drove), those
  entries go the way the game empties them (the K_TRACK_* constants say what each list is): out of the personal-vehicle,
  impound and world-position lists, -1 in the last-driven list, all zero in the one-entry lists. Tested on a PS5 by
  NexusRisen for phone-list and modded cars; the tracking forms are what 167 decrypted saves show, not PS5-tested yet.
  Replacing a car (replace) takes it out and adds a chosen model in the freed spot: the removal above, then the ordinary
  add path (the model's own record, trunk, plate, the spot now free, every add check), so one car leaves and one car of
  the model asked arrives in its place. A "standout" preset on a replace (STANDOUT VEHICLES, GAME CONFIGURATION LOOKS:
  for example a widebody configuration) puts that configuration in the freed spot the same way an add writes it, with the
  add's standout checks (experimental, the preset built and verified before anything is written, a standard-garage spot:
  the freed spot must not be a safehouse's parking); no police/variant word goes with a standout.

REMOVING A GARAGE (properties.remove; GitHub #313, LauraWalker07; 1.58.0, EXPERIMENTAL, not tested on a PS5)
  "properties": {"remove": [property ids]} takes a Vice City Real Estate garage (kind garage, sold, not storyGiven: the
  twelve garages the website sells) back out of the save, so it is unowned and can be bought in the game. It is the
  inverse of properties.give, record by record (_apply_unown):
  * the main list loses the property row and, under it, exactly its containers and garage_0N rows (the layout
    PROPERTIES names, nothing else under them); Items and ParentGuids are re-numbered and compacted the way removing a
    car does it (_remove_layout, _remove_inventory, the same _verify_inventory against the expected post-state);
  * stats: propertiesowned - 1 (every Real Estate garage is counted);
  * the checking ledger: with "ledger" (default true) one $0 Vice City Real Estate entry Save Garage wrote (exactly the
    entry _ledger_entry builds, owner Lucia) goes for each garage removed, the newest first. A purchase entry carries
    no property id (BusinessLabel, owner, amount and balance only), so the entry taken is "a $0 one", not "this
    garage's". An entry a give dropped from a full list (100) can't come back;
  * the unlock lists are left as they are. The state is 15 for every Real Estate garage the website has on sale, owned
    or not (52 corpus saves: 15 for unowned garages in every mid-game save; 0 only for a garage not on sale yet), so 15
    is what an unowned garage that can be bought reads. A give that raised a garage from 0 to 15 is not undone: the
    save keeps no record of the old value, and 15 is the state that lets the player buy it.
  Corpus check (1.58.0): in game-written saves with real Vice City Real Estate purchases in the ledger, a bought
  garage's id is found only in the inventory (its rows, a parked car's Properties column) and the unlock list, the same
  places a give writes; no other section names it. Give then remove gives the save back byte for byte when the give
  did not change the unlock state or drop a ledger entry (tests/test_garage_unown_158.py).
  Refused, nothing written: not_removable (the story safehouses, Shore Court, the first garage 72254fb4, the stockyard,
  Del Rio Boulevard, Southside Storage, the edition garages, the impound lots, the story property and the two garages
  never on sale: the story or an edition gives them); garage_has_cars (a car stands in it, or a car anywhere names it
  in its Properties column, a phone-list, personal or impounded car whose garage it is: the cars are listed in the
  detail; move them in the game first, as moving a car to another garage is not offered (other_garage); a car is
  never deleted); not_given_by_save_garage (_garage_origins can't show Save Garage, or another editor, gave it);
  garage_layout (its rows are not the game's layout); bad_spot (an add or move names a spot in it in the same edit);
  bad_request (the same garage given and removed). A garage the save doesn't own is a clean no-op.
  WHO GAVE IT (_garage_origins): the ledger doesn't say which garage an entry was for, so the origin is shown when the
  save proves it, else "can't tell":
  * 'given', 'guids': its rows sit in a block of GUIDs Save Garage allocates (_Guids: the first property of a give
    exactly GUID_GAP above the GUID below it, the properties of one give back to back); the game's own allocation never
    leaves that exact gap in the corpus;
  * 'given', 'zero_entries': the ledger holds at least as many $0 Real Estate entries (Save Garage's) as the save owns
    Real Estate garages, so none was bought;
  * 'given', 'full_history': the checking list never dropped an entry (fewer than 100) and holds no paid Real Estate
    entry: nothing was bought;
  * 'bought', 'paid_entries': the full history holds as many paid Real Estate entries as the garages left;
  * 'unknown' otherwise.
  Only a 'given' garage is removed: for a bought one the price isn't refunded and no PS5 has shown the website sells
  it again, so it stays (not_given_by_save_garage), as does one the save can't tell.

SHARED CARS (experimental; two cars tested on one PS5, 6 Dec 2026; vehicleshare.py, docs/vehicle-share.md)
  "shared": [{"code": "SGV2-..." (or SGV1-...)} or {"car": {...}}, with "spot" or "replace" and optionally "plate" and "name"] puts a
  car someone shared into a free spot (an add) or a car's spot (a replace: the removal above, then the add in the freed
  spot). It needs "experimental": true. vehicleshare.prepare reads it strictly and holds it against the catalogue
  (unknown_model, HELD BACK, edition cars, trackers, another model's parts); _plan refuses an edition's model on a save
  without that edition. It is written the add path's way with the share's own build: _vehicle_row with fresh GUIDs, serial
  and SaveKey, PARKED_BITS, owner 0, the share's OriginalPresets and NameOptions1/2 (V_B3, V_A5: the phone app's name,
  vehiclenames.py); the share's rows directly under it, in their order (item, slot, equipped, quantity); and a garage-form
  record built from the share's words and plate (_stock_record_raw: the spec joaat(<model>_base_spec), or since 1.58.0
  the model's police spec for a car shared on it (vehicleshare LIVERIES AND THE POLICE SPEC), the record id's number,
  the save's footer). A plate written by the player drops the plate_text words as for any plate; a share whose
  plate is the placeholder keeps its plate_text word, which is its plate. The model is owned and listed in the compendium
  as for an add. _verify_shared reads every shared car back from the written save (row, columns, rows, record words and
  plate); with _verify_inventory and the record check, nothing else may change. The same import with the spot it took
  changes nothing (_same_shared).
AIRCRAFT CALLED WITH SCOOTERBROTHERS (experimental; PS5-tested by a community tester, 6 Dec 2026; 1.53.0)
  An add of an aircraft (AIRCRAFT: the Aircraft class, the planes and helicopters, and the P-996 LAZER) may carry
  "slotModel": <8 hex>, a garage_seen road car (SLOT_CARS: not a bike, not held back, not an edition car). The
  inventory row then takes that road car's ItemId, and only that: the record (0x7e56d644, linked by SaveKey) is the
  aircraft's own build, with its model hash at offset 20, as are the serial, SaveKey, preset, the rows under it and the
  compendium. ScooterBrothers lists and delivers a vehicle by the ItemId on its row, so it shows the aircraft under the
  road car's name; spawning reads the record, so the aircraft comes. Tested on a PS5: a P-996 LAZER in a Banshee's slot
  showed in ScooterBrothers as "Banshee" and, called outside in an open area, a flyable P-996 LAZER came. Don't open the
  garage door where it is parked: it clips and explodes. read() shows such a car as modded with slotModel (the road
  car's label), as for any car whose record names another model (_display_model). Needs "experimental": true (an
  aircraft without it is model_not_garageable already; experimental_only otherwise) and a record: "record": "none" is
  bad_request, and the add always takes the donor record (no_donor when the aircraft has none). bad_slot_model: a slotModel that isn't a road car of SLOT_CARS, or on an add that isn't
  CALLABLE, or is an edition car, a police look or a standout other than an aircraft standout (STANDOUT VEHICLES CALLED
  WITH SCOOTERBROTHERS below, 1.55.0). 1.56.0 (Discord: "I keep adding them and they don't show up on scooter bro",
  "where can I tick call it with scooter bros", a LAZER and the APC not in the app): an aircraft or military vehicle
  added without "slotModel" goes in under its own item, which never lists in ScooterBrothers (SPECIAL_VEHICLES'
  note), so the page ticks the call by default for any callable model but the Special vehicles (the player can
  untick it) and offers a road car the save doesn't own; the engine still takes the plain add. The Rhino Tank's
  record (a Special vehicle, drkush1738's crash when called) is its configuration 0 less the marker, word for word
  the record the game delivered on a PS5 for issue #45: no data reason found, so only the page's call line changed.
  The "owned already" no-op of an add without a spot doesn't
  apply (the row's ItemId is another model's); the same add again into the same spot changes nothing.
  Aircraft and military vehicles (1.53.1): the same tester found the slot works "with almost everything, all helis,
  military stuff, tanks" (Discord, 7 Dec 2026), so CALLABLE is the aircraft and the garage_unseen Military class (the
  Rhino Tank among them), with the same rules. Other garage_unseen models (boats, trailers, trucks and the rest) stay out
  until tested: a player's wheelchair called this way crashed the game. Only the ones with a record are offered.
  1.57.0, WIDER CALLS (from expcodes' fork): trucks, boats, SUVs, industrial, emergency, utility, transport, off-road,
  other land vehicles and bikes may be called too (CALLABLE_EXP; trains, trailers and Unclassified never), with the same
  rules; read() marks them 'callableExp' and the page warns on each that it can crash the game. Not tested on a PS5.
  Xbox (Discord #issues, 7 Dec 2026, 1.54.0): a P-996 LAZER called in a Banshee's slot crashed an Xbox's game while
  it was being delivered (a loading screen, then black). Nothing here depends on the platform: an Xbox save's JSAV
  is edited exactly as a PS5 one's (xboxsave.py changes only the container), and the call writes the same bytes in
  1.53.0, 1.53.1 and 1.54.0 as the one that flew on two PS5s. So the Garage carried a plain-text note on an Xbox or
  PC-build save (ui/app.js GA_CALL_PS5_ONLY, 1.55.0); the const name is kept from then. 1.56.0 (GitHub #195,
  bruhmometum, Xbox): the first player confirmation in game that a called P-996 LAZER arrives and its weapons fire,
  picked on the weapon wheel, though the swap only holds while on the ground (so the note now says it works on an Xbox
  and still asks for a backup). The option stays; the owner has not tested it on a PS5.
  The owner's PS5 (7 Dec 2026, the 1.53.1 build): the P-996 LAZER called as the Banshee arrived and flew, but it can't
  climb above about 30,000 feet ("it has a tracker") and its weapons don't fire. The tracker: every configuration of
  the LAZER (and of the Rhino Tank, the Cargobob and 20 of the Buzzard's 23) lists military_tracker (0x6cfddd3e), and
  so does the build written here (the game's configuration 0; no game-written save on the development machine holds a
  LAZER, Buzzard or Rhino record that isn't an editor's, and those are the same build). It is a part word of the
  record as a car's tracker is, so "untrack" takes it out of a called aircraft or military vehicle (REMOVE TRACKER:
  CALLED AIRCRAFT below); not tested on a PS5 yet, and an add still writes the PS5-tested build with it. The game's
  own data groups the four tracker words together (advanced, integrated, aircraft and military, one set in the story
  scripts' data next to the vehicle weapon items), its text labels a military tracker with the advanced tracker's icon
  ("Military"), and the item catalogue sells vehiclemod_military_tracker (0xac17b5f3) as a vehicle mod. Whether the
  word caps the climb is what the 1.54.0 PS5 test checks: no field of the game's handling or vehicle data reads as an
  altitude limit near 30,000 feet (the LAZER's AeroHandlingData 9500.0 is its mass, the same value as its fMass).
  The weapons (7 Dec 2026, the game's data read again): the LAZER's record holds no weapon part to restore. Its only
  parts with a model are its callsign stickers (joaat('sticker')), lazer_chassis and the aircraft tyres (the note
  that called three mods "the weapon mounts" was wrong), the same in all three of its configurations, and the item
  catalogue has only a livery slot for it (slotid_vmod_lazer_base_livery: no weapon or tracker slot). The game keeps
  vehicle weapons as items of their own, vehicle_weaponspec_* (12 in the catalogue's vehicle mod table, held in the
  catch-all slot d7e2d44a: vehicle_weaponspec_missile_turret_jet 750a50d2 "Missile Turret Jet",
  vehicle_weaponspec_tank_default 163b0df6, vehicle_weaponspec_tank_ridgway 33b3a657, vehicle_weaponspec_spray,
  vehicle_weaponspec_manure_spray and seven more by text label: Machine Gun, Missiles, Rockets, Missile, Rocket Turret
  APC, Water Cannon, Searchlight), but nothing in the catalogue ties one to a vehicle item, and none of the 84
  distinct decrypted saves on the development machine holds a row of one (each lists all 12 only in its long list of
  item IDs), nor a row of a vehicle ammo item (the ammo table has none). So vehicle weapon ammo isn't kept in the
  player's inventory, and no save shows an owned armed vehicle to copy. The game's help text says "Some vehicles will
  have weapons installed. Hold ~INPUT_OPEN_WHEEL_MENU~ to select a vehicle weapon": a vehicle weapon is picked on the
  weapon wheel before it fires, which the PS5 test checks first. The Buzzard is another matter: its weapons are parts
  (ARMED BUILDS below), and the build an add writes (its configuration 1) has none of the pods.
ARMED BUILDS ("armed": true on a call; 1.54.0; garagearmed.py, generated by tools/gen_garagearmed.py; EXPERIMENTAL,
  not tested on a PS5; first confirmed on an Xbox in 1.56.0, GitHub #195 (bruhmometum): the Armed Valkyrie's and
  Buzzard's weapons fired, picked on the weapon wheel, but the swap only held while on the ground)
  Some callable vehicles carry their weapons as parts with a model, in the slots the game's archive names show as
  weapon mounts (9a9019bc: buzzard_weap_lf1/rf1/lf2/rf2, the gun and rocket pods, with the stub wings and
  buzzard_weap_ammo1; valkyrie_weapon_f; seasparrow_weapon_base; ae14c0c5 and c057654a: the Valkyrie's and Sea
  Sparrow's weap_* mounts; joaat('turret') f77d2a3e: <model>_turret_*mod). The build a call writes for five of them
  has fewer than the game's configurations: the Buzzard's (configuration 1) has only buzzard_turret_2mod, while 13 of
  its 23 configurations have pods, and every one of those 13 lists military_tracker; the Valkyrie's, Sea Sparrow's,
  APC's and '92 Patriot's builds have none. An add with "slotModel" may carry "armed": true: the record is then
  garagearmed.ARMED's build, the game's configuration with the most weapon-mount models (the Buzzard's 8: the turret
  mount, both pod pairs and the searchlight), less the marker and the advanced and integrated tracker words, on the
  base spec, preset 0; the row, the road car's ItemId and everything else as for any call. Its military tracker stays
  as in every called build; "untrack" takes it out. no_armed_build: a model without an armed build (the P-996 LAZER
  has no weapon part at all, see above); bad_request: "armed" that isn't a bool, or on an add without "slotModel".
  read(): catalogue 'armed' (the configuration number and the weapon-mount parts, or None).
REMOVE TRACKER: CALLED AIRCRAFT (1.54.0; EXPERIMENTAL as "untrack" is, not tested on a PS5)
  On a record that names a CALLABLE model (an aircraft or a Military vehicle, parked under its own item or called as a
  road car's), the tracker words aircraft_tracker (0x499debec) and military_tracker (0x6cfddd3e) are read as trackers
  (CALLED_TRACKER_WORDS; read() trackerKind 'aircraft' or 'military') and "untrack" takes them out as it takes a
  car's out: the word, the length, word count and CRC-32 worked out again, nothing else. The game's own Buzzard
  configurations 15 and 21 have no tracker word, so an aircraft without one is a shape the game builds.

PLATES (how the game lays one out, and what a plate written here may be)
  The game draws each of a plate's 8 positions in its own place, and the state emblem in the middle of a Leonida plate
  covers positions 4 and 5. On the PS5 (30 Nov 2026), 1.37.0's left-aligned "NZTEST1 " read NZT, the emblem over E and
  S, then T1 and a blank 8th position. The game's own plates leave those two positions blank: of the 47 record/plate
  pairs in the owner's game-written saves, 40 are 3 characters, 2 blanks, 3 characters, every registration
  ("EN4  76T", "AR2  28X") and the game's vanity-style plates ("ZR0  FKS", "MTW  VC8", "TH3  0VH") among them, and the
  other 7 are story and special plates ("J26 4B7 ", "ODQ 2250", the GTA+ Elegy's "VBFIGHTR", an all-digit one). The
  two third-party saves add 18 more in that layout; the rest of theirs are the '70 Ganado's "J26 4B7 " and editors'
  plates with characters under the emblem ("VIC MOD", "BYEBYE", "RHINO 01").
  A short left half starts at position 1 and ends in spaces, as the game's own left halves do. A short right half
  ends at position 8 (#161, nichtlegacy): the game drops a plate whose last position is blank and shows the car's
  registered plate (the placeholder's "BOB  RU " is the one game-written short right half that ends in a blank, and it
  means "no plate"), and the game's own plate_text plates lay a short right half out that way, the 1010 Cheetah's
  "10    10" (word ab5d5d22, a game-written Cheetah in the owner's saves) among them. On a PS5 Pro (14.40.00.05, 6 Dec
  2026) a Vitello whose tag-7 plate was written "2F    2F" showed 2F 2F, the halves either side of the emblem. So
  "AB CDE" is written "AB   CDE", "ABC DE" "ABC   DE" and "AB CD" "AB    CD"; "ABC" alone has nothing left of the emblem
  and is refused. A plate's characters are A-Z and 0-9: the game's plates use all 36 and nothing else.
  PLATE BLOCK (#161): 7 or 8 characters without a space are one block across the emblem, ending at position 8:
  "PARTYGRL", and "PARTYGR" is " PARTYGR". The game writes such plates itself: a Buffalo's "47936504", a Buzzard's
  "GTCH0PP4" and a scooter's "NV9SV35I" in a game-written save, with no plate word behind them, and the GTA+ Elegy's
  "VBFIGHTR" (a word). On the PS5 Pro above a Comet S2 written "PARTYGRL" showed all 8 letters, the emblem behind the
  T and the Y. A block of 7 (position 1 blank, as the zombie bike's game plate " 1986  F") isn't tested on a PS5.
  A plate written here (plate_halves): the left and the right half with spaces between them ("NZT EST", or "NZT  EST"
  as read() shows it), or up to 6 characters without a space, split before the last 3 ("NZTEST"), or a block of 7 or 8
  ("PARTYGRL"); 1 to 3 characters left of the emblem and 1 to 3 right of it. A car the Garage adds with a record gets
  DONOR_PLATE "SAV  GAR" (Save Garage) unless the add names a plate: garagedata.py's donor records hold "SGARAGE " as a
  template, and a plate is always written over it.
  PLATE WORD (6 Dec 2026, PS5 Pro, system software 14.40.00.05): a record's tag-1 word list can hold a plate_text word
  (slot a622a940, the game's 923 words are garageplates.PLATE_TEXT_WORDS, from the item database), each standing for a
  fixed plate string (8ef0e7d4 = "BN8  21X"). The game shows that plate and writes it back over the tag-7 bytes, so a
  plate written to tag 7 alone is lost: a Comet S2 (8ef0e7d4), a Brigade (8cb3fb2d "ID9  16C") and a Bison 1800
  (99bdf265 "CM3  14L") whose record held one showed the word's plate, and the game wrote it back over tag 7, while 8
  cars without one kept the custom plate. With the word dropped a parked Comet S2 showed GT3 RSS when called with the
  phone and the game's own re-save kept "GT3  RSS" with no plate word; a Comet S2 configuration look added with a
  plate (word dropped) and a car carried over with a plate kept theirs too. 20 of the 56 garagedata donors carry one
  (Banshee e725da1f, ...); the '88 Comet widebody looks in garagelooks.py carry 8cb3fb2d. Whenever Save Garage writes a
  plate the player chose (an in-place edit, an add or replace with a plate: donor, stock, standout, configuration-look
  and police builds) the record's plate_text words are taken out (record_drop_words) and the length, word count and
  CRC-32 worked out again. An add WITHOUT a plate keeps the build's word, and so does a record whose plate isn't being
  set. read() gives each car's word as plateWord, the log's plateWordDropped.

CHOOSING A SPOT
  A garage_0N has N spots (slotid_vehicle_0 .. N-1). A spot is taken when a vehicle row under that garage uses it, or
  a vehicle row outside the garages (an edition car) names the property and that spot. 1.57.0 (Discord, kevin3606_:
  at 40 with the experimental garages, added cars landed "in spot 1 when there is already a car there"): any other
  vehicle row that names a property and spot (its Properties and ParkingSpots columns) holds that spot too, in both
  lists, whatever its parent: a phone-list, personal or impounded car, and a car standing in one garage whose columns
  name another property's spot (the owner's saves hold one: a car in Port Gellhorn Station Garage naming Shore Court
  Garage spot 1). Only a car standing in the property its columns name is left to its own spot (the columns don't
  say indoor or parking). A spot held that way shows Taken and is never given to an added car; when every spot is
  held, the add is refused (no_free_spot, parking_only, spot_taken). Without "spot" the first free
  spot of the properties the save owns (or gets in the same edit) is used: garages before story safehouses before
  edition garages, a garage_02 from spot 1 (where the game parks), the rest from spot 0. A safehouse's ambient
  parking (story cars parked by the game) and impound lots are never chosen without "experimental".

CHECKED BEFORE AND AFTER (refused with FeatureError, nothing written)
  garage_layout: the inventory isn't shaped as the game writes it (InventoryId, list columns and their order, equal
    column lengths, one property_storage / property_storage_impound / vehicle_storage_exclusive), or an owned property's
    rows don't match its known layout. inventory_damaged: a Guid used twice, Items not listing each row once, a parent
    index that dangles, a ParentGuids entry without a child (a long Items array is large, not damaged). item_limit:
    Items would pass money.item_cap as guns.py and items.py keep it (5,492 and 300 more, or what Lucia has now when
    that is more; adding nothing is never refused), or, with a money.py that has no item_cap, 4,095 less the 300 kept free. vehicle_limit: more than 40 vehicles (the phone lists 40; every vehicle row counts,
    impounded, stored and undelivered edition cars too, so it can refuse with spots free: the page says so up front since
    1.51.0, woodstret). parking_only: no free garage spot, only a story safehouse's parking, which needs experimental. no_free_spot, spot_taken, bad_spot,
    not_owned: the spot asked for. experimental_only: a story safehouse, story property, impound lot, unavailable
    garage or ambient spot without "experimental": true. unknown_model, unknown_property, no_edition_car, no_donor,
    bad_request. model_not_garageable: a per-car add of a non-edition "garage_unseen" model (aircraft, boat, train,
    military, emergency, industrial, off-road -- the game gives no story-mode way to own one, so it can't build the
    car's component subtree and the car spawns with no tyres and unregistered) without "experimental": true; the curated
    SPECIAL_VEHICLES keep their own opt-in path; a replacement model takes the same check. model_held_back: a model
    Save Garage no longer adds even with "experimental": true (HELD BACK below: the CR5013). no_parts_record: a non-edition car that would go in without a record
    (SaveKey 0: a model no save or stock build has a record for, like the Jugular) without "experimental": true (CARS
    WITHOUT A RECORD below). no_record_asked: the same for an explicit "record": "none" on a model that has a record
    (1.56.0, GitHub #196: the page sent it for an edition's car picked from the list, the '72 Deviant or '55 Stanier,
    and no_parts_record said no save had a record for it). edition_not_owned: a car of an add-on (catalogue tag
    "edition": the Ultimate Edition's or the Vintage Vice City Pack's) into a save that shows no sign of that add-on,
    without "experimental": true (EDITION ADD-ON CARS below). edition_not_delivered: the GTA+ Elegy without
    "experimental": true (GTA+ ELEGY below). no_police_build: "police": true on a model with no police look (POLICE
    LOOK below). no_police_variant: a "variant" that isn't one of that model's police variants (POLICE VARIANTS below;
    since 1.51.0 a police look or variant needs no "experimental", nor does its model when it is garage_unseen).
    bad_slot_model: a "slotModel" that isn't a road car, or on an add that isn't a plain CALLABLE model or an aircraft
    standout (AIRCRAFT CALLED WITH SCOOTERBROTHERS above; STANDOUT VEHICLES CALLED WITH SCOOTERBROTHERS below);
    standout_call_only: an aircraft standout without "slotModel"; no_armed_build: "armed": true on a model with no armed
    build, and bad_request without a "slotModel" or with a "standout" (ARMED BUILDS below). unknown_standout: a "standout" preset the catalogue doesn't have for that model; invalid_standout: a recipe that
    fails its checks; a standout without "experimental": true is experimental_only, and one without an indoor spot of
    an owned standard garage bad_spot (STANDOUT VEHICLES below). tracker_too_early, tracker_layout ("tracker": true, TRACKER REMOVAL below). untag (RED TAG below): stale_item, a record id no
    car has; read_only, a car with the tag that isn't one an editor added (or isn't parked, or is an edition car).
    untrack (REMOVE TRACKER below): stale_item, record_shared, read_only. mods (MODS below): mod_unknown_slot,
    mod_slot_twice, mod_unknown_part, mod_wrong_slot, mod_tracker, mod_no_stock, mod_slot_locked, mod_no_record.
    not_supported_yet: upgrades (engine, transmission, turbo, nitrous ...) and trunk sizes other than the model's own. Plates (PLATES above): plate_characters, a character other than A-Z, 0-9 and the spaces between the
    halves (lower case too); plate_too_long, more than 3 characters on a side of the emblem (or more than 8 without a
    space); bad_plate, any other plate that doesn't fit the layout: not a string, nothing left of the emblem, a space at
    the start or the end, a third group, or the game's placeholder "BOB  RU" (its halves BOB and RU in any layout).
    read_only: a plate edit of a car whose plate the save doesn't hold as above. stale_item: a plate edit whose car or
    old plate isn't in this save. guid_overflow: no room for new GUIDs under the save's own prefix. autosave_too_big:
    with "autosave": true, the result would pass savedit.AUTOSAVE_MAX (2,080,000 bytes), the limit app.py holds every
    Autosave edit to by its slot. verify_failed: the result isn't the old save plus exactly the planned rows and values,
    or, for a removal, the old save less exactly the removed car's rows and record. record_shared: a car named for
    removal whose record another vehicle row uses too (the simple case add makes is one car, one record).
    remove_unsupported: a car whose parts reach outside the main and vehicle lists (a part in the weapon, wardrobe or
    character list), which no game-written save has -- removed rather than risk touching those, nothing is written.
    bad_spot (replace): the named car isn't standing in a garage spot, so there is no freed spot to fill.
    vehicle_active: a car named for removal is a character's only personal vehicle in ScriptVehicleTracking, or the
    only car with a world position there (no game-written save has either list empty): switch cars in the game first.

NOT SUPPORTED YET (not_supported_yet)
  Engine stages and other upgrades: turbo, transmission and nitrous have the same item id and record word across every
  vehicle class in the game-written saves and garagedata.DONORS (see UPGRADES below), so parked cars can take those three
  as experimental. As "upgrades" anything else stays not_supported_yet. Since 1.55.0 the mod editor (MODS) offers engine
  stages (by the model's engine family), transmission levels 1 to 3 and boost (nitrous or KERS) as slots, EXPERIMENTAL
  and not tested on a PS5; brakes and suspension stay out (VEHICLE STATS AND CONDITION below: the game sells no brakes
  upgrade, no armour and no bulletproof tyres, and holds a suspension setup as a row alone). Trunk sizes: each model's
  is fixed (2, 4, 6 or 10) and the game sells no other, so an add's "trunk" is only the model's own size (TRUNKS OF ADDED
  CARS); another size goes in with "trunkEdit" or the Trunks tab ("trunks"), as pull request #227 writes it.

VEHICLE STATS AND CONDITION (1.57.0; vehstats.py, dev_scratch/research/vehstats/01-findings.md)
  A save holds a car's parts, never a performance number: the engine stage, transmission level, turbo (or supercharger)
  and boost are one part word each in its record, which MODS and UPGRADES already write; read() gives each car's as
  "perf" and the words as "perfWords", for the page's stat bars, which are Save Garage's estimate from the model's
  handling in the game's data (ui/app.js VEHICLE STATS). No save holds a car's own handling, so none can be set.
  CONDITION ("condition": [{'key': record id, 'repair', 'refuel', 'clean'}]; EXPERIMENTAL, not tested on a PS5): only a
  record in the street form holds a car's fuel (tag 5), dirt (tag 6) and damage (tags 2, 3, 4, 8, 9); the garage form a
  parked car has holds none (read_only). vehstats.restore writes the damage tags as the game's own repair does (the
  owner's A2 to A3 and A6b to A6c_as: byte for byte the same tags), the fuel 1.0, the dirt 0.0, and a repair sets the
  row's RepairCosts to 0 where it holds a price (_apply_condition, after the trunks). read(): per car condition,
  conditionEdit, conditionWhy ('parked', 'no_record', 'shared', 'layout') and repairCost.

CARS WITHOUT A RECORD (no_parts_record; 3 Dec 2026, the Discord "Jugular gifted" report)
  A car added with no record (SaveKey 0, VehicleBitSets 0) spawns on its brake discs with no wheels or tyres and sinks
  once it moves. Proven three ways: (1) the Jugular has no record anywhere -- no donor in any save (59 distinct
  decrypted saves read, owner, community, mega, 100%, Leonida), no SaveRift native or Neon Tide shared build -- so
  every Save Garage version since 1.37.0 has added it on this path, and nassct's screenshots of it (1 and 2 Dec 2026,
  before and after 1.40.2) show it without wheels each time; (2) 1.40.2 sent every garage_seen car down this path and
  the 1.41.1 PS5 test (NexusRisen, pull request #74) saw added cars without wheels, which 1.42.2's stock records fixed
  for the models that have one; (3) the game itself never writes it: across the owner's 15 game-only saves (A0-A6, B7)
  every owned non-edition car carries a record, and SaveKey 0 is only ever an edition car waiting for delivery.
  1.40.2's premise that the Jugular came out complete this way was a misreading: its first screenshot (1 Dec, 16:05)
  already shows it on its discs. So a car that would go in without a record is refused unless "experimental": true.
  The 13 garage_seen models with no build (Asterope GZ, Street Blazer, FAN-E, '85 Emperor, '78 Journey, Jugular,
  Sojourn, Nimbe, Ragno, '86 Rancher, '70 Reclaimer, '82 Ruiner, Transient) are flagged noRecord by read(). The Esskey
  left that list in 1.51.0: its build is the "Thicc Esskey" standout someasshole (the TwistIt handoff) confirmed on a
  PS5, which is the game's own Esskey configuration 5 part for part (tools/gen_garagestock_ps5.py).
  What would make one addable: a game-written save (not one an editor touched) with that model bought or delivered and
  PARKED in a garage spot, so its record is in the Vehicles section; gen_garagedata.py then takes it as a donor.
  The red "tagged" mark is a separate problem: RED TAG below.

RED TAG (Discord "Jugular gifted", 1 and 3 Dec 2026: "can't customize because of the tag"; 1.44.2)
  Reports: a car Save Garage added shows a red tag and can't be customised. Neon Tide's players report the same of the
  cars it adds ("cannot be modded or used at a gas station"). The game-written data was read again, column by column:
  the owner's 15 game-only saves (A0-A6, B7; 107 vehicle rows, 69 of them non-edition, 140 records), the owner's later
  game-written downloads (Leonida JB PS5 saves, 2 Dec; the SARC0006 garage slot the game re-saved after 1.38-1.41
  adds), with the stats (lifetimemoneyspent/numpurchased vehicleregistration, stolen.<model>, numpurchased.<model>,
  spendvehiclemods.<model>, nummods.<model>) and the checking ledger. Third-party saves only as weak support.
  PROVEN from game-written data:
  * Registering a car in the game writes no registration row. The owner registered two stolen cars (stats and ledger
    agree): the '80 Impaler between A3 and A4 (stolen.impaler6 1 -> 2, numpurchased.impaler6 0 -> 1, VEHICLE
    REGISTRATION COSTS 0 -> 1,050, a -1,050 checking entry) and the Allander between A5 and A6a (2,650). Neither got a
    row at slotid_registration; that row (item 0x1b0f3a0e) is under the three edition cars only, 38 of 38, and under
    0 of the 69 other vehicle rows. So the registration row 1.42.2 to 1.44.1 added "so the car spawns registered
    instead of red/WANTED" is not how the game registers a car, and Neon Tide found on a PS5 that the game keeps such
    rows but a gas station still won't serve the car (VEHICLE_BASICS, 0.5.17). No longer written (ADD_REGISTRATION_ROW).
  * VehicleBitSets 0x10 (TAG_BIT) is on 2 cars of the owner's, never on a bought, registered or story car: the Comet S2
    and the Baller ST-D, which the game gave Lucia and Jason together between A1 and A2 (GUIDs written together,
    0x402c01da and 0x402c020e; acquired stat 2395b4b5 set, stolen 0, numpurchased 0). Every other owned car parked in
    a garage carries 0x20 without 0x10: 32 (18 rows), or 32 with the transient 0x400/0x800/0x1000 bits a car out or at
    a shop has (two cars the game parked without owning them carry 0x2000 alone). 1.42.2 to 1.44.1 wrote 48 (0x30)
    for every added car with a record: the value SaveRift's generator and Neon Tide write, never the game's for a car
    it bought, registered or gave in the story.
  * No game-written vehicle row uses a configuration hash as its serial (0 of 69), and every record the game wrote has
    a nonzero number in its bytes 24-25 (140 of 140). 1.42.2 to 1.44.1 used the stock build's configuration as the
    serial and wrote 0 there.
  * ScriptVehicleTracking (39f9d084) holds no stolen or wanted state for a garage car: it keys only the cars out on the
    street by serial (position, repair cost, two flags that don't follow 0x10). No other per-vehicle field differs.
  INFERRED, not proven (needs a PS5): that 0x10 IS the red tag. For it: the Comet S2 kept 0x10 in every later save (to
    the 2 Dec downloads) and never had a single mod bought (spendvehiclemods.comet7 and nummods.comet7 stay 0) although
    from A4 on it has the value of the column Neon Tide calls ModShops ($0x3ac987de, V_IMPOUND here) that the modded
    Allander has; the Baller ST-D lost 0x10 between A3 and A4 and only then had its first mod bought ($90, A5); cars
    without it took mods (the Allander, $400). Against it: 1.38 to 1.41 wrote 32 and
    some red tags were reported then too (those versions also added cars without any record; the game re-saved such
    cars unchanged at 0 or 32 and never set 0x10 on them), and in the third-party 100% save cars with 0x10 had mods
    bought (when is not known). So 0x10 explains the tag on cars added by 1.42.2 to 1.44.1 at best, not every report.
  WHAT 1.44.2 DOES: new adds are written the game's way: VehicleBitSets 32, a fresh serial, a numbered record, no
    registration row. A repair ("untag") clears 0x10 on cars an editor added (a registration row under a non-edition
    car, or a record numbered 0: shapes no game-written car has, _untag_state), one number each, nothing else; a car
    the game itself marked (the Comet S2) is left alone. Experimental and not tested on a PS5. The test that settles
    it: clear the tag on one added car only, load the save, and see whether the mark goes and a mod shop takes it.

POLICE LOOK (add with "police": true; Neon Tide's method, GPL-3.0-or-later; garagepolice.py has the details)
  The patrol car's parts (light bar where it has one, markings, police parts) under the model's NORMAL spec, item and
  configuration, parked in a garage spot as any added car: offered for the Tempesta and the '19 Buffalo (and the Lowline: below), the two
  models Neon Tide read a patrol car's part list for. Neon Tide tried this on a PS5: delivered, takes fuel, can be
  modded. Its other way, the police build (the record naming <model>_police_spec), was delivered and driven but takes
  no fuel and no mods, and its row item is a guess for most models, so it isn't offered. Tested by Save Garage on the
  owner's PS5 for both models (1.48.0): each arrives with the police look and can be fuelled (and was reported modded;
  a player's PS5 found a tracker on the '19 Buffalo: THE TRACKER below), so it no longer needs "experimental": true.
  A model without a police list is no_police_build. The game's own police models
  (Police Buffalo 48434af0, Police Lowline, Police Montagne, ...) have no record any save holds (noRecord), so they
  stay behind "experimental" as any car without one.

  The "Police Tempesta" and "Police '19 Buffalo" rows of the page (1.48.0) send exactly the add the PS5 test made
  ({"model", "spot", "record": "donor", "police": true}; 1.45/1.46 sent "experimental": true with it, which changes
  nothing written for a car in a garage spot): applied to the save the owner's 1.45.0 PS5 test was built from, the
  1.49.0 engine writes that test's police Tempesta and '19 Buffalo byte for byte, whole save included. Picked as
  the replacement for a parked car, 1.48.0 dropped the look and wrote the plain '19 Buffalo (Neon Tide's shared
  community build, not PS5-tested); a replacement takes "police": true too since 1.49.0.

  THE TRACKER (Discord, mr.moony_, 1.48.0/1.49.0: "the police buffalo says it has a tracker but its registered so i cant
  go into any workshop"; he did Randy's "¡Dale Mamba!" long before). 1.50.0's first answer, that a mod shop won't
  customise a police car at all, was a guess and is withdrawn. What the data shows: the '19 Buffalo's patrol list holds
  the integrated tracker word (0x3a402c7e), which every police '19 Buffalo Save Garage wrote up to 1.49.0 carried, and
  the police Tempesta got the advanced tracker row a game-made Tempesta has (its advanced word was always left out).
  So both carried a tracker of the kind a mod shop refuses (TRACKERS below); his report says the Mamba unlock didn't
  lift it on the Buffalo. Since 1.50.0 neither is written, and "untrack" takes it out of a police look already in a
  save (REMOVE TRACKER). Tested on the owner's PS5 (5 Dec 2026, the 1.50.0 build): a police '19 Buffalo added on a save
  before Randy's Mamba mission went into a mod shop with no tracker message, and so did the police '19 Buffalo and
  Tempesta of an end-of-story save once "untrack" took their trackers out. The owner's 1.45.0 PS5 test reported both
  cars modded; which mod shop or mod was tried isn't recorded.

  THE POLICE LOWLINE (pull request #132 by NexusRisen, 1.52.0): the third police look, the same way with another
  source. Neon Tide read no patrol list for it; its list in garagepolice is the 159 parts of the street patrol Lowline
  a game-written save of the owner's holds (garagedata.DONORS, under lowline_police_spec), word for word and in order,
  written under the NORMAL spec lowline_base_spec and its item, less the integrated tracker word (158 parts). No save
  holds a Lowline under its base spec, so _police_build takes a donor under <model>_police_spec only when the model's
  row item is vehiclespec_<model>_base_spec_item. Tested on a PS5 by NexusRisen (his report on the pull request, built
  on 1.51.0): delivered, takes fuel, and an auto body shop customised it. Not tested on the owner's PS5.
  THE SAME CAR (1.56.0; Discord, xjessi: "a police Tempesta not added after saving"): an add without a spot, or with
  a garage but no spot number, is skipped as "owned already" when the save (or that garage) holds the same car, and up
  to 1.55.0 that was any row of the model's item: a police look or variant asked for on a save with the plain car (or
  the reverse) was skipped with no word, and the page then said nothing changed, or saved the other edits without it.
  Now the same car is the same item with the same look (_plan same_car: the police variant asked, by _police_variant;
  else the police look or not, by _is_police_look), and a spot holding the model with another look is spot_taken.
  copyedits no longer drops a police add for a save that owns the model.

POLICE VARIANTS (add with "police": true and "variant": "<key>"; 1.50.0. Since 1.51.0, the owner's decision, no longer
  only with "experimental": true: every police and emergency look in the Police & emergency section is added with
  Experimental off, its model's garage_unseen gate (model_not_garageable) lifted for a police add. The cards keep
  saying which a PS5 has shown, the trackers rule and every other check stay)
  The game's own police standouts, its "Law & Order" set (PROG_VEHICLES_UNIQUE_LAW), as police looks, from research
  data by someasshole (the TwistIt handoff), generated by tools/gen_policevariants.py into garagepolicevariants.py:
  the Enforcer Coquette (the Coquette D10, "the C8"), the Valiant Tempesta and the Alpha Bison (Bison 1800). The other
  two of the set, the Lacewing Maverick and the Cold Case L35P, are a helicopter and a boat, which no garage holds.
  A variant is named by its preset hash (joaat of the preset name; the generator checks it, the model, the police spec
  and the name in the game's own text), the value the game writes in a standout's row (V_PRESET).
  WHAT THE GAME WRITES FOR A STANDOUT (46 game-written saves on the development machine, 56 rows of 21 standouts): the
  row names the model's own item, a serial of its own and the preset in V_PRESET; the record names the recipe's
  variation as its spec and lists the recipe's parts, less what the player changed since (Vanessa's Growler, unchanged:
  the same 140 parts in the same order; the SaveRift native build of the Lacewing Maverick in garagestock is the
  recipe's 70 parts in its order). 261 of the 265 recipes with a known model use <model>_base_spec; the four police
  ones use <model>_police_spec.
  WHAT SAVE GARAGE WRITES: the police look's way (POLICE LOOK above), the one PS5-tested here: the model's NORMAL spec,
  item and class, the variant's parts, a fresh serial and record number, VehicleBitSets 32 and V_PRESET 0. Not the
  police spec, which Neon Tide's PS5 test says takes no fuel and no mods; and not the preset, as the game pairs that with
  the police spec and no save holds the preset over a base spec. The rows under it are the model's usual ones (the
  Tempesta's game-made rows, as for the Police Tempesta), less any tracker row. NO TRACKER: the marker 0x41c9fac3 and the
  tracker words are left out (the Enforcer Coquette's recipe has advanced_tracker 0xbcd8a25f, the Alpha Bison's
  integrated_tracker 0x3a402c7e; a mod shop refused cars with either on a PS5, per someasshole), and no
  vehiclemod_*_tracker row is written under a variant.
  EVIDENCE PER CAR: the Enforcer Coquette was tested on a PS5 by someasshole (one of ten standouts confirmed in the game,
  built TwistIt's way: the standout's record under a borrowed inventory id with a nickname). Save Garage's own form of
  the Enforcer Coquette and the Valiant Tempesta was tested on the owner's PS5 (5 Dec 2026): delivered and working
  ('ps5': 'savegarage'). The Alpha Bison is not tested on a PS5. The Valiant Tempesta shares 122 of its 126 parts
  with the patrol Tempesta a game-written save holds on the street (research_scratch/leonida: tempesta_police_spec, the
  Police Tempesta's 127 parts in its order with no tracker); its four own parts are its markings. Every police list
  of these has one roof light bar part (cmn_siren_roofbar1_01 on the Coquette and both Tempestas, cmn_siren_roofbar1_02
  on the patrol '19 Buffalo, cmn_siren_roofbar1_02_tinted_rb on the Alpha Bison): none is a slicktop.
  THE GAME'S POLICE AND EMERGENCY CONFIGURATIONS (1.50.0, from the game's own vehicle data; tools/gen_policevariants.py
  has the method): a police car on the street is a configuration (carvariation) of the civilian model whose light
  patterns are the siren ones. The three standouts are configurations too (Valiant Tempesta = Tempesta 3, Enforcer
  Coquette = Coquette D10 1, Alpha Bison = Bison 1800 31, part for part). 21 more of them are offered the same way,
  keyed by Save Garage's own id (joaat "<model>_emergency_config_<n>"), labelled with the game's name and configuration
  number: the Tempesta 22, the Bison 1800 18 and 21, the Stanier G2 6, 16, 17 and 18, the '19 Buffalo 3, 7 and 8, the
  Coquette D10 12, the Gauntlet Hellfire 14 and 15, the Landstalker XL 4, the '07 Buffalo 3, the '99 Stockade 10, the
  Ambulance 4 and the Pumper 0. SLICKTOPS (no roof light bar part; police cars only): the Tempesta 22 (it keeps the
  bare roof mount), the Bison 1800 21, the '19 Buffalo 7, the Gauntlet Hellfire 14 and the '07 Buffalo 3. Their parts
  are the configuration's in its order (named parts as joaat(<name>); the native stock builds in garagestock are a
  configuration's list less the marker, which the generator checks), less the marker and any tracker word (nine of
  them list one), and they get the model's usual rows less any tracker row, as the standouts do. Only models with a
  record under their base spec are offered (the Lowline, Granger, Police Riot, Blast, the second Ambulance and the
  boats aren't). Only the '19 Buffalo slicktop (configuration 7) is tested on a PS5 (the owner's, 5 Dec 2026: added
  by Save Garage, delivered and working), and none is one of the PS5-tested Police Tempesta or Police '19 Buffalo
  (those are a patrol car's list from a save, not a configuration).
  read() names a car a variant (policeVariant, its key) when its record names the model and holds 80% of the
  variant's own parts (the ones neither the civilian build nor the plain police look of the model has; of two that
  qualify, the one with more of them there), and marks it policeLook. A
  variant goes through TRACKERS and REMOVE TRACKER below like any added car: never written with a tracker, and a
  parked one that has one (another editor's, or the game's own on first build) can be cleared with "untrack".
  WHERE THE STANDOUT PICKER MEETS THIS (STANDOUT VEHICLES below): a police standout is offered here only. The
  picker's catalogue has no preset of garagepolicevariants.BY_PRESET or BY_KEY (its generator leaves the Valiant
  Tempesta out, and _standout_build refuses one), and tests/test_garage_police_variants.py checks that no preset is
  offered twice (standout.BY_PRESET among the tables).

MAP BLIP / PERSONAL VEHICLE (GitHub #202, MartinXJason, 1.56.0: a police Valiant Tempesta added in Police & emergency,
  registered to Jason, parked in Paradise Garage spot 1, "arrives, drives and can be called with ScooterBrothers but
  never shows on the map as a personal vehicle, so it can't be found when parked"; other added cars do)
  Not a field Save Garage writes wrong, and not a field the save holds. The row a police look or variant gets is the
  same, column for column, as a plain owned car of the same model in the same spot registered to the same character: a
  diff of the Valiant Tempesta add against a plain Tempesta add (both "record": "donor", "owner": "jason", the same free
  spot) differs only in the record's part words and the car's child rows, never in the vehicle row (same ItemId, SlotIds,
  ParkingSpots, a fresh unique SerialNumber, VehicleBitSets 32 (PARKED_BITS), Owners player_jason, Properties the garage,
  RepairCosts 0, OriginalPresets 0, both bool columns). So nothing a mapped car has is missing from the police one.
  WHAT THE BLIP IS. The map's "find my car" blip is a character's one active personal vehicle, not every owned car. In
  every game-written save read here (A6a, the leonida patrol save, SARC0001) exactly the car that is OUT (parent
  vehicle_storage_personal, Properties 0, ParkingSpots 0, VehicleBitSets 0x820) is the one named by SerialNumber in
  ScriptVehicleTracking's personal-vehicle list (0e889caa) and in the world-position list (e2508dec, which carries its
  map position), and as that character's last-driven car (7babc747). No car parked in a garage spot is in any of those
  lists in any save. The game writes them at runtime when the player drives a car out and it becomes the active personal
  vehicle; a car wearing police or emergency parts is not made one, so it never gets the blip. A plain added car is the
  same until it is driven out and the game adopts it, which is why "other added cars show on the map" and this one does
  not: the difference is the game's runtime rule for an emergency vehicle, not anything in the save.
  WHAT SAVE GARAGE DOES. Nothing into ScriptVehicleTracking for an added car (it only takes a removed car's serial out,
  REMOVE CARS / pull request #86; _clean_tracking). It does not force the blip: that would mean moving the car out of its
  garage spot into vehicle_storage_personal with a made-up world position and naming a second active personal vehicle, a
  shape no game-written save has, and is exactly the wrong value this must not write. Instead the Police & emergency
  section says the car is written as the owner's car but the game will not put a police or emergency vehicle on the map
  as a personal vehicle (tests/test_garage_tempesta_map_202.py pins the row and that no tracking entry is written).
  DISTINCT FROM THE TRACKER. This is not the advanced or integrated tracker a mod shop refuses (TRACKERS, REMOVE TRACKER,
  TRACKER REMOVAL below): a police variant is written with no tracker word and no tracker row (VARIANT_OMITTED), and
  nothing here adds one. The map blip is a separate, runtime-only thing, and no fix here re-adds the tracker that feature
  removes.

LIGHTS AND SIREN ("sirens": [{"key", "bar", "livery", "lights", "sound"}] for a parked car, any of the four, or "siren":
  {...} on a police add; pull request #132 by NexusRisen, 1.52.0, the roof light bar; the livery, light pattern set and
  siren sound part since 1.54.0; EXPERIMENTAL, NOT TESTED ON A PS5: only with "experimental": true)
  Each one is a part word in its slot, swapped in its place among the record's words (else added at the end), every
  other word kept in order, never a tracker word more. Only on a model with a police spec whose record is already a
  patrol car's (both POLICE_MARKERS, a roof light bar part, or one of the model's police liveries or light sets:
  _siren_ok), parked in a garage spot; never a civilian build (bad_request). Written and checked as MODS is
  (_write_record_edits, every other record unchanged, each read back). Parked cars' edits name one save's record ids,
  so a copy leaves them out.
  * "bar": the roof light bar, one of the five the game's own police and emergency configurations use
    (garagepolice.ROOF_BARS), or null (a bare roof). Each bar is in at least one configuration of the game, but on
    other models: what the game draws when a model gets a bar none of its own configurations uses isn't known.
  * "livery" (Discord: dreamsofwillow, oosf_, cityslick: added police cars always wear the same livery): the livery
    of one of the game's police departments (garagepolicekit.MODELS, tools/gen_policekit.py has the method). The game's
    police cars are variations of the model's police spec, one per department (Vice City Police, Vice Beach Police,
    Leonida Highway Patrol, the county sheriffs ...), and each fills the Livery slot with that department's livery
    part, which carries its stickers. A save holds it as one word, so a police look always shows the livery of the
    car its parts list came from: the Police '19 Buffalo's is Vice Beach Police (05945925), the Lowline's Mariana County
    Sheriff (4ae8bda5), the Tempesta's its own (37691cad, no department). Only the model's own liveries are taken
    (police_kit_none otherwise).
  * "lights" (Discord T11, "blue only, as on LHP cars"): the light pattern set (slot 2964c66a), one the game gives the
    model's police variations or configurations. A set is a list of light patterns; the Highway Patrol's (870403ea) is
    the one whose siren patterns are blue, the others are red and blue. Only the model's own sets (a set's patterns
    address the lamps of the cars that use it).
  * "sound": true: the model's siren sound part (slot 6bb95519, garagepolicekit.SIREN_SOUNDS), added when the record
    holds none (some configurations, the Tempesta slicktop among them, list none). Nothing else is offered for it.
  THE SIREN SOUND (Discord T2: no siren sound on added police cars; the Police Montagne "no sirens or light bar" report).
  What the game data shows: the siren sound is a part (e98f6ca0 on most cars; the second of POLICE_MARKERS, which
  Save Garage has named patrol cars by since 1.45.0; the first, bae6a806, is the police scanner), and every
  <model>_police_spec lists the siren sound slot and the tag POLICE while no base spec does (but the two ambulances').
  Every police look and almost every police variant Save Garage writes already holds the sound part, as the game's
  patrol cars do, but under the model's BASE spec (POLICE LOOK: the police spec takes no fuel and no mods). On a PS5
  cars on the police spec had their siren: ALT-F4-sudo's Bison 1800 (#155, traffic yielded to it) and Neon Tide's
  Police Montagne ("siren and lights working"). So the record difference that explains the silence is the spec, and
  the fix offered is POLICE SPEC (below): the page points to it from this section. Not settled by a PS5 test of the
  same car both ways (THE TEST THAT SETTLES IT: one police look added twice, once on each spec, siren switched on).
  The Police Montagne variants hold the light bar parts and the sound part of the game's configurations (0, 1, 2),
  but on the base spec; the report doesn't say which spec or variant it was.

OWNERS ("owners": [{"key", "owner"}] for a parked car, or "owner" on an add; pull request #132 by NexusRisen, 1.52.0;
  EXPERIMENTAL, NOT TESTED ON A PS5: only with "experimental": true)
  The vehicle row's Owners column (V_OWNER): joaat player_jason, player_lucia, or 0 (shared), the three values the game
  writes for cars in garage spots (20 game-written saves on the development machine: 13 garaged rows Jason's, 15
  Lucia's, 68 shared, and 4 holding -1, which is never written over). What the game does with a value changed by an
  editor is not known (which character sees or can take the car out). Only for a car parked in a garage spot, not
  impounded (read_only otherwise; read() says ownerEdit), changed in place with every other column and row checked.
  An add's "owner" is written in its new row (not on an edition car). Edits of parked cars aren't copied to another save.

MOVING CARS ("moves": [{"key": record id or "guid:<16 hex>", "to": "<property>:<n>"}]; pull request #171 by huoadf,
  1.54.0; EXPERIMENTAL: only with "experimental": true; WITHIN ONE GARAGE ONLY since the PS5 test below)
  Puts a car parked in a garage spot into another indoor spot of the same garage (never a safehouse's parking, where
  the game keeps story cars, either way). A car already in that spot takes the moved car's old spot (a swap). What the
  game writes when it parks a car somewhere else (A4 to A6a, the Comet S2 from the GTA+ garage to a safehouse garage):
  the same row, GUID, serial, record and rows under it, its Parent the new garage_0N, Properties the new property; in
  all 249 garage rows of 30 game-written saves ParkingSpots equals SlotIds and Properties is the garage's property. So
  the move changes the vehicle row's Parent, SlotIds, ParkingSpots and Properties only (within one garage: SlotIds
  and ParkingSpots), and _write_moves still keeps ParentGuids and every list's parent indices right for a car that
  changes garage; the result is checked against an expected inventory built from the parsed values
  (_verify_inventory) and read back (each car in its new spot, no spot holding a second car).
  PS5 (huoadf, on the pull request, 7 Dec 2026, with the pull request's own build): a '90 Elegy moved from Mitchel
  Auto Center to an empty spot of Port Gellhorn Station Garage showed up and drove out; a swap of the Thrax (Atlantic
  Court Garage) and a Caracara 4x4 (Persistence Road Garage) put the Thrax in Persistence Road, but the Caracara was
  not in Atlantic Court: the spot was empty. Read again on the saves here: the pull request's writer and this one
  write the same bytes for that swap (two rows' Parent indices and Properties exchanged, nothing else, every other
  section the same), the shape of the row the game itself writes in that spot; no other section names a car's garage
  (the car's GUID, serial and record id appear only in the inventory and its record, the garages' ids only in the
  inventory and the unlock sections). So nothing written tells the game to drop the car: it looks like a rule of the
  game's own for that garage and car, perhaps a size limit (Atlantic Court Garage is property_oceanbeach_garage_sb_03;
  no save on the development machine has a pickup parked in it), which a save
  doesn't show. Until a garage's limits are known, a car stays in its own garage: a move to another garage is
  other_garage, and read() gives a car in a one-spot garage moveEdit false (one_spot).
  Moves run after remove and replace (a car can go into a removed car's spot) and before the adds (an add can't take
  a spot a move filled: spot_taken). A car already in its spot is skipped, so the same moves again change nothing.
  Refused: stale_item (no car has that record id or GUID), record_shared (two rows have that record id), read_only
  (a car read() gives moveEdit false: not parked in a garage spot, impounded, an edition car, a story car in a
  safehouse's parking, out of its garage or at a shop (transient bits 0x400/0x800/0x1000), an aircraft or military
  vehicle or any car whose record is another model: the ScooterBrothers slot, whose garage door must stay shut, or a
  car in a one-spot garage), bad_spot (no such spot, a safehouse's parking, an impound lot, or a standout look outside
  an indoor spot of a standard garage), not_owned, other_garage (a spot of another garage), spot_taken (an edition
  car's spot, or a car there that can't move), experimental_only.

TRUNKS OF ADDED CARS (1.57.0; Discord, lurannh, PS5: a heist bag wouldn't go in the trunk of a car Save Garage added)
  The game writes one trunk row under the cars it makes: vehicle_trunk_storage_<n> at slotid_trunk, quantity 1, not
  equipped, in the main list, no rows under it until something is stowed (slotid_trunk_slot_<i>: a stash bag each, its
  loot at 0xe2f17c38). Until 1.57.0 an added car got it only for the 13 models garagedata.MODELS had a size for, so most
  added cars (Thrax, Tempesta, Growler, Kamacho ...) had no trunk, and a bag had nowhere to go. With one (the Trunks tab,
  pull request #227) an added Thrax kept ten bags through a save and reload on a PS5 and they sold at a fence (kingchenc).
  garagetrunks.py (tools/gen_garagetrunks.py, which says what counts) has the size per model, first match wins: SEEN,
  the row the game wrote under its own cars of the model in the decrypted saves on the development machine (54 models;
  one size each, no model with two); GAME, the trunk row of the default contents the game's item database gives the
  model's vehicle item (93 more cars; it agrees with SEEN on 52 of the 53 models both have, the Ganado is 6 there and 4
  in every save, and SEEN stays); TYPE, the size of the model's storage type (model_info 90fd77d1: every model of a type
  with a GAME size has one size, 149 of 149) for the 5 cars the item database gives no contents; ESTIMATE, 2 for the 5
  cars nothing sizes (GitHub #283, below). The 13 models garagedata.MODELS had keep its size (TRUNK_FROM 'garagedata');
  the others are 'saves', 'game', 'type' or 'estimate'. Every model of WEAR_CLASSES gets a size; other classes only from
  SEEN. Sizes are 2, 4, 6 and 10 (the vans: Burrito, Speedo, Youga ... are 10 in the item database). The row is the one
  the 13 models have always had (_vehicle_child_rows: after the wear rows), so nothing new is gated; only its size comes
  from the table. A police look keeps garagedata's size only (GD_TRUNK): its rows are the PS5-tested 1.45.0 ones. A
  standout or game look of a model with a known size gets the trunk when its recipe has none (_standout_build, as #136
  did for size 6). OPEN: garagedata's Elegy 4 is the GTA+ edition car's row; the 5 game-made plain Elegys of SEEN and
  the item database have 2.
  #283 (Datadelete10426, 1.56.0): with no trunk row the game's trunk count climbs as items go in (2/8) and items past
  the second can't be taken out; the first 1.57.0 table still left 33 car models without a size (plain Dominator, Neon,
  Stallion, Slamvan, the vans ...). ESTIMATE covers the last 5 (Bandito, Blast, Outlaw, Spritz, Trotter: no storage
  type and no default contents in the game's data, so nothing says what the game gives them): the smallest trunk the
  game writes, so the car always has a trunk row, never more room than a game-made car has. read() says so
  ('trunkFrom': 'estimate') and the Trunks tab marks the size as an estimate.
  "trunkEdit" on an add ({size, slots}, as a "trunks" entry has them, the same experimental rule): the Trunks tab's edit
  of the car this add puts in. "trunks" and these run last (_apply), so the trunk of a car added in the same edit is
  there to edit (before 1.57.0 such an edit found no car and was dropped without a word); a "trunks" GUID the save
  doesn't hold is stale_item, and the trunk of a car this edit takes out is skipped with a log line.

STANDOUT VEHICLES (add with "standout": "<preset>", only with "experimental": true; pull request #92 by DKSus17, 1.51.0)
  The game's standout looks of ordinary cars, 54 of them, from DKSus17's research: standoutdata.py, generated by
  scripts/gen_standoutdata.py, keyed by (model, preset hash), with hashes only: the spec (joaat(<model>_base_spec)),
  the spec item, the preset the row keeps (V_PRESET: the preset, or 0), the parts in their order, the child rows
  (item, slot, equipped) and where each recipe came from (a story-mode collection, a Mall Rats donor save by drip.zk,
  SaveRift's native catalogue or XenoKing's car library), bound together by a CRC-32 the generator writes.
  _standout_build checks a recipe in full (the model's item and normal spec, every part and row a 32-bit hash, no
  slot twice, no reserved slot, a registration or trunk row only as the game writes one, the checksum) when _choice
  takes the add, so a bad recipe stops the request before anything is written (invalid_standout). It is written as
  a built record (_stock_record_raw: Save Garage's header, plate and footer, a fresh record number) with the recipe's
  rows under it, into a spot named explicitly ("<property>:<n>") of a standard garage the save already owns (bad_spot
  otherwise: no parking, no property given in the same edit, no first free spot). The same model with the same
  preset, spec and parts in the spot already makes the add a no-op; another car there is spot_taken.
  NO TRACKER (TRACKERS below): the generator takes the tracker words, the marker and any tracker row out of every
  recipe, as for every car Save Garage adds, _standout_build refuses a recipe that still has one, and _build and
  _record_raw_bytes keep their own checks. No police standout (above).
  PS5 (DKSus17's, firmware 14.40, reported on the pull request): all 55 of his variants (these 54 and the Valiant
  Tempesta) loaded, worked and stayed after a save and reload, added by his branch on the 1.44.0 and 1.45.0 writers
  (4 Dec 2026), with their trackers then. This form (1.51.0: without trackers) is tested offline only. He saw the
  Firebug Dominator grey with a closed hood (its reference is red, supercharged) and an orange tracker light on the
  Rocket Slamvan, whose recipe has no tracker part; both stay as they are.
  TRUNK (issue #136, pull request #147 by dylldev, 1.53.0): the recipes' child rows have no trunk row, so a Truth &
  Justice Caracara added from one couldn't stow a bag. Game-made Kamacho and Caracara 4x4 cars carry
  vehicle_trunk_storage_6 at slotid_trunk (eq False, the main list), and with that row added a Caracara kept a stowed
  bag across a save and reload on a PS5. _standout_build adds that row to every recipe of a STANDOUT_TRUNK_6 model that
  has none. A car added before this keeps its rows.

GAME CONFIGURATION LOOKS (add with "standout": "<key>", only with "experimental": true; 1.52.0; NOT TESTED ON A PS5)
  Discord, beeb.o (1.51.0): the Mod shop fits the RWB-style wing of the street racer's '88 Comet but not its wide fenders.
  The wing is cometretro_whaletail_wing_01 (67e3c6a3) in the spoiler slot, which garagemods offers. The fenders are one
  part, cometretro_body_kit_widearch_01 (6840fec1: the wide arches, both front wings and the bumper and skirt pieces that
  go with them), in the slot body_kit (9bbfb64c), which garagemods.SLOTS leaves out. The catalogue has a shop item for
  it (cc38c32b at slotid_vmod_cometretro_base_body_kit), but no game-written save on the development machine holds a
  body_kit part in a car's record as a bought mod: 64 decrypted saves read again for 1.52.0 have 47 rows at
  slotid_vmod_<model>_base_body_kit under 16 models (Ganado, Thrax, Toros, Comet S2 ...), each an item whose part word
  is no modelled part of the car and is never in the car's record; the only body_kit words in records are
  configuration parts (the GTA+ Elegy's, a Buzzard's, an Airgator's). None holds an '88 Comet. What the game writes
  when the kit is bought is not known, so the slot stays out of the Mod shop.
  The game builds three configurations of the '88 Comet with the kit and the wing (5, 6 and 7 of its 10; 7 is the blue
  one, the street racer's). They are offered whole, as the standouts are: garagelooks.py, generated by
  tools/gen_garagelooks.py from the game's vehicle data, in the standout recipe's shape and checked by _standout_build
  the same way (checksum, no tracker word, marker or tracker row). Parts: the configuration's, in the game's order (as
  the model's native stock build in garagestock is its configuration 0 less the marker and the tracker), under the
  normal spec cometretro_base_spec and its item, no rows (the stock build has none), preset 0, keyed by Save Garage's
  own id joaat("cometretro_config_<n>"). read() lists them with the standouts ("look": true, "config": the configuration
  number, which the 3D view and the Mod shop show). The model itself is garage_seen but never owned in a game-written
  save, so neither the plain car nor these looks have been seen on a PS5.

GAME VARIANTS (1.54.0; garagevariants.py, generated by tools/gen_garagevariants.py; EXPERIMENTAL, NOT TESTED ON A PS5)
  The game's vehicle variants Save Garage didn't offer, from the game's own vehicle data and someasshole's standout
  research, each added only with "experimental": true:
  * more game configuration looks (as above, "standout": <key>): the Comet S2 hardtop (GitHub #137, nichtlegacy: its
    configuration 4, which the game's row keeps as OriginalPresets 25fd8a86, so that preset is both its key and the
    V_PRESET written) and the body kit (widebody) configurations of the '90 Elegy (18) and the Dubsta (6); since
    1.57.0 also the pig police '95 Impaler SZ (impaler5 configuration 8, a Discord request: the pig ears and light bar
    roof part, the front plow, cyan headlights, pink exhaust flames; no standout recipe and no emergency configuration)
    and the Anime Akane (akane configuration 5, a Discord request: its livery part 31c04842 is the anime wrap; found
    through a car share code a player took from their own save, so read() marks it "fromSave" and the page says so; the
    game keeps it as OriginalPresets 06e1588a, configuration 5's own name, so that is its key and the V_PRESET written);
  * the game's standouts no table had (181: someasshole's recipes less the ones standoutdata, garagelooks and
    garagepolicevariants have, land vehicles a garage holds, on the model's base spec), "standout": <preset>, written
    with the preset in V_PRESET as the game's standouts are. Each is one of the game's configurations of the model
    part for part (read() config, for the 3D view). Bret's Rebel (GitHub #170) is among them; owners report it clips
    and explodes when its garage door is opened, so read() marks it oversized and the page says to call it;
  * a build of the game's configuration for the models that had no record (source 'gamedata', garagevariants
    GAME_STOCK): the 13 garage_seen models of CARS WITHOUT A RECORD, which went in without a record before, and the
    Granger, Police Riot, second Ambulance, Blast, APC, Ridgway, Taco Van and three planes, so the police
    configurations of the first four can be offered and the military vehicles and planes called. An add of one is
    experimental_only without "experimental" (it was no_parts_record), and "record": "none" still writes the old shape;
  * more police and emergency looks (POLICE VARIANTS, garagepolicevariants 'experimental': True): the Police Montagne
    (the game keeps its three configurations under joaat("montagne_police"), 9d45fc69, Montagne parts with no model of
    their own; written on the Montagne under montagne_police_spec, the spec that list belongs to: Neon Tide's police
    Montagne on it "arrives as a police car, siren and lights working"), the unmarked Montagne (its configuration 13:
    the police partition and wheels, no siren light patterns), the Lowline's five other police configurations (over
    its street patrol record), the Granger's, the Police Riot's seven, the second Ambulance's and the Blast's.
  * 1.55.0, the same way and with the same rules: the Tormentor, Chrome and Azalea Street Blazers, standouts of the
    Street Blazer (blazer4, e5ba6858: their recipes name model 01ae51fc, which has no vehicle data, but their variation
    is blazer4_base_spec and every part is in the Street Blazer's own data, so they are written with model e5ba6858,
    as every standout is; each is one of its configurations, 21 to 23);
  * 1.55.0, the game's mission versions as looks of their base model (garagevariants MISSION, "standout": <key>): 19
    configurations of unnamed models in the game's vehicle data that have no inventory item of their own, the rally
    Sugoi (5b653ef6, four), two Bison 3800 versions (0d84c659 with the bull bar, 85e85c24 off-road), the '70 Reclaimer
    Tow (6e7590fc, five) and two more '70 Reclaimers, a Transient, the Boomazoom's (the Speedy Boomazoom's parts among
    them), a Boxville's and a Brigade's. Each is the Police Montagne's way: the configuration's parts on the BASE model,
    its <base>_base_spec, item and rows, preset 0, keyed by Save Garage's own id
    joaat("<base>_mission_<variant>_config_<n>"). The variant's own model hash is never written: a record naming a
    variant under the base's item is the GTA+ Elegy's shape, and an added GTA+ Elegy stayed invisible in its garage
    (GitHub #85; thought to be delivery gating, but not ruled out). The parts only the variant's own model (or one
    other model) has are left out (read() dropped), the shared ones (in two or more models' data, and the shop's wheel
    parts) are kept, so some of a version's own pieces (a tow truck's rig, a roof light) may be missing. read()
    mission gives the version's model hash for the 3D view.
  Not addable, and why: boats, trains, trailers and props (the wheelchair, whose call crashed a game), industrial
  machines (the CR5013 crashed a game), trucks, the DZY drones; the mission versions on trucks (the box trucks on the
  MB2-10, Mule and Rubble) and the trailer's; the Kit Car (Ultimate Edition content).

STANDOUT VEHICLES CALLED WITH SCOOTERBROTHERS (1.55.0; garagevariants CALLED; EXPERIMENTAL, NOT TESTED ON A PS5)
  The game's 16 aircraft standouts from someasshole's recipes (the Love Fist Shamal, the Lacewing and Black Dragon
  Mavericks, four Mallards, the Stolen Valor 300-H and the rest) were left out in 1.54.0 only because no garage holds an
  aircraft and Save Garage refused "slotModel" on a standout (bad_slot_model, a Save Garage rule: the PS5-tested call
  takes the record's model and parts, whatever the row says). Each base model is CALLABLE. An add with "standout": <the
  recipe's preset> and "slotModel" (with "experimental": true, a road car of SLOT_CARS and an indoor spot of an owned
  standard garage, as any standout) writes the call's row exactly (the road car's ItemId, preset 0, the aircraft's
  serial, rows and compendium entry) over a record of the recipe: its parts on the aircraft's <model>_base_spec, its
  model at offset 20, the marker and every tracker word (aircraft_tracker, military_tracker among them) left out, so
  there is nothing for "untrack" to take out. Preset 0 rather than the recipe's: a preset of an aircraft's look on a
  road car's row is a shape no save has, so only the record differs from the PS5-tested LAZER call. Without
  "slotModel" it is standout_call_only; with "armed" bad_request (the recipe brings its own parts; the Bogskimmer Sea
  Sparrow is no armed build). The same add again into the same spot (same road car, model, preset and parts) changes
  nothing. Call it outside in an open area, and don't open the garage door where it is parked, as for any call.

POLICE SPEC (GitHub #155, ALT-F4-sudo; 1.54.0)
  A car's record names a spec at bytes 16-19; 25 land models have a second one, <model>_police_spec (POLICE_SPEC, from
  garagepolice.POLICE_MODELS less the boats). ALT-F4-sudo set a Bison 1800's to bison1800_police_spec (0x70612be3) and
  worked out the record's CRC-32 again: on a PS5 traffic yielded to its siren. Neon Tide's PS5 test of its "police
  build" (the same spec) says such a car takes no fuel and no mods. Save Garage writes it two ways, the row keeping
  the model's own item and nothing else changing: an add with "policeSpec": true (the build's spec word replaced,
  _with_spec; with a police look or variant too), and "specs": [{"key", "police": bool}] for a car parked in a garage
  spot whose record names its model and the model's base or police spec (read() policeSpec, specEdit, specWhy),
  switched in place (_apply_specs: the spec word and the CRC-32, read back). The Bison 1800 is PS5-tested
  (POLICE_SPEC_PS5) and needs no "experimental"; every other model's police spec does (switching back to the base spec
  never does). On the police spec a record is layout to the plate, upgrade, mod and siren edits, which all expect the
  base spec, so the switch goes last in an edit (apply), after those on the same car (1.54.0 switched first and refused
  a plate or an upgrade with it as read_only, Discord, 7 Dec 2026). Refused: no_police_spec (a model without one),
  police_spec_conflict (an edition car, a standout, a car called as another, "record": "none"), experimental_only.
  1.57.0 (skeletonpelican, Discord, 1.56.0, PS5): a '92 Patriot added on police spec with Experimental on was also
  called with ScooterBrothers by the page, and every save of that edit failed as a bare bad_request ("the edit for
  garage didn't match this save (garage.py line 3640)"). The refusal is police_spec_conflict now, its detail
  "<model hex> <what>: <label>: police spec can't go with <what in words>" (what: edition, standout, call, norecord,
  PSPEC_CLASH), so the page names the car and the choice; the page no longer builds such an add.

HELD BACK (model_held_back; HELD_BACK)
  Models Save Garage no longer adds, with experimental or without, because a PS5 showed them breaking the game: the
  CR5013 (crane, Industrial, garage_unseen, so only ever added with experimental), which crashed the game when
  called (Discord, 1.48.0). Its record is the SaveRift native build of its own model (crane_base_spec, 55 parts, no
  child rows, no trunk) and none of the 88 saves on the development machine holds a CR5013, so nothing in the data
  shows the fault: the game itself never parks one. The other Industrial machines added from the same kind of build
  (Bulldozer, B3000 Excavator, Furrow TC 2350, '99 Fieldmaster) are untested and stay behind experimental. read()
  leaves held-back models out of the catalogue and marks a car of one already in the save (heldBack), which the
  Garage can remove.

TRACKER REMOVAL ("tracker": true; garagetracker.py has the details; experimental, PS5-tested 4 Dec 2026)
  The values Randy's optional mission "¡Dale Mamba!" (task e3d0f7e5) writes when it unlocks the removal of advanced
  trackers, so a mod shop customises a car with one (a car Save Garage added among them) before that mission: two
  unlock states, a bit of Randy's showroom contact and two content bools. Skipped when the save has the mission done;
  tracker_too_early before the showroom contact exists. Whether Randy offers the mission afterwards isn't known yet.
  read() gives its state under "tracker".

TRACKERS (1.50.0; someasshole's findings, tested on a PS5 by someasshole, checked here against our own data)
  What a tracker is in a save: a word in the record's parts, advanced_tracker (0xbcd8a25f; at a mod shop "won't service
  stolen vehicles with advanced trackers") or integrated_tracker (0x3a402c7e, the "standard tracker"), and on some cars
  one row under the car, vehiclemod_advanced_tracker (0x2650b00f) or vehiclemod_integrated_tracker (0x24532939) at
  slotid_vmod_<model>_base_tracker (each name joaat-verified). Tested on a PS5 by someasshole: taking out the word and
  the row made a mod shop accept the car, twice (a Schutzen, 2 Dec 2026, with other values changed in the same edit; a
  Schafter V12, 3 Dec, on the record the game wrote once the car had been ordered); swapping advanced for integrated
  only changed the refusal to "standard tracker". Also by someasshole: a short record (the garage form Save Garage
  writes) can get the game's own integrated tracker when the game first builds the car (a Schafter, 3 Dec), and a
  complete game-built record without a tracker came without one (4 Dec).
  What Save Garage wrote up to 1.49.0: 12 of the 56 garagedata donor records carry a tracker word (advanced: Tempesta,
  '64 Mamba GT, Vitello, '96 Infernus, Toros, Banshee, Zorrusso, Paragon; integrated: Baller, Contender, Bison 3800,
  Lowline), and 26 of the 237 garagestock builds the integrated one (the V-STR, Cavalcade XL, Landstalker XL and '50
  Hermes among them): 33 models in all went in with a tracker word. The police '19 Buffalo's patrol list holds the
  integrated word; the police Tempesta's list holds the advanced one, which OMITTED_PARTS always left out, but the
  Tempesta's game-made rows (garagepolice.mod_rows) include the advanced tracker row. That fits the reports: #95's
  Toros, Paragon, '96 Infernus and '50 Hermes, the Police '19 Buffalo (THE TRACKER above) and the V-STR "came with a
  tracker after being added". #95's Vigero ZX was written without one, which the game's own tracker on first build
  may explain.
  Our saves (36 decrypted, read again for 1.50.0): the tracker words are on cars Save Garage added that the game then
  saved (the owner's 1 and 2 Dec 2026 downloads, where those donors come from, and the 1.45.0 PS5 test's cars), with
  no tracker row under any of them, and on none of the owner's own bought or story cars (A0-A6, B7). In the 100% save
  (a player's, weak support) a Baller carries the integrated word and a Toros the advanced row with no word. No save holds the same build with and without a tracker, so that a car without one differs by
  exactly the word and the row rests on someasshole's PS5 tests, not on a pair of our saves.
  Since 1.50.0 (WRITE_TRACKERS off) an add or a replacement writes no tracker word (OMITTED_PARTS for a built record,
  _tracker_free for a donor; _record_raw_bytes refuses one) and no tracker row; the row's GUID is left unused, so the car
  is what 1.49.0 wrote less exactly its tracker (the 1.45.0 PS5 test's police cars with "untrack" applied are, section
  for section, what 1.50.0 writes). The police variants (POLICE VARIANTS above) are new in 1.50.0 and never carry one:
  their parts lose the tracker words (VARIANT_OMITTED: the Enforcer Coquette's advanced one, the Alpha Bison's
  integrated one) and no tracker row goes under them (the Valiant Tempesta's Tempesta rows lose theirs). Tested on the
  owner's PS5 (5 Dec 2026, the 1.50.0 build): a Toros, a V-STR and a Police '19 Buffalo added to a save from before
  Randy's Mamba mission (tracker removal not unlocked) each went into a mod shop with no tracker message. TRACKER
  REMOVAL above stays as it was.

REMOVE TRACKER ("untrack": [record id ...]; experimental, tested on the owner's PS5 on 5 Dec 2026)
  For a car already in a save: one an earlier version or another editor added, or one the game built with its own
  tracker (order it once and save, as someasshole did with the V12). Takes the tracker words out of the car's record
  (record_drop_words: the word list shortened, the lengths and the CRC worked out again, every other byte and TLV as
  it was) and its tracker row out from under it (spliced out as remove takes rows out), nothing else; the inventory and
  the records are checked against what they must be and read back (_apply_untrack). Only a car standing in a garage
  spot with a record of its own, as plates have it: read() gives each vehicle trackerKind ('advanced', 'integrated' or
  None), trackerEdit and trackerWhy (not_parked, no_record, shared or layout, _car_trackers). Refused: stale_item (no
  car has that record id), record_shared (two rows have it), read_only (a car whose tracker it doesn't take out). A
  car without a tracker is skipped, so applying the edit again changes nothing.
  1.56.0 (GitHub #196: "Remove tracker isn't available on any car that comes with a tracker", a finished Xbox save):
  the rules that keep it from a car are now each said on the card. read()'s trackerWhy is impound (in an impound lot),
  not_parked (a personal, stored or edition car), parking, no_record, shared or layout. A car in a spot of a
  safehouse's parking (Save Garage adds cars there with "experimental") was not_parked up to 1.55.0; its record and
  tracker row are the same as a garage car's, so "untrack" takes its tracker out with "experimental" (trackerWhy
  parking, trackerExp; experimental_only without it). Not tested on a PS5 in the parking. Nothing else hides it:
  "untrack" needs no "experimental" for a garage car, the save's own tracker removal (tracker_too_early, below) is a
  separate edit that doesn't take a tracker out of any car, and an Xbox save is edited exactly as a PS5 one.
  PS5 test (5 Dec 2026): a Toros 1.49.0 added with its tracker, which a mod shop refused on 4 Dec before Randy's Mamba
  mission, went into a mod shop after "untrack"; so did the police '19 Buffalo and police Tempesta of an end-of-story
  save.

MODS ("mods": [{"key": record id, "set": {slot: part | null}}], and "mods": {slot: part | null} on an add; 1.51.0)
  EXPERIMENTAL, NOT TESTED ON A PS5: only with "experimental": true (experimental_only), and every page string says so.
  Changes the visible parts of a car parked in a garage spot (its record in the garage form, as plates have it) or of a
  car Add a car builds (a record is needed: mod_no_record): front and rear bumper, splitter, skirts, spoiler, diffuser,
  hood, intakes, exhaust, grille, bull bar, skid plate, snorkel, wings, mirrors, roof, roof rack and accessories, roof
  lights, aerials, towing, truck bed, rims and livery (garagemods.SLOTS; generated by tools/gen_garagemods.py from the
  game's vehicle data, its livery data and its item catalogue), since 1.55.0 the slots of 1.55.0 SLOTS below and since
  1.57.0 those of 1.57.0 SLOTS. Not the body shell, chassis, brakes, a car's seats, tyres, factory paint or the
  tracker, nor the body kit (no game-written record holds a bought one: GAME CONFIGURATION LOOKS).
  WHAT THE GAME WRITES WHEN A MOD IS BOUGHT (the owner's game-written saves, and 71 distinct decrypted saves read again
  for 1.51.0, editors' saves set apart):
  * the part goes in the car's record as one u32 word, joaat(<part name>) (vehicles.json's part hash). Between B7a and
    B7b (playthrough B, game only) the '70 Ganado (serial 1132238284) had 25 mods bought (nummods.ganado 2 -> 27,
    spendvehiclemods.ganado 100 -> 9,399): its front bumper ganado_bumf_01 (28e9a81b), rear bumper ganado_bumr_01
    (c0b35cbf), splitter ganado_splitter_01 (a6c5199d), hood fcd0f37d, exhaust d888195c, intakes 3f3539c7 and roof rack
    0723ab1a went into slots that held no word before (the stock state: the body's own part), and its rims rim_muscle_005
    (73c57f61) were replaced by 12f6d8ce;
  * a mod slot holds at most one word: of 183 distinct game-written records, no slot of the model's data holds two;
  * a row under the car for each bought part: the shop's item at slotid_vmod_<model>_base_<slot>, Quantity 1, not
    equipped. The item is the catalogue's for that part word (catalog_sp, table 0622eda3: item, part word, category,
    the slots it may be held in), and joaat('vehiclemod_' + part name) wherever the name is known (vehiclemod_
    ganado_bumf_01 = fbcf55c8, vehiclemod_impaler6_bumf_01 = 64b218ac, vehiclemod_rim_uni_10_suv_013 = ede91087, ...,
    the same rule as UPGRADES' nitrous and the tracker items). The Ganado got 39 such rows in B7b, each with the part's
    word in its record. Across the saves, every row of an editor slot under a game-made car names the word its record
    holds in that slot (411 of 411; the 11 that don't are cars an editor wrote: the 1.45.0 test's police Tempesta rows
    and one Toros);
  * when a slot's part changes, the old word and the old row go and the new word and a NEW row (a fresh GUID) come:
    91 of 91 row changes between saves of the same car (the same GUID), old word gone and new word there in every one;
  * the stats spendvehiclemods.<model> and nummods.<model> rise (the Baller ST-D's $90 respray, A4 -> A5; the
    Ganado above). Nothing is paid here, so they stay, as an add leaves the purchase counters;
  * a part in a slot without a row is what a configuration's part is (446 slot words in game-made records have none):
    a part the catalogue has no item for (most police liveries, such as the '19 Buffalo's 888559ca) is written as a
    word alone.
  WHAT SAVE GARAGE WRITES: per slot asked, the record's word swapped in place, added at the end (an empty slot) or taken
  out (null: the stock, only on a slot that some configuration of the model leaves empty, else mod_no_stock); the row
  of the slot taken out and a new one written for a part with an item (_mod_changes). Every other word, byte and row
  as it was; the CRC worked out again (record_set_words); the inventory and the records checked and read back
  (_apply_mods). A slot already as asked is skipped, so applying again changes nothing. Never a tracker word or a
  tracker row (mod_tracker; TRACKERS). On an add the build's words get the same change and the rows go under the car
  with its other rows (_mods_for_build).
  NOT KNOWN (why this is experimental): whether the game takes a part it didn't fit itself; other words the game may
  write with a part (the Ganado's 25 purchases changed about 90 words at once, paint and wheel words among them, so a
  one-part purchase was never isolated); whether a rim of another size needs its wheel-size row too.
  1.55.0 SLOTS (EXPERIMENTAL, NOT TESTED ON A PS5; tools/gen_garagemods.py 1.55.0 ADDITIONS, the findings in
  dev_scratch/findings/vehicles-weapons.md items 3, 6, 8 and 9): written exactly as the slots above, one word in the
  record and the shop's item at slotid_vmod_<model>_base_<suffix>, because that is the shape the game-written saves
  hold for each (read again 7 Dec 2026 from 39 distinct game-written saves, 281 cars; the word and the row agree in
  every row of rims 199/199, wheel_rim_size 173/173, plate_front_rear 167/167, plate_base 172/172, light_tint_front
  17/17, exhaust_vfx 30/30, the engine stages 41/41, transmission 14/14, boost 63/63 and the respray_* slots offered,
  but for one '72 Tulip whose stitching, exhaust tips and roof colour rows name another colour than its record):
  * rims: the shop's shared rims (catalogue category 2f8805ac, the ones the game names) of the model's wheel family,
    car or bike, besides its own: 97 times a game-written record holds a shared rim its model's own data doesn't list.
  * wheel_rim_size ("Sizing: 1" to "Sizing: 27", cmn_statmod_rim_size_decrease_NN / increase_NN), plate_front_rear
    (plate design), plate_base (plate frame), plate_position (the bikes' plate positions, per model as a bumper is),
    light_tint_front, exhaust_vfx and the part finishes respray_ext_bumper_f/_r, _bonnet, _mirrors, _trim1, _roof,
    _spoiler_body, _bedliner, respray_eng_exh_tips, respray_int_stitching, respray_wheel_brake_caliper: the shop's
    shared items of the slot's category, on the models whose own data (or a game-written save) has the slot.
  * engine: Engine Upgrade Stage 1 to 4 of the model's engine family (<family>_statmod_engine<N>), only where the
    family is known from the game's configurations or a game-written save of that model; transmission: Levels 1 to 3
    (Level 3 is UPGRADES' PS5-tested transmission); boost: nitrous or KERS (one slot: the game holds one of them).
    A car with Level 1 here shows UPGRADES' transmission as blocked (another item in the slot), as before.
  Left out, though the findings list them: factory paint (manufacturer_paint), its finish (manufacturer_paint_type),
  the Pay'n'Spray paint and window tint (manufacturer_window_tints). The game writes their row under the car, but no
  game-written record holds their word (246, 248, 23 and 97 rows across the saves read), and a respray changes about
  ten colour words of the record (the Baller ST-D's $90 respray between A4 and A5: 10 words out, 9 in, none of them a
  shop item) that no data here maps to a colour: Phantom gave the Baller one set and a Schafter V12 another. So where
  the colour is stored is not proven, and nothing is offered for it. Also out: respray_chs_frame (its row is without
  its word 191 times of 260) and respray_ext_roof_colour (the game names none of its items). Also not known for the
  new slots: how a plate design goes with a plate_text word (PLATE WORD), and which wheel sizes the shop lists for a
  given model.
  1.57.0 SLOTS (EXPERIMENTAL, NOT TESTED ON A PS5; tools/gen_garagemods.py 1.57.0 ADDITIONS, the findings in
  dev_scratch/findings/vehicles-weapons.md items 1, 2, 4 and 7): the slots INSTALLED_PART_SLOTS showed read-only whose
  game-written shape is the one above, one word in the record and the shop's item at slotid_vmod_<model>_base_<suffix>
  (read 9 Dec 2026 from 30 distinct decrypted saves, 164 cars with a record; every row of these slots names a word the
  record holds: steering 15/15, plaques 15/15, interior_shifter_head 15/15, bonnet_catches 25/25, bumper_f_canards
  8/8, roof_scoops 6/6, sidesteps 2/2, interior_rollcage 4/4, induction 25/25, the bikes' seats 4/4,
  tyres_sidewall_sticker 31/31). Written exactly as the slots above, by the same code:
  * per model, as a bumper is: canards, roof scoop, side steps, roll cage (interior_rollcage), the bikes' seats and
    induction (blowers, superchargers and filters). Induction is the slot UPGRADES' turbo is held in, so the turbo is
    one of its options (the same word and row UPGRADES writes) and a blower there shows UPGRADES' turbo as blocked, as
    a game-written car with one does.
  * the shop's shared items, as the 1.55.0 shop slots: hood catches, steering wheel, shifter, interior plaque and tyre
    lettering (tyres_sidewall_sticker), on the models whose own data or a game-written save has the slot.
  Left read-only (INSTALLED_PART_SLOTS still lists them): tyres (tyre_presets: 16 of 16 rows have no word in the
  record, so what the record holds for a tyre is not known and a row alone is not the game's shape), a car's seats
  (Modern High-end Seats on five game-written cars, a row with no word in the record; only the bikes' data has a seats
  slot), window tint and paint (above), the body kit, and the brake discs (none of their items has a shop name).
  Also not known: whether tyre lettering of one tyre brand shows on another brand's tyre (the shop's lettering names a
  brand: Red Litebeam, White Zenshin).
  1.57.0 PLATES (EXPERIMENTAL as every slot here): the plate design slot offers every plate design the game has
  (garageplatedesigns: 94 designs, tools/gen_garageplates.py), not only the 38 its shop sells: dealer plates (Giorgio
  Gallo and the novelty stickers), government and emergency (U.S. Government, State Trooper, city, county and state),
  military and veterans, other states (San Andreas, North Yankton, Liberty City, New Austin, Alderney, Gloriana) and the
  game's other Leonida specialty plates. Each design is two part words, one drawn on a car's plate and one on a bike's;
  a model is offered the words of its own kind (the owner's saves hold a car word on every car and a bike word on every
  bike), and every design word is read as the slot's, so a configuration that comes with a dealer plate now shows it as
  its stock plate instead of an unknown word. WHAT IS WRITTEN is MODS' own write: a design the shop sells with its shop
  item's row; one it doesn't with its word alone, as the game's own configurations hold theirs (the saves hold
  03500964, 252adda2, 53053264, f37e8423 and f39396b1 that way). Not tested on a PS5. plate_design() gives the page
  each design's name, group, picture (ui/art/plates/<design>.webp) and whether a save was seen holding it
  (garageplatedesigns.SEEN); the page warns on the ones never seen. The plate's text (PLATES above) is separate and
  PS5-tested; the page's bulk plate tool writes the text and the design per car exactly as the per-car edits do.
  1.57.0 PAINT FINISH ("finishes": [{"key": record id, "finish": item hex}]; EXPERIMENTAL, NOT TESTED ON A PS5;
  Discord #feature-requests 1580658372708016258, "holographic rainbow" paint on other cars; engine/garagepaint.py,
  tools/gen_garagepaint.py, dev_scratch/research/holopaint-157.md): the mod shop's Paint Type of a parked car. A car's
  paint is three layers, each with a colour, a specular and a TYPE word in the record (the library slots paint1_type,
  paint2_type, paint3_type); the type gives the layer its coat (clear coat, flakes, thin film). A shop Paint Type item
  names an option list of exactly three type words, and the record holds those three, not the item's own word: 309 of
  309 paint type rows (slotid_vmod_<model>_base_manufacturer_paint_type) of cars without a Pay 'n' Spray row name an
  item whose three words the record holds (Flip 14 times, Large Flake Glitter Flip 3, Pearlescent 22), and 2,384 of
  2,390 game-written records hold one word in each layer slot. This is why "no game-written record holds their word"
  above: the row's item word is the list, the record holds its parts. The colour shift ("holographic", "chameleon")
  finishes are the coats with a thin film: Flip (the Chameleon Elegy is the '90 Elegy's configuration 22 in dark blue
  with Flip), the three Glitter Flips, Pearlescent, and nine the shop doesn't sell (no name in the game's text; some
  standouts wear them, garagepaint.SEEN). WHAT IS WRITTEN: the record's three type words swapped in place for the
  finish's three (every other word, the colour words too, as it was; the CRC worked out again), and the row as the
  game keeps it for a bought finish: the old manufacturer_paint_type row out, a new one with the finish's item for a
  finish the shop sells; none for one it doesn't (written as words alone, as a configuration's paint is). Applying
  again changes nothing; a car's own unnamed finish (one the page doesn't offer) can be put back. REFUSED:
  experimental_only, paint_unknown (not one of the game's 40 Paint Type items), paint_layout (the record
  doesn't hold one type word per layer), paint_pns (a Pay 'n' Spray respray: the game keeps a paynspray_paint row and
  its own type words, and how it takes a finish under it is not known), mod_slot_locked (two paint type rows, or one
  with rows under it), and for a parked car stale_item, record_shared and read_only as MODS has them. Not known (why
  it is experimental): how the game draws a finish the shop doesn't sell on a model whose shop never offered it; how it
  looks varies per car, as the colour shift runs between the car's own colour and its partner colour.
  read(): per vehicle paintFinish ({item, name, edit, why}); "paintFinishes": the offered finishes for the page.
  REFUSED: experimental_only, mod_unknown_slot (not an editor slot), mod_slot_twice (a slot named twice, by suffix or
  hash), mod_unknown_part (not a part of that slot of the model), mod_wrong_slot (the model has no such slot, or the
  part belongs to another), mod_tracker, mod_no_stock, mod_slot_locked (the save holds the slot twice), mod_no_record;
  for a parked car stale_item, record_shared and read_only as untrack has them.
  read(): per vehicle modEdit, modWhy and mods ({words, slots: {slot: {part, item, locked}}}); "mods": the editor's
  slots, the slots and options of the save's own models and the models Add a car offers (addModels); mod_catalogue
  (app.py /api/garage/mods) gives any model's.

PARTS FROM OTHER CARS ("partSwaps": [{"key": record id, "set": {slot: part}}]; 1.55.0)
  EXPERIMENTAL, NOT TESTED ON A PS5: only with "experimental": true (experimental_only). A part of ANOTHER model (its
  configurations' parts or its mod kit: garagemods options) in a slot of the parked car's model that holds a model's
  own parts (garagepartswap.SLOTS: bumpers, splitters, skirts, spoilers, diffuser, hood, intakes, exhaust, grille, bull
  bars, skid plate, snorkel, wings, mirrors, roof parts, aerials, towing, truck bed, rims, livery). Not the shared
  slots (finishes, wheel size, plate parts, tint, flames, engine, transmission, boost): any model with them takes those
  in MODS already. An unofficial modified copy shared in December 2026 wrote any 32-bit word into any car, without
  checking that it is a part, that the car has its slot, or that Experimental is on, and made street records
  editable; this is the checked version.
  HOW A PART IS GRADED (partswap_grade, shown on every part on the page):
  * fits: the car's model has the slot, and every bone the part is modelled around (vehicles.json, the part's
    elements: the game fits a part's model on the car's own bone of that name) is a bone the model is known to have
    (the 3D assets' skeletons of its body and pieces, and the bones its own parts use: garagepartswap.SKELETON). Rims
    are fitted on the wheels, so their mount is the wheel bone.
  * mayNotShow: the model has the slot, but the mount isn't known (mount_unknown: a livery made only of stickers, a
    part the catalogue sells without a model, a model the 3D assets don't know) or isn't among the model's known bones
    (mount_missing: it may still be in the game's skeleton). Written all the same; the page says it may not show.
  * unsupported: the model has no such slot (no_slot). Refused (partswap_unsupported): nothing in the game data says
    where such a part would go, and no game-written record has a part in a slot its model lacks.
  A part that is one of the model's own options of the slot is a normal mod (MODS) and is written as one.
  WHAT IS WRITTEN: exactly what MODS writes for a part with no shop item (_mod_changes): the word in the record in
  place of the slot's old word (or at the end), the slot's old row out, every other word, byte and row as it was,
  read back. No new row: a model's own part has an item the catalogue ties to that model's slot alone (each of the
  5,201 checked lists slotid_vmod_<its model>_base_<slot> and the shared slot d7e2d44a, never another model's slot),
  so a row of it under another car would name a slot the item may not be held in; the word alone is the way the game
  writes a configuration's part (MODS: 446 slot words in game-made records have no row). The shop's shared parts
  (garagemods LOOSE: shared rims, liveries, aerials ...) are not parts from other cars: MODS offers them where the
  model takes them (mod_unknown_part here). Never a tracker word, a tracker item, the marker or joaat('null')
  (mod_tracker); never a word that isn't a model's own part of that slot (mod_unknown_part; mod_wrong_slot for a part
  of another slot). A part that is the car's own option of the slot is written as MODS writes it. One part per slot:
  a car's slot is read with the parts of other models too (_slot_words), so a part from another car is replaced, not
  added twice, and applying the same edit again changes nothing. Only cars MODS may change (read_only otherwise:
  street records stay as they are).
  NOT KNOWN: whether the game shows, keeps or drops a part of another model; where a part with a missing mount ends up;
  whether a mod shop visit takes it off. A slot can be put back with MODS (the stock, or one of the model's own parts).

EDITION ADD-ON CARS (edition_not_owned; GitHub #196, 8 Dec 2026, 1.56.0)
  The catalogue's add-on cars (tag "edition": the Ultimate Edition's '72 Deviant, '70 Riata, '67 Transgressor and Kit Car,
  the Vintage Vice City Pack's '55 Stanier) are added from Add a car like any car, with their record. Save Garage sees
  the save, never the account: a save with none of that add-on's edition cars (delivered or waiting) and not its garage
  (_has_edition, as vehicleshare.has_edition for shared cars) was written by a copy of GTA VI without it. Whether the
  game shows such a car there is untested, so into such a save it goes only with "experimental": true; read() marks
  the rows editionMissing and the page lists them only with Experimental on and says the add-on isn't seen in the save.
  The sign can be missing on a copy that has the add-on: the game never writes the '55 Stanier waiting for delivery
  (garagedata seen: undelivered 0), and the owner's playthrough B (B7a-B7b) has neither it nor its Port Gellhorn
  garage while the A saves have both. So the page says the add-on may not be on the account, or not given out yet.
  The #196 reporter (1.55.0, an Xbox save, no Ultimate Edition or Vintage Vice City Pack) saw no_parts_record with
  Experimental on: the page had sent these cars "record": "none" without the flag (no_record_asked now), nothing to do
  with the add-on.

GTA+ ELEGY (edition_not_delivered; GitHub issue #85, 2 Dec 2026, 1.43.7)
  An Elegy added to the GTA+ (Caledonia Boulevard / Crosstown) garage showed on the map as parked there, but the
  garage was empty and its one spot stayed taken. What the game-written saves prove: (1) the game writes this car in
  one of two states only: waiting for delivery (SaveKey 0, parked at a5e222d4 spot 0, and the garage NOT owned: 8
  files, all of the owner's playthrough B) or delivered (its record, bits 32, preset elegy_pv_preset1, the garage
  owned with unlock state 6, AND the delivery task 8c9379f4 "Collect your Venturas BLVD Elegy" (ft_gta_plus_garage)
  done in ScriptGameCompletion and Discovery: every one of the 41 files with it delivered, from 3 separate
  playthroughs); (2) the record the game builds for it names model 0x88093e1b, a GTA+ variant that is not one of the
  game's 334 vehicle models, unlike the other two edition cars, whose records name their own model; (3) no save holds
  the delivered Elegy at a5e222d4 (it is always where the player last parked it), while ordinary cars park in that
  garage fine (a Comet S2, a Vitello, a Thrax, all game-written). Save Garage writes neither the delivery task nor, of
  course, the GTA+ membership, so what it writes (the garage owned plus the Elegy at its spot 0, delivered or waiting)
  is a state no game-written save has. Inferred, not proven: the game only spawns the GTA+ variant through its own
  delivery for a GTA+ account, so the row reserves the spot and shows a map blip but no car appears. Kept behind
  "experimental": true until a PS5 shows otherwise; a car added this way is taken out by removing it by its spot
  ("a5e222d4:0"), which frees the spot. Writing the delivery task is not offered (paid content).

RISK: experimental. On a PS5 after title update 930.087.001 (30 Nov 2026) a car added with a donor record (a Rhino
Tank) was there and the game delivered it when asked. On a second PS5 test the same day a parked car's changed plate
showed in the game ("AB CDE" on a Chavos XS, a short left half), but the plate written for an added car did not: called
with the phone, the added Banshee came with a plate of the game's own, not "HGM  TST".

WHY AN ADDED CAR'S PLATE DIDN'T SHOW (30 Nov 2026; the cause found on 6 Dec 2026 is PLATE WORD above: the donor's
plate_text word, not a plate the game gives on the first summon). A plate lives in exactly one place: the
tag-7 TLV of the car's record (Vehicles section 7e56d644). The owner's saves and the two third-party saves were read in
full and no plate text appears anywhere else -- not in the vehicle row (its 19 columns are all ints), not in
ScriptVehicleTracking (39f9d084, which keys only the active/last-driven personal car by SerialNumber and holds its
trunk, impound state and repair cost -- never a plate, never a garage car), not in a personalisation or CRC block. So
the Garage already writes the plate into the one structure that holds it, and there is nothing else to write it into.
The parked-car edit works because the game had itself spawned that car and owns its record; an added car's record is a
donor the game has never materialised, and on the first phone summon the game gives the car a fresh plate of its own,
overwriting the donor's tag-7. (That was the reading on 30 Nov; PLATE WORD above supersedes it.) The path then was the tested one: add the car, call it out and park it in a garage so the game writes
its own record and plate, then change that plate with the parked-car plate edit (PS5-confirmed). Still to test: whether
the game spawns a car without a record (it makes one for an undelivered edition car), keeps a donor record after it
saves, shows a given garage on the map, and what a story safehouse out of order does.

RECORD NUMBERS (1.58.0; Discord thread 1580912338524053585, 1.57.0, likely PS5: "some of the cars that I added can't
  be called through ScooterBros ... The car isn't there, another car is, and the registration on that car has
  disappeared. The car that no longer had a registration was a car I already had"; tests/test_garage_callcar_158.py)
  The 16-bit number in a record's bytes 24-25 (_record_number) is the vehicle's own: the game keeps it with the car
  from save to save, also in the street-form records it keeps for cars out in the world that no row names (439 such
  records in the corpus saves), and no two records the game wrote in one save share a nonzero one (2,306 records, 162
  saves; every shared number there has an editor's copy on one side).
  Every other id an add writes was already unique (GUIDs, SerialNumbers, SaveKeys, checked against the whole save), but
  the number was not:
  * a donor record (garagedata.DONORS, 39 models a plain add takes it for: the '70 Ganado, Comet S2, Toros, '72 Tulip,
    '95 Cheetah, Windsor Drop and more) kept the number of the car it was copied from, so two added cars of one such
    model shared it, and so did the copies other editors and shared saves spread: the corpus holds the donors' numbers
    in up to 7 playthroughs each (the '72 Tulip's in 7, the '95 Cheetah's and SFB 1000's in 6), on the players'
    own game-written cars and street records;
  * a built record took the number its record id gives (two halves XORed), never checked against the save's numbers.
  So an added car could carry the number of a car the player already had. PROVEN: Save Garage wrote such duplicates and
  the game never does. LIKELY, not proven (needs a PS5): that the game finds the car to deliver by this number, which
  is what the report describes (the other car came, and its plate, the "registration", was lost).
  Since 1.58.0 every record an add writes (built, donor, police look, standout, shared car, replace) gets a number no
  record of the save has (_fresh_number: the record id's number when free, else the next free one from it), nonzero;
  an edition car's donor keeps the game's own (every edition record carries the edition's fixed number in every
  playthrough, and a save holds one of each), as does a donor numbered 0 (the PS5-tested Rhino Tank: the number is no
  identity there). A save that already has such a clash (read() 'numberClashes'): "renumber": "all" or [record id ...]
  (EXPERIMENTAL, not tested on a PS5) gives each clashing car Save Garage may change a number of its own: bytes 24-25 and
  the CRC-32 of its record, nothing else. It changes only a garage-form record that exactly one non-edition vehicle row
  names; a street record (a car out in the world), an edition car's record, a record two rows share and a record no row
  names stay as they are, and when every car of a clash could change, the first in the save keeps its number (the one
  the game knew first), preferring one without Save Garage's plate. Applying it again changes nothing.
"""
import bisect
import copy
import functools
import json
import re
import struct
import zlib
from collections import Counter

import featurelib as fl
import gamenames
import garagedata as gd
import garagetrunks as gtr
import garagemods as gmods
import garagepaint as gpaint
import garagepartswap as gps
import garagepolice as gp
import garagepolicekit as gpk
import garageplates as gpl
import garageplatedesigns as gpd
import garagepolicevariants as gpv
import garagetracker as gt
import garagestock as gs
import garagevariants as gvar
import garagearmed as garm
import money
import savedit
import standout
import vehiclenames as vn
import vehstats as vst

FEATURE = 'garage'
J = money.joaat
M32, M64 = 0xffffffff, (1 << 64) - 1
SEC_INV, SEC_VEH, SEC_TRACK, SEC_LEDGER = money.SEC_INV, 0x7e56d644, 0x39f9d084, money.SEC_LEDGER
SCRIPT = '$0x24d043f2'                                   # the script save blocks' wrapper (ledger, vehicle tracking)
K_INVS, K_INV_ID = '$0x789bdd41', '$0x3e226822'
LUCIA = 0xc0000002
LISTS = (money.K_MAIN,) + money.K_SUBLISTS               # list numbers 1 to 5: main, vehicles, weapons, wardrobe, character
K_VEH = money.K_SUBLISTS[0]
G, P, I, S, Q, F = money.K_GUID, money.K_PARENT, money.K_ITEM, money.K_SLOT, money.K_QTY, money.K_FLAG
MAIN_COLUMNS = (G, P, I, S, Q, F)
(V_IMPOUND, V_PARK, V_SERIAL, V_B3, V_A5, V_KEY, V_BITS, V_OWNER, V_PROP, V_REPAIR, V_PRESET, V_X95, V_RADIO) = (
    '$0x3ac987de', '$0xc63eb2eb', '$0x851442d9', '$0xb3d46c50', '$0xa5a2cfed', '$0xd65b1f97', '$0x28ce0fff', '$0xfb1eff6a',
    '$0xb4ca9f4d', '$0xa0481ea1', '$0xcba9e511', '$0x953769aa', '$0x6a775761')
VEH_COLUMNS = MAIN_COLUMNS + (V_IMPOUND, V_PARK, V_SERIAL, V_B3, V_A5, V_KEY, V_BITS, V_OWNER, V_PROP, V_REPAIR, V_PRESET,
                              V_X95, V_RADIO)
BOOL_COLUMNS = {F, V_X95}
# columns the game writes as signed 32-bit values (every save checked); ItemIds and SlotIds are written unsigned
SIGNED = {V_IMPOUND, V_PARK, V_SERIAL, V_KEY, V_OWNER, V_PROP, V_PRESET, V_RADIO}
K_RECORDS, K_REC_ID, K_REC_VER, K_REC_CRC, K_REC_BYTES = '$0x74b31be3', '$0x1b60404d', '$0x68c27e33', '$0x5405a4f4', '$0x08ccb621'
K_UNLOCK_IDS, K_UNLOCK_STATES = fl.key('UnlockItemHashArray'), fl.key('UnlockItemPackedDataArray')
K_LEDGER_LISTS = ('$0x92a8e532', money.LEDGER_CHECKING, money.LEDGER_SAVINGS)
REAL_ESTATE, REAL_ESTATE_X706 = 0xbde010d8, 6980245290434382473   # the label's fixed value in every save (42 labels checked)
LEDGER_CAP = 100

PROPERTY_STORAGE, IMPOUND_STORAGE, EXCLUSIVE = J('property_storage'), J('property_storage_impound'), J('vehicle_storage_exclusive')
VEHICLE_STORAGE_PERSONAL, VEHICLE_STORAGE_POOL = J('vehicle_storage_personal'), 0xd74179c5
OWNER_JASON, OWNER_LUCIA = J('player_jason'), J('player_lucia')
OWNER_MAP = {'jason': OWNER_JASON, 'lucia': OWNER_LUCIA}
OWNER_LABEL = {0: 'Shared', OWNER_JASON: 'Jason', OWNER_LUCIA: 'Lucia'}
# ScriptVehicleTracking (39f9d084): $0x45a134ec wraps five lists that name a vehicle by its SerialNumber ($0xfc9de891).
# How the game itself empties each one (167 decrypted saves read, 3 Dec 2026; pull request #86): DROP lists lose the
# entry (0e889caa, the personal vehicles, holds 1 or 2 and never a 0 serial; e2508dec, the world positions, 1 to 5),
# 464def97 (1 to 3) drops it too unless it is the only one, which the game writes all zero; LAST_DRIVEN (7babc747, one
# per character, always 2) names no car with -1; ZEROED (dc7073fc, always 1) is all zero when it names none.
K_TRACK_WRAP, K_TRACK_SERIAL = '$0x45a134ec', '$0xfc9de891'
K_TRACK_PERSONAL, K_TRACK_IMPOUND, K_TRACK_ONE, K_TRACK_LAST, K_TRACK_WORLD = (
    '$0x0e889caa', '$0x464def97', '$0xdc7073fc', '$0x7babc747', '$0xe2508dec')
S_PROPERTY, S_AMBIENT, S_GARAGE = J('slotid_property'), J('slotid_garage_container_ambient'), J('slotid_garage')
S_TRUNK, S_REGISTRATION = J('slotid_trunk'), J('slotid_registration')
GARAGES = {J('garage_01'): 1, J('garage_02'): 2, J('garage_03'): 3}             # garage_0N has N spots
SPOT = [J('slotid_vehicle_%d' % k) for k in range(3)]
SPOT_INDEX = {h: k for k, h in enumerate(SPOT)}
SPOT_ORDER = {(1, False): (0,), (2, False): (1, 0), (3, False): (0, 1, 2), (1, True): (0,), (2, True): (0, 1), (3, True): (0, 1, 2)}
TRUNK_ITEM = {n: J('vehicle_trunk_storage_%d' % n) for n in (2, 4, 6, 10)}   # 10: the vans (TRUNKS OF ADDED CARS)
TRUNK_SIZES = {n: J('vehicle_trunk_storage_%d' % n) for n in (2, 4, 6, 10)}
TRUNK_SIZE_BY_ITEM = {h: n for n, h in TRUNK_SIZES.items()}
TRUNK_SLOTS = tuple(J('slotid_trunk_slot_%d' % i) for i in range(10))
TRUNK_SLOT_INDEX = {h: i for i, h in enumerate(TRUNK_SLOTS)}
S_STASH_CONTENT = 0xe2f17c38
TRUNK_BAGS = (
    {'id': '8c703474', 'label': 'Narcotics Stash Bag', 'kind': 'narcotics'},
    {'id': '970d49ae', 'label': 'Jewelry Stash Bag (A)', 'kind': 'jewelry'},
    {'id': '0f8b3aa4', 'label': 'Jewelry Stash Bag (B)', 'kind': 'jewelry'},
)
# The loot a stash bag holds (at S_STASH_CONTENT). unitValue: dollars a unit at a fence, for the page's totals and its
# "Fill all to $" planning only; nothing about it is written into a save (a row holds the item and its quantity). Only
# what testers were paid in the game (1.57.0): Marked Bills T5 $180 a unit (99 sold for $17,820) and Cocaine $1,200 a
# brick (at Tyrone's). Pull request #227 had T5 at $3,600 and Cocaine at $1,600, and Marked Bills T1 to T4 at $1,650 to
# $2,500, which no tester confirmed, so T1 to T4 show no value (None) until someone sells some. Crystal and the two
# Jewelry tiers keep #227's values (not confirmed either way). Names are the game's text (its item database's name
# label, gen_gamenames' THE LINK): every Marked Bills tier is "Marked Bills" there (T1 to T5 are #227's), 2344ad8c is
# "Purple Drank" (#227: Lean), f0c21b48 "Precious Jewelry" and 961ede90 "Jewelry" (#227: High and Low). The last five
# were raw codes in #227; each is in a stash bag of a game-written save (1.57.0: Half Brick Cocaine, Imitation Jewelry,
# Acid and Jewelry; Shrooms in one more).
TRUNK_COMMODITIES = (
    {'id': 'faef2a6a', 'label': 'Marked Bills T5', 'unitValue': 180, 'bag': '0f8b3aa4'},
    {'id': '4d394efd', 'label': 'Marked Bills T4', 'unitValue': None, 'bag': '0f8b3aa4'},
    {'id': '0e75d177', 'label': 'Marked Bills T3', 'unitValue': None, 'bag': '0f8b3aa4'},
    {'id': '20b875fc', 'label': 'Marked Bills T2', 'unitValue': None, 'bag': '970d49ae'},
    {'id': '38aa25df', 'label': 'Marked Bills T1', 'unitValue': None, 'bag': '8c703474'},
    {'id': 'e60d02f5', 'label': 'Cocaine', 'unitValue': 1200, 'bag': '8c703474'},
    {'id': 'c4068de5', 'label': 'Half Brick Cocaine', 'unitValue': None, 'bag': '970d49ae'},
    {'id': '446b2ffd', 'label': 'Crystal (Meth)', 'unitValue': 830, 'bag': '8c703474'},
    {'id': 'befb879f', 'label': 'Weed', 'unitValue': 0, 'bag': '8c703474'},
    {'id': '2344ad8c', 'label': 'Lean', 'unitValue': 0, 'bag': '8c703474'},
    {'id': '1447376b', 'label': 'Acid', 'unitValue': None, 'bag': '970d49ae'},
    {'id': '849efa14', 'label': 'Shrooms', 'unitValue': None, 'bag': '0f8b3aa4'},
    {'id': 'f0c21b48', 'label': 'Jewelry High', 'unitValue': 210, 'bag': '970d49ae'},
    {'id': '961ede90', 'label': 'Jewelry Low', 'unitValue': 90, 'bag': '970d49ae'},
    {'id': 'c7e59bac', 'label': 'Jewelry', 'unitValue': None, 'bag': '8c703474'},
    {'id': '8f07f1c7', 'label': 'Imitation Jewelry', 'unitValue': None, 'bag': '970d49ae'},
)
TRUNK_QTY_MAX = 99
_TRUNK_UNIT = {c['id']: c['unitValue'] or 0 for c in TRUNK_COMMODITIES}


def _preset(pid, what, item, comm, note=''):
    """A Trunks tab preset: one bag of 99 of one loot, its worth in the label where the unit value is known."""
    worth = _TRUNK_UNIT[comm] * TRUNK_QTY_MAX
    return {'id': pid, 'label': '%s Bag (×%d%s%s)' % (what, TRUNK_QTY_MAX, note, ', $%s' % format(worth, ',') if worth else ''),
            'item': item, 'qty': 1, 'contents': [{'item': comm, 'qty': TRUNK_QTY_MAX}]}


TRUNK_PRESETS = (
    _preset('marked_t5_99', 'Marked Bills T5', '0f8b3aa4', 'faef2a6a'),
    _preset('cocaine_99', 'Cocaine', '8c703474', 'e60d02f5'),
    _preset('meth_99', 'Crystal / Meth', '8c703474', '446b2ffd'),
    _preset('weed_99', 'Weed', '8c703474', 'befb879f'),
    _preset('lean_99', 'Lean', '8c703474', '2344ad8c'),
    _preset('jewelry_99', 'Jewelry', '970d49ae', 'f0c21b48', ' High-tier'),
)
_TRUNK_BAG_BY_ID = {b['id']: b for b in TRUNK_BAGS}
TRUNK_BAG_ITEMS = frozenset(int(b['id'], 16) for b in TRUNK_BAGS)   # the slot items a trunk takes without experimental
_TRUNK_COMM_BY_ID = {c['id']: c for c in TRUNK_COMMODITIES}
TRUNK_CATALOG = {
    'sizes': [0, 2, 4, 6, 10],
    'qtyMax': TRUNK_QTY_MAX,
    'bags': list(TRUNK_BAGS),
    'commodities': list(TRUNK_COMMODITIES),
    'presets': list(TRUNK_PRESETS),
}
_TRUNK_ITEMS_CACHE = None


def _trunk_items():
    """Grouped game item choices for the Trunk Editor (Weapons, Consumables, Stash Bags, Commodities)."""
    global _TRUNK_ITEMS_CACHE
    if _TRUNK_ITEMS_CACHE is not None:
        return _TRUNK_ITEMS_CACHE
    import items as _items, guns as _guns, consumables as _cons, gamenames as _gnames
    out = []
    weps = {}
    for x in _items.ITEMS.values():
        if x.get('k') == 'weapon':
            hid = x['id'].lower()
            gn = (_gnames.ITEMS.get(hid) or [None])[0]
            raw = x.get('n') or ''
            lbl = gn or (raw.replace('weaponspec_', '').replace('_', ' ').title() if raw else hid)
            weps[hid] = lbl
    for name in _guns.ALL_RECIPES:
        hid = '%08x' % (J(name) & 0xffffffff)
        if hid not in weps:
            gn = (_gnames.ITEMS.get(hid) or [None])[0]
            weps[hid] = gn or name.replace('weaponspec_', '').replace('_', ' ').title()
    for hid, lbl in sorted(weps.items(), key=lambda kv: (kv[1].lower(), kv[0])):
        out.append({'id': hid, 'label': lbl, 'group': 'Weapons', 'maxQty': 1})
    for key, h, max_q in _cons.CONSUMABLES:
        lbl = _cons.LABEL.get(h, key.replace('_', ' ').title())
        out.append({'id': '%08x' % (h & 0xffffffff), 'label': lbl, 'group': 'Consumables', 'maxQty': max_q})
    for b in TRUNK_BAGS:
        out.append({'id': b['id'], 'label': b['label'], 'group': 'Stash Bags', 'maxQty': 1})
    for c in TRUNK_COMMODITIES:
        out.append({'id': c['id'], 'label': c['label'], 'group': 'Commodities', 'maxQty': TRUNK_QTY_MAX})
    _TRUNK_ITEMS_CACHE = out
    return out
# VehicleBitSets (RED TAG in the module notes). PARKED_BITS: what the game writes for an owned car parked in a garage spot
# (every registered, bought or story car of the owner's game-only saves), and what an added car with a record gets.
# REGISTERED_BITS: what 1.42.2 to 1.44.1 wrote instead (32 | 16, the value Neon Tide and SaveRift's generator write); kept
# only to recognise those cars. TAG_BIT (0x10): set by the game on just two owned cars of the owner's saves, never
# bought or registered, the one that kept it never modded; the likeliest save-side form of the red tag (INFERRED).
PARKED_BITS = 32
REGISTERED_BITS = 48
TAG_BIT = 0x10
REGISTRATION_ITEM = 0x1b0f3a0e                           # item held in slotid_registration (eq=True) under the 3 edition cars
# 1.42.2 to 1.44.1 put a registration row under every added road vehicle. The game writes one only under the three edition
# cars (38 of 38 such rows in the owner's game-only saves, 0 of the other 69 vehicle rows), and registering a car in the
# game (paying VEHICLE REGISTRATION COSTS for a stolen one) writes none (RED TAG). Off: an added car gets the rows a
# game-made car of its kind has. Kept as a switch, with the code, in case a PS5 test shows otherwise.
ADD_REGISTRATION_ROW = False
WEAR_ROWS = (                                            # base wear items held under four-wheeled owned road vehicles (eq=False)
    ('bodywork', 0x7521f812),
    ('engine', 0xf976a238),
    ('interior', 0xd43ad209),
    ('wheels', 0x9b13bceb),
    ('tires', 0x7e417c7c),
)
NO_REG_CLASSES = frozenset({'Aircraft', 'Watercraft', 'Trains', 'Trailers'})
WEAR_CLASSES = frozenset({'Coupes', 'Muscle Cars', 'Pickups', 'SUVs', 'Sedans', 'Sports', 'Supercars', 'Vans', 'Off-Road Vehicles'})
# TRACKERS (module notes): a car's tracker is a word in its record's parts and, on some cars, one row under the car
# (vehiclemod_<kind>_tracker at slotid_vmod_<model>_base_tracker). Names joaat-verified (tests/test_garage_trackers.py).
ADVANCED_TRACKER, INTEGRATED_TRACKER = 0xbcd8a25f, 0x3a402c7e          # advanced_tracker, integrated_tracker
TRACKER_WORDS = {ADVANCED_TRACKER: 'advanced', INTEGRATED_TRACKER: 'integrated'}
# 1.54.0: the tracker words of aircraft and military vehicles (joaat-checked: aircraft_tracker, military_tracker). Every
# configuration of the P-996 LAZER, the Rhino Tank and 20 of the Buzzard's 23 list military_tracker (the game's own
# Buzzard 15 and 21 have none, its 20 the advanced tracker), and so does every build Save Garage writes for them; a
# P-996 LAZER called with ScooterBrothers (PS5, 7 Dec 2026) flew but couldn't climb past about 30,000 feet, "it has a
# tracker". They are read as trackers, and "untrack" takes them out, only on a record of a CALLABLE model (REMOVE
# TRACKER: CALLED AIRCRAFT); an add still writes the build as the PS5 test had it.
CALLED_TRACKER_WORDS = {0x499debec: 'aircraft', 0x6cfddd3e: 'military'}
TRACKER_ITEMS = {0x2650b00f: 'advanced', 0x24532939: 'integrated'}     # vehiclemod_advanced_tracker, vehiclemod_integrated_tracker
# 1.50.0: a car Save Garage adds or puts in as a replacement gets neither (TRACKERS). Kept as a switch, as
# ADD_REGISTRATION_ROW is, in case a PS5 test shows otherwise; the tests turn it on to compare with what 1.49.0 wrote.
WRITE_TRACKERS = False
# parts no record Save Garage builds carries: the non-spawnable marker, and the tracker words (TRACKERS)
OMITTED_PARTS = frozenset({0x41c9fac3}) | frozenset(TRACKER_WORDS)
# a police variant (POLICE VARIANTS) carries no tracker either: the tracker words, and the vehiclemod items in case a
# part list ever names them (TRACKERS)
VARIANT_OMITTED = OMITTED_PARTS | frozenset(TRACKER_ITEMS)
DEFAULT_FOOTER = 2                                       # fallback terminator footer when a save has no existing vehicle record
MAX_VEHICLES = 40
# The Items budget, as guns.py and items.py keep it: money.item_cap (money.ITEM_HEADROOM past money.ITEM_MAX, 5,492,
# or what Lucia has now when that is more; see money.py for what it rests on) where money.py has it, else
# money.py's ITEM_LIMIT less the ITEM_RESERVE always left free. ITEM_BUDGET is ITEM_MAX, the most known to load on a
# PS5 (the page's itemMax). Past ITEM_LIMIT an inventory is over the usual size, not damaged.
ITEM_LIMIT, ITEM_RESERVE = money.ITEM_LIMIT, money.ITEM_RESERVE
ITEM_MAX = getattr(money, 'ITEM_MAX', None)
ITEM_BUDGET = ITEM_MAX if isinstance(ITEM_MAX, int) else ITEM_LIMIT - ITEM_RESERVE
ITEM_HEADROOM = getattr(money, 'ITEM_HEADROOM', 0)


def _item_cap(n):
    """The most Items entries an edit may leave Lucia's inventory with when it has n now (or had when the edit began:
    money.edit_start)."""
    return money.item_cap(n, ITEM_BUDGET, ITEM_HEADROOM, 'lucia') if hasattr(money, 'item_cap') else ITEM_BUDGET


# 1.57.1 (sviviid, Discord): a car added for Jason was refused because "Lucia's inventory" was full, which read as a
# mistake. It isn't one: inventory 0 holds every vehicle and property of both characters (see WHAT IT CHANGES), so the
# rows a car takes count against Lucia's Items. The detail says so (VEHICLES_NOTE), so the page can tell the player.
VEHICLES_NOTE = '; vehicles of both characters are kept in lucia\'s inventory'


def _item_check(n, add):
    """item_limit (its detail saying how many Lucia has, and that the vehicles are hers) when adding `add` Items entries
    to n passes _item_cap."""
    if add > 0 and n + add > _item_cap(n):
        detail = '%s: %d in use, %d to add, at most %d%s' % ('lucia', n, add, _item_cap(n), VEHICLES_NOTE)
        raise fl.FeatureError('item_limit', detail)
GUID_GAP = 1000                                          # new GUIDs start this far above the save's highest
EXPERIMENTAL_KINDS = ('safehouse', 'story', 'impound', 'unavailable')
# Experimental: special vehicles the game gives no story-mode way to own (military, emergency, service), offered as an
# opt-in set of their own and added like any other car (its own ItemId and a donor record). Only models that a save
# holds a record for are listed, so the game can be asked to deliver one as it delivered the Rhino Tank (the one
# PS5-tested case, issue #45); the Pumper and the '99 Stockade take the same record route but no PS5 has shown them yet.
# Kept out of the normal car list (the UI shows them in a section of their own). read() drops any that lose their donor.
SPECIAL_VEHICLES = (0x2ea68690, 0x65bca221, 0x6827cf72,   # rhino (Rhino Tank), firetruk2 (Pumper), stockade ('99 Stockade)
                    # big ground vehicles seen parked in a garage in a donor save; each has a native garagestock build, so it
                    # adds like the Rhino. PS5-confirmed: show in the ScooterBrothers app and are callable from it. Too large to
                    # drive out of a garage, so they must be retrieved via the app, not spawned in the garage.
                    0x5a9ec131, 0x49863e9c,              # Brigade, '20 Marshall
                    # a Military sedan (garage_unseen, native garagestock build): added with a donor record into a garage spot
                    # (6 Dec 2026, PS5 Pro) it was called with the phone's vehicle app, delivered and working, and kept its
                    # custom plate (PAT  IOT) across a game save. Nothing else is tested: not driving it out of a garage.
                    0xd80f4a44,                          # patriot3 ('92 Patriot)
                    # the Hauners Ridgway (ridgway, Military, garage_unseen). The one special here with neither a
                    # save-written nor a garagestock build: its record is the game's own configuration 0 of the model
                    # (garagevariants.GAME_STOCK, source 'gamedata' - ridgway_base_spec 0xe1e5b6cf, ItemId 0xefd24926,
                    # 77 parts, no tracker rows). It is added like the rest of the set: owned, registered, parked in a
                    # garage spot with its plate, no experimental flag. No PS5 has shown it yet, so it stays out of
                    # SPECIAL_PS5_TESTED (the card tags it untested); being Military it is CALLABLE, so the
                    # ScooterBrothers call crash-warning rides the catalogue's "callable" flag as for the other specials.
                    0x45990315,                          # ridgway (Hauners Ridgway)
                    # Papa Audacity's stunt/rocket bike from the story mission "The Unknown Stuntman" (pulsebike, Bikes class,
                    # garage_unseen). It has its own native garagestock build (spec pulsebike_base_spec 0xc37c2860, item
                    # 0x2f6febe0), so it adds with a record like the Rhino and registers cleanly in a garage spot. Unlike the
                    # oversized ground specials above it is a normal drivable bike, so the UI also lists it in the Bikes group
                    # of the car picker (not only the Special section). Spawning it is on CRASH_WARN_MODELS: some players
                    # report a crash, so the card carries the keep-a-backup warning. Not PS5-confirmed yet.
                    0x0535315e)                          # pulsebike (Pulsebike / Rocket Bike)
# Aircraft (LAZER b39b0ae6, Buzzard 2f03547b, Cargobob fcfcb68b, Police Maverick 1517d4d9) were tried too and DO NOT work from a
# car garage: the jet spawns inside the garage with no airspace and clips/glitches, and they never list in ScooterBrothers.
# They need an aircraft storage spot (airstrip/hangar/helipad) we don't place into yet, so they stay out until that exists.
SPECIAL_PS5_TESTED = frozenset({0x2ea68690, 0x5a9ec131, 0x49863e9c, 0xd80f4a44})   # Rhino Tank, Brigade, '20 Marshall, '92 Patriot — PS5-confirmed
# Models Save Garage no longer adds at all, not even with experimental (model_held_back; HELD BACK in the module notes),
# with the reason. read() leaves them out of the catalogue and flags a car of one already in the save (heldBack).
HELD_BACK = {
    # crane (CR5013, Industrial, garage_unseen): Discord, 1.48.0 (ongaudi): an added one crashed the game when first called,
    # came out once on the next call, then crashed every time after a restart. Its record is the SaveRift native stock
    # build of its own model (crane_base_spec, 55 parts, no child rows), no game-written save on this machine holds one
    # to compare, so no fault in the data shows; the game itself never parks one.
    J('crane'): 'crashed the game when called on a PS5 (1.48.0)',
}
# Edition cars added only with "experimental": true (edition_not_delivered). The GTA+ Elegy: on a PS5 one added to the
# GTA+ garage showed on the map but never in the garage, and its spot stayed taken (issue #85, GTA+ ELEGY in the module
# notes). Its record names the GTA+ variant model 0x88093e1b, which the game delivers itself (delivery task 8c9379f4).
# The Ultimate Edition Dominator Buggy and the Vintage Vice City '55 Stanier are left as they were: no report either
# way yet, and their records name their own catalogue models.
EDITION_EXPERIMENTAL = frozenset({J('elegy')})
# Edition cars whose edition garage is a one-spot garage for that car alone: the Ultimate Edition Dominator Buggy
# (Paradise Garage) and the Vintage Vice City '55 Stanier (Port Gellhorn Station Garage). Removing one drops its garage
# too, which holds nothing else, so it frees nothing useful (1.48.0); the page asks before it removes one.
EDITION_GARAGE_ONLY = frozenset({J('dominatorbuggy'), J('stanier55')})


def _has_edition(v, edition):
    """True when the save shows the add-on named (an EDITIONS car of it, delivered or waiting, or its garage), as
    vehicleshare.has_edition reads it. Save Garage sees the save only, never what the account owns: a save with none of
    them is the sign that the copy of GTA VI that wrote it has no such add-on (EDITION ADD-ON CARS in the module notes)."""
    for mh, e in EDITIONS.items():
        if e['edition'] == edition and (e['garage'] in v['owned'] or any(r['item'] == MODELS[mh]['item'] for r in v['vehicles'])):
            return True
    return False
UPGRADE_KEYS = {'upgrades', 'upgrade', 'engine', 'transmission', 'turbo', 'nitrous', 'boost', 'brakes', 'suspension',
                'armour', 'armor', 'stage', 'mods', 'kers'}
UPGRADE_KEYS_TOP = UPGRADE_KEYS - {'upgrades', 'mods'}             # 'mods': the mod editor (MODS)
UPGRADE_KEYS_ADD = UPGRADE_KEYS - {'mods'}
# Upgrades whose inventory item and record word are identical across every vehicle class (cars, SUVs, pickups, coupes,
# sports, supercars, bikes) in the game-written saves and garagedata.DONORS. Confirmed on a PS5.
UPGRADES = {
    'turbo': {'label': 'Turbo', 'slot': 'induction', 'category': 'Performance',
              'detail': 'Forced induction for stronger acceleration',
              'item': 0xd543d54b, 'word': 0x03b0dbd7},
    'transmission': {'label': 'Transmission', 'slot': 'transmission', 'category': 'Performance',
                     'detail': 'Upgraded gearbox for quicker shifts',
                     'item': 0xd82793df, 'word': 0x20d4dd0a},
    'nitrous': {'label': 'Nitrous', 'slot': 'boost', 'category': 'Performance',
                'detail': 'Nitrous oxide boost system',
                'item': J('vehiclemod_nitrous_boost_basic'),
                'word': J('nitrous_boost_basic')},
}
UPGRADE_ORDER = ('turbo', 'transmission', 'nitrous')
# Known GTA VI mod-shop slot suffixes (slotid_vmod_<model>_base_<slot>) surfaced read-only in the Customize panel
# when a parked car already holds a child row for them in inventory 0. Excludes trunk, registration, and UPGRADES.
# Since 1.57.0 the Mod shop (MODS, 1.57.0 SLOTS) changes hood catches, tyre lettering, the bikes' seats, steering wheel,
# shifter and interior plaque too; tyres, a car's seats, window tint, paint, the body kit and brake discs stay read-only.
INSTALLED_PART_SLOTS = (
    ('engine', 'Engine'),
    ('brakediscs', 'Brake discs'),
    ('exhaust', 'Exhaust'),
    ('intakes', 'Intakes'),
    ('body_kit', 'Body kit'),
    ('bumper_f', 'Front bumper'),
    ('bumper_r', 'Rear bumper'),
    ('bonnet', 'Hood'),
    ('bonnet_catches', 'Hood catches'),
    ('splitter', 'Splitter'),
    ('spoiler', 'Spoiler'),
    ('roof', 'Roof'),
    ('roof_attachments', 'Roof rack'),
    ('aerials', 'Aerial'),
    ('truckbed_accessories', 'Truck bed'),
    ('livery', 'Livery'),
    ('manufacturer_window_tints', 'Window tint'),
    ('light_tint_front', 'Headlight tint'),
    ('rims', 'Rims'),
    ('wheel_rim_size', 'Wheel size'),
    ('tyre_presets', 'Tyres'),
    ('tyres_sidewall_sticker', 'Tyre lettering'),
    ('seats', 'Seats'),
    ('steering', 'Steering wheel'),
    ('interior_shifter_head', 'Shifter'),
    ('plaques', 'Interior plaque'),
    ('paynspray_paint', 'Custom paint'),
    ('manufacturer_paint', 'Factory paint'),
)
_HEX = re.compile(r'(?:0x)?([0-9a-fA-F]{8})')
_SPOT = re.compile(r'(?:0x)?([0-9a-fA-F]{8})(?::(ambient))?(?::([0-9]))?')
_GUID = re.compile(r'guid:(?:0x)?([0-9a-fA-F]{16})')

MODELS = {m[1]: dict(zip(('name', 'hash', 'item', 'label', 'class', 'gameClass', 'tag', 'seen', 'trunk', 'edition', 'reason'), m))
          for m in gd.MODELS}
for _m in MODELS.values():                    # a label that is only the model name: the game's own name (gamenames.py, display)
    if (not _m['label'] or _m['label'] == _m['name']) and gamenames.vehicle(_m['hash']):
        _m['label'] = gamenames.vehicle(_m['hash'])
# TRUNKS OF ADDED CARS (module notes; 1.57.0): the trunk size a car this module adds gets, by where it is known from.
# 'garagedata': the 13 models garagedata.MODELS had a size for, as 1.56.0 wrote them (the Sanchez's 0 is no trunk);
# 'saves': game-written rows of the model (garagetrunks.SEEN); 'game': the game's item database (garagetrunks.GAME);
# 'type': its storage type's size (garagetrunks.TYPE); 'estimate': the smallest size, nothing else known (#283).
TRUNK_FROM = {}
GD_TRUNK = {_mh: _m['trunk'] for _mh, _m in MODELS.items()}     # garagedata's alone, what a police look keeps
for _mh, _m in MODELS.items():
    if _m['trunk'] is not None:
        if _m['trunk']:
            TRUNK_FROM[_mh] = 'garagedata'
    elif _m['name'] and gtr.source(_m['name']):
        _m['trunk'], TRUNK_FROM[_mh] = gtr.size(_m['name']), gtr.source(_m['name'])
EDITIONS = {J(name): dict(e, model=name) for name, e in gd.EDITION_CARS.items()}
# AIRCRAFT CALLED WITH SCOOTERBROTHERS (module notes): the aircraft an add may give a road car's inventory slot
# ("slotModel"), and the road cars that can lend theirs. AIRCRAFT: the Aircraft class and every plane and helicopter,
# with the P-996 LAZER (gameClass VC_MILITARY), the model the PS5 test used.
AIRCRAFT = frozenset(mh for mh, m in MODELS.items()
                     if m['class'] == 'Aircraft' or m['gameClass'] in ('VC_PLANE', 'VC_HELICOPTER') or mh == 0xb39b0ae6)
# CALLABLE (1.53.1): the aircraft and the Military class (see the module notes). The catalogue's "callable" adds that
# the model has a record to build.
# 1.53.1: aircraft and the Military class only, the ones tested on a PS5 (vyriith). Boats, trailers, trucks and the
# rest the garage refuses went in at first, untested; a player's wheelchair called this way crashed the game (Discord,
# 7 Dec 2026), so they stay out until someone tests them.
CALLABLE = frozenset(mh for mh, m in MODELS.items()
                     if (mh in AIRCRAFT or (m['tag'] == 'garage_unseen' and m['class'] == 'Military'))
                     and mh not in HELD_BACK and mh not in EDITIONS)
# WIDER CALLS (1.57.0, EXPERIMENTAL, NOT TESTED ON A PS5; from expcodes' My Mods fork, github.com/expcodes/save-garage,
# credited in CREDITS.md): the other garage_unseen classes his fork lets ScooterBrothers call: trucks, boats, SUVs,
# industrial, emergency, utility, transport, off-road, other land vehicles and bikes. Trains, trailers and Unclassified
# stay out (the wheelchair that crashed the game is Unclassified), as do HELD_BACK and the edition cars. A call needs
# "experimental": true already; read() marks these 'callableExp' (not 'callable', which stays the PS5-tested set) and the
# page shows CRASH_WARN_TEXT on each of them. CALL_ANY is what an add may call; reading a record stays as before (CALLABLE),
# so a police look of the same class parked in a garage is read exactly as it was.
CALL_CLASSES_EXP = ('Off-Road Vehicles', 'Trucks', 'Industrial', 'Emergency', 'Utility', 'Transport Vehicles',
                    'Other land vehicles', 'Watercraft', 'SUVs', 'Bikes')
CALLABLE_EXP = frozenset(mh for mh, m in MODELS.items()
                         if m['tag'] == 'garage_unseen' and m['class'] in CALL_CLASSES_EXP and mh not in CALLABLE
                         and mh not in HELD_BACK and mh not in EDITIONS)
CALL_ANY = CALLABLE | CALLABLE_EXP
SLOT_CARS = frozenset(mh for mh, m in MODELS.items()
                      if m['tag'] == 'garage_seen' and m['class'] != 'Bikes' and m['item'] and mh not in HELD_BACK
                      and mh not in EDITIONS)
SLOT_DEFAULT = 0xc1e908d2                                # the Banshee, the slot the PS5 test used
# CRASH-PRONE VEHICLES AND CALLS (1.56.0; dev_scratch/research/tested-matrix.md, 8 Dec 2026). A curated list of added
# vehicles and ScooterBrothers calls that players have reported can crash the game when spawned or called. These
# features stay on and Save Garage writes exactly what it wrote before: the ONLY effect is an in-app warning
# (CRASH_WARN_TEXT, with a keep-a-backup line) on the card. Keep the list here, in one place, so it is easy to extend as
# reports are confirmed or cleared.
#   CRASH_WARN_MODELS: adding and spawning the model is reported to crash ('20 Marshall: dacooderr, im.fam; Pulsebike:
#     xey1337; Police Riot: zpd3, rolm, oosf_, 030forever).
#   CRASH_WARN_POLICE_SPEC: the model on police spec is reported to crash (the "police Lamborghini" / Sovereign 107 and
#     the Police Riot on police spec: zpd3, rolm, oosf_, 030forever).
#   The ScooterBrothers aircraft/APC/helicopter calls (CALLABLE above and the CALLED aircraft standouts) are reported to
#     crash on call as a whole category (Buzzard, APC, P-996 LAZER, helicopters: drkush1738, beeb.o, 0gk, fmorais1337),
#     so the warning is carried by the catalogue's "callable" flag and a standout's "called" flag rather than a separate
#     per-model list. The ScooterBrothers default stays on (owner's decision); this is a warning only.
CRASH_WARN_TEXT = ('Some players report this can crash the game when it is spawned or called in game. Keep a backup of '
                   'your save before you load it.')
CRASH_WARN_MODELS = frozenset({J('marshall'), J('pulsebike'), J('riot')})
CRASH_WARN_POLICE_SPEC = frozenset({J('sovereign107'), J('riot')})
# CRASH-PRONE CALLS OF ADDED ROAD CARS (1.57.0, branch addcar-157; dev_scratch/research/addcar-157.md). Ordinary cars
# added in a garage spot that players report crash the game when ScooterBrothers delivers them, while the same models
# bought in the game are reported to work. {model: why it is listed}. The records these models get were compared field
# by field with game-written cars (row columns, child rows, record header, words, plate, footer): the Sandking XL's,
# '07 Buffalo's and Akane's are the game's own configurations part for part, the Coquette's and '19 Buffalo's are
# community builds whose parts are in the same range as game-written records, and no field was found that the game
# never writes, so the cause is not known (PS5 tests wanted). The page shows CRASH_WARN_CALL_TEXT on their Add cards.
# A warning only: what is written doesn't change.
CRASH_WARN_CALL = {
    J('sandking_4dr'): 'beeb.o (Discord, 10 Dec 2026): crashed on the ScooterBrothers white transition screen, at 30/40',
    J('ganado'): 'beeb.o (Discord, 10 Dec 2026), as the Sandking XL. Also the only record Save Garage has for it is '
                 "Jason's story Ganado's, and every Ganado in the 165 saves read (the story car, 17 distinct rows) has its "
                 'story kit row (b4afce1f at slotid_vmod_ganado_base_kits, equipped), which an added one lacks: a likely '
                 'cause, not proven',
    J('coquette'): 'beeb.o (Discord, 10 Dec 2026), as the Sandking XL',
    J('buffalo6'): "hearts4icecoffee (Discord): the '19 Buffalo crashed when called",
    J('buffalo'): "vzfg (Discord): the police '07 Buffalo crashed when ordered from ScooterBrothers",
    J('akane'): 'vzfg (Discord): crashed when ordered from ScooterBrothers',
}
CRASH_WARN_CALL_TEXT = ('Players report the game can crash when ScooterBrothers delivers this car after it was added. Get '
                        'it from its garage instead of calling it, and keep a backup of your save before you load it.')
PROPERTIES = {p[0]: dict(zip(('id', 'kind', 'name', 'label', 'storage', 'containers', 'layout', 'section', 'state', 'counted',
                              'sold', 'storyGiven'), p)) for p in gd.PROPERTIES}
UPGRADES_NOTE = ('Turbo, transmission and nitrous work on parked garage cars, confirmed on a PS5. Engine stages, '
                 'transmission levels 1 and 2 and KERS are in the Mod shop: experimental, not tested on a PS5.')
# a record's plate: its tag-7 TLV, 8 bytes laid out as the game lays its plates out (PLATES in the module notes): a half
# of up to PLATE_HALF characters, the PLATE_GAP positions the state emblem covers, the other half; a short left half
# padded with spaces at its end, a short right half at its start (or 7 or 8 in one block: PLATE BLOCK). The characters
# the game's plates use; its placeholder plate, which it ends with a NUL or a space; and the plate a car the Garage adds
# gets unless the add names one (Save Garage's)
PLATE_TAG, PLATE_LEN, PLATE_HALF = 7, 8, 3
PLATE_GAP = PLATE_LEN - 2 * PLATE_HALF
PLATE_CHARS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
PLACEHOLDER = b'BOB  RU'
DONOR_PLATE = 'SAV  GAR'
_PLATE_BYTES = re.compile(rb'[A-Z0-9 ]{8}')
_PLATE_TEXT = re.compile(r'([A-Z0-9]+)(?: +([A-Z0-9]+))?')    # a group, then maybe spaces and a second one
# the cars whose plate can be changed (_plates' why): parked in a garage spot with the plate in a garage-form record
# (None, PS5-tested), or (1.51.0, not tested on a PS5 yet) with the placeholder there (no_plate) or in a street-form
# record (street_record, whose plate the game may swap for the placeholder again when it next saves)
PLATE_EDIT = (None, 'no_plate', 'street_record')


def autosave_max():
    """The most bytes an edited Autosave (memory.dat) may have: GarlicSaves may re-pack the Autosave uncompressed into
    its 2 MiB slot (research_scratch/megasave/notes/inventory.md 9.4). savedit.AUTOSAVE_MAX, the figure app.py checks
    every Autosave edit against (autosave_too_big), where savedit.py has it; else 2,080,000, the same figure."""
    for mod in (savedit, money):
        v = getattr(mod, 'AUTOSAVE_MAX', None)
        if isinstance(v, int) and not isinstance(v, bool):
            return v
    return 2080000


AUTOSAVE_MAX = autosave_max()


def _s32(v):
    v &= M32
    return v - (1 << 32) if v & 0x80000000 else v


def _s64(v):
    v &= M64
    return v - (1 << 64) if v & (1 << 63) else v


def _tok(v):
    return b'true' if v is True else b'false' if v is False else b'%d' % v


def _column(x, bools):
    if bools:
        if not isinstance(x, list) or not all(isinstance(v, bool) for v in x):
            raise fl.FeatureError('garage_layout')
        return x
    if not isinstance(x, dict) or set(x) - {'$content', '$data'} or not isinstance(x.get('$data', []), list):
        raise fl.FeatureError('garage_layout')
    vals = x.get('$data', [])
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
        raise fl.FeatureError('garage_layout')
    return vals


def model_label(mh):
    m = MODELS.get(mh)
    return (m['label'] or m['name'] or fl.hexid(mh)) if m else fl.hexid(mh)


def property_label(pid):
    p = PROPERTIES.get(pid)
    if p and p['label']:
        return p['label']
    try:
        import itemnames
        lab = itemnames.ITEM_LABELS.get(pid)
        if lab:
            return lab
    except Exception:
        pass
    if p and p['name']:
        return p['name']
    return ('Garage ' if p and p['kind'] in ('garage', 'unavailable') else 'Property ') + fl.hexid(pid)


# ---------------------------------------------------------------- reading and checking the save
def _rows(inv):
    """Every row of the five lists of one inventory, after checking their columns (types and equal lengths)."""
    rows = []
    for li, L in enumerate(LISTS, 1):
        obj = inv.get(L)
        if not isinstance(obj, dict) or any(k not in obj for k in MAIN_COLUMNS):
            raise fl.FeatureError('garage_layout')
        cols = {}
        for k, x in obj.items():
            if k in MAIN_COLUMNS or li in (1, 2):
                cols[k] = _column(x, k in BOOL_COLUMNS)
            elif isinstance(x, list):
                cols[k] = x
            elif isinstance(x, dict) and isinstance(x.get('$data', []), list):
                cols[k] = x.get('$data', [])
            else:
                raise fl.FeatureError('garage_layout')
        n = len(cols[G])
        if any(len(c) != n for c in cols.values()):
            raise fl.FeatureError('garage_layout')
        for i in range(n):
            r = {'list': li, 'pos': i, 'guid': cols[G][i], 'parent': cols[P][i], 'item': cols[I][i] & M32, 'slot': cols[S][i] & M32}
            if li == 2:
                r['cols'] = {k: cols[k][i] for k in VEH_COLUMNS}
            else:
                r['qty'], r['eq'] = cols[Q][i], cols[F][i]
            rows.append(r)
    return rows


def _view(t):
    """Everything the edit needs from Lucia's inventory, after checking it the way the game keeps it. Raises
    FeatureError (garage_layout, inventory_damaged)."""
    try:
        p = fl.payload(t, SEC_INV)
        invs = p[K_INVS]
    except (KeyError, ValueError, TypeError):
        raise fl.FeatureError('garage_layout')
    if not isinstance(invs, list) or not invs or not isinstance(invs[0], dict):
        raise fl.FeatureError('garage_layout')
    inv = invs[0]
    if any(k not in inv for k in (K_INV_ID,) + LISTS + (money.K_ITEMS, money.K_PARENTS)):
        raise fl.FeatureError('garage_layout')
    if not isinstance(inv[K_INV_ID], int) or inv[K_INV_ID] & M32 != LUCIA:
        raise fl.FeatureError('garage_layout')
    if tuple(inv[money.K_MAIN]) != MAIN_COLUMNS or tuple(inv[K_VEH]) != VEH_COLUMNS:
        raise fl.FeatureError('garage_layout')
    rows = _rows(inv)
    items = _column(inv[money.K_ITEMS], False)
    parents = _column(inv[money.K_PARENTS], False)
    if not items or not parents or not any(r['list'] == 1 for r in rows):
        raise fl.FeatureError('garage_layout')       # money.py's in-place appends need these arrays non-empty
    guids = [r['guid'] for r in rows]
    if len(set(guids)) != len(guids) or len(set(parents)) != len(parents):
        raise fl.FeatureError('inventory_damaged')
    if Counter(items) != Counter((r['pos'] << 4) | r['list'] for r in rows):    # a long Items array is large, not damaged
        raise fl.FeatureError('inventory_damaged')
    known = set(guids)
    used = Counter()
    for r in rows:
        if not 0 <= r['parent'] < len(parents) or parents[r['parent']] not in known:
            raise fl.FeatureError('inventory_damaged')
        used[r['parent']] += 1
        r['parent_guid'] = parents[r['parent']]
    if len(used) != len(parents):
        raise fl.FeatureError('inventory_damaged')    # a ParentGuids entry with nothing under it
    by_guid = {r['guid']: r for r in rows}
    kids = {}
    for r in rows:
        kids.setdefault(r['parent_guid'], []).append(r)

    def one(item):
        x = [r for r in rows if r['list'] == 1 and r['item'] == item]
        if len(x) != 1:
            raise fl.FeatureError('garage_layout')
        return x[0]
    storage, impound, exclusive = one(PROPERTY_STORAGE), one(IMPOUND_STORAGE), one(EXCLUSIVE)
    owned = {}
    for r in rows:
        if r['list'] != 1 or r['slot'] != S_PROPERTY or r['parent_guid'] not in (storage['guid'], impound['guid']):
            continue
        conts = []
        for c in sorted(kids.get(r['guid'], []), key=lambda x: x['guid']):
            gars = [g for g in kids.get(c['guid'], []) if g['list'] == 1]
            conts.append({'row': c, 'garage': gars[0] if len(gars) == 1 else None, 'n_garages': len(gars)})
        known_p = PROPERTIES.get(r['item'])
        shape_ok = known_p is not None and [(c['row']['item'], c['row']['slot'], c['garage']['item'] if c['garage'] else None)
                                            for c in conts] == [(a, b, g) for a, b, _, g, _ in known_p['containers']] \
            and all(c['n_garages'] == (1 if k[3] is not None else 0) for c, k in zip(conts, known_p['containers']))
        owned[r['item']] = {'row': r, 'containers': conts, 'shape_ok': shape_ok}
    vehicles = [r for r in rows if r['list'] == 2]
    return {'inv': inv, 'invs': invs, 'payload': p, 'rows': rows, 'items': items, 'parents': parents, 'by_guid': by_guid,
            'kids': kids, 'storage': storage, 'impound': impound, 'exclusive': exclusive, 'owned': owned, 'vehicles': vehicles,
            'own_hi': (storage['guid'] & M64) >> 32}


def _all_ints(x, out):
    if isinstance(x, bool):
        return
    if isinstance(x, int):
        out.add(x & M32)
    elif isinstance(x, dict):
        for v in x.values():
            _all_ints(v, out)
    elif isinstance(x, list):
        for v in x:
            _all_ints(v, out)


def _tracked_serials(doc):
    """Non-zero SerialNumber values (u32) referenced in ScriptVehicleTracking (0x39f9d084)."""
    out = set()

    def walk(x):
        if isinstance(x, dict):
            sv = x.get(K_TRACK_SERIAL)
            if isinstance(sv, int) and not isinstance(sv, bool) and (sv & M32):
                out.add(sv & M32)
            for val in x.values():
                walk(val)
        elif isinstance(x, list):
            for val in x:
                walk(val)

    walk(doc)
    return out


def _context(s, v):
    """What else the edit reads: every GUID, serial and record id in use, the vehicle records, the unlock states of the
    properties, the stats and the ledger."""
    used_guids = set()
    serials, keys = set(), set()
    for inv in v['invs']:
        if not isinstance(inv, dict):
            continue
        for L in LISTS:
            obj = inv.get(L) or {}
            used_guids |= {x & M64 for x in (obj.get(G) or {}).get('$data', []) if isinstance(x, int)}
            if L == K_VEH:
                serials |= {x & M32 for x in (obj.get(V_SERIAL) or {}).get('$data', []) if isinstance(x, int)}
                keys |= {x & M32 for x in (obj.get(V_KEY) or {}).get('$data', []) if isinstance(x, int)}
        used_guids |= {x & M64 for x in (inv.get(money.K_PARENTS) or {}).get('$data', []) if isinstance(x, int)}
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
        rec_by_id = {r[K_REC_ID] & M32: r for r in recs}
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    numbers = {_record_num(raw) for raw in map(_record_raw, recs) if raw is not None and len(raw) >= 26}
    tracked, tracked_serials = set(), set()
    try:
        tdoc = json.loads(s.text(SEC_TRACK))
        _all_ints(tdoc, tracked)
        tracked_serials = _tracked_serials(tdoc)
    except (money.SaveError, ValueError, TypeError):
        pass
    unlock = {}
    for n, (e, t) in enumerate(zip(s.ents, s.secs)):
        if K_UNLOCK_IDS.encode() not in t:
            continue
        try:
            pl = json.loads(t)[fl.CODE][fl.key(e[0])]
            ids = [x & M32 for x in pl[K_UNLOCK_IDS].get('$data', [])]
            st = pl[K_UNLOCK_STATES].get('$data', [])
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
        if len(ids) != len(st):
            continue
        for i, x in enumerate(ids):
            if x in PROPERTIES:
                unlock.setdefault(x, []).append((n, e[0], i, st[i]))
    return {'guids': used_guids, 'serials': serials, 'keys': keys, 'records': rec_by_id, 'numbers': numbers,
            'tracked': tracked, 'tracked_serials': tracked_serials, 'unlock': unlock}


def _spot_id(pid, ambient, k):
    return '%s:%s%d' % (fl.hexid(pid), 'ambient:' if ambient else '', k)


def _garages(v, planned=()):
    """Every garage the save owns (or will own after the planned gives): [{pid, kind, ambient, capacity, row: the
    garage_0N row, or None for a planned one, item}], in the save's order, planned ones last. Impound lots and properties
    whose rows don't match their layout are left out."""
    out = []
    for pid, o in v['owned'].items():
        p = PROPERTIES.get(pid)
        if p is None or not o['shape_ok'] or p['kind'] == 'impound':
            continue
        for c in o['containers']:
            g = c['garage']
            if g is None or g['item'] not in GARAGES:
                continue
            out.append({'pid': pid, 'kind': p['kind'], 'ambient': c['row']['slot'] == S_AMBIENT, 'capacity': GARAGES[g['item']],
                        'row': g, 'item': g['item']})
    for pid in planned:
        p = PROPERTIES[pid]
        if p['kind'] == 'impound':
            continue
        for cont, cslot, coff, gitem, goff in p['containers']:
            if gitem in GARAGES:
                out.append({'pid': pid, 'kind': p['kind'], 'ambient': cslot == S_AMBIENT, 'capacity': GARAGES[gitem],
                            'row': None, 'item': gitem, 'goff': goff})
    return out


def _taken(v):
    """{(property, ambient, spot)} taken now: a vehicle under that garage on that spot, or a vehicle naming a property
    and spot in its columns (an edition car, a phone-list, personal or impounded car, or a car standing in another
    property's garage), which counts for each garage of the property (CHOOSING A SPOT, 1.57.0)."""
    taken = set()
    for r in v['vehicles']:
        par = v['by_guid'].get(r['parent_guid'])
        c = r['cols']
        here = None                                     # the property the car stands in, if it stands in a garage
        if par is not None and par['slot'] == S_GARAGE:
            cont = v['by_guid'].get(par['parent_guid'])
            prop = v['by_guid'].get(cont['parent_guid']) if cont else None
            if prop is not None:
                here = prop['item']
                if r['slot'] in SPOT_INDEX:
                    taken.add((here, cont['slot'] == S_AMBIENT, SPOT_INDEX[r['slot']]))
        pid = c[V_PROP] & M32
        if pid and (c[V_PARK] & M32) in SPOT_INDEX and pid != here:
            k = SPOT_INDEX[c[V_PARK] & M32]
            taken.add((pid, False, k))
            taken.add((pid, True, k))
    return taken


# ---------------------------------------------------------------- plates
def record_tlvs(raw):
    """[(tag, offset of its data, length, flag)] of a vehicle record in the layout every game-written record has (839 of
    839): u32 length = the record's size, then 0, 10 and 1; the u16 word count at 38 and the words from 42; then TLVs
    {u32 tag 1-9, u32 length, u32 flag, data} up to the end marker {0xffffffff, u32, u32 0}, which ends the record
    exactly. None for anything else."""
    if len(raw) < 54 or struct.unpack_from('<IIII', raw) != (len(raw), 0, 10, 1):
        return None
    pos = 42 + 4 * struct.unpack_from('<H', raw, 38)[0]
    out = []
    while pos + 12 <= len(raw):
        tag, n, flag = struct.unpack_from('<III', raw, pos)
        if tag == M32:
            return out if pos + 12 == len(raw) and flag == 0 else None
        if not 1 <= tag <= 9 or pos + 12 + n > len(raw) - 12:
            return None
        out.append((tag, pos + 12, n, flag))
        pos += 12 + n
    return None


def record_plate(raw):
    """(form, offset, the 8 bytes) of a record's plate: form 'garage' when the plate TLV is the record's only TLV (the form
    the game writes for a parked car), 'street' when there are others (tags 2-9); None when the record isn't in the known
    layout or hasn't exactly one 8-byte plate TLV with flag 0."""
    tlvs = record_tlvs(raw)
    if tlvs is None:
        return None
    plate = [x for x in tlvs if x[0] == PLATE_TAG]
    if len(plate) != 1 or plate[0][2] != PLATE_LEN or plate[0][3] != 0:
        return None
    off = plate[0][1]
    return ('garage' if len(tlvs) == 1 else 'street'), off, raw[off:off + PLATE_LEN]


def record_words(raw):
    """The u32 mod words in the record's tag-1 TLV (at offset 26: tag 1, len 4*wc+4, flag 0, u32 wc, words), or None."""
    if record_tlvs(raw) is None:
        return None
    tag, n, flag, wc = struct.unpack_from('<IIII', raw, 26)
    if tag != 1 or flag != 0 or n != 4 * wc + 4 or 42 + 4 * wc > len(raw) - 12:
        return None
    return struct.unpack_from('<%dI' % wc, raw, 42)


def record_add_words(raw, add_words):
    """Append missing u32 words to a record's tag-1 word list and update total length, TLV-1 length, word count and CRC."""
    words = record_words(raw)
    plate0 = record_plate(raw)
    if words is None or plate0 is None:
        raise fl.FeatureError('verify_failed')
    have = set(words)
    extra = [w & M32 for w in add_words if (w & M32) not in have]
    if not extra:
        return raw, zlib.crc32(raw) & M32
    wc = len(words)
    wc2 = wc + len(extra)
    if wc2 > 0xffff:
        raise fl.FeatureError('verify_failed')
    cut = 42 + 4 * wc
    out = bytearray(raw[:cut]) + struct.pack('<%dI' % len(extra), *extra) + raw[cut:]
    struct.pack_into('<I', out, 0, len(out))
    struct.pack_into('<I', out, 30, 4 * wc2 + 4)
    struct.pack_into('<I', out, 38, wc2)
    res = bytes(out)
    p2, w2 = record_plate(res), record_words(res)
    if p2 is None or w2 != words + tuple(extra) or (p2[0], p2[2]) != (plate0[0], plate0[2]) or p2[1] != plate0[1] + 4 * len(extra):
        raise fl.FeatureError('verify_failed')
    return res, zlib.crc32(res) & M32


def record_drop_words(raw, drop):
    """The record without the u32 words in `drop` in its tag-1 word list (the inverse of record_add_words), with the
    record length, the TLV-1 length, the word count and the CRC-32 worked out again: every other byte as it was, the
    TLVs after the words (the plate, and the street form's tags 2-9) moved up unchanged. (raw, crc) as it was when
    no such word is there. verify_failed for a record not in the known layout or a result that doesn't read back so."""
    words, tlvs = record_words(raw), record_tlvs(raw)
    if words is None or tlvs is None:
        raise fl.FeatureError('verify_failed')
    keep = [w for w in words if w not in drop]
    if len(keep) == len(words):
        return raw, zlib.crc32(raw) & M32
    cut = 4 * (len(words) - len(keep))
    out = bytearray(raw[:42]) + struct.pack('<%dI' % len(keep), *keep) + raw[42 + 4 * len(words):]
    struct.pack_into('<I', out, 0, len(out))
    struct.pack_into('<I', out, 30, 4 * len(keep) + 4)
    struct.pack_into('<I', out, 38, len(keep))
    res = bytes(out)
    t2 = record_tlvs(res)
    if record_words(res) != tuple(keep) or res[4:26] != raw[4:26] or t2 is None or len(t2) != len(tlvs) or \
            any((a[0], a[2], a[3], raw[a[1]:a[1] + a[2]]) != (b[0], b[2], b[3], res[b[1]:b[1] + b[2]]) or b[1] != a[1] - cut
                for a, b in zip(tlvs, t2)) or res[-12:] != raw[-12:]:
        raise fl.FeatureError('verify_failed')
    return res, zlib.crc32(res) & M32


def record_set_words(raw, words):
    """The record with its tag-1 word list replaced by `words` (MODS: a slot's word swapped in place, one added at the
    end, or one taken out), the record length, the TLV-1 length, the word count and the CRC-32 worked out again: every
    other byte as it was, the TLVs after the words (the plate, and the street form's tags 2-9) moved unchanged. (raw,
    crc) as it was when the list is the same. verify_failed for a record not in the known layout or a result that
    doesn't read back so."""
    old, tlvs = record_words(raw), record_tlvs(raw)
    words = tuple(w & M32 for w in words)
    if old is None or tlvs is None or len(words) > 0xffff:
        raise fl.FeatureError('verify_failed')
    if words == old:
        return raw, zlib.crc32(raw) & M32
    shift = 4 * (len(words) - len(old))
    out = bytearray(raw[:42]) + struct.pack('<%dI' % len(words), *words) + raw[42 + 4 * len(old):]
    struct.pack_into('<I', out, 0, len(out))
    struct.pack_into('<I', out, 30, 4 * len(words) + 4)
    struct.pack_into('<I', out, 38, len(words))
    res = bytes(out)
    t2 = record_tlvs(res)
    if record_words(res) != words or res[4:26] != raw[4:26] or t2 is None or len(t2) != len(tlvs) or \
            any((a[0], a[2], a[3], raw[a[1]:a[1] + a[2]]) != (b[0], b[2], b[3], res[b[1]:b[1] + b[2]]) or b[1] != a[1] + shift
                for a, b in zip(tlvs, t2)) or res[-12:] != raw[-12:]:
        raise fl.FeatureError('verify_failed')
    return res, zlib.crc32(res) & M32


def plate_text(b8):
    """A plate's 8 bytes as the game shows them (the padding off), or None for the placeholder and for bytes no plate has.
    Trailing NULs are padding, as the placeholder's is ("BOB  RU\\0")."""
    if b8.rstrip(b' \0') == PLACEHOLDER:
        return None
    b8 = b8.rstrip(b'\0').ljust(PLATE_LEN)
    if not _PLATE_BYTES.fullmatch(b8):
        return None
    return b8.decode('ascii').rstrip(' ') or None


def plate_state(b8):
    """'set' for a plate the record holds, 'placeholder' for the game's "BOB  RU" (it holds none: the game picks one when
    the car comes out), None for bytes no plate has."""
    if b8 is None:
        return None
    return 'placeholder' if b8.rstrip(b' \0') == PLACEHOLDER else 'set' if plate_text(b8) else None


def plate_halves(text):
    """(left, right): a plate the player wrote, as the text box gives it, in the two parts plate_layout lays out.
    Halves either side of the state emblem, separated by spaces ("NZT EST", "AB CD", or "NZT  EST", "AB    CD" as read()
    shows a plate): 1 to 3 characters each. Without a space, up to 6 characters split before the last 3 ("NZTEST",
    "ABCD" is "A" and "BCD"), and 7 or 8 characters are one block across the emblem (PLATE BLOCK in the module notes:
    "PARTYGRL"; also " PARTYGR" as read() shows a block of 7), given as its first 3 and the rest. Refused:
    plate_characters (anything but A-Z, 0-9 and the spaces between the halves), plate_too_long (more than 3 characters
    on a side, or more than 8), bad_plate (not a string, nothing left of the emblem, a space at the start or the end,
    a third group, the placeholder's BOB and RU)."""
    if not isinstance(text, str):
        raise fl.FeatureError('bad_plate')
    if any(c not in PLATE_CHARS and c != ' ' for c in text):
        raise fl.FeatureError('plate_characters')
    if len(text) == PLATE_LEN and text[0] == ' ' and ' ' not in text[1:]:
        text = text[1:]                               # a block of 7 as read() shows it: from position 2
    m = _PLATE_TEXT.fullmatch(text)
    if not m:
        raise fl.FeatureError('bad_plate')            # empty, a space at the start or the end, or a third group
    left, right = m.group(1), m.group(2)
    if right is None:
        s = left
        if len(s) > PLATE_LEN:
            raise fl.FeatureError('plate_too_long')
        if len(s) > 2 * PLATE_HALF:                   # PLATE BLOCK: 7 or 8 across the emblem, ending at position 8
            return s[:PLATE_HALF], s[PLATE_HALF:]
        left, right = s[:-PLATE_HALF], s[-PLATE_HALF:]   # the last up-to-3 right of the emblem, so position 8 is filled
    if len(left) > PLATE_HALF or len(right) > PLATE_HALF:
        raise fl.FeatureError('plate_too_long')
    if not left or (left, right) == ('BOB', 'RU'):
        raise fl.FeatureError('bad_plate')            # nothing left of the emblem, or the placeholder's own halves
    return left, right


def plate_layout(left, right):
    """The 8 bytes of a plate's two parts as the game lays them out (PLATES): the left half from position 1, padded with
    spaces to the emblem, the two positions under the emblem blank, the right half ending at position 8 ("AB", "CDE" ->
    "AB   CDE"; "2F", "2F" -> "2F    2F", as the 1010 Cheetah's "10    10"). A right part longer than 3 makes one
    block of the two, ending at position 8 ("PAR", "TYGRL" -> "PARTYGRL"; "PAR", "TYGR" -> " PARTYGR")."""
    if len(right) > PLATE_HALF:
        return (left + right).rjust(PLATE_LEN).encode('ascii')
    return (left.ljust(PLATE_HALF) + ' ' * PLATE_GAP + right.rjust(PLATE_HALF)).encode('ascii')


def plate_bytes(text):
    """The 8 bytes of a plate the player wrote, in the game's layout (plate_halves; bad_plate for the placeholder)."""
    b8 = plate_layout(*plate_halves(text))
    if b8.rstrip(b' \0') == PLACEHOLDER:
        raise fl.FeatureError('bad_plate')
    return b8


DONOR_BYTES = plate_bytes(DONOR_PLATE)


def _record_raw(rec):
    """A record's bytes when it is {id, version 1, crc, bytes} as the game writes it, with a right CRC-32; else None."""
    if not isinstance(rec, dict) or set(rec) != {K_REC_ID, K_REC_VER, K_REC_CRC, K_REC_BYTES} or rec[K_REC_VER] != 1:
        return None
    if not all(isinstance(rec[k], int) and not isinstance(rec[k], bool) for k in (K_REC_ID, K_REC_CRC)):
        return None
    x = rec[K_REC_BYTES]
    if not isinstance(x, dict) or x.get('$content') != 'char_array' or not isinstance(x.get('$data'), list) or \
            not all(isinstance(c, int) and not isinstance(c, bool) and 0 <= c <= 255 for c in x['$data']):
        return None
    raw = bytes(x['$data'])
    return raw if zlib.crc32(raw) & M32 == rec[K_REC_CRC] & M32 else None


def _record_model(raw):
    """The u32 model hash at offset 20 of a valid vehicle record, or None."""
    if raw is None or len(raw) < 24 or struct.unpack_from('<IIII', raw) != (len(raw), 0, 10, 1):
        return None
    return struct.unpack_from('<I', raw, 20)[0]


def _display_model(row, recs, rec_by_id):
    """(display model hash or None, is_modded, slot_model_label or None). When a modded vehicle stores a different
    catalogue model inside its 0x7e56d644 record than its inventory spec item (e.g. an aircraft in a civilian car
    slot), report the real record model and flag modded=True."""
    mh_inv = next((m['hash'] for m in MODELS.values() if m['item'] == row['item']), None)
    key = row['cols'][V_KEY] & M32
    mh_rec = None
    if key:
        hits = rec_by_id.get(key, [])
        if len(hits) == 1:
            mh_rec = _record_model(_record_raw(recs[hits[0]]))
    if mh_rec in MODELS and mh_rec != mh_inv:
        return mh_rec, True, (model_label(mh_inv) if mh_inv is not None else None)
    return mh_inv, False, None


def _plate_word(raw):
    """The record's plate_text word as 8 hex (PLATE WORD in the module notes), or None when it has none."""
    return next((fl.hexid(w) for w in record_words(raw) or () if w in gpl.PLATE_TEXT_WORDS), None)


def _drop_plate_words(raw):
    """(raw, crc) of a record without its plate_text words: the plate the player chose is the one the game must show."""
    return record_drop_words(raw, gpl.PLATE_TEXT_WORDS)


def _plates(v, recs):
    """{row GUID: {key, index, plate, why, offset, old}} for every vehicle of inventory 0: the plate the save holds for
    a car parked in a garage spot (plate: its text, or None), and why it can't be changed (why: None when it can). why:
    no_record (SaveKey 0), not_parked (a personal, edition or impounded car, or a story car in a safehouse's parking),
    shared (its SaveKey is on another row too, or on no record or two), layout (the record isn't as the game writes one,
    or is another model's), street_record (the record holds more than the plate: the save swaps such a plate for the
    placeholder from one save to the next) or no_plate (the record holds the placeholder). state: 'set', 'placeholder'
    (plate_state) or 'none' (no record, or one that can't be read: the game gives the car a plate when it first comes
    out). plate is read for every car whose record can be read, editable or not, so the page shows each car's plate.
    A plate can be changed (PLATE_EDIT) when why is None (PS5-tested) or no_plate or street_record (1.51.0, not tested
    on a PS5 yet: tested False)."""
    by_id = {}
    for i, rec in enumerate(recs):
        if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
            by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
    refs = Counter()
    for inv in v['invs']:
        obj = (inv.get(K_VEH) or {}) if isinstance(inv, dict) else {}
        refs.update(x & M32 for x in (obj.get(V_KEY) or {}).get('$data', []) if isinstance(x, int) and x & M32)
    out = {}
    for r in v['vehicles']:
        key = r['cols'][V_KEY] & M32
        car = {'key': fl.hexid(key) if key else None, 'index': None, 'plate': None, 'why': None, 'offset': None, 'old': None,
               'reverts': False, 'state': 'none', 'tested': True, 'word': None}
        out[r['guid']] = car
        par = v['by_guid'].get(r['parent_guid'])
        cont = v['by_guid'].get(par['parent_guid']) if par is not None and par['slot'] == S_GARAGE else None
        prop = v['by_guid'].get(cont['parent_guid']) if cont is not None else None
        if not key:
            car['why'] = 'no_record'
            continue
        if prop is None or cont['slot'] == S_AMBIENT or r['slot'] not in SPOT_INDEX or \
                PROPERTIES.get(prop['item'], {}).get('kind') == 'impound':
            car['why'] = 'not_parked'
            # Read-only display plate for cars outside a garage (e.g. phone/personal cars), without enabling edits
            if refs[key] == 1 and len(by_id.get(key, [])) == 1:
                raw = _record_raw(recs[by_id[key][0]])
                p = record_plate(raw) if raw is not None else None
                if p is not None:
                    car['plate'], car['state'] = plate_text(p[2]), plate_state(p[2]) or 'none'
                    car['word'] = _plate_word(raw)
            continue
        if len(by_id.get(key, [])) == 1:          # shown even when it can't be changed (a shared key, another layout)
            raw0 = _record_raw(recs[by_id[key][0]]) or b''
            p = record_plate(raw0)
            if p is not None:
                car['plate'], car['state'] = plate_text(p[2]), plate_state(p[2]) or 'none'
                car['word'] = _plate_word(raw0)
        if refs[key] != 1 or len(by_id.get(key, [])) != 1:
            car['why'] = 'shared'
            continue
        car['index'] = i = by_id[key][0]
        raw = _record_raw(recs[i])
        m = next((m for m in MODELS.values() if m['item'] == r['item']), None)
        p = record_plate(raw) if raw is not None else None
        if p is None or m is None or not m['name'] or struct.unpack_from('<I', raw, 16)[0] != J(m['name'] + '_base_spec'):
            car['why'] = 'layout'
            continue
        form, car['offset'], car['old'] = p
        car['plate'] = plate_text(car['old'])
        car['why'] = 'street_record' if form != 'garage' else 'no_plate' if car['plate'] is None else None
        car['tested'] = car['why'] is None
        # a plate the editor can change but whose last position is blank: the game reads that as "no plate" and keeps the
        # car's registered plate (plate_halves refuses to write one now, but an older version or another editor could)
        car['reverts'] = car['why'] is None and car['old'][PLATE_LEN - 1:PLATE_LEN] in (b' ', b'\x00')
    return out


def _write_plates(t, recs, plan):
    """The Vehicles section with each planned record's 8 plate bytes and its CRC-32 changed in place: the other values,
    records and bytes as they were. A CRC the save writes signed stays signed (every game-written one is unsigned)."""
    a, _ = fl.walk(t, fl.CODE, fl.key(SEC_VEH), K_RECORDS)
    els = fl.elements(t, a)
    if len(els) != len(recs):
        raise fl.FeatureError('verify_failed')
    edits = []
    for p in plan:
        ea, _ = els[p['index']]
        mem = {k: (s, e) for k, s, e in fl.members(t, ea)}
        old = recs[p['index']]
        raw = bytearray(old[K_REC_BYTES]['$data'])
        if bytes(raw[p['offset']:p['offset'] + PLATE_LEN]) != p['old']:
            raise fl.FeatureError('verify_failed')
        raw[p['offset']:p['offset'] + PLATE_LEN] = p['new']
        crc = zlib.crc32(bytes(raw)) & M32
        span, toks = fl.typed_values(t, mem[K_REC_BYTES][0])
        if span is None or [int(x) for x in toks] != list(old[K_REC_BYTES]['$data']):
            raise fl.FeatureError('verify_failed')
        toks = list(toks)
        for k in range(PLATE_LEN):
            toks[p['offset'] + k] = b'%d' % raw[p['offset'] + k]
        edits.append((span, b','.join(toks)))
        cs, ce = mem[K_REC_CRC]
        if int(t[cs:ce]) != old[K_REC_CRC]:
            raise fl.FeatureError('verify_failed')
        edits.append(((cs, ce), b'%d' % (_s32(crc) if old[K_REC_CRC] < 0 else crc)))
        p['crc'] = crc
        p['raw'] = bytes(raw)
    for (s, e), new in sorted(edits, key=lambda x: -x[0][0]):        # from the end, so the earlier spans stay valid
        t = t[:s] + new + t[e:]
    return t


def _installed_parts(model_name, kids):
    """Plain-English labels of other mod-shop slots already populated under a vehicle row (read-only)."""
    if not model_name or not kids:
        return []
    slots = {c['slot'] for c in kids}
    return [label for suffix, label in INSTALLED_PART_SLOTS
            if J('slotid_vmod_%s_base_%s' % (model_name, suffix)) in slots]


def _upgrades(v, recs, cars):
    """Per-vehicle upgrade state for parked cars with a garage-form record and valid tag-1 word stream."""
    kids_by = {}
    for r in v['rows']:
        kids_by.setdefault(r['parent_guid'], []).append(r)
    by_item = {m['item']: m for m in MODELS.values()}
    out = {}
    for r in v['vehicles']:
        car = cars.get(r['guid']) or {'key': None, 'index': None, 'why': 'layout'}
        why = None if car['why'] in (None, 'no_plate') else car['why']
        m = by_item.get(r['item'])
        entry = {'key': car['key'], 'index': car['index'], 'model': m['name'] if m else None,
                 'why': why, 'installed': [], 'canAdd': [], 'blocked': [], 'slots': {}}
        out[r['guid']] = entry
        if why is not None:
            continue
        raw = _record_raw(recs[car['index']])
        words = record_words(raw) if raw is not None else None
        if words is None or m is None or not m['name']:
            entry['why'] = 'layout'
            continue
        wset = set(words)
        kids = kids_by.get(r['guid'], ())
        for uid in UPGRADE_ORDER:
            u = UPGRADES[uid]
            slot_h = J('slotid_vmod_%s_base_%s' % (m['name'], u['slot']))
            items = [c['item'] for c in kids if c['slot'] == slot_h]
            has_item = u['item'] in items
            other = any(it != u['item'] for it in items)
            has_word = u['word'] in wset
            entry['slots'][uid] = (slot_h, has_item, has_word)
            if other:
                entry['blocked'].append(uid)
            elif has_word:
                entry['installed'].append(uid)
            else:
                entry['canAdd'].append(uid)
    return out


# ---------------------------------------------------------------- mods (MODS in the module notes; EXPERIMENTAL)
MODS_NOTE = ('Experimental, not tested on a PS5: changes the visible parts of a parked car (or of a car you add) the '
             'way the game writes a mod-shop purchase (the part in the car\'s record, the shop\'s item under the car). '
             'Back up your save first.')
MODS_NEW_NOTE = ('These slots are new in this version: experimental and not tested on a PS5. They are written the way '
                 'the game writes a shop purchase.')


def _mod_set(raw):
    """[(slot suffix, part word or None)] of a "set" (MODS): {slot: part} or [[slot, part], ...]; a slot by its suffix
    ("bumper_f") or its hash ("e7a4b1f5"), a part as 8 hex digits (or an int), None (null) for the model's stock.
    mod_unknown_slot: not a slot the editor offers; mod_slot_twice: a slot named twice; mod_unknown_part: a part that
    isn't a 32-bit hash; bad_request: nothing set, or another shape."""
    if isinstance(raw, dict):
        pairs = list(raw.items())
    elif isinstance(raw, list) and all(isinstance(x, list) and len(x) == 2 for x in raw):
        pairs = [tuple(x) for x in raw]
    else:
        raise fl.FeatureError('bad_request')
    if not pairs:
        raise fl.FeatureError('bad_request')
    by_hash = {fl.hexid(J(sl)): sl for sl in gmods.LABELS}
    out, seen = [], set()
    for slot, part in pairs:
        if not isinstance(slot, str):
            raise fl.FeatureError('mod_unknown_slot')
        low = slot.lower()
        low = low[2:] if low.startswith('0x') else low
        name = low if low in gmods.LABELS else by_hash.get(low)
        if name is None:
            raise fl.FeatureError('mod_unknown_slot')
        if name in seen:
            raise fl.FeatureError('mod_slot_twice')
        seen.add(name)
        out.append((name, None if part is None else _hexid(part, 'mod_unknown_part')))
    return out


def _check_mods(mh, pairs, force=False):
    """Refuse a set that the model can't take (MODS): mod_wrong_slot (the model has no such slot, or the part is one of
    its parts of another slot), mod_tracker (a tracker word or the marker, never written: TRACKERS), mod_unknown_part
    (not a part of that slot of the model), mod_no_stock (null on a slot every configuration of the model fills).
    Returns {slot: (word or None, item or 0)}.

    force (the Mod shop's experimental FORCE override, OFFLINE only): let a part through that the model's own data does
    not list and write it anyway, so the whole shop is editable. It bypasses exactly the three "the model does not
    support this" refusals -- mod_wrong_slot (a slot the model has no entry for, or a part of another slot),
    mod_unknown_part (a part that is not an option of its slot) and mod_no_stock (the stock on a slot every
    configuration fills) -- and nothing else. mod_tracker is STILL raised under force (a tracker word, tracker item or
    the marker is never written unless it is itself the part asked, which the shop never offers): force overrides model
    support, never the integrity rules. The caller (_mod_changes / _apply_mods) still keeps the CRC right, refuses a
    locked slot, and never writes a tracker. A forced part the model has no data for may not show in game or may be
    dropped on load; that risk is the point of the keep-a-backup warning on the toggle."""
    sl = gmods.slots(mh)
    out = {}
    for slot, part in pairs:
        if slot not in sl:
            if not force:
                raise fl.FeatureError('mod_wrong_slot')
            if part is None:
                out[slot] = (None, 0)                     # the stock on a slot the model lacks: nothing to write (no-op)
                continue
            if part in TRACKER_WORDS or part in TRACKER_ITEMS or part in OMITTED_PARTS \
                    or gmods.ITEM.get(part, 0) in TRACKER_ITEMS:
                raise fl.FeatureError('mod_tracker')      # never, not even forced
            out[slot] = (part, gmods.ITEM.get(part, 0))
            continue
        if part is None:
            if not sl[slot]['nullable'] and not force:
                raise fl.FeatureError('mod_no_stock')
            out[slot] = (None, 0)
            continue
        if part in TRACKER_WORDS or part in TRACKER_ITEMS or part in OMITTED_PARTS:
            raise fl.FeatureError('mod_tracker')
        if part not in sl[slot]['options']:
            if not force:
                if any(part in d['options'] for d in sl.values()) or gmods.LOOSE_SLOT.get(part, slot) != slot:
                    raise fl.FeatureError('mod_wrong_slot')
                raise fl.FeatureError('mod_unknown_part')
            if gmods.ITEM.get(part, 0) in TRACKER_ITEMS:
                raise fl.FeatureError('mod_tracker')      # never, not even forced
            out[slot] = (part, gmods.ITEM.get(part, 0))
            continue
        item = gmods.ITEM.get(part, 0)
        assert part not in TRACKER_WORDS and item not in TRACKER_ITEMS
        out[slot] = (part, item)
    return out


def _slot_words(mh, words):
    """{slot: [the record's words in that slot]} for a model's mod slots (its options, a shared shop part of the
    slot: gmods.LOOSE, or a part of that slot of another model: PARTS FROM OTHER CARS)."""
    out = {}
    other = _swap_slot_of()
    for slot, d in gmods.slots(mh).items():
        opts = set(d['options'])
        out[slot] = [w for w in words if w in opts or gmods.LOOSE_SLOT.get(w) == slot or other.get(w) == slot]
    return out


def _car_mods(v, recs, cars=None):
    """{vehicle row GUID: state} of every vehicle's mods (MODS). state: key, index (the record's), model (hash or None),
    why (None when the mods can be changed, else not_parked, no_record, shared, street_record or layout as plates have
    it, or no_slots: a model the editor has no slots for), words (the record's words, or None) and slots: {slot:
    {'word': the slot's word or None (stock), 'words', 'rows': the rows under the car at slotid_vmod_<model>_base_<slot>,
    'slot': that slot id, 'locked': the slot holds two words or two rows, or a row with rows under it}}."""
    cars = _plates(v, recs) if cars is None else cars
    by_item = {m['item']: m for m in MODELS.values()}
    out = {}
    for r in v['vehicles']:
        car = cars.get(r['guid']) or {'key': None, 'index': None, 'why': 'layout'}
        m = by_item.get(r['item'])
        why = None if car['why'] in (None, 'no_plate', 'street_record') else car['why']   # MY MODS: street_record forced editable
        st = {'key': car['key'], 'index': car['index'], 'model': m['hash'] if m else None, 'why': why, 'words': None,
              'slots': {}}
        out[r['guid']] = st
        if why is not None:
            continue
        raw = _record_raw(recs[car['index']])
        words = record_words(raw) if raw is not None else None
        if words is None or m is None or not m['name'] or _record_model(raw) != m['hash']:
            st['why'] = 'layout'
            continue
        if not gmods.slots(m['hash']):
            st['why'] = 'no_slots'
            continue
        st['words'] = list(words)
        kids = v['kids'].get(r['guid'], ())
        for slot, ws in _slot_words(m['hash'], words).items():
            sh = J('slotid_vmod_%s_base_%s' % (m['name'], slot))
            rows = [k for k in kids if k['slot'] == sh]
            locked = len(ws) > 1 or len(rows) > 1 or any(k['list'] != 1 or v['kids'].get(k['guid']) for k in rows)
            st['slots'][slot] = {'word': ws[0] if len(ws) == 1 else None, 'words': ws, 'rows': rows, 'slot': sh,
                                 'locked': locked}
    return out


def _mod_changes(st, want):
    """What setting `want` ({slot: (word or None, item or 0)}, _check_mods) on a car of state st (_car_mods) changes:
    (the record's new word list, rows to take out, rows to add as (item, slot id), [(slot, old word, new word)]). A
    slot's word is swapped in place, added at the end when the slot was empty, or taken out for the stock; the row the
    game keeps for a bought mod goes with it (a new row for a new item, as the game writes one; none for the stock or a
    part the shop has no item for). Nothing for a slot that is as asked already, so applying again changes nothing.
    mod_slot_locked: a slot the save holds twice."""
    words = list(st['words'])
    remove, add, changes = [], [], []
    for slot, (new, item) in want.items():
        ss = st['slots'][slot]
        if ss['locked']:
            raise fl.FeatureError('mod_slot_locked')
        old = ss['word']
        want_item = item if new is not None else 0
        have = ss['rows'][0] if ss['rows'] else None
        rows_ok = (have is None and not want_item) or (have is not None and have['item'] == want_item)
        if old == new and rows_ok:
            continue
        if old != new:
            if old is None:
                words.append(new)
            elif new is None:
                words.remove(old)
            else:
                words[words.index(old)] = new
        if not rows_ok:
            if have is not None:
                remove.append(have)
            if want_item:
                add.append((want_item, ss['slot']))
        changes.append((slot, old, new))
    if set(words) & set(TRACKER_WORDS) - set(st['words']) or any(i in TRACKER_ITEMS for i, _ in add):
        raise fl.FeatureError('verify_failed')          # TRACKERS: a mod edit never adds a tracker
    return words, remove, add, changes


# MY MODS: PART SWAP. Parts of any car put on a parked car: each "put" word goes in the place of the first "drop" word
# (else at the end), every "drop" word comes out, and a put word that is a shop part of one of this model's editor
# slots takes that slot's old word (and the row the game keeps for it) out too, so a slot never holds two. Never a
# tracker word or the marker. Rows go only with a word they stand for; no row is written for a foreign part (the game
# writes a configuration's parts the same way, as words alone). EXPERIMENTAL, NOT TESTED ON A PS5.
SWAP_MAX = 400
SWAP_ROW_SLOTS = ('engine', 'brakediscs')       # MY MODS: performance rows a swap may replace


def _swap_spec(raw):
    if not isinstance(raw, dict) or set(raw) - {'put', 'drop', 'rows'}:
        raise fl.FeatureError('bad_request')
    put = raw.get('put') or []
    drop = raw.get('drop') or []
    rows = raw.get('rows') or []                         # MY MODS: performance rows [{'item': hex, 'slot': 'engine'|'brakediscs'}]
    if not isinstance(rows, list) or len(rows) > 4 or any(not isinstance(x, dict) or set(x) != {'item', 'slot'} or
                                                          x['slot'] not in SWAP_ROW_SLOTS for x in rows):
        raise fl.FeatureError('bad_request')
    rows = [{'item': _hexid(x['item'], 'mod_unknown_part'), 'slot': x['slot']} for x in rows]
    if any(not x['item'] or x['item'] in TRACKER_ITEMS for x in rows) or len({x['slot'] for x in rows}) != len(rows):
        raise fl.FeatureError('mod_unknown_part')
    if not isinstance(put, list) or not isinstance(drop, list) or not (put or drop or rows) or len(put) + len(drop) > SWAP_MAX:
        raise fl.FeatureError('bad_request')
    put = [_hexid(w, 'mod_unknown_part') for w in put]
    drop = [_hexid(w, 'mod_unknown_part') for w in drop]
    if any(not w for w in put + drop):
        raise fl.FeatureError('mod_unknown_part')
    if set(put) & (set(TRACKER_WORDS) | set(TRACKER_ITEMS) | set(OMITTED_PARTS)):
        raise fl.FeatureError('mod_tracker')
    return {'put': list(dict.fromkeys(put)), 'drop': list(dict.fromkeys(w for w in drop if w not in put)), 'rows': rows}


def _swap_changes(st, sw):
    """(new words, rows to take out) for a PART SWAP on a car of state st (_car_mods)."""
    words = list(st['words'])
    slot_of = {}
    for slot, ss in st['slots'].items():
        for w in ss['words']:
            slot_of[w] = slot
    import mm_gmods154 as g154                         # MY MODS: 1.54's slot data, so stacked parts stay as on 1.54
    opts = {slot: set(d['options']) for slot, d in g154.slots(st['model']).items()}
    drop = set(sw['drop'])
    put, taken = [], set()
    for w in sw['put']:                                  # a shop part of one of the model's slots: that slot's old word out
        slots = [slot for slot, o in opts.items() if w in o or g154.LOOSE_SLOT.get(w) == slot]
        if any(sl in taken for sl in slots):             # one part per slot: the first put for a slot wins
            continue
        taken |= set(slots)
        put.append(w)
        for slot in slots:
            drop |= {x for x in st['slots'].get(slot, {}).get('words', ()) if x != w}
    sw = {**sw, 'put': put}
    drop -= set(TRACKER_WORDS)
    remove, gone_slots = [], set()
    for w in drop:
        sl = slot_of.get(w)
        if sl and sl in opts and sl not in gone_slots:  # MY MODS: only slots 1.54 knew (1.55's new shop slots keep their rows)
            ss = st['slots'][sl]
            if any(k['list'] != 1 for k in ss['rows']):
                raise fl.FeatureError('mod_slot_locked')
            remove += ss['rows']
            gone_slots.add(sl)
    at = next((i for i, w in enumerate(words) if w in drop), None)
    kept = [w for w in words if w not in drop]
    if at is not None:
        at = sum(1 for w in words[:at] if w not in drop)
    new = [w for w in sw['put'] if w not in kept]
    kept[at if at is not None else len(kept):at if at is not None else len(kept)] = new
    if set(kept) & set(TRACKER_WORDS) - set(st['words']):
        raise fl.FeatureError('verify_failed')
    return kept, remove


def _plan_mods(req, v, state):
    """The parked cars whose mods to change: [{guid, row, state, words, remove, add, changes}]. Each is named by record
    id: stale_item (no car has it), record_shared (two rows have it), read_only (a car whose mods the editor can't
    change: state why); then _check_mods and _mod_changes. A car already as asked is skipped."""
    plan = []
    for e in req['mods']:
        hits = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == e['key']]
        if not hits:
            raise fl.FeatureError('stale_item')
        if len(hits) != 1:
            raise fl.FeatureError('record_shared')
        r = hits[0]
        st = state[r['guid']]
        if 'finish' in e:                               # PAINT FINISH (1.57.0)
            ch = _finish_changes(_finish_state(st, v, r), st, v, e['finish'])
            if ch:
                words, remove, add = ch
                plan.append({'guid': r['guid'], 'row': r, 'state': st, 'words': words, 'remove': remove, 'add': add,
                             'changes': [], 'want': {}, 'swap': set(), 'finish': e['finish']})
            continue
        if st['why'] is not None:
            raise fl.FeatureError('read_only')
        if 'mmswap' in e:                               # MY MODS: PART SWAP (Merge Cars)
            words, remove = _swap_changes(st, e['mmswap'])
            add = []
            name = MODELS.get(st['model'], {}).get('name')
            for x in e['mmswap'].get('rows') or []:        # MY MODS: a performance row (engine, brake discs) put in place
                if not name:
                    raise fl.FeatureError('read_only')
                sh = J('slotid_vmod_%s_base_%s' % (name, x['slot']))
                old = [k for k in v['kids'].get(r['guid'], ()) if k['slot'] == sh]
                if any(k['list'] != 1 or v['kids'].get(k['guid']) for k in old):
                    raise fl.FeatureError('mod_slot_locked')
                if [k['item'] for k in old] == [x['item']]:
                    continue
                remove += [k for k in old if k not in remove]
                add.append((x['item'], sh))
            if words != list(st['words']) or remove or add:
                plan.append({'guid': r['guid'], 'row': r, 'state': st, 'words': words, 'remove': remove, 'add': add,
                             'changes': [], 'want': {}, 'swap': set(), 'mmswap': e['mmswap']})
            continue
        force = bool(e.get('force'))
        want = _check_mods(st['model'], e['set'], force)
        swap = _check_partswap(st['model'], e['swap']) if e.get('swap') else {}
        want.update(swap)
        if force:                                        # FORCE: synthesize a slot state for a forced slot the model
            st = _forced_slots(st, r, v, want)           # has no entry for, so _mod_changes can write to it
        words, remove, add, changes = _mod_changes(st, want)
        if changes:
            plan.append({'guid': r['guid'], 'row': r, 'state': st, 'words': words, 'remove': remove, 'add': add,
                         'changes': changes, 'want': want, 'swap': set(swap), 'force': force})
    return plan


def _forced_slots(st, r, v, want):
    """st (a _car_mods state) adjusted for a forced write (FORCE). Two adjustments, both needed because a forced part is
    one the model's own data does not list, so _car_mods / _slot_words cannot attribute it to a slot:

      * a slot the model has no entry for gets a synthetic state (no options, so no attributed words), with its child
        rows read from under the car at slotid_vmod_<model>_base_<slot> as the game keeps one for a bought part;
      * for ANY forced slot, if the exact word asked is already in the record but is not a word the model attributes to
        the slot, the slot is taken to hold it already. This is what makes a forced write idempotent: the first write
        appends (slot the model lacks) or replaces the model's own word (slot the model has); on re-apply the forced
        word is in the record but unattributed, so without this it would look like stock and be appended a second time.

    Applied only under force, so the normal path is untouched."""
    name = MODELS[st['model']]['name']
    kids = v['kids'].get(r['guid'], ())
    st = dict(st, slots=dict(st['slots']))
    for slot, (new, _it) in want.items():
        ss = st['slots'].get(slot)
        if ss is None:
            sh = J('slotid_vmod_%s_base_%s' % (name, slot))
            rows = [k for k in kids if k['slot'] == sh]
            locked = len(rows) > 1 or any(k['list'] != 1 or v['kids'].get(k['guid']) for k in rows)
            ss = {'word': None, 'words': [], 'rows': rows, 'slot': sh, 'locked': locked}
            st['slots'][slot] = ss
        if new is not None and new not in ss['words'] and new in st['words']:
            st['slots'][slot] = dict(ss, word=new, words=[new])   # already in the record as a forced part: a no-op now
    return st


FINISH_SUFFIX = 'manufacturer_paint_type'         # PAINT FINISH: the row the game keeps for a bought Paint Type
PNS_SUFFIX = 'paynspray_paint'                   # a Pay 'n' Spray respray's row (the finish is refused under it)


def _finish_state(st, v, r):
    """PAINT FINISH: the paint finish of a car of MODS state st (_car_mods) and vehicle row r: {'why': None or the
    reason it can't be changed (the MODS why, paint_layout, paint_pns), 'item': the finish its three type words are
    (None when they aren't one), 'at': the three words' places in the record, 'rows': the paint type rows under the car,
    'slot': their slot id}."""
    out = {'why': st['why'] if st else 'layout', 'item': None, 'at': None, 'rows': [], 'slot': None}
    if out['why'] is not None:
        return out
    name = MODELS.get(st['model'], {}).get('name')
    if st['words'] is None or not name:
        out['why'] = 'layout'
        return out
    words = st['words']
    at = []
    for k in range(3):
        idx = [i for i, w in enumerate(words) if w in gpaint.PART_ITEM and gpaint.FINISHES[gpaint.PART_ITEM[w]]['parts'][k] == w]
        if len(idx) != 1:
            out['why'] = 'paint_layout'
            return out
        at.append(idx[0])
    if len({w for w in words if w in gpaint.PART_ITEM}) != 3:
        out['why'] = 'paint_layout'                # another type word besides the three: not the game's shape
        return out
    kids = v['kids'].get(r['guid'], ())
    out['slot'] = J('slotid_vmod_%s_base_%s' % (name, FINISH_SUFFIX))
    out['rows'] = [k for k in kids if k['slot'] == out['slot']]
    out['at'] = at
    items = {gpaint.PART_ITEM[words[i]] for i in at}
    out['item'] = items.pop() if len(items) == 1 else None
    if any(k['slot'] == J('slotid_vmod_%s_base_%s' % (name, PNS_SUFFIX)) for k in kids):
        out['why'] = 'paint_pns'
    return out


def _finish_changes(fs, st, v, item):
    """(new words, rows to take out, rows to add) for PAINT FINISH `item` on a car of finish state fs (_finish_state):
    its three type words swapped in place, the paint type row as the game keeps it (the finish's item for a finish the
    shop sells, none for one it doesn't). None when the car is as asked already. mod_slot_locked: two rows, or one with
    rows under it."""
    if fs['why'] is not None:
        raise fl.FeatureError(fs['why'] if fs['why'] in ('paint_layout', 'paint_pns') else 'read_only')
    f = gpaint.FINISHES[item]
    if len(fs['rows']) > 1 or any(k['list'] != 1 or v['kids'].get(k['guid']) for k in fs['rows']):
        raise fl.FeatureError('mod_slot_locked')
    want_item = item if f['shop'] else 0
    words = list(st['words'])
    for k, i in enumerate(fs['at']):
        words[i] = f['parts'][k]
    rows_ok = [x['item'] for x in fs['rows']] == ([want_item] if want_item else [])
    if words == list(st['words']) and rows_ok:
        return None
    remove = [] if rows_ok else list(fs['rows'])
    add = [] if rows_ok or not want_item else [(want_item, fs['slot'])]
    if set(words) & set(TRACKER_WORDS) - set(st['words']):
        raise fl.FeatureError('verify_failed')
    return words, remove, add


def _finish_view(fs):
    """read()'s view of a car's paint finish: {'item': hex or None, 'name', 'shift', 'edit', 'why'}."""
    f = gpaint.FINISHES.get(fs['item']) if fs and fs['item'] is not None else None
    return {'item': fl.hexid(fs['item']) if f else None, 'name': f['name'] if f else None,
            'shift': bool(f and f['shift']), 'edit': bool(fs) and fs['why'] is None,
            'why': fs['why'] if fs else 'layout'}


def paint_finishes():
    """The page's paint finishes (PAINT FINISH), in their order: item, the game's name (None for a finish the shop
    doesn't sell), shift (a colour shift: a thin film), shop, film (its thickness), flakes, and seenOn (the game's own
    cars that wear an unnamed one)."""
    return [{'item': fl.hexid(it), 'name': gpaint.FINISHES[it]['name'], 'shift': gpaint.FINISHES[it]['shift'],
             'shop': gpaint.FINISHES[it]['shop'], 'film': gpaint.FINISHES[it]['film'],
             'flakes': gpaint.FINISHES[it]['flakes'], 'seenOn': list(gpaint.SEEN.get(it, ()))} for it in gpaint.OFFER]


def _apply_mods(b, req):
    """Change the mods of each parked car req['mods'] names (MODS in the module notes; EXPERIMENTAL): the rows of the
    changed slots taken out (spliced out as remove takes rows out), the new rows added under the car (fresh GUIDs, as
    the game writes a new row for a new item), and the record's word list set (record_set_words, the CRC worked out
    again, every other byte as it was). The inventory and the Vehicles section are each checked against what they must
    be, and the result is read back: each slot holds what was asked and the car's other rows and words are as they
    were. Returns (new bytes, log)."""
    s = fl.Save(b)
    t = s.text(SEC_INV)
    v = _view(t)
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    plan = _plan_mods(req, v, _car_mods(v, recs))
    if not plan:
        return b, []
    v0 = v
    removed = [k for p in plan for k in p['remove']]
    if removed:
        lay = _remove_layout(v, removed)
        t2 = _remove_inventory(t, v, lay)
        _verify_inventory(t2, v, _expected_after_remove(v, lay))
        s.set_text(SEC_INV, t2)
        t, v = t2, _view(t2)
    new_rows = [(p['guid'], item, slot) for p in plan for item, slot in p['add']]
    if new_rows:
        _item_check(len(v['items']), len(new_rows))
        guids = _Guids(_context(s, v)['guids'], v['own_hi'])
        block = guids.block(len(new_rows))
        rows = [_main_row(g, pg, item, slot) for g, (pg, item, slot) in zip(block, new_rows)]
        t2, new_parents, items, main, veh = _write_inventory(t, v, rows)
        _verify_inventory(t2, v, _expected_inventory(v, main, veh, new_parents, items))
        s.set_text(SEC_INV, t2)
    vt = s.text(SEC_VEH)
    whole = fl.payload(vt, SEC_VEH)
    old = whole[K_RECORDS]
    sets = [{'index': p['state']['index'], 'words': p['words']} for p in plan if p['words'] != p['state']['words']]
    if sets:
        vt2, edited = _write_record_edits(vt, old, [], [], sets=sets)
        whole2 = fl.payload(vt2, SEC_VEH)
        expect = list(old)
        for idx, (raw_bytes, crc) in edited.items():
            expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                            K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
        if whole2[K_RECORDS] != expect or set(edited) != {x['index'] for x in sets} or \
                {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
            raise fl.FeatureError('verify_failed')
        s.set_text(SEC_VEH, vt2)
    out = s.build()
    # Read back and verify. Two kinds of check, and FORCE draws the line between them:
    #  * STRUCTURAL INTEGRITY, always enforced (even forced): the save rebuilds; the car is still there as the same
    #    vehicle row under the same parent (wrong vehicle); its record still parses, _car_mods still reads it (why is
    #    None) and its FULL word list is exactly what we wrote (the record is well formed and its CRC is right -- the CRC
    #    itself was already re-checked where _write_record_edits ran); the child rows under the car are exactly the ones
    #    removed and added, and no tracker item or word slipped in. These do not depend on whether the model "supports" a
    #    part, so force never relaxes them.
    #  * MODEL SUPPORT / per-slot read-back, relaxed under force: that each slot reads back holding exactly the part
    #    asked. A forced part the model's own data does not list cannot be attributed to its slot by _car_mods (and the
    #    game itself may ignore it or drop it on load), so for a FORCED entry a slot that does not read back as asked is
    #    recorded as an accepted risk (log 'forcedNotRead') rather than aborting the whole write. Without force this is a
    #    hard failure, exactly as before.
    s2 = fl.Save(out)
    v2 = _view(s2.text(SEC_INV))
    recs2 = fl.payload(s2.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    after = _car_mods(v2, recs2)
    for p in plan:
        r, st = p['row'], p['state']
        force = p.get('force')
        r2, st2 = v2['by_guid'].get(r['guid']), after.get(r['guid'])
        gone = {k['guid'] for k in p['remove']}
        changed_slots = {x[0] for x in p['changes']}
        if r2 is None or st2 is None or st2['why'] is not None or list(st2['words']) != list(p['words']) or \
                {k: x for k, x in r2['cols'].items() if k != P} != {k: x for k, x in r['cols'].items() if k != P} or \
                r2['parent_guid'] != r['parent_guid']:
            raise fl.FeatureError('verify_failed')
        before_rows = sorted((k['guid'], k['item'], k['slot']) for k in v0['kids'].get(r['guid'], ()) if k['guid'] not in gone)
        after_rows = sorted((k['guid'], k['item'], k['slot']) for k in v2['kids'].get(r['guid'], ()))
        added = [x for x in after_rows if x not in before_rows]
        if sorted((i, sl) for _, i, sl in added) != sorted(p['add']) or [x for x in after_rows if x not in added] != before_rows \
                or any(i in TRACKER_ITEMS for _, i, _ in added):
            raise fl.FeatureError('verify_failed')
        forced_not_read = []
        for slot, (word, item) in p['want'].items():
            ss = st2['slots'].get(slot)
            ok = ss is not None and ss['word'] == word and not (slot in changed_slots and
                     [k['item'] for k in ss['rows']] != ([item] if word is not None and item else []))
            if not ok:
                if not force:
                    raise fl.FeatureError('verify_failed')
                forced_not_read.append(slot)             # the model does not list this part: written, but not read back
        if set(st2['words']) & set(TRACKER_WORDS) - set(st['words']):
            raise fl.FeatureError('verify_failed')
        if 'finish' in p:                               # PAINT FINISH: the three type words read back as the finish
            fs2 = _finish_state(st2, v2, r2)
            if fs2['item'] != p['finish'] or fs2['why'] not in (None,):
                raise fl.FeatureError('verify_failed')
        p['forcedNotRead'] = forced_not_read
    log = []
    for p in plan:
        r = p['row']
        cont = v0['by_guid'][v0['by_guid'][r['parent_guid']]['parent_guid']]
        mh = p['state']['model']
        if 'finish' in p:                                # PAINT FINISH (1.57.0)
            f = gpaint.FINISHES[p['finish']]
            fs0 = _finish_state(p['state'], v0, r)
            was = gpaint.FINISHES.get(fs0['item']) if fs0['item'] is not None else None
            log.append({'what': 'garage', 'step': 'paint', 'model': fl.hexid(mh), 'key': p['state']['key'],
                        'label': 'Paint finish (experimental): %s (%s, spot %d)' % (
                            model_label(mh), property_label(v0['by_guid'][cont['parent_guid']]['item']), SPOT_INDEX[r['slot']] + 1),
                        'from': (was['name'] or 'unnamed finish %s' % fl.hexid(fs0['item'])) if was else 'unknown',
                        'to': f['name'] or '%s %s' % ('colour shift' if f['shift'] else 'unnamed finish', fl.hexid(p['finish'])),
                        'finish': fl.hexid(p['finish']), 'shift': f['shift'],
                        'rows': {'added': len(p['add']), 'removed': len(p['remove'])}, 'experimental': True, 'tested': False})
            continue
        if 'mmswap' in p:                                # MY MODS: PART SWAP (Merge Cars)
            log.append({'what': 'garage', 'step': 'mods', 'model': fl.hexid(mh), 'key': p['state']['key'],
                        'label': 'Parts from other cars (experimental): %s (%s, spot %d)' % (
                            model_label(mh), property_label(v0['by_guid'][cont['parent_guid']]['item']), SPOT_INDEX[r['slot']] + 1),
                        'from': '%d parts out' % len(set(p['state']['words']) - set(p['words'])),
                        'to': '%d parts in' % len(set(p['words']) - set(p['state']['words'])),
                        'rows': {'added': 0, 'removed': len(p['remove'])}, 'experimental': True, 'tested': False})
            continue
        swapped = [sl for sl, _, _ in p['changes'] if sl in p['swap']]
        log.append({'what': 'garage', 'step': 'mods', 'model': fl.hexid(mh), 'key': p['state']['key'],
                    'label': '%s (experimental): %s (%s, spot %d)' % (
                        'Mods and parts from other cars' if swapped else 'Mods', model_label(mh),
                        property_label(v0['by_guid'][cont['parent_guid']]['item']), SPOT_INDEX[r['slot']] + 1),
                    'from': ', '.join('%s %s' % (gmods.LABELS[sl], fl.hexid(o) if o is not None else 'stock') for sl, o, _ in p['changes']),
                    'to': ', '.join('%s %s' % (gmods.LABELS[sl], fl.hexid(n) if n is not None else 'stock') for sl, _, n in p['changes']),
                    'mods': {sl: fl.hexid(n) if n is not None else None for sl, _, n in p['changes']},
                    'rows': {'added': len(p['add']), 'removed': len(p['remove'])}, 'experimental': True, 'tested': False,
                    **({'forced': True, 'forcedNotRead': [gmods.LABELS.get(sl, sl) for sl in p.get('forcedNotRead') or ()]}
                       if p.get('force') else {})})
        if swapped:                                     # PARTS FROM OTHER CARS: each part's grade, as the page showed it
            log[-1]['partSwaps'] = {sl: {'part': fl.hexid(p['want'][sl][0]), 'grade': partswap_grade(mh, p['want'][sl][0])[0]}
                                    for sl in swapped}
    return out, log


def _mods_view(st):
    """read()'s view of a car's mods (_car_mods state): {'words': the record's words less tracker words, 'slots': {slot:
    {'part': hex or None (stock), 'item': the row's item hex or None, 'locked': bool}}}; None when they can't be
    changed."""
    if not st or st['why'] is not None:
        return None
    own = gmods.slots(st['model'])
    out = {'words': [fl.hexid(w) for w in st['words'] if w not in TRACKER_WORDS],
           'slots': {sl: {'part': fl.hexid(ss['word']) if ss['word'] is not None else None,
                          'item': fl.hexid(ss['rows'][0]['item']) if len(ss['rows']) == 1 else None,
                          'locked': ss['locked']} for sl, ss in st['slots'].items()}}
    for sl, ss in st['slots'].items():                  # PARTS FROM OTHER CARS: a part of another model there
        if ss['word'] is not None and ss['word'] not in own[sl]['options'] and ss['word'] in _swap_slot_of():
            out['slots'][sl]['other'] = fl.hexid(_swap_index()[1].get(ss['word'], st['model']))   # the first model with it
    return out


def _mod_catalogue(mh):
    """read()'s mod slots of a model (MODS): [{slot, hash, label, stock, options, nullable, new, model3d}] in the
    editor's order, parts as 8 hex digits. new: a 1.55.0 slot (MODS 1.55.0, not tested on a PS5); model3d: False for a
    slot with no 3D part of its own (a finish, a size, an engine stage)."""
    return [{'slot': sl, 'hash': fl.hexid(J(sl)), 'label': gmods.LABELS[sl], 'stock': [fl.hexid(w) for w in d['stock']],
             'options': [fl.hexid(w) for w in d['options']], 'nullable': d['nullable'], 'new': sl in gmods.NEW,
             'model3d': sl not in gmods.NOT_3D}
            for sl, d in gmods.slots(mh).items()]


def mod_catalogue(models):
    """The mod editor's catalogue (MODS; EXPERIMENTAL) for some models (hashes or hex): {experimental, tested, note,
    slots: [{slot, hash, label, new}] (every editor slot, in order), models: {model hex: _mod_catalogue}, names: {part
    hex: the game's name of it} and groups: {rim hex: its wheel type} for the options of those models (display only)};
    a model without mod slots or not known is left out."""
    out, names, groups, plates = {}, {}, {}, {}
    for x in models:
        try:
            mh = _hexid(x, 'bad_request')
        except fl.FeatureError:
            continue
        if gmods.slots(mh):
            out[fl.hexid(mh)] = _mod_catalogue(mh)
            for sl, d in gmods.slots(mh).items():
                for w in d['options']:
                    if w in gmods.NAME:
                        names[fl.hexid(w)] = gmods.NAME[w]
                    if w in gmods.GROUP:
                        groups[fl.hexid(w)] = gmods.GROUP[w]
                    if sl == 'plate_front_rear' and w in gpd.WORD:
                        plates[fl.hexid(w)] = plate_design(w)
                        names.setdefault(fl.hexid(w), plates[fl.hexid(w)]['name'])
    return {'experimental': True, 'tested': False, 'note': MODS_NOTE, 'newNote': MODS_NEW_NOTE,
            'slots': [{'slot': sl, 'hash': fl.hexid(J(sl)), 'label': lab, 'new': sl in gmods.NEW}
                      for sl, lab in gmods.SLOTS],
            'models': out, 'names': names, 'groups': groups, 'plates': plates,
            'plateGroups': [{'key': k, 'label': lab} for k, lab in gpd.GROUPS]}


def plate_design(w):
    """A plate design word's page entry (PLATES 1.57.0 in MODS): {design (the plate definition, its picture's name),
    group, name, kind ('car' or 'bike'), shop (the game's mod shop sells it, so it is written with its shop item),
    seen (a save was seen holding this word), img (the picture under ui/)}; None for a word that is no design."""
    if w not in gpd.WORD:
        return None
    dh, kind = gpd.WORD[w]
    d = gpd.BY_DESIGN[dh]
    return {'design': dh, 'group': d[1], 'name': gmods.NAME.get(w) or d[2], 'kind': kind, 'shop': d[5],
            'seen': w in gpd.SEEN, 'img': 'art/plates/%s.webp' % dh}


def _build_words(d):
    """The part words of a build: a garagestock entry (or a police look), a standout or configuration look (parts as a
    tuple of ints), or a donor record."""
    if d.get('kind') == 'stock':
        if d.get('parts') is not None:
            return [w & M32 for w in d['parts']]
        b = bytes.fromhex(d['parts_hex'])
        return list(struct.unpack('<%dI' % (len(b) // 4), b))
    return list(record_words(bytes.fromhex(d['hex'])) or ())


def _mods_for_build(mh, d, pairs):
    """A build (a garagestock entry, a police look or a donor record) with the mods of an add set (MODS): the slot's
    word swapped, added or taken out as for a parked car, and the rows (item, slot id, False) the game keeps for the
    bought parts. (d itself, []) without mods. mod_slot_locked: the build holds a slot twice."""
    if not pairs:
        return d, []
    want = _check_mods(mh, pairs)
    name = MODELS[mh]['name']
    words = _build_words(d)
    st = {'words': words, 'slots': {}}
    for slot, ws in _slot_words(mh, words).items():
        st['slots'][slot] = {'word': ws[0] if len(ws) == 1 else None, 'words': ws, 'rows': [],
                             'slot': J('slotid_vmod_%s_base_%s' % (name, slot)), 'locked': len(ws) > 1}
    new, _remove, add, _changes = _mod_changes(st, want)
    if set(new) & set(TRACKER_WORDS):
        raise fl.FeatureError('verify_failed')          # TRACKERS: never written
    if d.get('kind') == 'stock':
        d2 = dict(d, parts_hex=struct.pack('<%dI' % len(new), *new).hex(), words=len(new),
                  bytes=d['bytes'] + 4 * (len(new) - len(words)))
    else:
        raw, crc = record_set_words(bytes.fromhex(d['hex']), new)
        d2 = dict(d, hex=raw.hex(), crc=crc, words=len(new), bytes=len(raw))
    return d2, [(item, slot, False) for item, slot in add]


# ---------------------------------------------------------------- parts from other cars (PARTS FROM OTHER CARS; EXPERIMENTAL)
PARTSWAP_NOTE = ('Experimental, not tested on a PS5: fits a part of another model on a parked car, written the way the '
                 'game writes a mod. Whether the game shows or keeps a part of another model is not known. Keep a backup '
                 'of your save.')
PARTSWAP_NEVER = frozenset(TRACKER_WORDS) | frozenset(TRACKER_ITEMS) | frozenset(CALLED_TRACKER_WORDS) | OMITTED_PARTS


@functools.lru_cache(maxsize=1)
def _swap_index():
    """({part word: slot}, {part word: the first model with it among its options}) over every model's own parts in
    gps.SLOTS (a word is in one of those slots only: tools/gen_garagepartswap.py checks it): not the shop's shared
    parts (gmods.LOOSE, read as their slot's already) nor a tracker word."""
    slot_of, donor = {}, {}
    for mh in sorted(gmods.MODS):
        for slot, d in gmods.slots(mh).items():
            if slot in gps.SLOTS:
                for w in d['options']:
                    if w not in PARTSWAP_NEVER and w not in gmods.LOOSE_SLOT:
                        slot_of[w] = slot
                        donor.setdefault(w, mh)
    return slot_of, donor


def _swap_slot_of():
    return _swap_index()[0]


def partswap_grade(mh, part):
    """(grade, why) of fitting part (a word) on model mh (PARTS FROM OTHER CARS): ('own', None) for one of the model's
    own options of the slot (a MODS edit); ('fits', None): the model has the slot and every bone the part is mounted
    on; ('mayNotShow', 'mount_unknown' | 'mount_missing'): the model has the slot, the mount isn't known or isn't among
    its known bones; ('unsupported', 'no_slot' | 'not_a_part')."""
    slot = _swap_slot_of().get(part)
    if slot is None:
        return 'unsupported', 'not_a_part'
    sl = gmods.slots(mh).get(slot)
    if sl is None:
        return 'unsupported', 'no_slot'
    if part in sl['options']:
        return 'own', None
    mount, known = gps.MOUNT.get(part), gps.known(mh)
    if not mount or not known:
        return 'mayNotShow', 'mount_unknown'
    return ('fits', None) if mount <= known else ('mayNotShow', 'mount_missing')


def _check_partswap(mh, pairs):
    """Refuse a PARTS FROM OTHER CARS set ([(slot, part)], _mod_set) that model mh can't take: mod_tracker (a tracker
    word or item, the marker), mod_wrong_slot (a slot parts from other cars don't go in, or a part of another slot),
    mod_unknown_part (not a part of that slot of any model), partswap_unsupported (the model has no such slot).
    Returns {slot: (word, item or 0)} as _check_mods does: the item for one of the model's own options (MODS), else 0
    (the word alone: the item of another model's own part names that model's slot only)."""
    sl, slot_of = gmods.slots(mh), _swap_slot_of()
    out = {}
    for slot, part in pairs:
        if part in PARTSWAP_NEVER:
            raise fl.FeatureError('mod_tracker')
        if slot not in gps.SLOTS:
            raise fl.FeatureError('mod_wrong_slot')
        if slot_of.get(part) != slot:
            raise fl.FeatureError('mod_wrong_slot' if part in slot_of or gmods.LOOSE_SLOT.get(part, slot) != slot
                                  else 'mod_unknown_part')
        grade, _why = partswap_grade(mh, part)
        if grade == 'unsupported':
            raise fl.FeatureError('partswap_unsupported')
        item = gmods.ITEM.get(part, 0) if grade == 'own' else 0
        if item in TRACKER_ITEMS:
            raise fl.FeatureError('mod_tracker')
        assert slot in sl and part not in TRACKER_WORDS
        out[slot] = (part, item)
    return out


@functools.lru_cache(maxsize=64)
def _partswap_donors(mh):
    """((donor, parts, fits), ...): each other model with own parts for model mh's slots of gps.SLOTS."""
    sl = gmods.slots(mh)
    out = []
    for d in sorted(gmods.MODS):
        if d == mh:
            continue
        n = fits = 0
        for s, x in gmods.slots(d).items():
            if s in sl and s in gps.SLOTS:
                for w in x['options']:
                    if w not in sl[s]['options'] and w in _swap_slot_of():
                        n += 1
                        fits += partswap_grade(mh, w)[0] == 'fits'
        if n:
            out.append((d, n, fits))
    return tuple(out)


def partswap_catalogue(model, donor=None):
    """The Mod shop's parts from other cars for a model (hash or hex; PARTS FROM OTHER CARS, EXPERIMENTAL): {experimental,
    tested, note, model, slots: [{slot, label}] (the model's slots parts from other cars go in), donors: [{model, label,
    parts, fits}] (each other model with parts for those slots: how many, how many fit), and with donor: parts: [{slot,
    part, name, grade, why}] (the donor's own parts of SLOTS, each graded; not the shop's shared parts, which MODS
    offers where the model takes them), unsupported: how many of them are in slots the model lacks}. bad_request for a
    model without such slots."""
    mh = _hexid(model, 'bad_request')
    sl = {s: d for s, d in gmods.slots(mh).items() if s in gps.SLOTS} if mh else {}
    if not sl:
        raise fl.FeatureError('bad_request')
    dh = _hexid(donor, 'bad_request') if donor is not None else None
    out = {'experimental': True, 'tested': False, 'note': PARTSWAP_NOTE, 'model': fl.hexid(mh),
           'slots': [{'slot': s, 'label': gmods.LABELS[s]} for s in sl],
           'donors': [dict(model=fl.hexid(d), label=model_label(d), parts=n, fits=f) for d, n, f in _partswap_donors(mh)]}
    if dh is not None:
        if dh == mh or dh not in gmods.MODS:
            raise fl.FeatureError('bad_request')
        parts, unsupported = [], 0
        for s, x in gmods.slots(dh).items():
            if s not in gps.SLOTS:
                continue
            for w in x['options']:
                if w not in _swap_slot_of():
                    continue                            # the shop's shared parts: MODS', where the model takes them
                grade, why = partswap_grade(mh, w)
                if grade == 'own':
                    continue
                if grade == 'unsupported':
                    unsupported += 1
                parts.append({'slot': s, 'part': fl.hexid(w), 'name': gmods.NAME.get(w), 'grade': grade, 'why': why})
        out.update(donor=fl.hexid(dh), parts=parts, unsupported=unsupported)
    return out


def _owner_val(raw):
    """A character registration for "owner" (OWNERS in the module notes): 'jason', 'lucia', or None/'' for shared (0)."""
    if raw is None or raw == '':
        return 0
    if isinstance(raw, str) and raw.lower() in OWNER_MAP:
        return OWNER_MAP[raw.lower()]
    raise fl.FeatureError('bad_request')


def _plan_owners(req, v):
    """The cars whose V_OWNER (character registration: Jason, Lucia, or Shared 0) to update: [(row, old, new)]."""
    if not req['owners']:
        return []
    plan = []
    for e in req['owners']:
        if e['kind'] == 'guid':
            r = v['by_guid'].get(e['val'])
            if r is None or r['list'] != 2:
                raise fl.FeatureError('stale_item')
        else:
            hits = [x for x in v['vehicles'] if x['cols'][V_KEY] & M32 == e['val']]
            if not hits:
                raise fl.FeatureError('stale_item')
            if len(hits) != 1:
                raise fl.FeatureError('record_shared')
            r = hits[0]
        # OWNERS: only a car parked in a garage spot (not a character's personal car in storage, not an impounded one),
        # and only from a value the game writes there (0, Jason, Lucia), never over another one (some rows hold -1)
        if not r['cols'][V_PROP] or (r['cols'][V_PARK] & M32) not in SPOT_INDEX or r['cols'][V_IMPOUND] \
                or (r['cols'][V_OWNER] & M32) not in OWNER_LABEL:
            raise fl.FeatureError('read_only')
        old = r['cols'][V_OWNER]
        new = _s32(e['owner'])
        if old != new:
            plan.append((r, old, new))
    return plan


def _write_owners(t, v, plan):
    """Update V_OWNER in place for each planned vehicle row, verifying every other row and column is unchanged."""
    k = b'"%s":' % K_VEH.encode()
    for r, old, new in plan:
        vs = t.index(k, money._main(t, 0)) + len(k)
        cols = {kk: a for kk, a, _z in fl.members(t, vs)}
        if tuple(cols) != VEH_COLUMNS:
            raise fl.FeatureError('garage_layout')
        t = fl.typed_set(t, cols[V_OWNER], r['pos'], _tok(old), _tok(new))
    v2 = _view(t)
    want = {r['guid']: new for r, _old, new in plan}
    if len(v2['rows']) != len(v['rows']):
        raise fl.FeatureError('verify_failed')
    for a, b in zip(v['rows'], v2['rows']):
        if a['list'] != b['list'] or a['guid'] != b['guid'] or a['parent_guid'] != b['parent_guid'] or a['item'] != b['item'] \
                or a['slot'] != b['slot']:
            raise fl.FeatureError('verify_failed')
        if a['list'] == 2:
            exp = dict(a['cols'], **({V_OWNER: want[a['guid']]} if a['guid'] in want else {}))
            if b['cols'] != exp:
                raise fl.FeatureError('verify_failed')
        elif (a['qty'], a['eq']) != (b['qty'], b['eq']):
            raise fl.FeatureError('verify_failed')
    if v2['items'] != v['items'] or v2['parents'] != v['parents']:
        raise fl.FeatureError('verify_failed')
    return t, v2


MOVE_OUT_BITS = 0x400 | 0x800 | 0x1000                  # a car out of its garage or at a shop (RED TAG: transient bits)


def _move_why(v, r, main_garage, recs, rec_by_id):
    """Why a vehicle row can't be moved to another garage spot (MOVING CARS in the module notes), or None: not_parked
    (not standing in a garage spot: an edition car, a phone-list, personal or impounded car), story_parking (a story
    car in a safehouse's parking), car_out (out of its garage or at a shop: the transient bits), called_car (an
    aircraft or military vehicle, or a car whose record is another model: the ScooterBrothers slot), one_spot (its
    garage has no other spot, and a car moves within its own garage only)."""
    where, spot = _locate_vehicle(v, r, main_garage)
    if where != 'garage' or spot is None or r['cols'][V_IMPOUND]:
        return 'not_parked'
    if spot[1]:
        return 'story_parking'
    if r['cols'][V_BITS] & MOVE_OUT_BITS:
        return 'car_out'
    mh, modded, _slot = _display_model(r, recs, rec_by_id)
    if modded or mh in CALLABLE or mh in AIRCRAFT:   # a widened call (CALLABLE_EXP) is modded already: the record names another model
        return 'called_car'
    par = v['by_guid'].get(r['parent_guid'])
    if GARAGES.get(par['item'] if par else None, 0) < 2:
        return 'one_spot'                               # a car moves within its own garage only (MOVING CARS)
    return None


# GitHub #186 (PMTEA42, 1.55.0): the page said only "no free spot in a standard garage", and the free spot the player saw
# was Port Gellhorn Station Garage, the Vintage Vice City Pack's edition garage. A standout's bad_spot now names the
# garage and why it can't take one, as the refusal's detail (the page says the same for each garage with room)
STANDOUT_SPOT_WHY = {'edition': "it's an edition garage", 'safehouse': "it's a story safehouse",
                     'unavailable': "it's a garage the game never sells", 'story': "it's a story property"}


def _standout_spot_why(pid, ambient=False, given=False):
    """bad_spot's detail for a standout (STANDOUT VEHICLES): the garage's name and why that spot can't take one."""
    p = PROPERTIES.get(pid)
    name = property_label(pid)
    if p and p['kind'] == 'edition':
        name = name.split(' (', 1)[0]                   # "Crosstown Garage (GTA+: ...)": the name the page shows
    why = ("it's a spot in the parking outside, not inside the garage" if ambient
           else "it's given in this edit, and a standout goes only in a garage the save already owns" if given
           else STANDOUT_SPOT_WHY.get(p['kind'] if p else None, "it isn't a standard garage"))
    return "%s can't take a standout: %s. A standout goes only in an indoor spot of a standard garage you own." % (name, why)


def _move_spot_ok(r, g):
    """A standout look goes in an indoor spot of a standard garage only, as an add of one does (STANDOUT VEHICLES)."""
    return (r['cols'][V_PRESET] & M32) not in standout.BY_PRESET or (g['kind'] == 'garage' and not g['ambient'])


def _plan_moves(req, v, recs):
    """MOVING CARS: [(row, old spot, new spot, new garage)] for each parked car whose spot the moves change, in the
    vehicle list's order. Each move puts one car (by record id or row GUID) into another spot of its own garage; a
    car standing there goes to the moved car's spot (a swap). A car already in its spot is skipped, so the same moves
    again change nothing."""
    if not req['moves']:
        return []
    main_garage = {(g['pid'], g['ambient']) for g in _garages(v)}
    rec_by_id = {}
    for i, rec in enumerate(recs):
        if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
            rec_by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
    garages = {(g['pid'], g['ambient']): g for g in _garages(v)}
    at, where = {}, {}                                  # spot -> row, row GUID -> spot (as the moves leave them)
    held = set()                                        # spots an edition car holds (_taken): never a move's
    for r in v['vehicles']:
        loc, spot = _locate_vehicle(v, r, main_garage)
        if loc == 'garage' and spot is not None:
            at.setdefault(spot, r)
            where[r['guid']] = spot
        elif loc == 'exclusive' and spot is not None:
            held |= {(spot[0], False, spot[2]), (spot[0], True, spot[2])}
    orig = dict(where)
    for mv in req['moves']:
        if mv['kind'] == 'guid':
            r = v['by_guid'].get(mv['val'])
            if r is None or r['list'] != 2:
                raise fl.FeatureError('stale_item')
        else:
            hits = [x for x in v['vehicles'] if x['cols'][V_KEY] & M32 == mv['val']]
            if not hits:
                raise fl.FeatureError('stale_item')
            if len(hits) != 1:
                raise fl.FeatureError('record_shared')
            r = hits[0]
        if where.get(r['guid']) == mv['to']:
            continue                                    # there already: nothing to do
        if _move_why(v, r, main_garage, recs, rec_by_id) is not None:
            raise fl.FeatureError('read_only')
        pid, ambient, k = mv['to']
        if pid not in PROPERTIES or PROPERTIES[pid]['kind'] == 'impound' or ambient:
            raise fl.FeatureError('bad_spot')           # never an impound lot, nor a safehouse's parking (story cars)
        if pid not in v['owned']:
            raise fl.FeatureError('not_owned')
        if not v['owned'][pid]['shape_ok']:
            raise fl.FeatureError('garage_layout')
        g = garages.get((pid, ambient))
        if g is None or not 0 <= k < g['capacity']:
            raise fl.FeatureError('bad_spot')
        to, cur = (pid, ambient, k), where[r['guid']]
        if to[:2] != cur[:2]:
            raise fl.FeatureError('other_garage')       # within its own garage only: a PS5 lost a car swapped across
        if to in held:
            raise fl.FeatureError('spot_taken')         # an edition car's spot
        other = at.get(to)
        if not _move_spot_ok(r, g):
            raise fl.FeatureError('bad_spot', _standout_spot_why(pid, ambient=ambient))
        if other is not None:                           # a swap: the car there takes the moved car's spot
            if _move_why(v, other, main_garage, recs, rec_by_id) is not None:
                raise fl.FeatureError('spot_taken')
            if not _move_spot_ok(other, garages[(cur[0], cur[1])]):
                raise fl.FeatureError('bad_spot')
            at[cur], where[other['guid']] = other, cur
        else:
            del at[cur]
        at[to], where[r['guid']] = r, to
    return [(r, orig[r['guid']], where[r['guid']], garages[where[r['guid']][:2]]) for r in v['vehicles']
            if r['guid'] in where and where[r['guid']] != orig[r['guid']]]


def _write_moves(t, v, plan):
    """MOVING CARS: each moved car's vehicle row under its new garage_0N (Parent), at its new spot (SlotIds and
    ParkingSpots) and property (Properties), as the game writes a parked car; ParentGuids without a garage left empty
    and with a garage that gets its first car (appended, as an add does), and every list's parent indices re-numbered
    to match. The car keeps its row, GUID, serial, record and the rows under it. Every other value stays the exact
    bytes the game wrote; the result is checked against an expected inventory built from the parsed values."""
    new_pg = {r['guid']: g['row']['guid'] for r, _old, _new, g in plan}
    pg = lambda r: new_pg.get(r['guid'], r['parent_guid'])
    used = {pg(r) for r in v['rows']}
    new_parents = [x for x in v['parents'] if x in used]
    for r, _old, _new, _g in plan:
        if new_pg[r['guid']] not in new_parents:
            new_parents.append(new_pg[r['guid']])
    index = {x: i for i, x in enumerate(new_parents)}
    moved = {r['pos']: (SPOT[new[2]] & M32, _s32(SPOT[new[2]]), _s32(new[0])) for r, _old, new, _g in plan}
    vcols = {S: 0, V_PARK: 1, V_PROP: 2}
    # the expected inventory, from the parsed values
    exp = copy.deepcopy(v['inv'])
    rows_of = {li: [r for r in v['rows'] if r['list'] == li] for li in range(1, len(LISTS) + 1)}
    p_changed = {li: any(index[pg(r)] != r['parent'] for r in rows) for li, rows in rows_of.items()}
    for li, L in enumerate(LISTS, 1):
        if p_changed[li]:
            _col_set(exp[L], P, [index[pg(r)] for r in rows_of[li]])
    for key, n in vcols.items():
        cur = exp[K_VEH][key]
        vals = list(cur if isinstance(cur, list) else cur['$data'])
        for pos, new in moved.items():
            vals[pos] = new[n]
        _col_set(exp[K_VEH], key, vals)
    _col_set(exp, money.K_PARENTS, new_parents)
    # the text, in place
    a_invs, _ = fl.walk(t, fl.CODE, fl.key(SEC_INV), K_INVS)
    inv0 = fl.elements(t, a_invs)[0][0]
    mem = {k: (vs, ve) for k, vs, ve in fl.members(t, inv0)}
    edits = []
    for li, L in enumerate(LISTS, 1):
        for key, cvs, cve in fl.members(t, mem[L][0]):
            if key == P and p_changed[li]:
                (s0, s1), toks, _bare = _col_span(t, cvs, cve)
                edits.append((s0, s1, b','.join(b'%d' % index[pg(r)] for r in rows_of[li])))
            elif li == 2 and key in vcols:
                (s0, s1), toks, _bare = _col_span(t, cvs, cve)
                for pos, new in moved.items():
                    toks[pos] = _tok(new[vcols[key]])
                edits.append((s0, s1, b','.join(toks)))
    (ps0, ps1), ptoks, _b = _col_span(t, *mem[money.K_PARENTS])
    kept = [tok for x, tok in zip(v['parents'], ptoks) if x in used]       # the game's own tokens, in its order
    edits.append((ps0, ps1, b','.join(kept + [b'%d' % x for x in new_parents[len(kept):]])))
    for s0, s1, new in sorted(edits, key=lambda e: -e[0]):
        t = t[:s0] + new + t[s1:]
    _verify_inventory(t, v, exp)
    # read back: each moved car stands in its new spot, and no spot holds a second car it didn't hold before
    v2 = _view(t)
    mg2 = {(g['pid'], g['ambient']) for g in _garages(v2)}
    want = {r['guid']: new for r, _old, new, _g in plan}
    for r in v2['vehicles']:
        if r['guid'] in want and _locate_vehicle(v2, r, mg2) != ('garage', want[r['guid']]):
            raise fl.FeatureError('verify_failed')
    before, after = _spot_counts(v), _spot_counts(v2)
    if any(n > 1 and n > before.get(spot, 0) for spot, n in after.items()):
        raise fl.FeatureError('verify_failed')
    return t, v2


def _spot_counts(v):
    """{spot: how many cars stand in it}: a garage car in its own spot, an edition car in its property's spot in
    both lists (as _taken counts them)."""
    mg = {(g['pid'], g['ambient']) for g in _garages(v)}
    n = Counter()
    for r in v['vehicles']:
        loc, spot = _locate_vehicle(v, r, mg)
        if spot is not None and loc == 'garage':
            n[spot] += 1
        elif spot is not None and loc == 'exclusive':
            n[(spot[0], False, spot[2])] += 1
            n[(spot[0], True, spot[2])] += 1
    return n


SIREN_KEYS = ('bar', 'livery', 'lights', 'sound')


def _siren_spec(raw):
    """A LIGHTS AND SIREN choice (module notes), any of: 'bar': one of gp.ROOF_BARS as 8 hex digits, or None for no bar;
    'livery': a police livery part (gpk.ALL_LIVERIES; the model's own is checked when written); 'lights': a light set
    part (gpk.ALL_LIGHTS); 'sound': True (the model's siren sound part, when the record has none). At least one."""
    if not isinstance(raw, dict) or not raw or set(raw) - set(SIREN_KEYS):
        raise fl.FeatureError('bad_request')
    out = {}
    if 'bar' in raw:
        b = raw['bar']
        if b is None or b == '':
            out['bar'] = None
        else:
            bh = _hexid(b, 'bad_request')
            if bh not in gp.ROOF_BAR_BY_HASH:
                raise fl.FeatureError('bad_request')
            out['bar'] = bh
    for k, allowed in (('livery', gpk.ALL_LIVERIES), ('lights', gpk.ALL_LIGHTS)):
        if k in raw:
            h = _hexid(raw[k], 'bad_request')
            if h not in allowed:
                raise fl.FeatureError('bad_request')
            out[k] = h
    if 'sound' in raw:
        if raw['sound'] is not True:
            raise fl.FeatureError('bad_request')
        out['sound'] = True
    return out


def _police_kit(mh):
    """The game's police liveries, light sets and siren sound part of a model (gpk.MODELS), or an empty kit."""
    return gpk.MODELS.get(mh) or {'sound': (), 'liveries': (), 'lights': ()}


def _livery_words(mh):
    """Every word that fills a model's livery slot: its police liveries and the mod editor's livery options."""
    out = {w for w, _ in _police_kit(mh)['liveries']}
    e = (gmods.MODS.get(mh) or {}).get('livery')
    if e:
        out |= set(gmods.words(e[0])) | set(gmods.words(e[1]))
    return out | set(gmods.words(gmods.LOOSE.get('livery', '')))


def _siren_ok(mh, words):
    """True when a record may have its roof light bar changed (LIGHTS AND SIREN): a model with a police spec whose
    record is already a patrol car's (both POLICE_MARKERS, or a roof light bar part). Never a civilian build."""
    w = set(words or ())
    kit = _police_kit(mh)
    return mh in gp.POLICE_MODEL_HASHES and (set(gp.POLICE_MARKERS) <= w or bool(w & set(gp.ROOF_BAR_BY_HASH))
                                              or bool(w & {x[0] for x in kit['lights']})
                                              or bool(w & {x for x, _ in kit['liveries']}))


def _slot_swap(words, slot_words, new_word):
    """words with every word of slot_words taken out and new_word (None: none) in the first one's place, else at the end."""
    new = list(words)
    idx = next((i for i, w in enumerate(new) if w in slot_words), None)
    new = [w for w in new if w not in slot_words]
    if new_word is not None:
        new.insert(idx if idx is not None and idx <= len(new) else len(new), new_word)
    return new


def _siren_words(words, spec, mh):
    """A record's part words with LIGHTS AND SIREN applied, each in the old part's place, else at the end, every other
    word kept in its order; never a tracker word more (TRACKERS): spec['bar'] the roof light bar (None: no bar);
    spec['livery'] the livery (one of the model's police liveries, gpk); spec['lights'] the light set (one of the
    model's); spec['sound'] the model's siren sound part when the record holds none (police_kit_none if it has none)."""
    kit = _police_kit(mh)
    new = list(words)
    if 'bar' in spec:
        new = _slot_swap(new, gp.ROOF_BAR_BY_HASH, spec['bar'])
    if 'livery' in spec:
        if spec['livery'] not in {w for w, _ in kit['liveries']}:
            raise fl.FeatureError('police_kit_none')
        new = _slot_swap(new, _livery_words(mh) | {spec['livery']}, spec['livery'])
    if 'lights' in spec:
        if spec['lights'] not in {x[0] for x in kit['lights']}:
            raise fl.FeatureError('police_kit_none')
        new = _slot_swap(new, gpk.ALL_LIGHTS, spec['lights'])
    if spec.get('sound') and not set(new) & gpk.SIREN_SOUNDS:
        if not kit['sound']:
            raise fl.FeatureError('police_kit_none')
        new.append(kit['sound'][0])
    if set(new) & set(TRACKER_WORDS) - set(words):
        raise fl.FeatureError('verify_failed')
    return new


def _dept_names(keys):
    return ', '.join(gpk.DEPARTMENTS[k] for k in keys) or 'a police configuration'


def _siren_what(spec, mh):
    """The log's words for a LIGHTS AND SIREN change: what was set, by the game's names."""
    kit = _police_kit(mh)
    out = []
    if 'bar' in spec:
        out.append('roof light bar %s' % (gp.ROOF_BAR_BY_HASH[spec['bar']] if spec['bar'] is not None else 'none'))
    if 'livery' in spec:
        out.append('livery %s' % _dept_names(dict(kit['liveries']).get(spec['livery'], ())))
    if 'lights' in spec:
        x = next((x for x in kit['lights'] if x[0] == spec['lights']), None)
        out.append('light pattern set %s (%s)' % (fl.hexid(spec['lights']), _dept_names(x[3]) if x else '?'))
    if spec.get('sound'):
        out.append('siren sound part')
    return 'Lights and siren: ' + '; '.join(out)


def _siren_for_build(d, spec, mh):
    """An added car's build (a police look or variant) with its roof light bar changed (LIGHTS AND SIREN)."""
    if not spec:
        return d
    words = _build_words(d)
    if not _siren_ok(mh, words):
        raise fl.FeatureError('bad_request')
    new = _siren_words(words, spec, mh)
    if new == words:
        return d
    if set(new) & set(TRACKER_WORDS):
        raise fl.FeatureError('verify_failed')
    if d.get('kind') == 'stock':
        return dict(d, parts_hex=struct.pack('<%dI' % len(new), *new).hex(), words=len(new),
                    bytes=d['bytes'] + 4 * (len(new) - len(words)))
    raw, crc = record_set_words(bytes.fromhex(d['hex']), new)
    return dict(d, hex=raw.hex(), crc=crc, words=len(new), bytes=len(raw))


def _car_sirens(v, recs, cars=None):
    """{vehicle row GUID: state} for changing the roof light bar of a parked police car (LIGHTS AND SIREN;
    EXPERIMENTAL): why is None when it can be changed ('not_police' for any other car)."""
    cars = _plates(v, recs) if cars is None else cars
    by_item = {m['item']: m for m in MODELS.values()}
    out = {}
    for r in v['vehicles']:
        car = cars.get(r['guid']) or {'key': None, 'index': None, 'why': 'layout'}
        m = by_item.get(r['item'])
        why = None if car['why'] in (None, 'no_plate') else car['why']
        st = {'key': car['key'], 'index': car['index'], 'model': m['hash'] if m else None, 'why': why, 'words': None,
              'bar': None, 'livery': None, 'lights': None, 'sound': None}
        out[r['guid']] = st
        if why is not None:
            continue
        raw = _record_raw(recs[car['index']])
        words = record_words(raw) if raw is not None else None
        if words is None:
            st['why'] = 'layout'
            continue
        st['words'] = list(words)
        if not _siren_ok(st['model'], words) or (r['cols'][V_PARK] & M32) not in SPOT_INDEX or not r['cols'][V_PROP]:
            st['why'] = 'not_police'
            continue
        st['bar'] = next((w for w in words if w in gp.ROOF_BAR_BY_HASH), None)
        st['livery'] = next((w for w in words if w in _livery_words(st['model'])), None)
        st['lights'] = next((w for w in words if w in gpk.ALL_LIGHTS), None)
        st['sound'] = next((w for w in words if w in gpk.SIREN_SOUNDS), None)
    return out


def _siren_view(st):
    """read()'s view of a parked police car's roof light bar, or None when it can't be changed."""
    if not st or st['why'] is not None:
        return None
    bar = st['bar']
    hx = lambda w: fl.hexid(w) if w is not None else None
    return {'bar': hx(bar), 'barName': gp.ROOF_BAR_BY_HASH[bar] if bar is not None else None,
            'livery': hx(st.get('livery')), 'lights': hx(st.get('lights')), 'sound': hx(st.get('sound'))}


def _apply_sirens(b, req):
    """Change the roof light bar of parked police cars in place (LIGHTS AND SIREN; EXPERIMENTAL), checked as MODS is:
    only the records named change, and each reads back with the words planned."""
    s = fl.Save(b)
    v = _view(s.text(SEC_INV))
    vt = s.text(SEC_VEH)
    try:
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        if not isinstance(old, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    state = _car_sirens(v, old)
    plan = []
    for e in req['sirens']:
        hits = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == e['key']]
        if not hits:
            raise fl.FeatureError('stale_item')
        if len(hits) != 1:
            raise fl.FeatureError('record_shared')
        r = hits[0]
        st = state[r['guid']]
        if st['why'] is not None:
            raise fl.FeatureError('read_only')
        new_words = _siren_words(st['words'], e['spec'], st['model'])
        if new_words != st['words']:
            plan.append({'guid': r['guid'], 'row': r, 'state': st, 'words': new_words, 'spec': e['spec']})
    if not plan:
        return b, []
    sets = [{'index': p['state']['index'], 'words': p['words']} for p in plan]
    vt2, edited = _write_record_edits(vt, old, [], [], sets=sets)
    whole2 = fl.payload(vt2, SEC_VEH)
    expect = list(old)
    for idx, (raw_bytes, crc) in edited.items():
        expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                        K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
    if whole2[K_RECORDS] != expect or set(edited) != {x['index'] for x in sets} or \
            {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC_VEH, vt2)
    out = s.build()
    s2 = fl.Save(out)
    v2 = _view(s2.text(SEC_INV))
    recs2 = fl.payload(s2.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    after = _car_sirens(v2, recs2)
    for p in plan:
        st2 = after.get(p['guid'])
        if st2 is None or st2['words'] is None or list(st2['words']) != list(p['words']):
            raise fl.FeatureError('verify_failed')
    log = []
    for p in plan:
        r, st = p['row'], p['state']
        cont = v['by_guid'][v['by_guid'][r['parent_guid']]['parent_guid']]
        mh = st['model']
        old_bar = gp.ROOF_BAR_BY_HASH[st['bar']] if st['bar'] in gp.ROOF_BAR_BY_HASH else 'none'
        new_bar_h = next((w for w in p['words'] if w in gp.ROOF_BAR_BY_HASH), None)
        new_bar = gp.ROOF_BAR_BY_HASH[new_bar_h] if new_bar_h in gp.ROOF_BAR_BY_HASH else 'none'
        log.append({'what': 'garage', 'step': 'sirens', 'model': fl.hexid(mh) if mh is not None else None,
                    'key': st['key'], 'experimental': True, 'tested': False,
                    'label': '%s (experimental): %s (%s, spot %d)' % (
                        _siren_what({k: x for k, x in p['spec'].items()
                                     if st.get(k) != x and (k != 'sound' or st['sound'] is None)} or p['spec'], mh),
                        model_label(mh) if mh is not None else st['key'],
                        property_label(v['by_guid'][cont['parent_guid']]['item']), SPOT_INDEX[r['slot']] + 1),
                    'from': old_bar, 'to': new_bar})
    return out, log


# POLICE SPEC (GitHub #155, ALT-F4-sudo; 1.54.0): the record's spec word (bytes 16-19) set to <model>_police_spec
# (gvar.POLICE_SPEC) on a car whose model has one, the CRC-32 worked out again, nothing else: the row keeps the model's
# own item. On a PS5 a Bison 1800 changed this way made traffic yield to its siren. ALT-F4-sudo (#155) confirmed the
# police config on an owned car survives a full game restart and a ScooterBrothers delivery of the car. Caveat (also
# Neon Tide's PS5 test of the same "police build" spec): such a car takes no fuel at a gas station and no mods in a mod
# shop while on the police config.
POLICE_SPEC = gvar.POLICE_SPEC
# what police spec on an added car can't go with (police_spec_conflict), in the words its detail uses
PSPEC_CLASH = {'edition': 'an edition car', 'standout': 'a standout', 'call': 'a ScooterBrothers call',
               'norecord': 'no car record'}
POLICE_SPEC_PS5 = frozenset({J('bison1800')})          # tested on a PS5 (#155); every other model only with experimental


def _with_spec(d, spec):
    """A build (garagestock shape, a police look, a standout, or a garagedata donor record) with its record's spec set to
    spec: the same parts and bytes, the spec word and (for a donor) the CRC-32 worked out again."""
    if d.get('kind') == 'stock':
        return dict(d, spec=spec, note='%s, police spec' % d.get('note', ''))
    raw = bytearray(bytes.fromhex(d['hex']))
    struct.pack_into('<I', raw, 16, spec & M32)
    return dict(d, hex=bytes(raw).hex(), crc=zlib.crc32(bytes(raw)) & M32, note='%s, police spec' % d.get('note', ''))


def _car_specs(v, recs, cars=None):
    """{vehicle row GUID: state} for the police spec edit of a parked car (POLICE SPEC): key, index, model, police (the
    record names the model's police spec), and why: None when it can be switched, else why not (the plate edit's
    reasons for a car that isn't parked with a record of its own, no_police_spec for a model without one, layout for a
    record that names another model or a spec other than the model's base or police spec)."""
    cars = _plates(v, recs) if cars is None else cars
    by_item = {m['item']: m for m in MODELS.values()}
    out = {}
    for r in v['vehicles']:
        car = cars.get(r['guid']) or {'key': None, 'index': None, 'why': 'layout'}
        m = by_item.get(r['item'])
        # the plate edit's reasons, except its layout: a record on the police spec is layout to every other edit
        st = {'key': car['key'], 'index': car['index'], 'model': m['hash'] if m else None, 'police': False,
              'why': car['why'] if car['why'] in ('no_record', 'not_parked', 'shared') or car['index'] is None else None}
        out[r['guid']] = st
        if st['why'] is not None:
            continue
        if m is None or m['hash'] not in POLICE_SPEC or not m['name']:
            st['why'] = 'no_police_spec'
            continue
        raw = _record_raw(recs[car['index']])
        if raw is None or len(raw) < 24 or (r['cols'][V_PARK] & M32) not in SPOT_INDEX or not r['cols'][V_PROP]:
            st['why'] = 'layout'
            continue
        spec, model = struct.unpack_from('<II', raw, 16)
        if model != m['hash'] or spec not in (J(m['name'] + '_base_spec'), POLICE_SPEC[m['hash']]):
            st['why'] = 'layout'
            continue
        st['police'] = spec == POLICE_SPEC[m['hash']]
        st['spec'] = spec
    return out


def _spec_view(st):
    """read()'s view of a parked car's police spec, or None when it can't be switched."""
    if not st or st['why'] is not None:
        return None
    return {'police': st['police'], 'tested': st['model'] in POLICE_SPEC_PS5, 'spec': fl.hexid(POLICE_SPEC[st['model']])}


def _apply_specs(b, req):
    """Switch parked cars between their model's base spec and its police spec in place (POLICE SPEC), checked as MODS
    is: only the records named change (the spec word and the CRC-32), and each reads back with the spec asked."""
    s = fl.Save(b)
    v = _view(s.text(SEC_INV))
    vt = s.text(SEC_VEH)
    try:
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        if not isinstance(old, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    state = _car_specs(v, old)
    plan = []
    for e in req['specs']:
        hits = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == e['key']]
        if not hits:
            raise fl.FeatureError('stale_item')
        if len(hits) != 1:
            raise fl.FeatureError('record_shared')
        r = hits[0]
        st = state[r['guid']]
        if st['why'] is not None:
            raise fl.FeatureError('no_police_spec' if st['why'] == 'no_police_spec' else 'read_only')
        if e['police'] and st['model'] not in POLICE_SPEC_PS5 and not req['experimental']:
            raise fl.FeatureError('experimental_only')
        if st['police'] == e['police']:
            continue                                    # already so: applying again changes nothing
        name = MODELS[st['model']]['name']
        new = POLICE_SPEC[st['model']] if e['police'] else J(name + '_base_spec')
        plan.append({'guid': r['guid'], 'row': r, 'state': st, 'old': st['spec'], 'new': new, 'police': e['police']})
    if not plan:
        return b, []
    specs = [{'index': p['state']['index'], 'old': p['old'], 'new': p['new']} for p in plan]
    vt2, edited = _write_record_edits(vt, old, [], [], specs=specs)
    whole2 = fl.payload(vt2, SEC_VEH)
    expect = list(old)
    for idx, (raw_bytes, crc) in edited.items():
        expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                        K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
    if whole2[K_RECORDS] != expect or set(edited) != {x['index'] for x in specs} or \
            {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
        raise fl.FeatureError('verify_failed')
    for p in plan:                                      # nothing but the spec word differs
        a_, b_ = bytes(old[p['state']['index']][K_REC_BYTES]['$data']), edited[p['state']['index']][0]
        if len(a_) != len(b_) or a_[:16] != b_[:16] or a_[20:] != b_[20:] or zlib.crc32(b_) & M32 != edited[p['state']['index']][1]:
            raise fl.FeatureError('verify_failed')
    s.set_text(SEC_VEH, vt2)
    out = s.build()
    s2 = fl.Save(out)
    v2 = _view(s2.text(SEC_INV))
    recs2 = fl.payload(s2.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    after = _car_specs(v2, recs2)
    for p in plan:
        st2 = after.get(p['guid'])
        if st2 is None or st2['why'] is not None or st2['police'] != p['police']:
            raise fl.FeatureError('verify_failed')
    log = []
    for p in plan:
        r, st = p['row'], p['state']
        cont = v['by_guid'][v['by_guid'][r['parent_guid']]['parent_guid']]
        mh = st['model']
        log.append({'what': 'garage', 'step': 'police_spec', 'model': fl.hexid(mh), 'key': st['key'],
                    'experimental': mh not in POLICE_SPEC_PS5, 'tested': mh in POLICE_SPEC_PS5,
                    'label': 'Police spec: %s (%s, spot %d)' % (model_label(mh), property_label(v['by_guid'][cont['parent_guid']]['item']),
                                                               SPOT_INDEX[r['slot']] + 1),
                    'from': 'police spec' if st['police'] else 'normal spec', 'to': 'police spec' if p['police'] else 'normal spec'})
    return out, log


def _write_record_edits(t, recs, plates, upgrades, drops=(), sets=(), specs=(), raws=()):
    """Apply plate changes, upgrade word appends, tracker word removals (drops: {'index', 'words'}, REMOVE TRACKER),
    whole word lists (sets: {'index', 'words'}, MODS), the record's spec (specs: {'index', 'old', 'new'}, POLICE
    SPEC) and/or whole new bytes (raws: {'index', 'raw'}, CONDITION, alone on its record) in place to existing records
    in the Vehicles section."""
    a, _ = fl.walk(t, fl.CODE, fl.key(SEC_VEH), K_RECORDS)
    els = fl.elements(t, a)
    if len(els) != len(recs):
        raise fl.FeatureError('verify_failed')
    by_idx = {}
    for p in plates:
        by_idx.setdefault(p['index'], {})['plate'] = p
    for u in upgrades:
        if u['words']:
            by_idx.setdefault(u['index'], {})['upgrade'] = u
    for d in drops:
        by_idx.setdefault(d['index'], {})['drop'] = d
    for d in sets:
        by_idx.setdefault(d['index'], {})['set'] = d
    for d in specs:
        by_idx.setdefault(d['index'], {})['spec'] = d
    for d in raws:
        if d['index'] in by_idx:                        # whole bytes go alone: nothing else may edit that record too
            raise fl.FeatureError('verify_failed')
        by_idx[d['index']] = {'raw': d}
    edits, results = [], {}
    for idx, todo in by_idx.items():
        ea, _ = els[idx]
        mem = {k: (s, e) for k, s, e in fl.members(t, ea)}
        old = recs[idx]
        raw = bytearray(old[K_REC_BYTES]['$data'])
        sp = todo.get('spec')
        if sp is not None:
            if len(raw) < 24 or struct.unpack_from('<I', raw, 16)[0] != sp['old']:
                raise fl.FeatureError('verify_failed')
            struct.pack_into('<I', raw, 16, sp['new'])
        p = todo.get('plate')
        if p is not None:
            if bytes(raw[p['offset']:p['offset'] + PLATE_LEN]) != p['old']:
                raise fl.FeatureError('verify_failed')
            raw[p['offset']:p['offset'] + PLATE_LEN] = p['new']
        raw_bytes = bytes(raw)
        if p is not None:
            p['word'] = _plate_word(raw_bytes)
            raw_bytes, _ = _drop_plate_words(raw_bytes)         # PLATE WORD: the word would override the new plate
        u = todo.get('upgrade')
        if u is not None:
            raw_bytes, crc = record_add_words(raw_bytes, u['words'])
        else:
            crc = zlib.crc32(raw_bytes) & M32
        dr = todo.get('drop')
        if dr is not None:
            raw_bytes, crc = record_drop_words(raw_bytes, set(dr['words']))
        se = todo.get('set')
        if se is not None:
            raw_bytes, crc = record_set_words(raw_bytes, se['words'])
        rw = todo.get('raw')
        if rw is not None:
            raw_bytes = bytes(rw['raw'])
            crc = zlib.crc32(raw_bytes) & M32
        span, toks = fl.typed_values(t, mem[K_REC_BYTES][0])
        if span is None or [int(x) for x in toks] != list(old[K_REC_BYTES]['$data']):
            raise fl.FeatureError('verify_failed')
        edits.append((span, b','.join(b'%d' % x for x in raw_bytes)))
        cs, ce = mem[K_REC_CRC]
        if int(t[cs:ce]) != old[K_REC_CRC]:
            raise fl.FeatureError('verify_failed')
        edits.append(((cs, ce), b'%d' % (_s32(crc) if old[K_REC_CRC] < 0 else crc)))
        results[idx] = (raw_bytes, crc)
        if p is not None:
            p['raw'], p['crc'] = raw_bytes, crc
        if u is not None:
            u['raw'], u['crc'] = raw_bytes, crc
    for (s, e), new in sorted(edits, key=lambda x: -x[0][0]):
        t = t[:s] + new + t[e:]
    return t, results


# ---------------------------------------------------------------- the request
def _hexid(x, code):
    if isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= M32:
        return x
    m = _HEX.fullmatch(x) if isinstance(x, str) else None
    if not m:
        raise fl.FeatureError(code)
    return int(m.group(1), 16)


def _remove_ident(x):
    """How a 'remove'/'replace' names the car to take out: a record id (its SaveKey, 8 hex or an int), a spot id a
    colon marks ("<property>:<spot>" or "<property>:ambient:<spot>", the id read() gives each spot, for a parked car
    that has no record), or a row GUID ("guid:<16 hex>", for any vehicle including phone/storage cars that have neither
    a garage spot nor a record). Returns ('key', record id), ('spot', (property, ambient, index)), or ('guid', u64);
    bad_request for anything else."""
    if isinstance(x, str):
        mg = _GUID.fullmatch(x)
        if mg:
            val = int(mg.group(1), 16)
            if not val:
                raise fl.FeatureError('bad_request')
            return 'guid', val
        if ':' in x:
            m = _SPOT.fullmatch(x)
            if not m or m.group(3) is None:                 # a spot id names its index
                raise fl.FeatureError('bad_request')
            return 'spot', (int(m.group(1), 16), bool(m.group(2)), int(m.group(3)))
    key = _hexid(x, 'bad_request')
    if not key:                                         # SaveKey 0 is "no record": name such a car by its spot or guid
        raise fl.FeatureError('bad_request')
    return 'key', key


def _target_id(kind, val):
    """A canonical string for a remove/replace target, so the same car named twice is one target."""
    if kind == 'spot':
        return _spot_id(*val)
    if kind == 'guid':
        return 'guid:%016x' % (val & M64)
    return fl.hexid(val)


def _trunk_spec(x):
    """(size or None, slots or None) of one trunk edit (a "trunks" entry, or an add's "trunkEdit"): size 0, 2, 4, 6 or 10;
    slots [{slotIndex, item, qty, contents: [{item, qty}]}], each index once, quantities 1 to TRUNK_QTY_MAX. bad_request
    for anything else."""
    tsize = x.get('size')
    if tsize is not None and (not isinstance(tsize, int) or isinstance(tsize, bool) or tsize not in (0, 2, 4, 6, 10)):
        raise fl.FeatureError('bad_request')
    tslots = None
    if 'slots' in x and x['slots'] is not None:
        if not isinstance(x['slots'], list):
            raise fl.FeatureError('bad_request')
        tslots, used_idx = [], set()
        for sl in x['slots']:
            if not isinstance(sl, dict) or 'slotIndex' not in sl or 'item' not in sl:
                raise fl.FeatureError('bad_request')
            idx = sl['slotIndex']
            if not isinstance(idx, int) or isinstance(idx, bool) or idx < 0 or idx >= len(TRUNK_SLOTS) or idx in used_idx:
                raise fl.FeatureError('bad_request')
            used_idx.add(idx)
            ih = _hexid(sl['item'], 'bad_request')
            if not ih:
                raise fl.FeatureError('bad_request')
            qty = sl.get('qty', 1)
            if not isinstance(qty, int) or isinstance(qty, bool) or qty < 1 or qty > TRUNK_QTY_MAX:
                raise fl.FeatureError('bad_request')
            contents = []
            for c in (sl.get('contents') or ()):
                if not isinstance(c, dict) or 'item' not in c:
                    raise fl.FeatureError('bad_request')
                ch = _hexid(c['item'], 'bad_request')
                cqty = c.get('qty', 1)
                if not ch or not isinstance(cqty, int) or isinstance(cqty, bool) or cqty < 1 or cqty > TRUNK_QTY_MAX:
                    raise fl.FeatureError('bad_request')
                contents.append({'item': ch, 'qty': cqty})
            tslots.append({'slotIndex': idx, 'item': ih, 'qty': qty, 'contents': contents})
    return tsize, tslots


def _choice(choice):
    if not isinstance(choice, dict):
        raise fl.FeatureError('bad_request')
    if set(choice) & UPGRADE_KEYS_TOP:
        raise fl.FeatureError('not_supported_yet')
    if set(choice) - {'add', 'properties', 'plates', 'upgrades', 'remove', 'replace', 'untag', 'untrack', 'tracker', 'experimental',
                      'autosave', 'mods', 'partSwaps', 'mmSwaps', 'finishes', 'sirens', 'owners', 'shared', 'moves', 'specs',
                      'trunks', 'condition', 'renumber'}:
        raise fl.FeatureError('bad_request')
    # renumber: "all", or the record ids of cars whose record number another record shares (RECORD NUMBERS)
    renumber_raw = choice.get('renumber')
    if renumber_raw is None:
        renumber = []
    elif renumber_raw == 'all':
        renumber = 'all'
    elif isinstance(renumber_raw, list):
        renumber = []
        for x in renumber_raw:
            key = _hexid(x, 'bad_request')
            if not key:
                raise fl.FeatureError('bad_request')
            if key not in renumber:
                renumber.append(key)
    else:
        raise fl.FeatureError('bad_request')
    # untrack: the record ids of parked cars whose tracker to take out (REMOVE TRACKER, _plan_untrack)
    untrack_raw = choice.get('untrack')
    untrack_raw = [] if untrack_raw is None else untrack_raw
    if not isinstance(untrack_raw, list):
        raise fl.FeatureError('bad_request')
    untrack = []
    for x in untrack_raw:
        key = _hexid(x, 'bad_request')
        if not key:
            raise fl.FeatureError('bad_request')
        if key not in untrack:
            untrack.append(key)
    tracker = choice.get('tracker', False)          # TRACKER REMOVAL: the values "¡Dale Mamba!" writes (garagetracker.py)
    if not isinstance(tracker, bool):
        raise fl.FeatureError('bad_request')
    # untag: "all", or the record ids of cars added by an editor whose VehicleBitSets carry TAG_BIT (_plan_untag)
    untag_raw = choice.get('untag')
    if untag_raw is None:
        untag = []
    elif untag_raw == 'all':
        untag = 'all'
    elif isinstance(untag_raw, list):
        untag = []
        for x in untag_raw:
            key = _hexid(x, 'bad_request')
            if not key:
                raise fl.FeatureError('bad_request')
            if key not in untag:
                untag.append(key)
    else:
        raise fl.FeatureError('bad_request')
    plates = choice.get('plates')
    plates = [] if plates is None else plates
    if not isinstance(plates, list):
        raise fl.FeatureError('bad_request')
    edits = []
    for x in plates:
        if not isinstance(x, dict) or set(x) != {'key', 'from', 'to'} or not isinstance(x['from'], str):
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(e['key'] == key for e in edits):
            raise fl.FeatureError('bad_request')
        new = plate_bytes(x['to'])
        edits.append({'key': key, 'from': x['from'], 'to': plate_text(new), 'new': new})   # to: the plate as read() will show it
    up_raw = choice.get('upgrades')
    up_raw = [] if up_raw is None else up_raw
    if not isinstance(up_raw, list):
        raise fl.FeatureError('bad_request')
    upgrades = []
    for x in up_raw:
        if not isinstance(x, dict) or set(x) != {'key', 'add'} or not isinstance(x['add'], list) or not x['add']:
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(u['key'] == key for u in upgrades):
            raise fl.FeatureError('bad_request')
        want = []
        for name in x['add']:
            if not isinstance(name, str):
                raise fl.FeatureError('bad_request')
            low = name.lower()
            if low in UPGRADES:
                if low not in want:
                    want.append(low)
            elif low in UPGRADE_KEYS:
                raise fl.FeatureError('not_supported_yet')
            else:
                raise fl.FeatureError('bad_request')
        upgrades.append({'key': key, 'add': want})
    exp = choice.get('experimental', False)
    autosave = choice.get('autosave')
    if not isinstance(exp, bool) or not (autosave is None or isinstance(autosave, bool)):
        raise fl.FeatureError('bad_request')
    # mods: the visible mods of parked cars (MODS in the module notes), EXPERIMENTAL only
    mods_raw = choice.get('mods')
    mods_raw = [] if mods_raw is None else mods_raw
    if not isinstance(mods_raw, list):
        raise fl.FeatureError('bad_request')
    mods = []
    for x in mods_raw:
        # force (FORCE override, EXPERIMENTAL and OFFLINE only, default off): write parts the model's data does not list
        if not isinstance(x, dict) or not {'key', 'set'} <= set(x) or set(x) - {'key', 'set', 'force'}:
            raise fl.FeatureError('bad_request')
        force = x.get('force', False)
        if not isinstance(force, bool):
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(e['key'] == key for e in mods):
            raise fl.FeatureError('bad_request')
        mods.append({'key': key, 'set': _mod_set(x['set']), **({'force': True} if force else {})})
    # partSwaps: parts of other models on parked cars (PARTS FROM OTHER CARS in the module notes), EXPERIMENTAL only;
    # each car's goes with its mods (one plan, one write), a slot named in both refused
    sw_raw = choice.get('partSwaps')
    sw_raw = [] if sw_raw is None else sw_raw
    if not isinstance(sw_raw, list):
        raise fl.FeatureError('bad_request')
    mm_legacy = [x for x in sw_raw if isinstance(x, dict) and ('put' in x or 'drop' in x)]   # MY MODS: older My Mods edits
    for x in sw_raw:
        if any(x is y for y in mm_legacy):
            continue
        if not isinstance(x, dict) or set(x) != {'key', 'set'}:
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        pairs = _mod_set(x['set'])
        if not key or any(p is None for _, p in pairs):
            raise fl.FeatureError('bad_request')        # the stock (null) is a MODS edit
        e = next((e for e in mods if e['key'] == key), None)
        if e is None:
            e = {'key': key, 'set': []}
            mods.append(e)
        if 'swap' in e:
            raise fl.FeatureError('bad_request')
        if {sl for sl, _ in pairs} & {sl for sl, _ in e['set']}:
            raise fl.FeatureError('mod_slot_twice')
        e['swap'] = pairs
    if mods and not exp:
        raise fl.FeatureError('experimental_only')
    # MY MODS: PART SWAP (Merge Cars), "mmSwaps": [{'key', 'put': [part hex], 'drop': [part hex]}]; saved edits of
    # older My Mods builds carry the same entries in "partSwaps" (told apart from 1.55's own by put/drop)
    sw_raw = choice.get('mmSwaps')
    sw_raw = [] if sw_raw is None else sw_raw
    if not isinstance(sw_raw, list):
        raise fl.FeatureError('bad_request')
    sw_raw = sw_raw + mm_legacy
    swaps = []
    for x in sw_raw:
        if not isinstance(x, dict) or 'key' not in x or set(x) - {'key', 'put', 'drop', 'rows'}:
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(e['key'] == key for e in swaps):
            raise fl.FeatureError('bad_request')
        swaps.append({'key': key, 'mmswap': _swap_spec({k: x[k] for k in ('put', 'drop', 'rows') if k in x})})
    # MY MODS: forced, part swaps no longer need Experimental
    # finishes: the paint finish of parked cars (PAINT FINISH in the module notes; 1.57.0), EXPERIMENTAL only
    fin_raw = choice.get('finishes')
    fin_raw = [] if fin_raw is None else fin_raw
    if not isinstance(fin_raw, list):
        raise fl.FeatureError('bad_request')
    finishes = []
    for x in fin_raw:
        if not isinstance(x, dict) or set(x) != {'key', 'finish'}:
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        item = _hexid(x['finish'], 'paint_unknown')
        if not key or any(e['key'] == key for e in finishes):
            raise fl.FeatureError('bad_request')
        if item not in gpaint.FINISHES:               # an offered finish, or a car's own unnamed one put back
            raise fl.FeatureError('paint_unknown')
        finishes.append({'key': key, 'finish': item})
    if finishes and not exp:
        raise fl.FeatureError('experimental_only')
    # sirens: the roof light bar of parked police cars (LIGHTS AND SIREN in the module notes), EXPERIMENTAL only
    sirens_raw = choice.get('sirens')
    sirens_raw = [] if sirens_raw is None else sirens_raw
    if not isinstance(sirens_raw, list):
        raise fl.FeatureError('bad_request')
    sirens = []
    for x in sirens_raw:
        if not isinstance(x, dict) or 'key' not in x or len(x) < 2 or set(x) - {'key'} - set(SIREN_KEYS):
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(e['key'] == key for e in sirens):
            raise fl.FeatureError('bad_request')
        sirens.append({'key': key, 'spec': _siren_spec({k: x[k] for k in SIREN_KEYS if k in x})})
    if sirens and not exp:
        raise fl.FeatureError('experimental_only')
    # owners: the character a parked car is registered to (OWNERS in the module notes), EXPERIMENTAL only
    owners_raw = choice.get('owners')
    owners_raw = [] if owners_raw is None else owners_raw
    if not isinstance(owners_raw, list):
        raise fl.FeatureError('bad_request')
    owners, owner_seen = [], set()
    for x in owners_raw:
        if not isinstance(x, dict) or set(x) != {'key', 'owner'}:
            raise fl.FeatureError('bad_request')
        raw_k = x['key']
        if isinstance(raw_k, str) and _GUID.fullmatch(raw_k):
            kind, val = 'guid', int(_GUID.fullmatch(raw_k).group(1), 16)
            if not val:
                raise fl.FeatureError('bad_request')
            tid = 'guid:%016x' % (val & M64)
        else:
            kind, val = 'key', _hexid(raw_k, 'bad_request')
            if not val:
                raise fl.FeatureError('bad_request')
            tid = fl.hexid(val)
        if tid in owner_seen:
            raise fl.FeatureError('bad_request')
        owner_seen.add(tid)
        owners.append({'kind': kind, 'val': val, 'owner': _owner_val(x['owner'])})
    if owners and not exp:
        raise fl.FeatureError('experimental_only')
    # specs: parked cars switched between their model's base spec and its police spec (POLICE SPEC, #155; the PS5-tested
    # models without experimental, _apply_specs)
    specs_raw = choice.get('specs')
    specs_raw = [] if specs_raw is None else specs_raw
    if not isinstance(specs_raw, list):
        raise fl.FeatureError('bad_request')
    specs = []
    for x in specs_raw:
        if not isinstance(x, dict) or set(x) != {'key', 'police'} or not isinstance(x['police'], bool):
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(e['key'] == key for e in specs):
            raise fl.FeatureError('bad_request')
        specs.append({'key': key, 'police': x['police']})
    adds = choice.get('add')
    props = choice.get('properties')
    adds = [] if adds is None else adds
    props = {} if props is None else props
    if not isinstance(adds, list) or not isinstance(props, dict) or set(props) - {'give', 'ledger', 'remove'}:
        raise fl.FeatureError('bad_request')
    give = props.get('give')
    give = [] if give is None else give
    ledger = props.get('ledger', True)
    if not isinstance(give, list) or not isinstance(ledger, bool):
        raise fl.FeatureError('bad_request')
    gives = []
    for x in give:
        pid = _hexid(x, 'bad_request')
        if pid not in PROPERTIES:
            raise fl.FeatureError('unknown_property')
        if PROPERTIES[pid]['kind'] in EXPERIMENTAL_KINDS and not exp:
            raise fl.FeatureError('experimental_only')
        if pid not in gives:
            gives.append(pid)
    # REMOVING A GARAGE (GitHub #313; EXPERIMENTAL): Vice City Real Estate garages only
    unown_raw = props.get('remove')
    unown_raw = [] if unown_raw is None else unown_raw
    if not isinstance(unown_raw, list):
        raise fl.FeatureError('bad_request')
    unown = []
    for x in unown_raw:
        pid = _hexid(x, 'bad_request')
        if pid not in PROPERTIES:
            raise fl.FeatureError('unknown_property')
        why = _unown_refusal(pid)
        if why is not None:
            raise fl.FeatureError('not_removable', '%s: %s' % (property_label(pid), UNOWN_WHY[why]))
        if pid in gives:
            raise fl.FeatureError('bad_request')        # given and removed in one edit
        if pid not in unown:
            unown.append(pid)
    if unown and not exp:
        raise fl.FeatureError('experimental_only')
    out = []
    for a in adds:
        if not isinstance(a, dict):
            raise fl.FeatureError('bad_request')
        if set(a) & UPGRADE_KEYS_ADD:
            raise fl.FeatureError('not_supported_yet')
        if 'model' not in a or set(a) - {'model', 'spot', 'record', 'edition', 'trunk', 'plate', 'police', 'variant', 'standout', 'mods', 'siren', 'owner', 'slotModel', 'policeSpec', 'armed', 'trunkEdit'}:
            raise fl.FeatureError('bad_request')
        mh = _hexid(a['model'], 'bad_request')
        if mh not in MODELS:
            raise fl.FeatureError('unknown_model')
        if mh in HELD_BACK:
            raise fl.FeatureError('model_held_back')    # crashed the game on a PS5 (HELD BACK), even with experimental
        edition = a.get('edition', False)
        record = a.get('record', 'auto')
        spot = a.get('spot')
        trunk = a.get('trunk')
        plate = plate_bytes(a['plate']) if a.get('plate') is not None else None
        if not isinstance(edition, bool) or record not in ('auto', 'donor', 'none') or not (spot is None or isinstance(spot, str)):
            raise fl.FeatureError('bad_request')
        if trunk is not None and (isinstance(trunk, bool) or not isinstance(trunk, int)):
            raise fl.FeatureError('bad_request')
        police = a.get('police', False)
        if not isinstance(police, bool):
            raise fl.FeatureError('bad_request')
        aowner = _owner_val(a.get('owner'))
        if aowner:
            # OWNERS: a character's registration on an added car, EXPERIMENTAL only, not on an edition car
            if not exp:
                raise fl.FeatureError('experimental_only')
            if edition:
                raise fl.FeatureError('bad_request')
        variant = _variant_of(a, mh, police, exp)
        if police:
            # the police look (POLICE LOOK in the module notes): a patrol car's parts on the normal car, Neon Tide's
            # method; only for a model with a police list and a known normal spec, with its record (PS5-tested, 1.48.0)
            if edition or record == 'none':
                raise fl.FeatureError('bad_request')
            if variant is None and _police_build(mh) is None:
                raise fl.FeatureError('no_police_build')
        if edition:
            if mh not in EDITIONS:
                raise fl.FeatureError('no_edition_car')
            if spot is not None:
                raise fl.FeatureError('bad_spot')     # an edition car takes spot 0 of its own garage, as the game parks it
            own = EDITIONS[mh]['trunk']
        else:
            own = MODELS[mh]['trunk'] or None
        if trunk is not None and trunk != own:
            raise fl.FeatureError('not_supported_yet')  # a trunk size the game never gave the model
        if not edition and MODELS[mh]['tag'] == 'garage_unseen' and mh not in SPECIAL_VEHICLES and not exp and not police \
                and not a.get('policeSpec'):
            raise fl.FeatureError('model_not_garageable')   # aircraft/boat/train/military/emergency/...: no story-mode way to
            # own one, so the game can't build its subtree -- it spawns incomplete (no tyres) and unregistered, and some crash
            # save-load. Allowed only with experimental: true (as fill_plan gates the same models behind unseen=True). The
            # curated SPECIAL_VEHICLES keep their own opt-in path (the Rhino was PS5-confirmed), as do edition cars.
        if spot is not None:
            m = _SPOT.fullmatch(spot)
            if not m:
                raise fl.FeatureError('bad_spot')
            spot = (int(m.group(1), 16), bool(m.group(2)), None if m.group(3) is None else int(m.group(3)))
            if spot[1] and not exp:
                raise fl.FeatureError('experimental_only')
        amods = _mod_set(a['mods']) if a.get('mods') is not None else []
        if amods:
            # the mods of an added car (MODS): EXPERIMENTAL, and only on a car that gets a record (the words go in it)
            if not exp:
                raise fl.FeatureError('experimental_only')
            if edition or record == 'none' or 'standout' in a:
                raise fl.FeatureError('bad_request')
            _check_mods(mh, amods)
        asiren = _siren_spec(a['siren']) if a.get('siren') is not None else None
        if asiren:
            # LIGHTS AND SIREN on an added car: EXPERIMENTAL, and only on a police look or variant (its build's words)
            if not exp:
                raise fl.FeatureError('experimental_only')
            if not police or edition or record == 'none' or 'standout' in a:
                raise fl.FeatureError('bad_request')
        pick = {'model': mh, 'edition': edition, 'record': record, 'spot': spot, 'plate': plate, 'police': police,
                'variant': variant, 'mods': amods, 'siren': asiren, 'owner': aowner}
        if a.get('trunkEdit') is not None:
            # TRUNKS OF ADDED CARS: the Trunks tab's edit of the car this add puts in, written once the car is there (an
            # edition car's trunk is the game's equipped row, never edited); the experimental rule is the trunks' below
            if not isinstance(a['trunkEdit'], dict) or set(a['trunkEdit']) - {'size', 'slots'} or edition:
                raise fl.FeatureError('bad_request')
            tsize, tslots = _trunk_spec(a['trunkEdit'])
            if tsize is not None or tslots is not None:
                pick['trunk_edit'] = {'size': tsize, 'slots': tslots}
        pspec = a.get('policeSpec', False)
        if not isinstance(pspec, bool):
            raise fl.FeatureError('bad_request')
        if pspec:
            # POLICE SPEC on an added car: its record on <model>_police_spec (#155), with a record, not on an edition car,
            # a standout or a car called as another; EXPERIMENTAL except on a PS5-tested model
            if mh not in POLICE_SPEC:
                raise fl.FeatureError('no_police_spec')
            clash = 'edition' if edition else 'standout' if 'standout' in a else 'call' if a.get('slotModel') is not None \
                else 'norecord' if record == 'none' else None
            if clash:
                raise fl.FeatureError('police_spec_conflict', "%s %s: %s: police spec can't go with %s" % (
                    fl.hexid(mh), clash, MODELS[mh].get('label') or MODELS[mh].get('name') or fl.hexid(mh), PSPEC_CLASH[clash]))
            if mh not in POLICE_SPEC_PS5 and not exp:
                raise fl.FeatureError('experimental_only')
            pick['police_spec'] = True
        if a.get('slotModel') is not None:
            # AIRCRAFT CALLED WITH SCOOTERBROTHERS: an aircraft (or another CALLABLE model) on a road car's inventory slot,
            # EXPERIMENTAL, with its record
            slot_mh = _hexid(a['slotModel'], 'bad_slot_model')
            if not exp:
                raise fl.FeatureError('experimental_only')
            if record == 'none':
                raise fl.FeatureError('bad_request')    # the record is what spawns the aircraft
            # a standout only when it is an aircraft standout (STANDOUT VEHICLES CALLED WITH SCOOTERBROTHERS, 1.55.0)
            if 'standout' in a and standout.recipe(mh, _hexid(a['standout'], 'bad_request')) is None:
                raise fl.FeatureError('unknown_standout')
            if slot_mh not in SLOT_CARS or mh not in CALL_ANY or edition or police or variant is not None \
                    or ('standout' in a and not standout.called(mh, _hexid(a['standout'], 'bad_request'))):
                raise fl.FeatureError('bad_slot_model')
            pick.update(record='donor', slot_model=slot_mh)
        elif 'standout' in a and standout.called(mh, _hexid(a['standout'], 'bad_request')):
            raise fl.FeatureError('standout_call_only')     # an aircraft standout goes in only as a call
        armed = a.get('armed', False)
        if not isinstance(armed, bool) or (armed and a.get('slotModel') is None) or (armed and 'standout' in a):
            raise fl.FeatureError('bad_request')            # a standout brings its own parts: never the armed build
        if armed:
            # ARMED BUILDS: the game's configuration with its weapon mounts, for a call only (EXPERIMENTAL, checked above)
            if mh not in garm.ARMED:
                raise fl.FeatureError('no_armed_build')
            if a.get('mods') or pspec:
                raise fl.FeatureError('bad_request')
            pick['armed'] = True
        if 'standout' in a:
            # a Standout Vehicle (STANDOUT VEHICLES in the module notes) or a game configuration look (GAME
            # CONFIGURATION LOOKS): its generated recipe, checked here, before anything in the request is written
            if not exp:
                raise fl.FeatureError('experimental_only')
            if edition or police or variant is not None or record == 'none' or trunk is not None:
                raise fl.FeatureError('bad_request')
            if spot is None or spot[2] is None:
                raise fl.FeatureError('bad_spot', 'a standout needs a spot named as "<property>:<n>"')
            if spot[1]:
                raise fl.FeatureError('bad_spot', _standout_spot_why(spot[0], ambient=True))
            preset = _hexid(a['standout'], 'bad_request')
            recipe = standout.recipe(mh, preset)
            if recipe is None:
                raise fl.FeatureError('unknown_standout')
            pick.update(standout=_standout_build(mh, preset, recipe), record='donor')
            if plate is None and (mh, preset) in standout.PLATES:
                pick['plate'] = plate_bytes(standout.PLATES[mh, preset])
        out.append(pick)
    # remove: cars to take out of the save (a record id or a spot id each). replace: a car to take out and a model to
    # put in the freed spot (the add path fills it). A car named more than once, by remove or replace, is one target.
    remove_raw = choice.get('remove')
    remove_raw = [] if remove_raw is None else remove_raw
    replace_raw = choice.get('replace')
    replace_raw = [] if replace_raw is None else replace_raw
    if not isinstance(remove_raw, list) or not isinstance(replace_raw, list):
        raise fl.FeatureError('bad_request')
    remove, replace, tids = [], [], set()
    for x in remove_raw:
        kind, val = _remove_ident(x)
        tid = _target_id(kind, val)
        if tid in tids:
            continue
        tids.add(tid)
        remove.append({'tid': tid, 'kind': kind, 'val': val})
    for x in replace_raw:
        if not isinstance(x, dict) or 'key' not in x or 'model' not in x or set(x) - {'key', 'model', 'record', 'plate', 'police', 'variant', 'standout'}:
            raise fl.FeatureError('bad_request')
        kind, val = _remove_ident(x['key'])
        tid = _target_id(kind, val)
        if tid in tids:
            raise fl.FeatureError('bad_request')          # the same car removed and replaced, or replaced twice
        tids.add(tid)
        mh = _hexid(x['model'], 'bad_request')
        if mh not in MODELS:
            raise fl.FeatureError('unknown_model')
        if mh in HELD_BACK:
            raise fl.FeatureError('model_held_back')
        plate = plate_bytes(x['plate']) if x.get('plate') is not None else None
        if 'standout' in x:
            # a Standout Vehicle or game configuration look (STANDOUT VEHICLES, GAME CONFIGURATION LOOKS) as the
            # replacement: the add's standout path builds it and _replace_add fills the freed spot with it, with the
            # add's checks. A standout brings its own look, so no police/variant/record word goes with it.
            if set(x) - {'key', 'model', 'plate', 'standout'}:
                raise fl.FeatureError('bad_request')
            if not exp:
                raise fl.FeatureError('experimental_only')
            preset = _hexid(x['standout'], 'bad_request')
            recipe = standout.recipe(mh, preset)
            if recipe is None:
                raise fl.FeatureError('unknown_standout')
            if standout.called(mh, preset):
                raise fl.FeatureError('standout_call_only')   # an aircraft standout goes in only as a call, not a replace
            build = _standout_build(mh, preset, recipe)       # checked in full here: invalid_standout before anything is written
            if plate is None and (mh, preset) in standout.PLATES:
                plate = plate_bytes(standout.PLATES[mh, preset])
            replace.append({'tid': tid, 'target': {'kind': kind, 'val': val}, 'model': mh, 'record': 'donor',
                            'plate': plate, 'police': False, 'variant': None, 'standout': build})
            continue
        rec = x.get('record', 'auto')
        police = x.get('police', False)
        if rec not in ('auto', 'donor', 'none') or not isinstance(police, bool) or (police and rec == 'none'):
            raise fl.FeatureError('bad_request')
        # the replacement goes through the add path, with the add's checks: the police look (the "Police '19 Buffalo"
        # and "Police Tempesta" rows, 1.49.0: 1.48.0 dropped the look here and wrote the plain car) and the models only
        # experimental adds
        variant = _variant_of(x, mh, police, exp)
        if police and variant is None and _police_build(mh) is None:
            raise fl.FeatureError('no_police_build')
        if MODELS[mh]['tag'] == 'garage_unseen' and mh not in SPECIAL_VEHICLES and not exp and not police:
            raise fl.FeatureError('model_not_garageable')
        replace.append({'tid': tid, 'target': {'kind': kind, 'val': val}, 'model': mh, 'record': rec, 'plate': plate,
                        'police': police, 'variant': variant})
    # shared: cars from vehicle share codes or files (SHARED CARS; vehicleshare.py), EXPERIMENTAL only. Each is read
    # strictly and held against the catalogue here; it then goes in as an add (a free spot) or a replace (a car's spot)
    shared_raw = choice.get('shared')
    shared_raw = [] if shared_raw is None else shared_raw
    if not isinstance(shared_raw, list) or len(shared_raw) > MAX_VEHICLES:
        raise fl.FeatureError('bad_request')
    if shared_raw:
        if not exp:
            raise fl.FeatureError('experimental_only')
        import vehicleshare
        for x in shared_raw:
            sh = vehicleshare.prepare(x)
            kind, val = sh['target']
            if kind == 'replace':
                rk, rv = _remove_ident(val)
                tid = _target_id(rk, rv)
                if tid in tids:
                    raise fl.FeatureError('bad_request')
                tids.add(tid)
                replace.append({'tid': tid, 'target': {'kind': rk, 'val': rv}, 'model': sh['model'], 'record': 'shared',
                                'plate': sh['plate'], 'shared': sh})
                continue
            spot = None
            if kind == 'spot':
                m = _SPOT.fullmatch(val)
                if not m:
                    raise fl.FeatureError('bad_spot')
                spot = (int(m.group(1), 16), bool(m.group(2)), None if m.group(3) is None else int(m.group(3)))
            out.append({'model': sh['model'], 'edition': False, 'record': 'auto', 'spot': spot, 'plate': sh['plate'],
                        'police': False, 'variant': None, 'mods': [], 'siren': None, 'owner': 0, 'shared': sh})
    # moves: parked cars into other spots of the garages the save owns (MOVING CARS in the module notes), EXPERIMENTAL
    moves_raw = choice.get('moves')
    moves_raw = [] if moves_raw is None else moves_raw
    if not isinstance(moves_raw, list):
        raise fl.FeatureError('bad_request')
    moves, move_seen = [], set()
    for x in moves_raw:
        if not isinstance(x, dict) or set(x) != {'key', 'to'} or not isinstance(x['to'], str):
            raise fl.FeatureError('bad_request')
        raw_k = x['key']
        if isinstance(raw_k, str) and _GUID.fullmatch(raw_k):
            kind, val = 'guid', int(_GUID.fullmatch(raw_k).group(1), 16)
            tid = 'guid:%016x' % (val & M64)
        else:
            kind, val = 'key', _hexid(raw_k, 'bad_request')
            tid = fl.hexid(val)
        if not val or tid in move_seen:
            raise fl.FeatureError('bad_request')
        move_seen.add(tid)
        m = _SPOT.fullmatch(x['to'])
        if not m or m.group(3) is None:
            raise fl.FeatureError('bad_spot')
        moves.append({'kind': kind, 'val': val, 'to': (int(m.group(1), 16), bool(m.group(2)), int(m.group(3)))})
    if moves and not exp:
        raise fl.FeatureError('experimental_only')
    # trunks: edit a vehicle's trunk storage size (0/2/4/6/10) and/or trunk slot items & stash bag contents
    trunks_raw = choice.get('trunks')
    trunks_raw = [] if trunks_raw is None else trunks_raw
    if not isinstance(trunks_raw, list):
        raise fl.FeatureError('bad_request')
    trunks, trunk_seen = [], set()
    for x in trunks_raw:
        if not isinstance(x, dict) or 'guid' not in x or set(x) - {'guid', 'size', 'slots'}:
            raise fl.FeatureError('bad_request')
        raw_g = x['guid']
        if isinstance(raw_g, str) and raw_g.startswith('guid:'):
            raw_g = raw_g[5:]
        if not isinstance(raw_g, str) or not re.fullmatch(r'[0-9a-fA-F]{16}', raw_g):
            raise fl.FeatureError('bad_request')
        vg = int(raw_g, 16)
        if vg in trunk_seen:
            raise fl.FeatureError('bad_request')
        trunk_seen.add(vg)
        tsize, tslots = _trunk_spec(x)
        if tsize is None and tslots is None:
            continue
        trunks.append({'guid': vg, 'size': tsize, 'slots': tslots})
    # TRUNKS (pull request #227, 1.57.0): a stash bag in a trunk slot, with its loot, is what game-written saves hold (every
    # trunk slot row in 17 owner saves is one of the three bags) and was loaded on a PS5 and an Xbox; any other item in a
    # trunk slot (a weapon, a consumable, loose loot, a raw item hash) no game-written save has, so EXPERIMENTAL only
    # trunk; the same for the trunk of a car this edit adds ("trunkEdit" on the add, TRUNKS OF ADDED CARS)
    if not exp and any(sl['item'] not in TRUNK_BAG_ITEMS for tr in trunks + [a['trunk_edit'] for a in out if a.get('trunk_edit')]
                       for sl in tr['slots'] or ()):
        raise fl.FeatureError('experimental_only')
    # CONDITION (1.57.0, EXPERIMENTAL, not tested on a PS5; vehstats.py): [{'key': record id, 'repair', 'refuel', 'clean':
    # bools, at least one true}] for cars whose record is in the street form
    cond_raw = choice.get('condition')
    cond_raw = [] if cond_raw is None else cond_raw
    if not isinstance(cond_raw, list):
        raise fl.FeatureError('bad_request')
    condition = []
    for x in cond_raw:
        if not isinstance(x, dict) or 'key' not in x or set(x) - {'key', 'repair', 'refuel', 'clean'} or \
                any(not isinstance(x.get(k, False), bool) for k in ('repair', 'refuel', 'clean')):
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(c['key'] == key for c in condition):
            raise fl.FeatureError('bad_request')
        want = {k: x.get(k, False) for k in ('repair', 'refuel', 'clean')}
        if not any(want.values()):
            raise fl.FeatureError('bad_request')
        condition.append(dict(want, key=key))
    if condition and not exp:
        raise fl.FeatureError('experimental_only')
    if renumber and not exp:                            # RECORD NUMBERS: not tested on a PS5
        raise fl.FeatureError('experimental_only')
    if unown:                                           # no car goes into, or moves within, a garage that goes
        gone = set(unown)
        for a in out:
            sp = a.get('spot')
            if isinstance(sp, tuple) and sp and sp[0] in gone:
                raise fl.FeatureError('bad_spot', 'that garage is removed in this same edit')
        if any(mv['to'][0] in gone for mv in moves):
            raise fl.FeatureError('bad_spot', 'that garage is removed in this same edit')
    return {'add': out, 'give': gives, 'ledger': ledger, 'unown': unown, 'experimental': exp, 'autosave': autosave, 'plates': edits,
            'upgrades': upgrades, 'remove': remove, 'replace': replace, 'untag': untag, 'untrack': untrack, 'tracker': tracker,
            'mods': mods, 'mmSwaps': swaps, 'finishes': finishes, 'sirens': sirens, 'owners': owners, 'moves': moves, 'specs': specs, 'trunks': trunks,
            'condition': condition, 'renumber': renumber}


def _variant_of(a, mh, police, exp):
    """The police variant an add or replacement asks for (POLICE VARIANTS in the module notes), as its key, or
    None. It goes with "police": true, names one of that model's variants, and needs "experimental": true."""
    if 'variant' not in a:
        return None
    vh = _hexid(a['variant'], 'bad_request')
    if not vh or police is not True:
        raise fl.FeatureError('bad_request')
    if _police_build(mh, vh) is None:
        raise fl.FeatureError('no_police_variant')
    # 1.51.0, the owner's decision: every police and emergency look is added without "experimental" (the cards still
    # say which a PS5 has shown). 1.54.0: the looks new in 1.54.0 (garagepolicevariants 'experimental': the Police
    # Montagne, the unmarked Montagne, the Lowline, Granger, Police Riot, Blast and second Ambulance configurations)
    # are untested on a PS5 and need it
    if gpv.BY_KEY[vh].get('experimental') and not exp:
        raise fl.FeatureError('experimental_only')
    return vh


# ---------------------------------------------------------------- planning
class _Guids:
    """New GUIDs under the save's own prefix (the high 32 bits every game-made row of a playthrough shares), from
    GUID_GAP above the highest low part in use (the game's 32-bit counter can wrap without touching the prefix, so a
    block that would pass 2^32 goes into the first gap that fits instead), never one in use in any inventory."""

    def __init__(self, used, hi):
        self.hi = hi
        self.lows = sorted({g & M32 for g in used if g >> 32 == hi})
        self.taken = set(self.lows)
        self.next = (self.lows[-1] if self.lows else 0) + GUID_GAP

    def block(self, n):
        lo = self.next
        if lo + n - 1 > M32 or any(x in self.taken for x in range(lo, lo + n)):
            lo = None
            edges = [-1] + sorted(self.taken) + [M32 + 1]      # every value in use, the blocks given out so far too
            for a, b in zip(edges, edges[1:]):
                if b - a - 1 >= n + 2 * GUID_GAP:
                    lo = a + 1 + GUID_GAP
                    break
            if lo is None:
                raise fl.FeatureError('guid_overflow')
        for x in range(lo, lo + n):
            self.taken.add(x)
        self.next = lo + n
        return [_s64((self.hi << 32) | x) for x in range(lo, lo + n)]


def _fresh32(seed, taken):
    """A new nonzero 32-bit value (a serial or a record id) that nothing in the save uses; derived from seed, so the
    same edit of the same save always writes the same value."""
    k = 0
    while True:
        x = J('%s:%d' % (seed, k))
        if x not in taken and x not in (0, M32):
            taken.add(x)
            return x
        k += 1


def _vehicle_child_rows(mh, police=False, variant=None):
    """Child rows (item, slot, eq) a newly added non-edition garage vehicle carries under its vehicle row.

    A police look (police=True) of a model whose game-made rows are known (garagepolice.mod_rows: the Tempesta's, as Neon
    Tide read them from a Tempesta the game made) gets exactly those, trunk included. Any other car gets: the five base
    wear rows (eq=False) for four-wheeled civilian road vehicles whose model name is known (the game writes them under
    some of its own cars, the Comet S2 and the '70 Ganado among them), and the model's own trunk row (eq=False) when
    garagedata.MODELS records one. Bicycles, aircraft, watercraft, trains and trailers carry no wear rows.

    No registration row (ADD_REGISTRATION_ROW is off): the game writes one only under the three edition cars, and its own
    registration of a car adds none (RED TAG in the module notes). 1.42.2 to 1.44.1 wrote one (item 0x1b0f3a0e at
    slotid_registration, eq=True) under every motorised road vehicle on the untested belief that it stops the red tag.

    These are the rows a game-made car has: the Tempesta's include its tracker row (vehiclemod_advanced_tracker), which
    _build leaves out (TRACKERS in the module notes); _written_child_rows gives the rows actually written.

    A police variant (POLICE VARIANTS) gets the same rows as the model's police look, or as the plain car where it has
    none, less any tracker row (a vehiclemod_*_tracker item, or the model's slotid_vmod_<model>_base_tracker)."""
    if variant is not None:
        tslot = J('slotid_vmod_%s_base_tracker' % MODELS[mh]['name'])
        return [r for r in _vehicle_child_rows(mh, True) if r[0] not in gpv.TRACKER_ITEMS and r[1] != tslot]
    if police and gp.mod_rows(mh):
        return list(gp.mod_rows(mh))
    m = MODELS[mh]
    rows = []
    if m['class'] not in NO_REG_CLASSES and m['gameClass'] != 'VC_CYCLE':
        if ADD_REGISTRATION_ROW:
            rows.append((REGISTRATION_ITEM, S_REGISTRATION, True))
        if m['class'] in WEAR_CLASSES and m['name']:
            for kind, item in WEAR_ROWS:
                rows.append((item, J('slotid_vmod_%s_base_wear_%s' % (m['name'], kind)), False))
    # a police look keeps the rows 1.45.0 to 1.56.0 wrote and PS5-tested (the Police Buffalo, byte for byte): garagedata's
    # trunk only, never the 1.57.0 table's (TRUNKS OF ADDED CARS)
    trunk = (GD_TRUNK[mh] if police else m['trunk']) or None
    if trunk:
        rows.append((TRUNK_ITEM[trunk], S_TRUNK, False))
    return rows


def _written_child_rows(mh, police=False, variant=None):
    """The child rows _build writes under an added car: _vehicle_child_rows less any tracker row (TRACKERS)."""
    return [r for r in _vehicle_child_rows(mh, police, variant) if WRITE_TRACKERS or r[0] not in TRACKER_ITEMS]


def _donor(mh, edition):
    """The record source of a model (or of its edition car): a garagedata donor or a garagestock stock build, or None.
    Edition cars and curated SPECIAL_VEHICLES keep their garagedata donor (the PS5-confirmed Rhino route). For normal
    models, prefer a clean native stock build (garagestock.STOCK, source='native'), then a clean un-upgraded
    garagedata donor, then a shared community build, then an upgraded garagedata donor. Without its tracker words
    (_tracker_free; TRACKERS in the module notes)."""
    return _tracker_free(_donor_source(mh, edition))


def _armed_or_donor(mh, a):
    """The record source of a plain add: ARMED BUILDS' build for a call with "armed": true, else _donor()."""
    if a.get('armed'):
        return _tracker_free(garm.ARMED[mh])
    return _donor(mh, a.get('edition', False))


def _donor_source(mh, edition):
    """_donor() before the tracker words are taken out: the garagedata or garagestock entry as it is."""
    if edition:
        return EDITIONS[mh]['donor']
    if mh in SPECIAL_VEHICLES:
        # a curated donor (the Rhino route), else a native stock build, else the game's own configuration 0 of the
        # model (the Hauners Ridgway, which no save and no garagestock build holds; GAME_STOCK, source 'gamedata')
        return gd.DONORS.get(mh) or gs.STOCK.get(mh) or gvar.GAME_STOCK.get(mh)
    stock = gs.STOCK.get(mh)
    donor = gd.DONORS.get(mh)
    if stock is not None and stock['source'] == 'native':
        return stock
    if donor is not None and not donor['upgrades']:
        return donor
    if stock is not None:
        return stock
    # GAME VARIANTS (1.54.0): a model with no record anywhere takes the game's own configuration (source 'gamedata'),
    # EXPERIMENTAL (_plan: experimental_only without it)
    return donor if donor is not None else gvar.GAME_STOCK.get(mh)


def _gamebuild_gated(mh, d):
    """True when a record is only the game's own configuration (source 'gamedata', GAME VARIANTS) and so is offered
    experimental-only, untested. The curated SPECIAL_VEHICLES are the exception: they are an opt-in set of their own
    and go in as owned like the rest of that set even when their donor is a game-config build (the Hauners Ridgway)."""
    return bool(d) and d.get('source') == 'gamedata' and mh not in SPECIAL_VEHICLES


_TRACKER_FREE = {}


def _tracker_free(d):
    """A build as Save Garage writes it (TRACKERS in the module notes): a garagestock entry or a garagedata donor record
    without the tracker words, every other part, byte and field as it was, its 'words' and 'bytes' (and a donor's CRC)
    worked out again. The entry itself when it has none (most), or with WRITE_TRACKERS on. Static entries only, so the
    result is kept per entry."""
    if d is None or WRITE_TRACKERS:
        return d
    hit = _TRACKER_FREE.get(id(d))
    if hit is not None and hit[0] is d:
        return hit[1]
    if d.get('kind') == 'stock':
        b = bytes.fromhex(d['parts_hex'])
        words = struct.unpack('<%dI' % (len(b) // 4), b)
        keep = [w for w in words if w not in TRACKER_WORDS]
        out = d if len(keep) == len(words) else dict(d, parts_hex=struct.pack('<%dI' % len(keep), *keep).hex(),
                                                      words=len(keep), bytes=d['bytes'] - 4 * (len(words) - len(keep)))
    else:
        raw = bytes.fromhex(d['hex'])
        new, crc = record_drop_words(raw, TRACKER_WORDS)
        out = d if new == raw else dict(d, hex=new.hex(), crc=crc, words=len(record_words(new)), bytes=len(new))
    _TRACKER_FREE[id(d)] = (d, out)
    return out


def _police_build(mh, variant=None):
    """The police look of a model as a build _stock_record_raw takes (POLICE LOOK in the module notes): the model's NORMAL
    spec (its stock build's or donor record's, which is joaat(<model>_base_spec) for both models offered) and the patrol
    car's part list from garagepolice (Neon Tide's), less the parts no record Save Garage builds carries (OMITTED_PARTS).
    None for a model without a police list or without a known normal spec. 'config' 0: the car gets a serial of its own.
    With a variant (a key of garagepolicevariants, POLICE VARIANTS): that police standout's or configuration's parts instead, less
    the tracker words too (VARIANT_OMITTED), and still the normal spec and preset 0; None when it isn't the model's."""
    v = gpv.BY_KEY.get(variant) if variant is not None else None
    if variant is not None and (v is None or v['model'] != mh):
        return None
    parts = v['parts'] if v else gp.police_parts(mh)
    m = MODELS.get(mh)
    if not parts or not m or not m['name']:
        return None
    src = gs.STOCK.get(mh) or gd.DONORS.get(mh) or gvar.GAME_STOCK.get(mh)
    spec = J(m['name'] + '_base_spec')
    pol_spec = J(m['name'] + '_police_spec')
    if src is None or src['spec'] & M32 not in (spec, pol_spec):
        return None
    if src['spec'] & M32 == pol_spec and m['item'] != J('vehiclespec_%s_base_spec_item' % m['name']):
        return None
    # with WRITE_TRACKERS on, what 1.49.0 left out of a police look: the marker and the advanced tracker, not the integrated
    # one; a variant (new in 1.50.0) never carries one
    words = [p for p in parts if p not in (VARIANT_OMITTED if v else {0x41c9fac3, ADVANCED_TRACKER} if WRITE_TRACKERS else OMITTED_PARTS)]
    # 1.54.0: a configuration of the model's own police list (<model>_police, the Police Montagne's) goes on the police
    # spec, the spec that list belongs to: Neon Tide's police Montagne on it "arrives as a police car, siren and lights
    # working" (garagepolice.py); no save shows its parts under the normal spec
    if v and v.get('list'):
        spec = pol_spec
    return {'kind': 'stock', 'model': mh, 'spec': spec, 'config': 0, 'preset': 0, 'source': 'police_variant' if v else 'police',
            'words': len(words), 'bytes': 42 + 4 * len(words) + 12 + PLATE_LEN + 12, 'upgrades': (),
            'note': ('police look: the game\'s %s on the normal car (%s)' % (
                v['label'], 'someasshole\'s data' if v['preset'] is not None else 'the game\'s vehicle data')) if v else
            'police look: a patrol car\'s parts on the normal car (%s)' % (
                'street donor' if src['spec'] & M32 == pol_spec else 'Neon Tide'),
            'parts_hex': struct.pack('<%dI' % len(words), *words).hex()}


def _police_variant(row, recs, rec_by_id):
    """The police variant a vehicle row's record is (POLICE VARIANTS: 80% of the variant's own parts, under the model's
    own item), or None."""
    key = row['cols'][V_KEY] & M32
    hits = rec_by_id.get(key, []) if key else []
    if len(hits) != 1:
        return None
    raw = _record_raw(recs[hits[0]])
    mh = _record_model(raw)
    if mh is None or not gpv.of_model(mh) or MODELS.get(mh, {}).get('item') != row['item']:
        return None
    return gpv.named(mh, record_words(raw) or ())


def police_models():
    """The models the Garage adds with a police look: those _police_build can build, in catalogue order."""
    return [mh for mh in MODELS if _police_build(mh) is not None]


# POLICE AND EMERGENCY SECTION (1.51.0): the page's "Police & emergency" tab lists every look above, the two police looks
# ("Police Tempesta", "Police '19 Buffalo") and every police variant, as cards in groups. The adds are exactly the ones
# the rows of Add a car sent (police: true, record donor, and the variant key with experimental: true): nothing here
# changes what is written or refused. Groups: fire_ems (kind ambulance or fire), slicktop (a police car with no roof
# light bar part), sheriff_highway (a police look the game's data names for a sheriff's or highway patrol department:
# none does yet, the game's vehicle data names no department, so it is empty until one is known), police (the rest of
# the police cars) and other (any other kind).
POLICE_GROUPS = ('police', 'sheriff_highway', 'slicktop', 'police_spec', 'fire_ems', 'other')
SHERIFF_HIGHWAY = frozenset()          # variant keys known to be a sheriff's or highway patrol look (none yet)
# the two police looks, tested on the owner's PS5: 1.48.0, both arrive with the look and can be fuelled; 5 Dec 2026 (1.50.0),
# a trackerless Police '19 Buffalo delivered and went into a mod shop, and Remove tracker on a police Tempesta worked.
# Police Tempesta also confirmed by MartinXJason (GitHub #202, PS5 Pro, 1.55.0): added through Police & emergency it
# arrives, drives and is callable with ScooterBrothers. Caveat: it does NOT show on the map as a personal vehicle.
# The Police Lowline (POLICE LOOK THE POLICE LOWLINE): NexusRisen's PS5 (pull request #132), not the owner's
POLICE_LOOK_PS5 = frozenset({0x1044926f, 0x36f2d2cf, 0x57a536c6})


def _police_group(kind, slicktop, key=None):
    if kind in ('ambulance', 'fire'):
        return 'fire_ems'
    if kind != 'police':
        return 'other'
    if slicktop or (key is not None and gpv.BY_KEY.get(key, {}).get('unmarked')):
        return 'slicktop'
    return 'sheriff_highway' if key in SHERIFF_HIGHWAY else 'police'


def _closest_config(mh):
    """The game configuration a police look (Neon Tide's patrol list) matches best, by the share of parts it has with
    each police variant of the model (each is one of the game's configurations): (config, share) or (None, 0)."""
    have = set(gp.police_parts(mh) or ())
    best = (None, 0.0)
    for v in gpv.of_model(mh):
        p = set(v['parts'])
        share = len(have & p) / max(1, len(have | p))
        if share > best[1]:
            best = (v['config'], round(share, 3))
    return best


def _kit_state(mh, words):
    """{'livery', 'lights', 'sound'}: the police livery, light set and siren sound part a part list holds (8 hex or None),
    as read() shows a parked car's (LIGHTS AND SIREN)."""
    w = list(words or ())
    hx = lambda x: fl.hexid(x) if x is not None else None
    return {'livery': hx(next((x for x in w if x in _livery_words(mh)), None)),
            'lights': hx(next((x for x in w if x in gpk.ALL_LIGHTS), None)),
            'sound': hx(next((x for x in w if x in gpk.SIREN_SOUNDS), None))}


def police_looks():
    """The cards of the Police & emergency section: every look the Garage adds with "police": true, in groups (POLICE
    AND EMERGENCY SECTION in the module notes). Each card: id (the model for a police look, the variant key for a
    variant), model, variant (None for a police look), label, model label and name, config (the game's configuration
    number; for a police look the closest one, configExact False), kind, group, slicktop, roofBar (the roof light bar
    parts), tested (on a PS5), experimental (False for every look since 1.51.0, the owner's decision) and standout."""
    out = []
    bars = {gp._joaat(n): n for v in gpv.VARIANTS for n in v['roof_bar']}
    for mh in police_models():
        cfg, share = _closest_config(mh)
        roof = [bars[p] for p in gp.police_parts(mh) if p in bars]
        out.append({'id': fl.hexid(mh), 'model': fl.hexid(mh), 'variant': None, 'label': 'Police %s' % model_label(mh),
                    'modelLabel': model_label(mh), 'modelName': MODELS[mh]['name'], 'config': cfg, 'configExact': False,
                    'configShare': share, 'kind': 'police', 'group': _police_group('police', not roof),
                    'slicktop': not roof, 'roofBar': roof, 'tested': mh in POLICE_LOOK_PS5, 'experimental': False, 'standout': False,
                    'unmarked': False, 'policeSpec': False, 'kit': _kit_state(mh, gp.police_parts(mh))})
    for v in gpv.VARIANTS:
        mh = v['model']
        if mh in HELD_BACK or _police_build(mh, v['key']) is None:
            continue
        out.append({'id': fl.hexid(v['key']), 'model': fl.hexid(mh), 'variant': fl.hexid(v['key']), 'label': v['label'],
                    'modelLabel': model_label(mh), 'modelName': v['model_name'], 'config': v['config'], 'configExact': True,
                    'configShare': 1.0, 'kind': v['kind'], 'group': _police_group(v['kind'], v['slicktop'], v['key']),
                    'slicktop': v['slicktop'], 'roofBar': list(v['roof_bar']), 'tested': v['ps5'] is not None,
                    'experimental': bool(v.get('experimental')), 'standout': v['preset'] is not None,
                    'unmarked': bool(v.get('unmarked')), 'policeSpec': False, 'kit': _kit_state(mh, v['parts']),
                    # the 3D assets' entry its configuration number belongs to: the model's, or its own police list's
                    # (the Police Montagne's montagne_police, 9d45fc69, has an entry of its own)
                    'model3d': fl.hexid(J(v['list'])) if v.get('list') else None})
    # POLICE SPEC (#155): the plain car with its record on the model's police spec, an unmarked police car (the game
    # treats it as a police vehicle: ALT-F4-sudo's Bison 1800 made traffic yield to its siren)
    for mh in POLICE_SPEC:
        d = _donor(mh, False) if mh not in HELD_BACK and mh in MODELS else None
        if d is None:
            continue
        out.append({'id': 'spec:' + fl.hexid(mh), 'model': fl.hexid(mh), 'variant': None, 'label': '%s (police spec)' % model_label(mh),
                    'modelLabel': model_label(mh), 'modelName': MODELS[mh]['name'], 'config': d.get('configNumber'),
                    'configExact': False, 'configShare': 0.0, 'kind': 'police', 'group': 'police_spec', 'slicktop': True,
                    'roofBar': [], 'tested': mh in POLICE_SPEC_PS5, 'experimental': mh not in POLICE_SPEC_PS5,
                    'standout': False, 'unmarked': True, 'policeSpec': True})
    return out


def _is_police_look(row, recs, rec_by_id):
    """True when a vehicle row's record is a police look (POLICE LOOK in the module notes): it names a model with a
    police list here, under that model's own spec item, and its parts hold every one of gp.POLICE_MARKERS, which no
    civilian build has. That is the car the "Police Tempesta" and "Police '19 Buffalo" rows add, in the garage form
    Save Garage writes or the street form the game writes once the car was driven (both read on the owner's saves)."""
    key = row['cols'][V_KEY] & M32
    hits = rec_by_id.get(key, []) if key else []
    if len(hits) != 1:
        return False
    raw = _record_raw(recs[hits[0]])
    mh = _record_model(raw)
    if mh is None or not gp.police_parts(mh) or MODELS.get(mh, {}).get('item') != row['item']:
        return False
    words = set(record_words(raw) or ())
    return all(p in words for p in gp.POLICE_MARKERS)


def _record_mode(a):
    """'donor' or 'none' for one add. An explicit 'donor' or 'none' is honoured as asked. For 'auto': an edition car
    gets none (the car before delivery, which the game delivers itself); a garage_seen civilian model gets 'donor'
    whenever a complete stock build (garagestock.STOCK) or donor record (garagedata.DONORS) exists so the game spawns
    it with all parts (wheels, tyres, doors, bodywork) instead of a stripped shell, falling back to 'none' only for
    the few models without a build (like the Jugular); garage_unseen and SPECIAL models get 'donor' when a native
    stock build or clean (un-upgraded) donor record exists (keeping the Rhino Tank's PS5-confirmed route). A
    non-edition 'none' is only written with experimental (no_parts_record, checked in _plan): see CARS WITHOUT A RECORD
    in the module notes."""
    if a.get('police') or a.get('standout') or a.get('shared'):
        return 'donor'                                  # these builds supply their own record
    d = _donor(a['model'], a['edition'])
    if a['record'] == 'donor':
        if d is None:
            raise fl.FeatureError('no_donor')
        return 'donor'
    if a['record'] == 'none':
        return 'none'
    if a['edition']:
        return 'none'
    if MODELS[a['model']]['tag'] == 'garage_seen':
        return 'donor' if d is not None else 'none'
    return 'donor' if d is not None and (d.get('source') == 'native' or not d['upgrades']) else 'none'


def _plan(req, v, ctx):
    owned = v['owned']
    gives = [pid for pid in req['give'] if pid not in owned]
    adds = []
    # edition cars first: one each, at spot 0 of their own garage
    have_slots = {r['slot'] for r in v['vehicles'] if v['by_guid'].get(r['parent_guid']) is v['exclusive']}
    taken = _taken(v)
    extra_gives = []
    for a in req['add']:
        if not a['edition']:
            continue
        e = EDITIONS[a['model']]
        if e['slot'] in have_slots:
            continue                                    # the save has this edition car already
        if a['model'] in EDITION_EXPERIMENTAL and not req['experimental']:
            # the GTA+ Elegy: the game delivers it itself (task 8c9379f4) and an added one stayed invisible in its
            # garage on a PS5, holding the spot (issue #85; GTA+ ELEGY in the module notes), so only on request
            raise fl.FeatureError('edition_not_delivered')
        mode = _record_mode(a)
        if a['plate'] is not None and mode != 'donor':
            raise fl.FeatureError('bad_request')        # a plate goes in a record: a car without one has none
        gpid = e['garage']
        if (gpid, False, 0) in taken or (gpid, True, 0) in taken:
            raise fl.FeatureError('spot_taken')         # the game parks an edition car at spot 0 of its garage
        if mode == 'donor' and gpid not in owned and gpid not in gives and gpid not in extra_gives:
            extra_gives.append(gpid)                    # delivered with its garage, as the game delivers them
        have_slots.add(e['slot'])
        taken |= {(gpid, False, 0), (gpid, True, 0)}
        adds.append(dict(a, mode=mode, kind='edition'))
    gives += extra_gives
    garages = _garages(v, gives)
    look_recs = list(ctx['records'].values())
    look_ids = {r[K_REC_ID] & M32: [i] for i, r in enumerate(look_recs) if isinstance(r, dict) and isinstance(r.get(K_REC_ID), int)}

    def same_car(r, a):
        # 1.56.0 (Discord, xjessi: "a police Tempesta not added after saving"): the "owned already" no-op of an add
        # matched the model's item alone, so a police look or a police variant was skipped, with no word, on a save that
        # holds the plain car (and a plain add on one holding only the police look). The same car now is the same
        # model with the same look: the police variant asked (POLICE VARIANTS), else the police look or not (POLICE LOOK)
        if r['item'] != MODELS[a['model']]['item']:
            return False
        pv = _police_variant(r, look_recs, look_ids)
        if a.get('variant') is not None:
            return pv is not None and pv['key'] == a['variant']
        return pv is None and _is_police_look(r, look_recs, look_ids) == bool(a.get('police'))
    for a in req['add']:
        if a['edition']:
            continue
        mode = _record_mode(a)
        if a['plate'] is not None and mode != 'donor':
            raise fl.FeatureError('bad_request')        # a plate goes in a record: a car without one has none
        sh = a.get('shared')
        if sh and MODELS[a['model']]['tag'] == 'edition':
            import vehicleshare                         # SHARED CARS: an edition's car only into a save with the edition
            if not vehicleshare.has_edition(v, MODELS[a['model']]['edition']):
                raise fl.FeatureError('share_edition_missing')
        spot = a['spot']
        if spot is None:
            if not sh and not a.get('slot_model') and any(same_car(r, a) for r in v['vehicles']):
                continue                                # owned already: applying the edit again changes nothing
            pick = None
            prio = {'garage': 0, 'unavailable': 0, 'safehouse': 1, 'story': 1, 'edition': 2}
            for g in sorted(garages, key=lambda g: (g['ambient'], prio.get(g['kind'], 3))):
                if g['ambient'] and not req['experimental']:
                    continue
                for k in SPOT_ORDER[(g['capacity'], g['ambient'])]:
                    if (g['pid'], g['ambient'], k) not in taken:
                        pick = (g, k)
                        break
                if pick:
                    break
            if pick is None:
                # free spots left only in a story safehouse's parking, which takes a car only with experimental: say so
                # rather than "no free spot" (woodstret, 1.51.0: the page showed those spots as Free)
                if any((g['pid'], True, k) not in taken for g in garages if g['ambient']
                       for k in SPOT_ORDER[(g['capacity'], True)]):
                    raise fl.FeatureError('parking_only')
                raise fl.FeatureError('no_free_spot')
        else:
            pid, ambient, k = spot
            if pid not in PROPERTIES:
                raise fl.FeatureError('bad_spot')
            if PROPERTIES[pid]['kind'] == 'impound':
                raise fl.FeatureError('bad_spot')       # impound lots hold impounded cars, never parked ones
            if pid not in owned and pid not in gives:
                raise fl.FeatureError('not_owned')
            if pid in owned and not owned[pid]['shape_ok']:
                raise fl.FeatureError('garage_layout')
            gs = [g for g in garages if g['pid'] == pid and g['ambient'] == ambient]
            if not gs:
                raise fl.FeatureError('bad_spot')
            g = gs[0]
            if a.get('standout') and (g['kind'] != 'garage' or g['row'] is None):
                raise fl.FeatureError('bad_spot', _standout_spot_why(pid, given=g['kind'] == 'garage'))
            if k is None:
                if not sh and not a.get('slot_model') and g['row'] is not None and any(r['parent_guid'] == g['row']['guid'] and same_car(r, a)
                                                for r in v['vehicles']):
                    continue                            # that garage holds the model already: applying again changes nothing
                k = next((x for x in SPOT_ORDER[(g['capacity'], ambient)] if (pid, ambient, x) not in taken), None)
                if k is None:
                    raise fl.FeatureError('spot_taken')
            if k >= g['capacity']:
                raise fl.FeatureError('bad_spot')
            if (pid, ambient, k) in taken:
                here = [r for r in v['vehicles'] if g['row'] is not None and r['parent_guid'] == g['row']['guid'] and r['slot'] == SPOT[k]]
                if sh:
                    if here and _same_shared(v, ctx, here[0], sh):
                        continue                        # the spot holds this shared car already: applying again changes nothing
                    raise fl.FeatureError('spot_taken')
                if here and a.get('slot_model'):
                    # AIRCRAFT CALLED WITH SCOOTERBROTHERS: the same one is the road car's ItemId over this aircraft's record
                    # (a called standout: with the same preset and parts too)
                    entry = ctx['records'].get(here[0]['cols'][V_KEY] & M32)
                    so = a.get('standout')
                    if here[0]['item'] == MODELS[a['slot_model']]['item'] and entry and \
                            _record_model(_record_raw(entry)) == a['model'] and (
                                so is None or (here[0]['cols'][V_PRESET] & M32 == so['preset']
                                               and tuple(record_words(_record_raw(entry)) or ()) == tuple(so['parts']))):
                        continue
                    raise fl.FeatureError('spot_taken')
                if here and here[0]['item'] == MODELS[a['model']]['item']:
                    so = a.get('standout')
                    if so is None:
                        if same_car(here[0], a):
                            continue                    # the ordinary add treats the model, with its look, as the identity
                        raise fl.FeatureError('spot_taken')   # 1.56.0: the plain car in a police look's spot, or the reverse
                    # a Standout Vehicle is the same one only with the same preset, spec and parts in their order
                    cols = here[0]['cols']
                    entry = ctx['records'].get(cols[V_KEY] & M32)
                    raw = _record_raw(entry) if entry else None
                    if (cols[V_PRESET] & M32 == so['preset'] and raw
                            and tuple(record_words(raw) or ()) == tuple(so['parts'])
                            and struct.unpack_from('<II', raw, 16) == (so['spec'], so['model'])):
                        continue
                raise fl.FeatureError('spot_taken')
            pick = (g, k)
        m_ed = MODELS[a['model']]['edition'] if MODELS[a['model']]['tag'] == 'edition' else ''
        if m_ed and not sh and not req['experimental'] and not _has_edition(v, m_ed):
            # EDITION ADD-ON CARS: an add-on's car into a save that shows no sign of the add-on, untested (#196)
            raise fl.FeatureError('edition_not_owned', m_ed)
        if mode == 'donor' and not req['experimental'] and not a.get('police') and not a.get('standout') and not sh and \
                _gamebuild_gated(a['model'], _donor(a['model'], False)):
            raise fl.FeatureError('experimental_only')  # GAME VARIANTS: a build from the game's configuration, untested
        if mode == 'none' and not req['experimental']:
            # no record (SaveKey 0): a shape the game never writes for an owned car, which spawns on its brake discs with
            # no wheels (the Jugular, 1.40.2-1.43.7; CARS WITHOUT A RECORD in the module notes), so only on request. Checked
            # after the no-op cases above, so applying an experimental edit again without the flag still changes nothing.
            # A model that has a record and was asked for without one says so (no_record_asked, GitHub #196)
            raise fl.FeatureError('no_record_asked' if a['record'] == 'none' and _donor(a['model'], False) is not None
                                  else 'no_parts_record')
        g, k = pick
        taken.add((g['pid'], g['ambient'], k))
        adds.append(dict(a, mode=mode, kind='garage', garage=g, k=k))
    return gives, adds


def _plan_plates(req, s, v):
    """The plate edits to make: each names a car by its record id (key), the plate read() showed (from) and the new one
    (to, laid out by plate_bytes). A car whose record holds the new plate's 8 bytes already is skipped, so applying the
    edit again changes nothing; a key no car of the save has, or another plate than `from`, is stale_item; a car whose
    plate the save doesn't hold, read_only."""
    if not req['plates']:
        return []
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    cars = _plates(v, recs)
    plan = []
    for e in req['plates']:
        hits = [(g, c) for g, c in cars.items() if c['key'] == fl.hexid(e['key'])]
        if not hits:
            raise fl.FeatureError('stale_item')
        g, car = hits[0]
        if len(hits) != 1 or car['why'] not in PLATE_EDIT:
            raise fl.FeatureError('read_only')
        if car['old'] == e['new']:
            continue                                    # that plate already: applying again changes nothing
        if (car['plate'] or '') != e['from']:           # the placeholder: read() shows no plate, so from is ''
            raise fl.FeatureError('stale_item')
        r = v['by_guid'][g]
        cont = v['by_guid'][v['by_guid'][r['parent_guid']]['parent_guid']]
        plan.append({'guid': g, 'key': e['key'], 'index': car['index'], 'offset': car['offset'], 'old': car['old'],
                     'new': e['new'], 'from': car['plate'], 'to': e['to'], 'property': v['by_guid'][cont['parent_guid']]['item'],
                     'spot': SPOT_INDEX[r['slot']]})
    return plan


def _plan_upgrades(req, s, v):
    """Plan parked-car upgrade edits. Upgrades already in the record are skipped so re-applying is a no-op;
    a slot holding another mod is refused with slot_in_use."""
    if not req['upgrades']:
        return []
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    cars = _plates(v, recs)
    ups = _upgrades(v, recs, cars)
    plan = []
    for e in req['upgrades']:
        hk = fl.hexid(e['key'])
        hits = [(g, u) for g, u in ups.items() if u['key'] == hk]
        if not hits:
            raise fl.FeatureError('stale_item')
        g, up = hits[0]
        if len(hits) != 1 or up['why']:
            raise fl.FeatureError('read_only')
        add, rows_spec, words = [], [], []
        for uid in e['add']:
            if uid in up['blocked']:
                raise fl.FeatureError('slot_in_use')
            if uid in up['installed']:
                continue
            slot_h, has_item, has_word = up['slots'][uid]
            spec = UPGRADES[uid]
            add.append(uid)
            if not has_item:
                rows_spec.append((spec['item'], slot_h))
            if not has_word:
                words.append(spec['word'])
        if not add:
            continue
        r = v['by_guid'][g]
        cont = v['by_guid'][v['by_guid'][r['parent_guid']]['parent_guid']]
        plan.append({'guid': g, 'key': e['key'], 'index': up['index'], 'model': up['model'],
                     'property': v['by_guid'][cont['parent_guid']]['item'], 'spot': SPOT_INDEX[r['slot']],
                     'add': add, 'rows_spec': rows_spec, 'words': words})
    return plan


def _record_numbers(s):
    """{record id: the number in its bytes 24-25} of every vehicle record of the save that is in the known layout."""
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    except (KeyError, ValueError, TypeError, money.SaveError):
        return {}
    out = {}
    for rec in recs if isinstance(recs, list) else ():
        raw = _record_raw(rec)
        if raw is not None and record_tlvs(raw) is not None:
            out[rec[K_REC_ID] & M32] = struct.unpack_from('<H', raw, 24)[0]
    return out


def _untag_state(v, nums):
    """{vehicle row GUID: None (its tag can be cleared) or why not} for every vehicle row that carries TAG_BIT.

    Only a car an editor added is offered (RED TAG in the module notes): a non-edition car (not in
    vehicle_storage_exclusive) with a record, parked in a garage spot, that carries either a registration row under it
    (which the game writes only under the three edition cars, so 1.42.2 to 1.44.1 or Neon Tide wrote it) or a record whose
    bytes 24-25 are 0 (every record the game wrote has a number there; Save Garage's stock records before 1.44.2 and
    Neon Tide's did not). A car the game itself marked (the owner's Comet S2) is left alone: 'game'. Others: 'edition',
    'no_record', 'not_parked'."""
    out = {}
    for r in v['vehicles']:
        if not r['cols'][V_BITS] & TAG_BIT:
            continue
        par = v['by_guid'].get(r['parent_guid'])
        key = r['cols'][V_KEY] & M32
        kids = v['kids'].get(r['guid'], [])
        if par is v['exclusive']:
            out[r['guid']] = 'edition'
        elif not key:
            out[r['guid']] = 'no_record'
        elif par is None or par['slot'] != S_GARAGE or r['slot'] not in SPOT_INDEX:
            out[r['guid']] = 'not_parked'
        elif any(k['slot'] == S_REGISTRATION for k in kids) or nums.get(key) == 0:
            out[r['guid']] = None
        else:
            out[r['guid']] = 'game'
    return out


def _plan_untag(req, s, v):
    """The cars whose TAG_BIT to clear: [(row, old bits, new bits)]. "all" takes every car _untag_state offers; a list
    names cars by record id, each of which must be one of them (stale_item: no car has that record id; read_only: the
    car has the bit but isn't one Save Garage may clear). A named car without the bit is skipped, so applying the edit
    again changes nothing."""
    if not req['untag']:
        return []
    state = _untag_state(v, _record_numbers(s))
    if req['untag'] == 'all':
        rows = [r for r in v['vehicles'] if state.get(r['guid'], 'x') is None]
    else:
        rows = []
        for key in req['untag']:
            hits = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == key]
            if not hits:
                raise fl.FeatureError('stale_item')
            if len(hits) != 1:
                raise fl.FeatureError('record_shared')
            r = hits[0]
            if r['guid'] not in state:
                continue                                # no tag bit: nothing to clear (applying again is a no-op)
            if state[r['guid']] is not None:
                raise fl.FeatureError('read_only')
            if r not in rows:
                rows.append(r)
    return [(r, r['cols'][V_BITS], r['cols'][V_BITS] & ~TAG_BIT) for r in rows]


def _write_untag(t, v, plan):
    """Clear TAG_BIT in the VehicleBitSets cell of each planned car, in place (one number each, nothing else), and check
    that the inventory reads back as before with exactly those cells changed."""
    k = b'"%s":' % K_VEH.encode()
    for r, old, new in plan:
        vs = t.index(k, money._main(t, 0)) + len(k)
        cols = {kk: a for kk, a, _z in fl.members(t, vs)}
        if tuple(cols) != VEH_COLUMNS:
            raise fl.FeatureError('garage_layout')
        t = fl.typed_set(t, cols[V_BITS], r['pos'], _tok(old), _tok(new))
    v2 = _view(t)
    want = {r['guid']: new for r, _old, new in plan}
    if len(v2['rows']) != len(v['rows']):
        raise fl.FeatureError('verify_failed')
    for a, b in zip(v['rows'], v2['rows']):
        if a['list'] != b['list'] or a['guid'] != b['guid'] or a['parent_guid'] != b['parent_guid'] or a['item'] != b['item'] \
                or a['slot'] != b['slot']:
            raise fl.FeatureError('verify_failed')
        if a['list'] == 2:
            exp = dict(a['cols'], **({V_BITS: want[a['guid']]} if a['guid'] in want else {}))
            if b['cols'] != exp:
                raise fl.FeatureError('verify_failed')
        elif (a['qty'], a['eq']) != (b['qty'], b['eq']):
            raise fl.FeatureError('verify_failed')
    if v2['items'] != v['items'] or v2['parents'] != v['parents']:
        raise fl.FeatureError('verify_failed')
    return t, v2


# ---------------------------------------------------------------- record numbers (RECORD NUMBERS)
def _number_clashes(v, recs):
    """Every nonzero record number two or more records of the save share (RECORD NUMBERS): [{'number', 'members':
    [{'index', 'key', 'raw', 'row' (the one vehicle row naming it, or None), 'kind', 'renumber'}]}], members in the
    save's order. kind: 'car' (a garage-form record exactly one non-edition row names: Save Garage may change its
    number), 'street' (a car out in the world, or the record of one), 'edition', 'shared' (two rows name it, or two
    records have its id), 'unnamed' (no row names it). renumber: whether "renumber" changes it (every 'car' when another
    kind is in the clash, else every 'car' but one, the first without Save Garage's plate or else the first)."""
    rows_by_key, ids = {}, Counter()
    for r in v['vehicles']:
        k = r['cols'][V_KEY] & M32
        if k:
            rows_by_key.setdefault(k, []).append(r)
    groups = {}
    for i, rec in enumerate(recs):
        raw = _record_raw(rec)
        n = _record_num(raw)
        if n:
            ids[rec[K_REC_ID] & M32] += 1
            groups.setdefault(n, []).append((i, rec[K_REC_ID] & M32, raw))
    out = []
    for n, mem in groups.items():
        if len(mem) < 2:
            continue
        members = []
        for i, key, raw in mem:
            rows = rows_by_key.get(key, [])
            p = record_plate(raw)
            kind = 'shared' if len(rows) > 1 or ids[key] > 1 else 'unnamed' if not rows else \
                'edition' if rows[0]['parent_guid'] == v['exclusive']['guid'] else \
                'street' if p is None or p[0] != 'garage' else 'car'
            members.append({'index': i, 'key': key, 'raw': raw, 'row': rows[0] if len(rows) == 1 else None, 'kind': kind,
                            'renumber': kind == 'car'})
        cars = [m for m in members if m['kind'] == 'car']
        if len(cars) == len(members):                   # every one could change: the first the game knew keeps it
            keep = next((m for m in cars if (record_plate(m['raw']) or (0, 0, None))[2] != DONOR_BYTES), cars[0])
            keep['renumber'] = False
        out.append({'number': n, 'members': members})
    return out


def _plan_renumber(req, v, recs):
    """The records to give a number of their own: [(member, new number)]. "all" takes every member _number_clashes
    marks; a list names cars by record id (stale_item: no record has it; read_only: in a clash but not one Save Garage
    changes). A named car in no clash is skipped, so applying the edit again changes nothing."""
    if not req.get('renumber'):
        return []
    clashes = _number_clashes(v, recs)
    by_key = {m['key']: m for c in clashes for m in c['members']}
    if req['renumber'] == 'all':
        todo = [m for c in clashes for m in c['members'] if m['renumber']]
    else:
        ids = {rec[K_REC_ID] & M32 for rec in recs if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int)}
        todo = []
        for key in req['renumber']:
            if key not in ids:
                raise fl.FeatureError('stale_item')
            m = by_key.get(key)
            if m is None:
                continue                                # no clash (any more): nothing to change
            if not m['renumber']:
                raise fl.FeatureError('read_only')
            todo.append(m)
    taken = {_record_num(raw) for raw in map(_record_raw, recs) if raw is not None and len(raw) >= 26}
    return [(m, _fresh_number(m['key'], taken)) for m in todo]


def _apply_renumber(b, req):
    """Give each car req['renumber'] names a record number no other record of the save has (RECORD NUMBERS): bytes
    24-25 of its record and the CRC-32, nothing else; the Vehicles section is checked against what it must be and read
    back with no clash left on those cars. Returns (new bytes, log)."""
    s = fl.Save(b)
    v = _view(s.text(SEC_INV))
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    plan = _plan_renumber(req, v, recs)
    if not plan:
        return b, []
    vt = s.text(SEC_VEH)
    whole = fl.payload(vt, SEC_VEH)
    raws = [{'index': m['index'], 'raw': _with_number(m['raw'], n)[0]} for m, n in plan]
    vt2, edited = _write_record_edits(vt, recs, [], [], raws=raws)
    whole2 = fl.payload(vt2, SEC_VEH)
    expect = list(recs)
    for idx, (raw_bytes, crc) in edited.items():
        expect[idx] = dict(recs[idx], **{K_REC_CRC: _s32(crc) if recs[idx][K_REC_CRC] < 0 else crc,
                                         K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
    if whole2[K_RECORDS] != expect or set(edited) != {m['index'] for m, _n in plan} or \
            {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC_VEH, vt2)
    out = s.build()
    s2 = fl.Save(out)
    recs2 = fl.payload(s2.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    left = {m['key'] for c in _number_clashes(_view(s2.text(SEC_INV)), recs2) for m in c['members']}
    for m, n in plan:
        raw2 = _record_raw(recs2[m['index']])
        if raw2 is None or _record_num(raw2) != n or raw2[:24] != m['raw'][:24] or raw2[26:] != m['raw'][26:] or m['key'] in left:
            raise fl.FeatureError('verify_failed')
    log = []
    for m, n in plan:
        mh = _record_model(m['raw'])
        r = m['row']
        log.append({'what': 'garage', 'step': 'renumber', 'model': fl.hexid(mh) if mh is not None else None,
                    'key': fl.hexid(m['key']), 'guid': '%016x' % (r['guid'] & M64) if r else None,
                    'from': _record_num(m['raw']), 'to': n, 'experimental': True, 'tested': False,
                    'label': 'Own record number: %s (shared %d with another car, now %d)' % (
                        model_label(mh) if mh is not None else fl.hexid(m['key']), _record_num(m['raw']), n)})
    return out, log


# ---------------------------------------------------------------- removing a tracker (REMOVE TRACKER)
def _car_trackers(v, recs):
    """{vehicle row GUID: state} for every vehicle of inventory 0 with a tracker (TRACKERS in the module notes): a
    tracker word in its record's parts (TRACKER_WORDS) or a tracker row under it (TRACKER_ITEMS). state: key (record
    id, or None), index (the record's index, or None), kind ('advanced' when either part is the advanced tracker, else
    'integrated'), words (the tracker words), rows (the tracker rows) and why: None when "untrack" can take it out,
    else impound (in an impound lot), not_parked (not standing in a spot of a garage or a safehouse's parking: a
    personal, stored or edition car), no_record (SaveKey 0), shared (its SaveKey is on another row too, or on no record
    or two), layout (the record isn't as the game writes one or names another model, or a tracker row isn't a lone row
    at the model's slotid_vmod_<model>_base_tracker, or there are two) or parking (in a spot of a safehouse's parking
    and otherwise as a garage car: "untrack" takes it out only with "experimental", 1.56.0, GitHub #196). Up to 1.55.0
    a car in the parking or an impound lot was not_parked."""
    by_id = {}
    for i, rec in enumerate(recs):
        if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
            by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
    refs = Counter()
    for inv in v['invs']:
        obj = (inv.get(K_VEH) or {}) if isinstance(inv, dict) else {}
        refs.update(x & M32 for x in (obj.get(V_KEY) or {}).get('$data', []) if isinstance(x, int) and x & M32)
    by_item = {m['item']: m for m in MODELS.values()}
    out = {}
    for r in v['vehicles']:
        key = r['cols'][V_KEY] & M32
        hits = by_id.get(key, []) if key else []
        raw = _record_raw(recs[hits[0]]) if len(hits) == 1 else None
        words = record_words(raw) if raw is not None else None
        rmodel = _record_model(raw) if raw is not None else None
        called = rmodel in CALLABLE                      # an aircraft or military vehicle: its own tracker words too
        tw = [w for w in words or () if w in TRACKER_WORDS or (called and w in CALLED_TRACKER_WORDS)]
        trows = [k for k in v['kids'].get(r['guid'], ()) if k['item'] in TRACKER_ITEMS]
        if not tw and not trows:
            continue
        kinds = {TRACKER_WORDS.get(w) or CALLED_TRACKER_WORDS[w] for w in tw} | {TRACKER_ITEMS[k['item']] for k in trows}
        m = by_item.get(r['item'])
        if called and m is not None and m['hash'] != rmodel and r['item'] in {MODELS[x]['item'] for x in SLOT_CARS}:
            m = MODELS[rmodel]                          # AIRCRAFT CALLED WITH SCOOTERBROTHERS: a road car's item, its own record
        par = v['by_guid'].get(r['parent_guid'])
        cont = v['by_guid'].get(par['parent_guid']) if par is not None and par['slot'] == S_GARAGE else None
        prop = v['by_guid'].get(cont['parent_guid']) if cont is not None else None
        if prop is not None and PROPERTIES.get(prop['item'], {}).get('kind') == 'impound' or \
                prop is None and r['cols'][V_IMPOUND]:
            why = 'impound'                             # in an impound lot's garage, or impounded (read()'s where)
        elif prop is None or r['slot'] not in SPOT_INDEX:
            why = 'not_parked'
        elif not key:
            why = 'no_record'
        elif refs[key] != 1 or len(hits) != 1:
            why = 'shared'
        elif words is None or m is None or not m['name'] or _record_model(raw) != m['hash'] or len(trows) > 1 or \
                any(k['list'] != 1 or k['slot'] != J('slotid_vmod_%s_base_tracker' % m['name']) or v['kids'].get(k['guid'])
                    for k in trows):
            why = 'layout'
        elif cont['slot'] == S_AMBIENT:
            why = 'parking'                             # a safehouse's parking: "untrack" only with experimental (1.56.0)
        else:
            why = None
        out[r['guid']] = {'key': fl.hexid(key) if key else None, 'index': hits[0] if len(hits) == 1 else None,
                          'kind': 'advanced' if 'advanced' in kinds else 'integrated' if 'integrated' in kinds else
                          'military' if 'military' in kinds else 'aircraft', 'words': tw, 'rows': trows, 'why': why}
    return out


def _plan_untrack(req, v, state):
    """The cars whose tracker to take out: [(row, state)]. Each is named by record id (stale_item: no car has it;
    record_shared: two rows have it; read_only: the car has a tracker that "untrack" doesn't take out, _car_trackers'
    why; experimental_only: a car in a safehouse's parking without "experimental"). A named car without a tracker is
    skipped, so applying the edit again changes nothing."""
    plan = []
    for key in req['untrack']:
        hits = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == key]
        if not hits:
            raise fl.FeatureError('stale_item')
        if len(hits) != 1:
            raise fl.FeatureError('record_shared')
        st = state.get(hits[0]['guid'])
        if st is None:
            continue                                    # no tracker: nothing to take out (applying again is a no-op)
        if st['why'] == 'parking' and not req.get('experimental'):
            raise fl.FeatureError('experimental_only')  # a safehouse's parking: only with experimental (1.56.0)
        if st['why'] not in (None, 'parking'):
            raise fl.FeatureError('read_only')
        plan.append((hits[0], st))
    return plan


def _apply_untrack(b, req):
    """Take the tracker out of each car req['untrack'] names (REMOVE TRACKER in the module notes): its tracker row
    (spliced out of the main list as remove takes rows out, the Items and ParentGuids re-numbered) and the tracker word
    of its record (record_drop_words, the CRC worked out again), nothing else. The inventory and the Vehicles section
    are each checked against what they must be, and the result is read back: the cars stand where they stood with the
    same rows and the same parts, less exactly the tracker. Returns (new bytes, log)."""
    s = fl.Save(b)
    t = s.text(SEC_INV)
    v = _view(t)
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    plan = _plan_untrack(req, v, _car_trackers(v, recs))
    if not plan:
        return b, []
    removed = [k for _r, st in plan for k in st['rows']]
    if removed:
        lay = _remove_layout(v, removed)
        t2 = _remove_inventory(t, v, lay)
        _verify_inventory(t2, v, _expected_after_remove(v, lay))
        s.set_text(SEC_INV, t2)
    drops = [{'index': st['index'], 'words': st['words']} for _r, st in plan if st['words']]
    want_words = {}
    if drops:
        vt = s.text(SEC_VEH)
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        vt2, edited = _write_record_edits(vt, old, [], [], drops)
        whole2 = fl.payload(vt2, SEC_VEH)
        expect = list(old)
        for idx, (raw_bytes, crc) in edited.items():
            expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                            K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
        if whole2[K_RECORDS] != expect or set(edited) != {d['index'] for d in drops} or \
                {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
            raise fl.FeatureError('verify_failed')
        s.set_text(SEC_VEH, vt2)
        for d in drops:
            want_words[d['index']] = [w for w in record_words(_record_raw(old[d['index']])) if w not in d['words']]
    out = s.build()
    # read back: each car where it stood, with its record and every other row and part, and no tracker left
    s2 = fl.Save(out)
    v2 = _view(s2.text(SEC_INV))
    recs2 = fl.payload(s2.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    left = _car_trackers(v2, recs2)
    for r, st in plan:
        r2 = v2['by_guid'].get(r['guid'])
        gone = {k['guid'] for k in st['rows']}
        if r2 is None or {k: x for k, x in r2['cols'].items() if k != P} != {k: x for k, x in r['cols'].items() if k != P} or \
                r2['parent_guid'] != r['parent_guid'] or r['guid'] in left or \
                sorted((k['guid'], k['item'], k['slot']) for k in v2['kids'].get(r['guid'], ())) != \
                sorted((k['guid'], k['item'], k['slot']) for k in v['kids'].get(r['guid'], ()) if k['guid'] not in gone):
            raise fl.FeatureError('verify_failed')
        if st['index'] is not None and st['index'] in want_words:
            raw2 = _record_raw(recs2[st['index']])
            if raw2 is None or list(record_words(raw2)) != want_words[st['index']]:
                raise fl.FeatureError('verify_failed')
    log = []
    for r, st in plan:
        par = v['by_guid'][r['parent_guid']]
        cont = v['by_guid'][par['parent_guid']]
        mh = _record_model(_record_raw(recs[st['index']])) if st['index'] is not None else None
        if mh not in MODELS:
            mh = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
        log.append({'what': 'garage', 'step': 'untrack', 'model': fl.hexid(mh) if mh is not None else None, 'key': st['key'],
                    'label': 'Tracker removed: %s (%s, spot %d)' % (model_label(mh) if mh is not None else fl.hexid(r['item']),
                                                                    property_label(v['by_guid'][cont['parent_guid']]['item']),
                                                                    SPOT_INDEX[r['slot']] + 1),
                    'from': st['kind'] + ' tracker', 'to': 'removed', 'words': len(st['words']), 'rows': len(st['rows']),
                    'experimental': True})
    return out, log


# ---------------------------------------------------------------- building the rows
def _main_row(guid, parent_guid, item, slot, qty=1, eq=False):
    return {'list': 1, 'guid': guid, 'parent_guid': parent_guid, G: guid, I: item & M32, S: slot & M32, Q: qty, F: eq}


def _vehicle_row(guid, parent_guid, item, slot, park, serial, key, bits, prop, preset, owner=0):
    return {'list': 2, 'guid': guid, 'parent_guid': parent_guid, G: guid, I: item & M32, S: slot & M32, Q: 1, F: False,
            V_IMPOUND: 0, V_PARK: _s32(park), V_SERIAL: _s32(serial), V_B3: 0, V_A5: 0, V_KEY: _s32(key), V_BITS: bits,
            V_OWNER: _s32(owner), V_PROP: _s32(prop), V_REPAIR: 0, V_PRESET: _s32(preset), V_X95: True, V_RADIO: 0}


def _build(v, ctx, gives, adds, upgrades=()):
    """The new rows (in writing order), records and the plan per object, with GUIDs, serials and record ids."""
    guids = _Guids(ctx['guids'], v['own_hi'])
    serial_taken = set(ctx['serials']) | set(ctx['tracked']) | {e['serial'] for e in EDITIONS.values()} | \
        {e['kit'] for e in EDITIONS.values()}
    key_taken = set(ctx['records']) | set(ctx['keys']) | set(ctx['tracked'])
    num_taken = set(ctx['numbers'])                     # RECORD NUMBERS: every record's number, street records too
    rows, records, objects = [], [], []
    garage_guid = {}                                    # (pid, ambient) -> the garage GUID of a planned property
    for pid in gives:
        p = PROPERTIES[pid]
        size = 1 + max([c[2] for c in p['containers']] + [c[4] for c in p['containers'] if c[4] is not None] + [0])
        block = guids.block(size)
        parent = v['storage'] if p['storage'] == PROPERTY_STORAGE else v['impound']
        first = len(rows)
        rows.append(_main_row(block[0], parent['guid'], pid, S_PROPERTY))
        for cont, cslot, coff, gitem, goff in p['containers']:
            rows.append(_main_row(block[coff], block[0], cont, cslot))
            if gitem is not None:
                rows.append(_main_row(block[goff], block[coff], gitem, S_GARAGE))
                garage_guid[(pid, cslot == S_AMBIENT)] = block[goff]
        objects.append({'what': 'property', 'pid': pid, 'rows': rows[first:]})
    for a in adds:
        mh = a['model']
        first = len(rows)
        if a['kind'] == 'edition':
            e = EDITIONS[mh]
            block = guids.block(4)
            key = 0
            if a['mode'] == 'donor':
                key = _fresh32('sgarage/record/%08x/%d' % (mh, block[0] & M32), key_taken)
                d = _donor(mh, True)
                records.append((key, d, a['plate'], None))  # RECORD NUMBERS: the edition's own fixed number
            rows.append(_vehicle_row(block[0], v['exclusive']['guid'], MODELS[mh]['item'], e['slot'], SPOT[0], e['serial'], key,
                                     e['delivered_bits'] if key else 0, e['garage'], e['delivered_preset'] if key else 0))
            rows.append(_main_row(block[1], block[0], e['kit'], J('slotid_vmod_%s_base_kits' % e['model']), eq=True))
            rows.append(_main_row(block[2], block[0], e['registration'], S_REGISTRATION, eq=True))
            rows.append(_main_row(block[3], block[0], TRUNK_ITEM[e['trunk']], S_TRUNK, eq=True))
            objects.append({'what': 'edition_car', 'add': a, 'rows': rows[first:], 'key': key})
            continue
        g, k = a['garage'], a['k']
        so = a.get('standout')                          # a Standout Vehicle's checked build (_standout_build), or None
        police = bool(a.get('police'))
        variant = a.get('variant')
        sh = a.get('shared')                            # SHARED CARS: the code's build and rows
        if sh:
            child_specs, rec_src = [], sh['build']
        else:
            child_specs = list(so['children']) if so else _vehicle_child_rows(mh, police, variant)
            rec_src = (so or (_police_build(mh, variant) if police else _armed_or_donor(mh, a))) if a['mode'] == 'donor' else None
        mod_rows = []
        if a.get('mods'):                               # MODS on an added car (EXPERIMENTAL): its build's words and rows
            if rec_src is None:
                raise fl.FeatureError('mod_no_record')
            rec_src, mod_rows = _mods_for_build(mh, rec_src, a['mods'])
        if a.get('siren'):                              # LIGHTS AND SIREN on an added police car (EXPERIMENTAL)
            if rec_src is None:
                raise fl.FeatureError('mod_no_record')
            rec_src = _siren_for_build(rec_src, a['siren'], mh)
        if a.get('police_spec'):                        # POLICE SPEC on an added car (#155)
            if rec_src is None:
                raise fl.FeatureError('no_donor')
            rec_src = _with_spec(rec_src, POLICE_SPEC[mh])
        block = guids.block(1 + len(sh['rows']) if sh else 1 + len(child_specs) + len(mod_rows))
        gguid = g['row']['guid'] if g['row'] is not None else garage_guid[(g['pid'], g['ambient'])]
        # a serial of its own, never the build's configuration hash: no row of the owner's game-written saves has a
        # configuration hash as its serial (1.42.2 to 1.44.1 used the stock build's when free; RED TAG in the notes)
        serial = _fresh32('sgarage/serial/%08x/%d' % (mh, block[0] & M32), serial_taken)
        preset = rec_src.get('preset', 0) if rec_src else 0
        key = 0
        if a['mode'] == 'donor':
            key = _fresh32('sgarage/record/%08x/%d' % (mh, block[0] & M32), key_taken)
            # RECORD NUMBERS: a number no record of the save has (a donor numbered 0, the Rhino Tank's, keeps its 0)
            keep0 = rec_src.get('kind') != 'stock' and _record_num(bytes.fromhex(rec_src.get('hex', ''))) == 0
            records.append((key, rec_src, a['plate'], None if keep0 else _fresh_number(key, num_taken)))
        if sh:
            root = _vehicle_row(block[0], gguid, MODELS[mh]['item'], SPOT[k], SPOT[k], serial, key, PARKED_BITS, g['pid'], preset)
            root.update({V_B3: _s32(sh['n1']), V_A5: _s32(sh['n2'])})
            rows.append(root)
            for idx, (item, slot_h, eq, qty) in enumerate(sh['rows'], 1):
                rows.append(_main_row(block[idx], block[0], item, slot_h, qty=qty, eq=eq))
        else:
            # AIRCRAFT CALLED WITH SCOOTERBROTHERS: the road car's ItemId on the row, everything else the aircraft's own
            inv_mh = a.get('slot_model') or mh
            rows.append(_vehicle_row(block[0], gguid, MODELS[inv_mh]['item'], SPOT[k], SPOT[k], serial, key,
                                     PARKED_BITS if key else 0, g['pid'], preset, owner=a.get('owner', 0)))
        for idx, (item, slot_h, eq) in enumerate(child_specs, 1):
            if item in TRACKER_ITEMS and not WRITE_TRACKERS:
                continue                                # TRACKERS: never written; its GUID stays unused, so the car's
                # other rows keep the GUIDs 1.49.0 gave them, and the car is the 1.49.0 car less exactly its tracker
            rows.append(_main_row(block[idx], block[0], item, slot_h, eq=eq))
        for idx, (item, slot_h, eq) in enumerate(mod_rows, 1 + len(child_specs)):
            rows.append(_main_row(block[idx], block[0], item, slot_h, eq=eq))
        objects.append({'what': 'vehicle', 'add': a, 'rows': rows[first:], 'key': key, 'spot': _spot_id(g['pid'], g['ambient'], k)})
    for u in upgrades:
        if not u['rows_spec']:
            continue
        block = guids.block(len(u['rows_spec']))
        for i, (item, slot_h) in enumerate(u['rows_spec']):
            rows.append(_main_row(block[i], u['guid'], item, slot_h))
    return rows, records, objects


# ---------------------------------------------------------------- writing in place
def _write_inventory(t, v, rows):
    """Append the rows to Lucia's main and vehicles lists, their Items entries and the new ParentGuids, in place.
    Returns (text, the new ParentGuids, the new Items entries, the new main-list rows, the new vehicle rows), each row
    with its parent index set."""
    parents = list(v['parents'])
    index = {g: i for i, g in enumerate(parents)}
    new_parents, items = [], []
    n_main = sum(1 for r in v['rows'] if r['list'] == 1)
    n_veh = sum(1 for r in v['rows'] if r['list'] == 2)
    main, veh = [], []
    for r in rows:
        pg = r['parent_guid']
        if pg not in index:
            index[pg] = len(parents)
            parents.append(pg)
            new_parents.append(pg)
        r[P] = index[pg]
        if r['list'] == 1:
            items.append(((n_main + len(main)) << 4) | 1)
            main.append(r)
        else:
            items.append(((n_veh + len(veh)) << 4) | 2)
            veh.append(r)
    # each append finds its own array again in the current text (money.py's way), so the order doesn't matter
    if new_parents:
        t = money._append(t, 0, money.K_PARENTS, b','.join(b'%d' % g for g in new_parents))
    t = money._append(t, 0, money.K_ITEMS, b','.join(b'%d' % x for x in items))
    if veh:
        k = b'"%s":' % K_VEH.encode()
        vs = t.index(k, money._main(t, 0)) + len(k)
        mem = fl.members(t, vs)
        if tuple(x[0] for x in mem) != VEH_COLUMNS:
            raise fl.FeatureError('garage_layout')
        for key, a, z in reversed(mem):
            toks = [_tok(r[key]) for r in veh]
            if t[a] == ord('['):                        # a bare true/false list
                t = t[:z - 1] + (b',' if z - a > 2 else b'') + b','.join(toks) + t[z - 1:]
            else:
                t = fl.typed_append(t, a, toks)
    if main:
        for key in reversed(MAIN_COLUMNS):
            t = money._append(t, 0, key, b','.join(_tok(r[key]) for r in main))
    return t, new_parents, items, main, veh


def _record_footer(recs):
    """Borrow the terminator footer word from an existing valid vehicle record in the save,
    matching the format verified on PS5; fall back to DEFAULT_FOOTER when no record exists."""
    for rec in reversed(recs):
        raw = _record_raw(rec)
        if raw is not None and record_tlvs(raw) is not None:
            return struct.unpack_from('<I', raw, len(raw) - 8)[0]
    return DEFAULT_FOOTER


def _record_number(key):
    """The 16-bit number a record Save Garage builds carries in its bytes 24-25: the two halves of its record id XORed
    together (never 0). Every record of the owner's game-written saves has a nonzero number there (meaning unknown), and
    1.42.2 to 1.44.1 wrote 0 in every record they built; Neon Tide 0.5.18 sets it the same way for the Tempestas it says
    can be tuned. Aligning with the game, not a proven cure (RED TAG in the module notes)."""
    return (((key >> 16) ^ key) & 0xffff) or 1


def _record_num(raw):
    """The number in a record's bytes 24-25 (RECORD NUMBERS), or None for bytes too short to hold one."""
    return struct.unpack_from('<H', raw, 24)[0] if raw is not None and len(raw) >= 26 else None


def _fresh_number(key, taken):
    """A nonzero 16-bit record number no record of the save has (RECORD NUMBERS): the record id's own number
    (_record_number) when free, else the next free one derived from it, so the same edit of the same save always writes
    the same number. Marks it taken."""
    n, k = _record_number(key), 0
    while n in taken or not n:
        k += 1
        n = J('sgarage/number/%08x/%d' % (key & M32, k)) & 0xffff
    taken.add(n)
    return n


def _with_number(raw, number):
    """(bytes, CRC-32) of a record with `number` in its bytes 24-25, nothing else changed."""
    out = bytearray(raw)
    struct.pack_into('<H', out, 24, number)
    out = bytes(out)
    return out, zlib.crc32(out) & M32


def _stock_record_raw(d, plate=None, footer=DEFAULT_FOOTER, key=None):
    """Build a garage-form packed vehicle record (header + tag-1 parts + tag-7 plate + terminator)
    from a stock, police look or Standout build and return (bytes, CRC-32). With the record id
    (key) the header's bytes 24-25 get _record_number(key), as the game's own records have a number there; without one
    (a check of the build alone) they stay 0."""
    plate = DONOR_BYTES if plate is None else plate
    if not isinstance(plate, bytes) or len(plate) != PLATE_LEN:
        raise fl.FeatureError('verify_failed')
    parts = d.get('parts')
    parts_bytes = struct.pack('<%dI' % len(parts), *parts) if parts is not None else bytes.fromhex(d['parts_hex'])
    if not parts_bytes or len(parts_bytes) % 4 != 0:
        raise fl.FeatureError('verify_failed')
    wc = len(parts_bytes) // 4
    if wc > 0xffff:
        raise fl.FeatureError('verify_failed')
    parts_len = 4 * wc + 4
    total = 42 + len(parts_bytes) + 12 + PLATE_LEN + 12
    out = bytearray(total)
    struct.pack_into('<IIIIII', out, 0, total, 0, 10, 1, d['spec'] & M32, d['model'] & M32)
    struct.pack_into('<H', out, 24, _record_number(key & M32) if key else 0)
    struct.pack_into('<IIII', out, 26, 1, parts_len, 0, wc)
    out[42:42 + len(parts_bytes)] = parts_bytes
    p_at = 42 + len(parts_bytes)
    struct.pack_into('<III', out, p_at, PLATE_TAG, PLATE_LEN, 0)
    out[p_at + 12:p_at + 12 + PLATE_LEN] = plate
    struct.pack_into('<III', out, p_at + 12 + PLATE_LEN, M32, footer & M32, 0)
    raw = bytes(out)
    p = record_plate(raw)
    if p is None or p[0] != 'garage' or p[2] != plate or len(record_words(raw) or ()) != wc:
        raise fl.FeatureError('verify_failed')
    return raw, zlib.crc32(raw) & M32


def _donor_raw(d, plate=None):
    """(bytes, CRC-32) of a donor record as it is written: the 8 plate bytes given, or Save Garage's DONOR_BYTES, in its
    plate TLV in place of the template's SGARAGE (every donor is in the garage form, the plate TLV alone), with the CRC
    worked out again."""
    raw = bytes.fromhex(d['hex'])
    if zlib.crc32(raw) & M32 != d['crc'] or struct.unpack_from('<I', raw, 0)[0] != len(raw):
        raise fl.FeatureError('verify_failed')
    plate = DONOR_BYTES if plate is None else plate
    p = record_plate(raw)
    if p is None or p[0] != 'garage' or not isinstance(plate, bytes) or len(plate) != PLATE_LEN:
        raise fl.FeatureError('verify_failed')
    raw = raw[:p[1]] + plate + raw[p[1] + PLATE_LEN:]
    return raw, zlib.crc32(raw) & M32


def _record_raw_bytes(d, plate=None, footer=DEFAULT_FOOTER, key=None, number=None):
    """(bytes, CRC-32) for either a garagestock stock build (or a police look) or a pre-packed garagedata donor record.
    A donor record keeps the number the game gave it and a built one gets the record id's (_record_number), unless
    `number` is given: then that number (RECORD NUMBERS: an add passes one no record of the save has)."""
    raw, crc = _stock_record_raw(d, plate, footer, key) if d.get('kind') == 'stock' else _donor_raw(d, plate)
    if number is not None:
        raw, crc = _with_number(raw, number)
    if plate is not None and not d.get('keep_plate_words'):
        raw, crc = _drop_plate_words(raw)               # PLATE WORD: the word would override the plate the player chose
        p = record_plate(raw)
        if p is None or p[0] != 'garage' or p[2] != plate or set(record_words(raw) or ()) & gpl.PLATE_TEXT_WORDS:
            raise fl.FeatureError('verify_failed')
    if not WRITE_TRACKERS and set(record_words(raw) or ()) & set(TRACKER_WORDS):
        raise fl.FeatureError('verify_failed')          # TRACKERS: no record Save Garage writes carries a tracker word
    return raw, crc


# Standout models whose game-made cars carry a size-6 trunk row (issue #136: a game-made Kamacho and Caracara 4x4 have
# vehicle_trunk_storage_6 at slotid_trunk, eq False; a Truth & Justice Caracara with that row added kept a stowed bag
# across a save and reload on a PS5). The trunk is the model's, so every standout recipe of these models gets it: the
# Gunrunner and Black Moth Kamacho and the Truth & Justice Caracara. The recipes' own child rows have none.
STANDOUT_TRUNK_6 = frozenset({J('kamacho'), J('caracara4x4')})


def _standout_build(mh, preset, recipe):
    """A Standout Vehicle's generated recipe (standoutdata.RECIPES) as a build _stock_record_raw takes, after checking
    every field of it (STANDOUT VEHICLES in the module notes); invalid_standout when anything is off. A police standout
    (a preset of garagepolicevariants.BY_PRESET) is refused here: it belongs to the Police & emergency section."""
    def hash32(x):
        return type(x) is int and 0 < x < M32

    if not isinstance(recipe, dict) or set(recipe) != {
            'name', 'source', 'item', 'spec', 'saved_preset', 'parts', 'children', 'checksum'}:
        raise fl.FeatureError('invalid_standout')
    m = MODELS.get(mh)
    if (not hash32(mh) or not hash32(preset) or not m or not m['name'] or preset in gpv.BY_PRESET or preset in gpv.BY_KEY
            or mh in HELD_BACK
            or not hash32(recipe['item']) or recipe['item'] != m['item']
            or not hash32(recipe['spec']) or recipe['spec'] != J(m['name'] + '_base_spec')
            or type(recipe['saved_preset']) is not int or recipe['saved_preset'] not in (0, preset)
            or any(not isinstance(recipe[k], str) or not recipe[k].strip() for k in ('name', 'source'))):
        raise fl.FeatureError('invalid_standout')
    parts, children = recipe['parts'], recipe['children']
    # TRACKERS: no tracker word, no non-spawnable marker (OMITTED_PARTS), as for every car Save Garage adds
    if (not isinstance(parts, tuple) or not 0 < len(parts) <= 0xffff
            or any(not hash32(word) or word in OMITTED_PARTS or word in standout.TRACKER_PARTS for word in parts)
            or not isinstance(children, tuple) or len(children) > ITEM_BUDGET):
        raise fl.FeatureError('invalid_standout')
    slots = {S_PROPERTY, S_AMBIENT, S_GARAGE, *SPOT, standout.tracker_slot(m['name'])}
    for child in children:
        if not isinstance(child, tuple) or len(child) != 3:
            raise fl.FeatureError('invalid_standout')
        item, slot, eq = child
        # TRACKERS: no vehiclemod_*_tracker row and nothing at the model's tracker slot
        if (not hash32(item) or not hash32(slot) or type(eq) is not bool or slot in slots
                or item in TRACKER_ITEMS or item in standout.TRACKER_ITEMS
                or (slot == S_REGISTRATION and (item != REGISTRATION_ITEM or not eq))
                or (slot == S_TRUNK and (item not in TRUNK_ITEM.values() or eq))):
            raise fl.FeatureError('invalid_standout')
        slots.add(slot)
    if type(recipe['checksum']) is not int or recipe['checksum'] != standout.checksum(mh, preset, recipe):
        raise fl.FeatureError('invalid_standout')
    # TRUNKS OF ADDED CARS (1.57.0): every recipe of a model whose trunk is known gets that trunk when it has none
    trunk = MODELS[mh]['trunk'] or (6 if mh in STANDOUT_TRUNK_6 else None)
    if trunk and not any(slot == S_TRUNK for _, slot, _ in children):
        children += ((TRUNK_ITEM[trunk], S_TRUNK, False),)
    return {'kind': 'stock', 'key': preset, 'model': mh, 'preset': recipe['saved_preset'], 'spec': recipe['spec'],
            'config': 0, 'parts': parts, 'children': children, 'name': recipe['name'], 'source': recipe['source'],
            'words': len(parts), 'bytes': 42 + 4 * len(parts) + 12 + PLATE_LEN + 12,
            'upgrades': [k for k, u in UPGRADES.items() if u['word'] in parts], 'note': 'Standout Vehicle: %s' % recipe['name']}


def _write_records(t, records, footer=DEFAULT_FOOTER):
    a, z = fl.walk(t, fl.CODE, fl.key(SEC_VEH), K_RECORDS)
    toks = []
    for rec in records:                                 # (key, build, plate, number); a number may be left out (None)
        key, d, plate, number = (tuple(rec) + (None,))[:4]
        raw, crc = _record_raw_bytes(d, plate, footer, key, number)
        toks.append(b'{"%s":%d,"%s":1,"%s":%d,"%s":{"$content":"char_array","$data":[%s]}}' % (
            K_REC_ID.encode(), key, K_REC_VER.encode(), K_REC_CRC.encode(), crc, K_REC_BYTES.encode(),
            b','.join(b'%d' % x for x in raw)))
    return t[:z - 1] + (b',' if z - a > 2 else b'') + b','.join(toks) + t[z - 1:]


def _write_unlock(s, changes):
    """changes: {section index: [(position, old, new)]} -> the states spliced into each section's list."""
    for n, edits in changes.items():
        t = s.secs[n]
        mem = {k: a for k, a, _ in fl.members(t, fl.walk(t, fl.CODE, fl.key(s.ents[n][0]))[0])}
        span, toks = fl.typed_values(t, mem[K_UNLOCK_STATES])
        if span is None:
            raise fl.FeatureError('verify_failed')
        toks = list(toks)
        for pos, old, new in edits:
            if toks[pos] != b'%d' % old:
                raise fl.FeatureError('verify_failed')
            toks[pos] = b'%d' % new
        s.secs[n] = t[:span[0]] + b','.join(toks) + t[span[1]:]


def _ledger(t):
    return json.loads(t)[SCRIPT][fl.key(SEC_LEDGER)]['$0x45a134ec']


def _write_ledger(t, entries, drop):
    a, z = fl.walk(t, SCRIPT, fl.key(SEC_LEDGER), '$0x45a134ec', money.LEDGER_CHECKING)
    els = fl.elements(t, a)
    keep = [t[x:y] for x, y in els[drop:]]
    return t[:a + 1] + b','.join(keep + entries) + t[z - 1:]


def _ledger_entry(entry_id, balance):
    return (b'{"$0x9d8e7980":%d,"$0x6d0bd92f":%d,"$0xf0e40798":{"$data":"0x00000000"},"$0x37f7ebed":{"$data":"0x00000000"},'
            b'"$0xd876c338":{"$data":"0x%08x"},"$0xcfcdc72c":0,"$0x706a1287":%d,"$0xa662d8be":0,"$0x818f6f6d":%d}' % (
                entry_id, LUCIA, REAL_ESTATE, REAL_ESTATE_X706, balance))


# ---------------------------------------------------------------- checking the result
def _expected_inventory(v, main, veh, new_parents, items):
    exp = copy.deepcopy(v['inv'])

    def push(obj, key, vals):
        if not vals:
            return
        x = obj[key]
        if isinstance(x, list):
            x.extend(vals)
        else:
            x.setdefault('$data', []).extend(vals)
    for key in MAIN_COLUMNS:
        push(exp[money.K_MAIN], key, [r[key] for r in main])
    for key in VEH_COLUMNS:
        push(exp[K_VEH], key, [r[key] for r in veh])
    push(exp, money.K_ITEMS, items)
    push(exp, money.K_PARENTS, new_parents)
    return exp


def _verify_inventory(t_new, v, exp):
    p2 = fl.payload(t_new, SEC_INV)
    invs2 = p2.get(K_INVS)
    if not isinstance(invs2, list) or len(invs2) != len(v['invs']) or invs2[0] != exp or invs2[1:] != v['invs'][1:]:
        raise fl.FeatureError('verify_failed')
    if {k: x for k, x in p2.items() if k != K_INVS} != {k: x for k, x in v['payload'].items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    _view(t_new)                                        # every rule the game keeps still holds


# ---------------------------------------------------------------- removing a vehicle (the exact inverse of add)
def _locate_vehicle(v, r, main_garage):
    """(where, spot) of one vehicle row. where: 'garage' | 'exclusive' | 'impound' | 'storage'. spot: (property,
    ambient, index) when the car stands in a spot, the same spot read() shows for it, else None."""
    par = v['by_guid'].get(r['parent_guid'])
    c = r['cols']
    if par is not None and par['slot'] == S_GARAGE:
        cont = v['by_guid'].get(par['parent_guid'])
        prop = v['by_guid'].get(cont['parent_guid']) if cont else None
        if prop is not None and PROPERTIES.get(prop['item'], {}).get('kind') == 'impound':
            return 'impound', None
        if prop is not None and r['slot'] in SPOT_INDEX:
            return 'garage', (prop['item'], cont['slot'] == S_AMBIENT, SPOT_INDEX[r['slot']])
        return 'garage', None
    if par is v['exclusive']:
        if c[V_PROP] and (c[V_PARK] & M32) in SPOT_INDEX:
            pid = c[V_PROP] & M32
            return 'exclusive', (pid, (pid, False) not in main_garage and (pid, True) in main_garage, SPOT_INDEX[c[V_PARK] & M32])
        return 'exclusive', None
    return ('impound' if c[V_IMPOUND] else 'storage'), None


def _subtree(v, guid):
    """The vehicle row at `guid` and all its parts (every descendant), by walking the inventory's parent links. These
    are the rows add would have written for the car (the vehicle row and, under it, its trunk, kit, registration and
    mod rows), the rows remove takes out."""
    rows, seen, stack = [v['by_guid'][guid]], {guid}, [guid]
    while stack:
        g = stack.pop()
        for c in v['kids'].get(g, ()):
            if c['guid'] not in seen:
                seen.add(c['guid'])
                rows.append(c)
                stack.append(c['guid'])
    return rows


def _col_span(t, cvs, cve):
    """(inner data span, [token bytes], is a bare true/false list) of one inventory column's value at t[cvs:cve],
    whether a typed array object {"$content":..,"$data":[..]} or a bare [true,false,..] list."""
    if t[cvs] == ord('['):                              # a bare true/false list (the equipped flags)
        inner = t[cvs + 1:cve - 1]
        return (cvs + 1, cve - 1), (inner.split(b',') if inner else []), True
    span, toks = fl.typed_values(t, cvs)
    if span is None:                                    # a typed array with no $data: only an empty column, which a dropped row can't be in
        raise fl.FeatureError('verify_failed')
    return span, list(toks), False


def _remove_layout(v, removed):
    """The bookkeeping both the splice and the expected post-state use, worked out once from the rows to drop: per list
    the dropped positions and the kept rows in order, the ParentGuids kept (old order) with their new indices, and the
    new Items array (each entry's position re-numbered, the dropped rows' entries gone, the order kept)."""
    drop_pos = {}
    for r in removed:
        drop_pos.setdefault(r['list'], set()).add(r['pos'])
    kept_rows = {li: [r for r in v['rows'] if r['list'] == li and r['pos'] not in drop_pos.get(li, ())]
                 for li in range(1, len(LISTS) + 1)}

    def new_pos(li, p):
        return p - sum(1 for x in drop_pos.get(li, ()) if x < p)

    kept_guids = {r['parent_guid'] for rows in kept_rows.values() for r in rows}
    new_parents = [g for g in v['parents'] if g in kept_guids]
    new_parent_index = {g: i for i, g in enumerate(new_parents)}
    new_items = [(new_pos(it & 0xf, it >> 4) << 4) | (it & 0xf) for it in v['items'] if (it >> 4) not in drop_pos.get(it & 0xf, ())]
    return {'drop_pos': drop_pos, 'kept_rows': kept_rows, 'new_parents': new_parents,
            'new_parent_index': new_parent_index, 'new_items': new_items}


def _col_set(obj, key, newlist):
    """Put a new value list into one column of a parsed inventory list (a bare list, or a typed array's $data)."""
    x = obj[key]
    if isinstance(x, list):
        obj[key] = newlist
    else:
        x['$data'] = newlist


def _p_changed(v, lay, li):
    return any(lay['new_parent_index'][r['parent_guid']] != r['parent'] for r in lay['kept_rows'][li])


def _expected_after_remove(v, lay):
    """The parsed Lucia inventory the splice must produce: the kept rows only, ParentGuids compacted and the parent
    indices and Items re-numbered to match. Built from the parsed values (the splice is built from the text), so the
    two are independent and _verify_inventory refuses unless they agree."""
    exp = copy.deepcopy(v['inv'])
    for li, L in enumerate(LISTS, 1):
        dropped, kept = lay['drop_pos'].get(li), lay['kept_rows'][li]
        if not dropped and not _p_changed(v, lay, li):
            continue
        obj = exp[L]
        for key in list(obj):
            cur = obj[key]
            vals = cur if isinstance(cur, list) else cur['$data']
            if key == P:
                _col_set(obj, key, [lay['new_parent_index'][r['parent_guid']] for r in kept])
            elif dropped:
                _col_set(obj, key, [vals[r['pos']] for r in kept])
    _col_set(exp, money.K_ITEMS, lay['new_items'])
    _col_set(exp, money.K_PARENTS, lay['new_parents'])
    return exp


def _remove_inventory(t, v, lay):
    """Lucia's inventory with the dropped rows spliced out of her main and vehicle lists, their Items entries and the
    freed ParentGuids gone, and the parent indices and Items re-numbered: every kept value stays the exact bytes the
    game wrote (the dropped tokens are removed, the rest joined again), so other bytes are untouched."""
    a_invs, _ = fl.walk(t, fl.CODE, fl.key(SEC_INV), K_INVS)
    inv0 = fl.elements(t, a_invs)[0][0]
    mem = {k: (vs, ve) for k, vs, ve in fl.members(t, inv0)}
    edits = []
    for li, L in enumerate(LISTS, 1):
        dropped, kept = lay['drop_pos'].get(li), lay['kept_rows'][li]
        if not dropped and not _p_changed(v, lay, li):
            continue
        for key, cvs, cve in fl.members(t, mem[L][0]):
            (s0, s1), toks, _bare = _col_span(t, cvs, cve)
            if key == P:
                newtoks = [b'%d' % lay['new_parent_index'][r['parent_guid']] for r in kept]
            elif dropped:
                newtoks = [toks[r['pos']] for r in kept]
            else:
                continue                                # only the parent index moved on this list
            edits.append((s0, s1, b','.join(newtoks)))
    (is0, is1), _it, _b = _col_span(t, *mem[money.K_ITEMS])
    edits.append((is0, is1, b','.join(b'%d' % x for x in lay['new_items'])))
    (ps0, ps1), ptoks, _b = _col_span(t, *mem[money.K_PARENTS])
    keep = set(lay['new_parents'])
    edits.append((ps0, ps1, b','.join(tok for g, tok in zip(v['parents'], ptoks) if g in keep)))
    for s0, s1, new in sorted(edits, key=lambda e: -e[0]):   # from the end, so earlier spans stay valid
        t = t[:s0] + new + t[s1:]
    return t


def _remove_records(t, recs, drop):
    """The Vehicles section with the records at the indices in `drop` spliced out: the kept records stay the exact
    bytes they were (the array rebuilt from their slices), nothing else touched."""
    a, z = fl.walk(t, fl.CODE, fl.key(SEC_VEH), K_RECORDS)
    els = fl.elements(t, a)
    if len(els) != len(recs):
        raise fl.FeatureError('verify_failed')
    kept = [t[s:e] for i, (s, e) in enumerate(els) if i not in drop]
    return t[:a + 1] + b','.join(kept) + t[z - 1:]


def _zeroed(t, s0, s1):
    """The element t[s0:s1] (one object of a tracking list) with every value as the game writes it in an entry that
    names no vehicle: integers 0, booleans false, a 64-bit {"$data": "0x..."} all zeros. Anything else (a nested list,
    text) is not a shape a game-written empty entry has: verify_failed."""
    out, last = [], s0
    for _k, vs, ve in fl.members(t, s0):
        raw = t[vs:ve]
        if re.fullmatch(rb'-?[0-9]+', raw):
            new = b'0'
        elif raw in (b'true', b'false'):
            new = b'false'
        elif re.fullmatch(rb'\{"\$data":"0x[0-9a-fA-F]{16}"\}', raw):
            new = b'{"$data":"0x0000000000000000"}'
        else:
            raise fl.FeatureError('verify_failed')
        out += [t[last:vs], new]
        last = ve
    return b''.join(out + [t[last:s1]])


def _clean_tracking(t, drop_serials):
    """ScriptVehicleTracking (39f9d084) without the removed cars' serials (pull request #86, NexusRisen; rewritten on
    merge to the forms the game writes, K_TRACK_* above): a car named in the personal-vehicle, impound or world-position
    lists loses its entry there (the impound list's only entry becomes the game's all-zero one), a character's last
    driven car becomes -1, and the one-entry list dc7073fc becomes all zero. Returns (new bytes, changed). Refused with
    vehicle_active, nothing written, when the car is the only personal vehicle or its removal would leave the world
    positions empty: no game-written save has either list empty, so the player switches cars in the game first.
    verify_failed when the section isn't shaped as above or the result isn't the old section less exactly those."""
    if not drop_serials:
        return t, False
    try:
        doc = json.loads(t)
        wrap = doc[SCRIPT][fl.key(SEC_TRACK)][K_TRACK_WRAP]
    except (KeyError, ValueError, TypeError):
        return t, False
    if not isinstance(wrap, dict):
        return t, False
    sec_k = fl.key(SEC_TRACK)
    exp = copy.deepcopy(doc)
    exp_wrap = exp[SCRIPT][sec_k][K_TRACK_WRAP]

    def hit(x):
        sv = x.get(K_TRACK_SERIAL) if isinstance(x, dict) else None
        return isinstance(sv, int) and not isinstance(sv, bool) and (sv & M32) in drop_serials

    edits = []
    for lk in (K_TRACK_PERSONAL, K_TRACK_IMPOUND, K_TRACK_ONE, K_TRACK_LAST, K_TRACK_WORLD):
        arr = wrap.get(lk)
        if not isinstance(arr, list):
            continue
        idx = [i for i, x in enumerate(arr) if hit(x)]
        if not idx:
            continue
        a, z = fl.walk(t, SCRIPT, sec_k, K_TRACK_WRAP, lk)
        els = fl.elements(t, a)
        if len(els) != len(arr):
            raise fl.FeatureError('verify_failed')
        if lk == K_TRACK_LAST:                          # one entry per character: -1 names no car
            for i in idx:
                mem = {k: (vs, ve) for k, vs, ve in fl.members(t, els[i][0])}
                if K_TRACK_SERIAL not in mem:
                    raise fl.FeatureError('verify_failed')
                edits.append((*mem[K_TRACK_SERIAL], b'-1'))
                exp_wrap[lk][i][K_TRACK_SERIAL] = -1
        elif lk == K_TRACK_ONE or (lk == K_TRACK_IMPOUND and len(idx) == len(arr)):
            if len(arr) != 1:                           # dc7073fc is always one entry; an impound list emptied of more
                raise fl.FeatureError('verify_failed' if lk == K_TRACK_ONE else 'vehicle_active')   # than one: unseen
            new = _zeroed(t, *els[0])
            edits.append((*els[0], new))
            exp_wrap[lk][0] = json.loads(new)
        else:                                           # the personal vehicles, the impound list, the world positions
            if len(idx) == len(arr):
                raise fl.FeatureError('vehicle_active')
            kept = [t[s0:s1] for i, (s0, s1) in enumerate(els) if i not in idx]
            edits.append((a + 1, z - 1, b','.join(kept)))
            exp_wrap[lk] = [x for i, x in enumerate(arr) if i not in idx]
    if not edits:
        return t, False
    for s0, s1, new in sorted(edits, key=lambda x: -x[0]):
        t = t[:s0] + new + t[s1:]
    if json.loads(t) != exp:
        raise fl.FeatureError('verify_failed')
    return t, True


def _apply_removes(b, req):
    """Take out every car named by req['remove'] and the car each req['replace'] names, in one inventory and one
    Vehicles-section write. Returns (new bytes, log, freed) where freed[target id] is ('ok', spot) for a car taken out
    of a garage spot, ('ok', None) for one taken from elsewhere, or ('absent', None) when no car matched (a clean
    no-op, so removing a car that isn't there changes nothing). Refuses (nothing written) with record_shared (the
    record is used by more than this car), remove_unsupported (a part outside the main and vehicle lists, which no
    game-written save has), bad_spot (a replace whose car isn't standing in a garage spot), bad_request (one car named
    by remove and by replace under different names) or vehicle_active (_clean_tracking)."""
    s = fl.Save(b)
    t = s.text(SEC_INV)
    v = _view(t)
    main_garage = {(g['pid'], g['ambient']) for g in _garages(v)}
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    refs = Counter()                                    # how many vehicle rows (any inventory) use each SaveKey
    for inv in v['invs']:
        obj = (inv.get(K_VEH) or {}) if isinstance(inv, dict) else {}
        refs.update(x & M32 for x in (obj.get(V_KEY) or {}).get('$data', []) if isinstance(x, int) and x & M32)
    rec_by_id = {}
    for i, rec in enumerate(recs):
        if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
            rec_by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
    descs = [dict(d, need_spot=False) for d in req['remove']] + \
            [dict(rep['target'], tid=rep['tid'], need_spot=True) for rep in req['replace']]
    freed, chosen, picked, remove_guids, replace_guids = {}, [], set(), set(), set()
    for d in descs:
        row = None
        for r in v['vehicles']:
            if d['kind'] == 'key':
                if (r['cols'][V_KEY] & M32) == d['val']:
                    row = r
                    break
            elif d['kind'] == 'guid':
                if (r['guid'] & M64) == d['val']:
                    row = r
                    break
            elif _locate_vehicle(v, r, main_garage)[1] == d['val']:
                row = r
                break
        if row is None:
            freed[d['tid']] = ('absent', None)
            continue
        where, spot = _locate_vehicle(v, row, main_garage)
        if d['need_spot']:
            if where != 'garage' or spot is None:
                raise fl.FeatureError('bad_spot')       # replace puts a car in a garage spot: its car must stand in one
            if row['guid'] in remove_guids or row['guid'] in replace_guids:
                raise fl.FeatureError('bad_request')    # same car named by different idents for remove and replace
            replace_guids.add(row['guid'])
        else:
            remove_guids.add(row['guid'])
        freed[d['tid']] = ('ok', spot)
        if row['guid'] not in picked:
            picked.add(row['guid'])
            chosen.append((row, spot, where))
    if not chosen:
        return b, [], freed
    removed, drop_recs, log, seen, removed_serials = [], set(), [], set(), set()
    for row, spot, where in chosen:
        for r in _subtree(v, row['guid']):
            if r['list'] not in (1, 2):
                raise fl.FeatureError('remove_unsupported')
            if id(r) not in seen:
                seen.add(id(r))
                removed.append(r)
        key = row['cols'][V_KEY] & M32
        ser = row['cols'][V_SERIAL] & M32
        if ser:
            removed_serials.add(ser)
        hits = rec_by_id.get(key, []) if key else []
        if key:
            if refs[key] != 1 or len(hits) > 1:
                raise fl.FeatureError('record_shared')
            if hits:
                drop_recs.add(hits[0])
        mh, _, _ = _display_model(row, recs, rec_by_id)
        par = v['by_guid'].get(row['parent_guid'])
        loc = ('%s, spot %d' % (property_label(spot[0]), spot[2] + 1)) if spot else \
              'phone list' if where == 'storage' and par is not None and par['item'] == VEHICLE_STORAGE_POOL else \
              'personal vehicle' if where == 'storage' else \
              'impounded' if where == 'impound' else \
              'edition car' if where == 'exclusive' else where
        log.append({'what': 'garage', 'step': 'remove', 'model': fl.hexid(mh) if mh is not None else None,
                    'guid': '%016x' % (row['guid'] & M64),
                    'key': fl.hexid(key) if key else None, 'record': bool(hits),
                    'label': 'Vehicle removed: %s (%s)' % (model_label(mh) if mh is not None else fl.hexid(row['item']), loc),
                    'from': 'parked' if spot else where, 'to': 'removed',
                    'spot': _spot_id(*spot) if spot else None, 'rows': len(_subtree(v, row['guid']))})
    lay = _remove_layout(v, removed)
    t2 = _remove_inventory(t, v, lay)
    _verify_inventory(t2, v, _expected_after_remove(v, lay))
    s.set_text(SEC_INV, t2)
    if drop_recs:
        vt = s.text(SEC_VEH)
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        vt2 = _remove_records(vt, old, drop_recs)
        whole2 = fl.payload(vt2, SEC_VEH)
        if whole2[K_RECORDS] != [r for i, r in enumerate(old) if i not in drop_recs] or \
                {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
            raise fl.FeatureError('verify_failed')
        s.set_text(SEC_VEH, vt2)
    kept_serials = {r['cols'][V_SERIAL] & M32 for r in lay['kept_rows'][2] if r['cols'][V_SERIAL] & M32}
    drop_serials = removed_serials - kept_serials
    if drop_serials:
        try:
            tt = s.text(SEC_TRACK)
        except money.SaveError:
            tt = None
        if tt is not None:
            tt2, changed = _clean_tracking(tt, drop_serials)
            if changed:
                s.set_text(SEC_TRACK, tt2)
    return s.build(), log, freed


# ---------------------------------------------------------------- removing a garage (REMOVING A GARAGE; GitHub #313)
UNOWN_WHY = {
    'safehouse': 'a story safehouse: the story gives it',
    'story': 'a story property: the story gives it',
    'story_given': 'the story gives this garage, Vice City Real Estate doesn’t sell it',
    'edition': 'an edition garage: it comes with the edition',
    'impound': 'an impound lot: every save has it',
    'unavailable': 'a garage the game never puts on sale',
    'not_sold': 'Vice City Real Estate doesn’t sell it',
}
UNOWN_ORIGIN_WHY = {
    'bought': 'bought in the game: the price isn’t refunded and it isn’t tested that the website sells it again',
    'unknown': 'the save doesn’t show who gave it, so it may have been bought in the game',
}


def _unown_refusal(pid):
    """Why a property can't be removed (a key of UNOWN_WHY), or None for a Vice City Real Estate garage."""
    p = PROPERTIES[pid]
    if p['kind'] in ('safehouse', 'story', 'edition', 'impound', 'unavailable'):
        return p['kind']
    if p['storyGiven']:
        return 'story_given'
    if not p['sold'] or p['kind'] != 'garage':
        return 'not_sold'
    return None


def _sg_entry(entry):
    """True for a $0 Vice City Real Estate entry exactly as properties.give writes it (_ledger_entry)."""
    if not isinstance(entry, dict) or not isinstance(entry.get(money.K_ENTRY), int) or \
            not isinstance(entry.get(money.K_BALANCE), int):
        return False
    return entry == json.loads(_ledger_entry(entry[money.K_ENTRY], entry[money.K_BALANCE]))


def _real_estate_entry(entry):
    return isinstance(entry, dict) and (entry.get('$0xd876c338') or {}).get('$data') == '0x%08x' % REAL_ESTATE


def _ledger_or_none(s):
    """(the ledger section's text, its book) or (None, None) when the save has no ledger the way the game writes it."""
    try:
        lt = s.text(SEC_LEDGER)
        book = _ledger(lt)
    except (money.SaveError, KeyError, ValueError, TypeError):
        return None, None
    return (lt, book) if isinstance(book, dict) and isinstance(book.get(money.LEDGER_CHECKING), list) else (None, None)


def _ledger_evidence(book):
    """The checking list's Vice City Real Estate entries: {'zero': [Save Garage's $0 entries], 'paid': [entries with a
    price], 'complete': the list never dropped an entry (it holds fewer than LEDGER_CAP)}. No ledger: nothing known."""
    if book is None:
        return {'zero': [], 'paid': [], 'complete': False, 'entries': None}
    checking = [e for e in book.get(money.LEDGER_CHECKING) or () if isinstance(e, dict)]
    zero = [e for e in checking if _sg_entry(e)]
    paid = [e for e in checking if _real_estate_entry(e) and isinstance(e.get(money.K_DELTA), int) and e[money.K_DELTA] < 0]
    return {'zero': zero, 'paid': paid, 'complete': len(checking) < LEDGER_CAP, 'entries': len(checking)}


def _property_block(o, p):
    """(first low GUID, size) when the property's rows sit at the GUID offsets of its layout, else None."""
    g = o['row']['guid'] & M64
    for c, (_cont, _cslot, coff, gitem, goff) in zip(o['containers'], p['containers']):
        if c['row']['guid'] & M64 != g + coff:
            return None
        if gitem is not None and (c['garage'] is None or c['garage']['guid'] & M64 != g + goff):
            return None
    size = 1 + max([c[2] for c in p['containers']] + [c[4] for c in p['containers'] if c[4] is not None] + [0])
    return g & M32, size


def _sg_given(v, ctx):
    """The owned properties whose rows sit in a block of GUIDs Save Garage allocated (_Guids): the first property of a
    give exactly GUID_GAP above the highest GUID in use then (or GUID_GAP + 1 above a gap's edge, _Guids' fallback), the
    others of that give back to back after it."""
    hi = v['own_hi']
    used = sorted({g & M32 for g in ctx['guids'] if (g & M64) >> 32 == hi})
    blocks = {}
    for pid, o in v['owned'].items():
        p = PROPERTIES.get(pid)
        if p is None or not o['shape_ok'] or (o['row']['guid'] & M64) >> 32 != hi:
            continue
        blk = _property_block(o, p)
        if blk is not None:
            blocks[blk[0]] = (pid, blk[1])
    ends = {lo + size: lo for lo, (_pid, size) in blocks.items()}
    out = set()
    for lo, (pid, _size) in blocks.items():
        s, seen = lo, set()
        while s in ends and s not in seen:
            seen.add(s)
            s = ends[s]
        i = bisect.bisect_left(used, s)
        if i and s - used[i - 1] in (GUID_GAP, GUID_GAP + 1):
            out.add(pid)
    return out


def _garage_origins(v, ctx, ev):
    """{property: (origin, evidence)} for every owned Vice City Real Estate garage (WHO GAVE IT in the module notes):
    origin 'given' (Save Garage or another editor gave it; nothing was paid), 'bought' or 'unknown'."""
    owned = [pid for pid in v['owned'] if pid in PROPERTIES and _unown_refusal(pid) is None]
    sig = _sg_given(v, ctx)
    rest = [pid for pid in owned if pid not in sig]
    out = {}
    for pid in owned:
        if pid in sig:
            out[pid] = ('given', 'guids')
        elif ev['zero'] and len(ev['zero']) >= len(owned):
            out[pid] = ('given', 'zero_entries')
        elif ev['complete'] and not ev['paid']:
            out[pid] = ('given', 'full_history')
        elif ev['complete'] and not ev['zero'] and len(ev['paid']) >= len(rest):
            out[pid] = ('bought', 'paid_entries')
        else:
            out[pid] = ('unknown', None)
    return out


def _cars_naming(v, pid, sub, recs, rec_by_id):
    """The vehicle rows that stand in the property's garages (under its rows) or name it in their Properties column,
    each as {'model', 'label', 'key', 'guid', 'where', 'spot'} for the refusal and the page."""
    main_garage = {(g['pid'], g['ambient']) for g in _garages(v)}
    out = []
    for r in v['vehicles']:
        if r['parent_guid'] not in sub and (r['cols'][V_PROP] & M32) != pid:
            continue
        where, spot = _locate_vehicle(v, r, main_garage)
        mh, _m, _sm = _display_model(r, recs, rec_by_id)
        par = v['by_guid'].get(r['parent_guid'])
        place = ('spot %d' % (spot[2] + 1)) if spot and spot[0] == pid else \
            ('%s, spot %d' % (property_label(spot[0]), spot[2] + 1)) if spot else \
            'phone list' if where == 'storage' and par is not None and par['item'] == VEHICLE_STORAGE_POOL else \
            'personal vehicle' if where == 'storage' else 'impounded' if where == 'impound' else \
            'edition car' if where == 'exclusive' else where
        key = r['cols'][V_KEY] & M32
        out.append({'model': fl.hexid(mh) if mh is not None else None,
                    'label': model_label(mh) if mh is not None else fl.hexid(r['item']),
                    'key': fl.hexid(key) if key else None, 'guid': '%016x' % (r['guid'] & M64),
                    'where': where, 'place': place, 'spot': _spot_id(*spot) if spot else None})
    return out


def _unown_plan(v, recs, pid, origins=None):
    """What removing one owned property would do, or why it can't: {'removable', 'why' (a refusal code or None),
    'detail', 'origin', 'evidence', 'cars', 'rows' (the inventory rows that go)}."""
    p = PROPERTIES[pid]
    o = v['owned'][pid]
    why = _unown_refusal(pid)
    origin, evidence = (origins or {}).get(pid, (None, None))
    rec_by_id = {}
    for i, rec in enumerate(recs):
        if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
            rec_by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
    rows = _subtree(v, o['row']['guid'])
    sub = {r['guid'] for r in rows}
    cars = _cars_naming(v, pid, sub, recs, rec_by_id)
    layout = 1 + len(p['containers']) + sum(1 for c in p['containers'] if c[3] is not None)
    # the rows that go: the property's own (never a car's, nor a part under a car: a garage with a car is refused)
    car_rows = {r['guid'] for c in v['vehicles'] if c['parent_guid'] in sub for r in _subtree(v, c['guid'])}
    own = [r for r in rows if r['guid'] not in car_rows]
    plan = {'removable': False, 'why': None, 'detail': None, 'origin': origin, 'evidence': evidence, 'cars': cars,
            'rows': own}
    label = property_label(pid)
    if why is not None:
        plan.update(why='not_removable', detail='%s: %s' % (label, UNOWN_WHY[why]))
    elif not o['shape_ok'] or len(own) != layout or any(r['list'] != 1 for r in own):
        plan.update(why='garage_layout', detail='%s: its rows are not the game’s layout' % label)
    elif origin != 'given':
        plan.update(why='not_given_by_save_garage', detail='%s: %s' % (label, UNOWN_ORIGIN_WHY.get(origin, UNOWN_ORIGIN_WHY['unknown'])))
    elif cars:
        plan.update(why='garage_has_cars', detail='%s: %s' % (label, ', '.join('%s (%s)' % (c['label'], c['place']) for c in cars)))
    else:
        plan['removable'] = True
    return plan


def _write_ledger_drop(t, drop_ids):
    """The ledger section with the checking entries whose EntryId is in drop_ids spliced out; the others stay the exact
    bytes they were."""
    a, z = fl.walk(t, SCRIPT, fl.key(SEC_LEDGER), '$0x45a134ec', money.LEDGER_CHECKING)
    els = fl.elements(t, a)
    book = _ledger(t)
    checking = book[money.LEDGER_CHECKING]
    if len(els) != len(checking):
        raise fl.FeatureError('verify_failed')
    keep = [t[x:y] for (x, y), e in zip(els, checking) if not (isinstance(e, dict) and e.get(money.K_ENTRY) in drop_ids)]
    return t[:a + 1] + b','.join(keep) + t[z - 1:]


def _apply_unown(b, req):
    """REMOVING A GARAGE: each property of req['unown'] the save owns taken back out (the inverse of properties.give):
    its rows, its Items and ParentGuids entries, propertiesowned - 1 and, with req['ledger'], one $0 Real Estate entry.
    The unlock state stays. Refuses, nothing written, with what _unown_plan says; a property the save doesn't own is
    skipped. Returns (new bytes, log)."""
    s = fl.Save(b)
    t = s.text(SEC_INV)
    v = _view(t)
    targets = [pid for pid in req['unown'] if pid in v['owned']]
    log = [{'what': 'garage', 'step': 'property_remove', 'property': fl.hexid(pid), 'skipped': 'not_owned',
            'label': 'Garage removal skipped: %s is not owned' % property_label(pid), 'from': '', 'to': 'not owned'}
           for pid in req['unown'] if pid not in v['owned']]
    if not targets:
        return b, log
    ctx = _context(s, v)
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    lt, book = _ledger_or_none(s)
    ev = _ledger_evidence(book)
    origins = _garage_origins(v, ctx, ev)
    plans = {}
    for pid in targets:
        plan = _unown_plan(v, recs, pid, origins)
        if not plan['removable']:
            raise fl.FeatureError(plan['why'], plan['detail'])
        plans[pid] = plan
    removed = [r for pid in targets for r in plans[pid]['rows']]
    lay = _remove_layout(v, removed)
    t2 = _remove_inventory(t, v, lay)
    _verify_inventory(t2, v, _expected_after_remove(v, lay))
    s.set_text(SEC_INV, t2)
    freed_parents = [g for g in v['parents'] if g not in set(lay['new_parents'])]
    entries = {}
    for pid in targets:
        p = PROPERTIES[pid]
        rows = plans[pid]['rows']
        origin, evidence = origins[pid]
        hits = ctx['unlock'].get(pid) or []
        entries[pid] = {
            'what': 'garage', 'step': 'property_remove', 'property': fl.hexid(pid), 'kind': p['kind'],
            'label': 'Garage removed (experimental): ' + property_label(pid), 'from': 'owned', 'to': 'not owned',
            'experimental': True, 'tested': False, 'origin': origin, 'evidence': evidence,
            'rows': [{'guid': '%016x' % (r['guid'] & M64), 'item': fl.hexid(r['item']), 'slot': fl.hexid(r['slot']),
                      'what': 'property' if r is rows[0] else 'garage' if r['slot'] == S_GARAGE else 'container'} for r in rows],
            'parents': ['%016x' % (g & M64) for g in freed_parents if g in {r['guid'] for r in rows}],
            'catalog': {'section': fl.hexid(hits[0][1]), 'state': hits[0][3], 'kept': True} if len(hits) == 1 else None,
            'counted': p['counted'], 'ledger': None}
    # stats: propertiesowned - 1 a counted garage
    st = fl.Stats(s.text(fl.STATS))
    counted = sum(1 for pid in targets if PROPERTIES[pid]['counted'])
    if counted:
        old = st.value('propertiesowned')
        if isinstance(old, int) and not isinstance(old, bool) and old >= counted:
            st.set('propertiesowned', 0, old - counted, 'Properties owned')
    # the ledger: one $0 Real Estate entry each, the newest first
    if req['ledger'] and ev['zero'] and lt is not None:
        zero = sorted(ev['zero'], key=lambda e: -e[money.K_ENTRY])[:len(targets)]
        drop = {e[money.K_ENTRY] for e in zero}
        lt2 = _write_ledger_drop(lt, drop)
        book2 = _ledger(lt2)
        want = [e for e in book[money.LEDGER_CHECKING] if not (isinstance(e, dict) and e.get(money.K_ENTRY) in drop)]
        if book2[money.LEDGER_CHECKING] != want or {k: x for k, x in book2.items() if k != money.LEDGER_CHECKING} != \
                {k: x for k, x in book.items() if k != money.LEDGER_CHECKING}:
            raise fl.FeatureError('verify_failed')
        s.set_text(SEC_LEDGER, lt2)
        for pid, e in zip(targets, zero):
            entries[pid]['ledger'] = {'entry': e[money.K_ENTRY], 'amount': 0, 'balance': e[money.K_BALANCE]}
    for pid in targets:
        x = entries[pid]
        log.append(x)
        for r in x['rows']:
            log.append({'what': 'garage', 'step': 'property_row', 'property': x['property'], 'guid': r['guid'],
                        'label': 'Inventory row removed: %s %s (GUID %s)' % (property_label(pid), r['what'], r['guid']),
                        'from': 'item %s, slot %s' % (r['item'], r['slot']), 'to': 'removed'})
        if x['parents']:
            log.append({'what': 'garage', 'step': 'property_parents', 'property': x['property'],
                        'label': 'ParentGuids entries removed: %s' % property_label(pid),
                        'from': ', '.join(x['parents']), 'to': 'removed'})
        log.append({'what': 'garage', 'step': 'property_items', 'property': x['property'],
                    'label': 'Items entries removed: %s' % property_label(pid), 'from': '%d entries' % len(x['rows']),
                    'to': 'removed, the rest re-numbered'})
        if x['catalog']:
            log.append({'what': 'garage', 'step': 'property_unlock', 'property': x['property'],
                        'label': 'Unlock state kept: %s%s' % (property_label(pid), ' (on sale)' if x['catalog']['state'] == 15 else ''),
                        'from': x['catalog']['state'], 'to': x['catalog']['state']})
        if x['ledger']:
            log.append({'what': 'garage', 'step': 'property_ledger', 'property': x['property'],
                        'label': 'Bank history: $0 Vice City Real Estate entry %d removed' % x['ledger']['entry'],
                        'from': '$0', 'to': 'removed'})
    txt, slog = st.apply()
    if slog:
        s.set_text(fl.STATS, txt)
    log += slog
    return s.build(), log


def unown_preview(b, pids):
    """REMOVING A GARAGE, read only: what removing these properties would change, or why it can't. Runs the edit on a
    copy of the bytes (nothing is kept) and returns {'ok', 'refused', 'detail', 'log'}."""
    try:
        _out, log = apply(b, {'properties': {'remove': list(pids)}, 'experimental': True})
    except fl.FeatureError as e:
        return {'ok': False, 'refused': str(e), 'detail': getattr(e, 'detail', None), 'log': []}
    return {'ok': True, 'refused': None, 'detail': None, 'log': log}


def _replace_add(rep, spot, experimental):
    """The add the chosen replacement model becomes, in the freed spot, in the internal shape _plan takes."""
    if rep.get('standout'):                             # STANDOUT VEHICLES / GAME CONFIGURATION LOOKS in the freed spot
        if spot[1]:                                     # a standout goes only inside a standard garage, never parking
            raise fl.FeatureError('bad_spot', _standout_spot_why(spot[0], ambient=True))
        return {'model': rep['model'], 'edition': False, 'record': 'donor', 'spot': spot, 'plate': rep['plate'],
                'police': False, 'variant': None, 'standout': rep['standout']}
    if spot[1] and not experimental:
        raise fl.FeatureError('experimental_only')      # a safehouse parking spot stays experimental
    if rep.get('shared'):                               # SHARED CARS: the shared car in the freed spot
        return {'model': rep['model'], 'edition': False, 'record': 'auto', 'spot': spot, 'plate': rep['plate'],
                'police': False, 'variant': None, 'mods': [], 'siren': None, 'owner': 0, 'shared': rep['shared']}
    return {'model': rep['model'], 'edition': False, 'record': rep['record'], 'spot': spot, 'plate': rep['plate'],
            'police': rep.get('police', False), 'variant': rep.get('variant')}


# ---------------------------------------------------------------- apply
def apply(b, choice):
    """choice: {'add': [{'model': hash, 'spot': id (optional), 'record': 'auto' | 'donor' | 'none', 'edition': bool,
    'trunk': n (optional), 'plate': text (optional, with a record), 'police': bool (optional, the police look),
    'variant': a police variant's key (optional, with 'police': true and 'experimental': true: POLICE VARIANTS)}],
    'tracker': bool (optional, TRACKER REMOVAL), 'untag': 'all' | [record id ...] (optional, RED TAG), 'untrack': [record id
    ...] (optional, REMOVE TRACKER: runs after remove and replace, before the rest), 'properties': {'give': [property ids], 'ledger':
    bool, 'remove': [property ids] (optional, experimental only: REMOVING A GARAGE, after the cars remove takes out)},
    'plates': [{'key': record id, 'from': the plate read() gave, 'to': text}], 'upgrades': [{'key': record id,
    'add': ['turbo' | 'transmission' | 'nitrous']}], 'mods': [{'key': record id, 'set': {slot: part hex | None}}]
    (optional, experimental only: MODS; an add takes 'mods': {slot: part hex | None} too), 'sirens': [{'key': record id,
    'bar': roof light bar hex | None, 'livery', 'lights': hex, 'sound': true; any of them}] (optional, experimental only:
    LIGHTS AND SIREN; a police add takes 'siren': {...} the same),
    'owners': [{'key': record id or 'guid:<16 hex>', 'owner': 'jason' | 'lucia' | None}] (optional, experimental only:
    OWNERS; an add takes 'owner' too), 'moves': [{'key': record id or 'guid:<16 hex>', 'to': spot id}] (optional,
    experimental only, within a car's own garage: MOVING CARS), 'remove': [car ...], 'replace': [{'key': car,
    'model': hash, 'record': 'auto' | 'donor' | 'none' (optional), 'plate': text (optional), 'police': bool (optional,
    the police look), 'variant': a police variant's key (optional, as for an add), 'standout': a preset (optional: a
    Standout Vehicle or game configuration look in the freed spot, as an add's 'standout', experimental and no police
    look or variant with it)}], 'shared': [{'code': text | 'car': dict,
    'spot' | 'replace' (optional), 'plate' (optional), 'name' (optional)}] (experimental only: SHARED CARS),
    'condition': [{'key': record id, 'repair': bool, 'refuel': bool, 'clean': bool}] (optional, experimental only:
    VEHICLE STATS AND CONDITION), 'renumber': 'all' | [record id ...] (optional, experimental only: RECORD NUMBERS,
    after untrack), 'experimental': bool,
    'autosave': bool (optional)} -> (new bytes, log).

    remove and replace name a car by its record id (SaveKey, 8 hex or an int), by its spot id (the "<property>:<spot>"
    read() gives, a colon in it), or by its row GUID ("guid:<16 hex>", for any vehicle including phone/storage cars
    that have neither a garage spot nor a record). remove takes the car out; replace takes it out and
    adds the chosen model in the freed spot (the ordinary add path fills it, so the model's own record, trunk, plate and
    all the add checks apply). remove and replace run first, so an added or replaced car can reuse the freed GUIDs,
    serials and record ids, and the freed spot.

    Removing a car is the exact inverse of adding one: only that car's own rows go -- its vehicle row and, under it, its
    trunk, kit, registration and mod rows (its whole subtree) -- and its vehicle record, nothing else. The inventory's
    Items array and ParentGuids are re-numbered, a ParentGuids entry no row points to any more is dropped, and every
    kept value stays the exact bytes the game wrote. No stat, compendium, unlock or ledger value is touched, so a model
    stays "owned" and the 100% count unchanged even when its last car goes (removing a car never lowers completion):
    add-then-remove returns the inventory and the records to the original bytes, the rest as the add left it. Removing a
    car that isn't in the save is a clean no-op. The result is re-parsed and re-checked against an expected post-state
    (both the inventory section and the vehicle-record section) and refused (FeatureError, nothing written) if it is
    off: verify_failed, or record_shared (its record is used by another car too), remove_unsupported (a part outside the
    main and vehicle lists, which no game-written save has), bad_spot (a replace whose car isn't in a garage spot) or
    vehicle_active (the only personal vehicle the game tracks).

    A plate's text is laid out as the game lays plates out (PLATES). Properties the save owns, edition cars it has, cars
    named without a spot whose model it has, spots already holding that model, plates a car has already and upgrades it
    has already are skipped, so applying the result again changes nothing. The tracker removal ("tracker": true) goes
    last and is skipped the same way (garagetracker.apply).

    An add with 'standout' names a preset for that model and requires Experimental and an explicit indoor spot in an
    already-owned standard garage.
    Adding it again skips an occupied spot only when the existing vehicle has the same model, preset, spec and parts."""
    req = _choice(choice)
    out, log = _apply(b, req)
    if req['tracker']:
        out, tlog = gt.apply(out)
        log += tlog
        if req['autosave'] and len(out) > AUTOSAVE_MAX:
            raise fl.FeatureError('autosave_too_big')
    return out, log


def _trunk_view(v, r):
    """Read a vehicle's trunk row, capacity (0/2/4/6/10), slot items, and stash-bag contents."""
    tr = next((k for k in v['kids'].get(r['guid'], ()) if k['slot'] == S_TRUNK), None)
    if tr is None:
        return {'size': 0, 'item': None, 'guid': None, 'slots': [], 'value': 0}
    size = TRUNK_SIZE_BY_ITEM.get(tr['item'], 0)
    slots, total_val = [], 0
    for c in v['kids'].get(tr['guid'], ()):
        chx = fl.hexid(c['item'])
        bag = _TRUNK_BAG_BY_ID.get(chx)
        comm_direct = _TRUNK_COMM_BY_ID.get(chx)
        label = (bag['label'] if bag else comm_direct['label'] if comm_direct else None) or ('0x' + chx)
        contents = []
        for sub in v['kids'].get(c['guid'], ()):
            shx = fl.hexid(sub['item'])
            cm = _TRUNK_COMM_BY_ID.get(shx)
            uval = cm['unitValue'] if cm else None             # None: no value known (TRUNK_COMMODITIES)
            total_val += (uval or 0) * (sub['qty'] or 0)
            contents.append({
                'guid': '%016x' % (sub['guid'] & M64),
                'item': shx,
                'label': cm['label'] if cm else ('0x' + shx),
                'unitValue': uval,
                'qty': sub['qty'],
                'slot': fl.hexid(sub['slot']),
            })
        slots.append({
            'slotIndex': TRUNK_SLOT_INDEX.get(c['slot']),
            'slot': fl.hexid(c['slot']),
            'guid': '%016x' % (c['guid'] & M64),
            'item': chx,
            'label': label,
            'qty': c['qty'],
            'contents': contents,
        })
    slots.sort(key=lambda x: (99 if x['slotIndex'] is None else x['slotIndex']))
    return {'size': size, 'item': fl.hexid(tr['item']), 'guid': '%016x' % (tr['guid'] & M64),
            'slots': slots, 'value': total_val}


def _apply_trunks(b, req):
    """Apply trunk capacity and/or trunk slot + stash bag edits to SEC_INV."""
    s = fl.Save(b)
    t = s.text(SEC_INV)
    v = _view(t)
    log = []
    changed = False
    for edit in req['trunks']:
        veh = next((r for r in v['vehicles'] if (r['guid'] & M64) == edit['guid']), None)
        if veh is None:                                 # taken out by this same edit (_apply checked it was in the save)
            log.append({'what': 'garage', 'step': 'trunk', 'guid': '%016x' % edit['guid'], 'skipped': 'removed',
                        'label': 'Trunk edit skipped: the car is taken out in this edit'})
            continue
        mh = next((m['hash'] for m in MODELS.values() if m['item'] == veh['item']), None)
        vlabel = model_label(mh) if mh is not None else fl.hexid(veh['item'])
        tr = next((k for k in v['kids'].get(veh['guid'], ()) if k['slot'] == S_TRUNK), None)
        tsize = edit['size']
        tslots = edit['slots']

        # 1. Remove trunk completely if size == 0
        if tsize == 0:
            if tr is not None:
                drop = _subtree(v, tr['guid'])
                lay = _remove_layout(v, drop)
                t = _remove_inventory(t, v, lay)
                v = _view(t)
                changed = True
                log.append({'what': 'garage', 'step': 'trunk', 'guid': '%016x' % edit['guid'],
                            'label': 'Trunk removed: %s' % vlabel})
            continue

        # 2. Add trunk row if missing and size > 0 (or slots requested)
        if tr is None and (tsize in TRUNK_SIZES or tslots):
            use_size = tsize if tsize in TRUNK_SIZES else 6
            ctx = _context(s, v)
            guids = _Guids(ctx['guids'], v['own_hi'])
            tg = guids.block(1)[0]
            new_row = _main_row(tg, veh['guid'], TRUNK_SIZES[use_size], S_TRUNK, qty=1, eq=False)
            t, _, _, _, _ = _write_inventory(t, v, [new_row])
            v = _view(t)
            tr = v['by_guid'].get(tg)
            changed = True
            log.append({'what': 'garage', 'step': 'trunk', 'guid': '%016x' % edit['guid'],
                        'label': 'Trunk added (%d-slot): %s' % (use_size, vlabel)})

        # 3. Resize existing trunk row in place if requested
        if tr is not None and tsize in TRUNK_SIZES and tr['item'] != TRUNK_SIZES[tsize]:
            old_item = tr['item']
            new_item = TRUNK_SIZES[tsize]
            a_invs, _ = fl.walk(t, fl.CODE, fl.key(SEC_INV), K_INVS)
            inv0 = fl.elements(t, a_invs)[0][0]
            mem = {k: (vs, ve) for k, vs, ve in fl.members(t, inv0)}
            cols = {kk: a for kk, a, _z in fl.members(t, mem[money.K_MAIN][0])}
            if tuple(cols) != MAIN_COLUMNS:
                raise fl.FeatureError('garage_layout')
            t = fl.typed_set(t, cols[I], tr['pos'], _tok(old_item & M32), _tok(new_item & M32))
            v = _view(t)
            tr = v['by_guid'].get(tr['guid'])
            changed = True
            log.append({'what': 'garage', 'step': 'trunk', 'guid': '%016x' % edit['guid'],
                        'label': 'Trunk resized (%d-slot): %s' % (tsize, vlabel)})

        # 4. Replace trunk slot contents if slots was specified
        if tr is not None and tslots is not None:
            existing_kids = v['kids'].get(tr['guid'], ())
            if existing_kids:
                drop, seen = [], set()
                for c in existing_kids:
                    for node in _subtree(v, c['guid']):
                        if node['guid'] not in seen:
                            seen.add(node['guid'])
                            drop.append(node)
                lay = _remove_layout(v, drop)
                t = _remove_inventory(t, v, lay)
                v = _view(t)
                tr = v['by_guid'].get(tr['guid'])
                changed = True
            if tslots:
                ctx = _context(s, v)
                needed = sum(1 + len(sl['contents']) for sl in tslots)
                _item_check(len(v['items']), needed)    # 1.57.1: the cap every other add keeps, not ITEM_BUDGET (5,492)
                guids = _Guids(ctx['guids'], v['own_hi'])
                block = guids.block(needed)
                bi = 0
                new_rows = []
                for sl in tslots:
                    sg = block[bi]; bi += 1
                    new_rows.append(_main_row(sg, tr['guid'], sl['item'], TRUNK_SLOTS[sl['slotIndex']], qty=sl['qty'], eq=False))
                    for c in sl['contents']:
                        cg = block[bi]; bi += 1
                        new_rows.append(_main_row(cg, sg, c['item'], S_STASH_CONTENT, qty=c['qty'], eq=False))
                t, _, _, _, _ = _write_inventory(t, v, new_rows)
                v = _view(t)
                changed = True
            log.append({'what': 'garage', 'step': 'trunk', 'guid': '%016x' % edit['guid'],
                        'label': 'Trunk contents updated (%d items): %s' % (len(tslots), vlabel)})

    if not changed:
        return b, log
    s.set_text(SEC_INV, t)
    return s.build(), log


def _apply(b, req):
    """apply() less the tracker removal, on the checked request: _apply_main, then the trunk edits (TRUNKS OF ADDED CARS:
    last, so the trunk of a car this edit adds is there to edit, and a parked car's edit sees the save the rest made).
    A trunk edit names a car of this save by its GUID (stale_item when the save has none); a car this same edit takes
    out (remove, replace) has no trunk left to edit, which the log says."""
    req = dict(req, _added_trunks=[])
    edits = list(req.get('trunks') or ())
    conds = list(req.get('condition') or ())
    before_v = _view(fl.Save(b).text(SEC_INV))['vehicles'] if edits or conds else []
    before = {r['guid'] & M64 for r in before_v}
    if any(e['guid'] not in before for e in edits):
        raise fl.FeatureError('stale_item')
    if any(not any(r['cols'][V_KEY] & M32 == c['key'] for r in before_v) for c in conds):
        raise fl.FeatureError('stale_item')
    b, log = _apply_main(b, req)
    edits += req['_added_trunks']
    if edits:
        b, tlog = _apply_trunks(b, dict(req, trunks=edits))
        log += tlog
        if req['autosave'] and len(b) > AUTOSAVE_MAX:
            raise fl.FeatureError('autosave_too_big')
    if conds:
        b, clog = _apply_condition(b, conds)
        log += clog
    return b, log


def _apply_condition(b, conds):
    """CONDITION (vehstats.py; EXPERIMENTAL, not tested on a PS5): repair, refuel and/or clean each car named, in its
    street-form record (vehstats.restore: the damage tags as the game's own repair writes them, the fuel float 1.0, the
    dirt float 0.0) and, for a repair, the vehicle row's RepairCosts set to 0 where it holds a price. Nothing else: every
    other record, row and column is checked to be as it was, and the result is read back. A car this same edit took out
    is skipped (the log says so); read_only for a car whose record isn't in the street form (a parked car: the save holds
    no condition for it), record_shared for a record two rows use, stale_item for a car or record not in the save."""
    s = fl.Save(b)
    t = s.text(SEC_INV)
    v = _view(t)
    try:
        vt = s.text(SEC_VEH)
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        if not isinstance(old, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    raws, costs, log, want_cond = [], [], [], {}
    for c in conds:
        rows = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == c['key']]
        if not rows:                                    # taken out by this same edit (_apply checked it was in the save)
            log.append({'what': 'garage', 'step': 'condition', 'key': fl.hexid(c['key']), 'skipped': 'removed',
                        'label': 'Repair, refuel and clean skipped: the car is taken out in this edit'})
            continue
        if len(rows) > 1:
            raise fl.FeatureError('record_shared')
        idx = [i for i, rec in enumerate(old) if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int)
               and rec[K_REC_ID] & M32 == c['key']]
        if not idx:
            raise fl.FeatureError('stale_item')
        if len(idx) > 1:
            raise fl.FeatureError('record_shared')
        raw = _record_raw(old[idx[0]])
        tl = record_tlvs(raw) if raw is not None else None
        new = vst.restore(raw, tl, c['repair'], c['refuel'], c['clean']) if tl else None
        if new is None:
            raise fl.FeatureError('read_only')
        r = rows[0]
        cost = vst.repair_cost(r['cols'][V_REPAIR]) if c['repair'] else None
        if new == raw and cost is None:
            continue                                    # already repaired, full and clean: nothing to write
        if new != raw:
            raws.append({'index': idx[0], 'raw': new})
            want_cond[idx[0]] = vst.condition(new, record_tlvs(new))
        if cost is not None:
            costs.append((r, r['cols'][V_REPAIR], 0))
        mh = _record_model(raw)
        label = model_label(mh) if mh in MODELS else fl.hexid(r['item'])
        done = [w for w, on in (('repaired', c['repair']), ('refuelled', c['refuel']), ('cleaned', c['clean'])) if on]
        log.append({'what': 'garage', 'step': 'condition', 'key': fl.hexid(c['key']), 'model': fl.hexid(mh) if mh in MODELS else None,
                    'label': 'Car %s: %s' % (', '.join(done), label), 'from': vst.condition(raw, tl),
                    'to': vst.condition(new, record_tlvs(new)), 'repairCost': cost, 'experimental': True})
    if not raws and not costs:
        return b, log
    if raws:
        vt2, edited = _write_record_edits(vt, old, [], [], raws=raws)
        whole2 = fl.payload(vt2, SEC_VEH)
        expect = list(old)
        for idx, (raw_bytes, crc) in edited.items():
            expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                            K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
        if whole2[K_RECORDS] != expect or set(edited) != {d['index'] for d in raws} or \
                {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
            raise fl.FeatureError('verify_failed')
        s.set_text(SEC_VEH, vt2)
    if costs:
        t2, _v2 = _write_repair_costs(t, v, costs)
        s.set_text(SEC_INV, t2)
    out = s.build()
    # read back: each car's record holds the condition asked, and its row the cost
    s2 = fl.Save(out)
    recs2 = fl.payload(s2.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    for idx, want in want_cond.items():
        raw2 = _record_raw(recs2[idx])
        if raw2 is None or vst.condition(raw2, record_tlvs(raw2)) != want or zlib.crc32(raw2) & M32 != recs2[idx][K_REC_CRC] & M32:
            raise fl.FeatureError('verify_failed')
    v3 = _view(s2.text(SEC_INV))
    for r, _old, new in costs:
        if v3['by_guid'][r['guid']]['cols'][V_REPAIR] != new:
            raise fl.FeatureError('verify_failed')
    return out, log


def _write_repair_costs(t, v, plan):
    """Set V_REPAIR in place for each planned vehicle row (CONDITION), checking every other row and column is unchanged."""
    k = b'"%s":' % K_VEH.encode()
    for r, old, new in plan:
        vs = t.index(k, money._main(t, 0)) + len(k)
        cols = {kk: a for kk, a, _z in fl.members(t, vs)}
        if tuple(cols) != VEH_COLUMNS:
            raise fl.FeatureError('garage_layout')
        t = fl.typed_set(t, cols[V_REPAIR], r['pos'], _tok(old), _tok(new))
    v2 = _view(t)
    want = {r['guid']: new for r, _old, new in plan}
    if len(v2['rows']) != len(v['rows']):
        raise fl.FeatureError('verify_failed')
    for a, b in zip(v['rows'], v2['rows']):
        if a['list'] != b['list'] or a['guid'] != b['guid'] or a['parent_guid'] != b['parent_guid'] or a['item'] != b['item'] \
                or a['slot'] != b['slot']:
            raise fl.FeatureError('verify_failed')
        if a['list'] == 2:
            exp = dict(a['cols'], **({V_REPAIR: want[a['guid']]} if a['guid'] in want else {}))
            if b['cols'] != exp:
                raise fl.FeatureError('verify_failed')
        elif (a['qty'], a['eq']) != (b['qty'], b['eq']):
            raise fl.FeatureError('verify_failed')
    if v2['items'] != v['items'] or v2['parents'] != v['parents']:
        raise fl.FeatureError('verify_failed')
    return t, v2


def _apply_main(b, req):
    """_apply less the trunk edits. The trunk edit of a car an add puts in ("trunkEdit") goes to req['_added_trunks'],
    with the car's GUID."""
    log = []
    if req['remove'] or req['replace']:
        b, log, freed = _apply_removes(b, req)
        for rep in req['replace']:
            status, spot = freed.get(rep['tid'], ('absent', None))
            if status == 'ok':                          # the car was there and in a garage spot; fill the freed spot
                if spot is not None and spot[0] in (req.get('unown') or ()):
                    raise fl.FeatureError('bad_spot', 'that garage is removed in this same edit')
                req['add'].append(_replace_add(rep, spot, req['experimental']))
    if req.get('unown'):                                # REMOVING A GARAGE (#313), after the cars the edit takes out
        b, ulog = _apply_unown(b, req)
        log += ulog
    if req['untrack']:                                  # trackers out of parked cars (REMOVE TRACKER), in place
        b, ulog = _apply_untrack(b, req)
        log += ulog
    if req.get('renumber'):                             # a record number of its own for clashing cars (RECORD NUMBERS)
        b, nlog = _apply_renumber(b, req)
        log += nlog
    specs_off = [x for x in req.get('specs') or () if not x['police']]
    specs_on = [x for x in req.get('specs') or () if x['police']]
    if specs_off:                                       # switch back to base spec before mods/sirens/plates/upgrades
        b, plog = _apply_specs(b, dict(req, specs=specs_off))
        log += plog
    if req['mods']:                                     # the mods of parked cars (MODS; EXPERIMENTAL), in place
        b, mlog = _apply_mods(b, req)
        log += mlog
    if req.get('mmSwaps'):                              # MY MODS: Merge Cars, parts of other cars on parked cars
        b, wlog = _apply_mods(b, {'mods': req['mmSwaps']})
        log += wlog
    if req.get('finishes'):                             # PAINT FINISH (1.57.0; EXPERIMENTAL), after the mods
        b, flog = _apply_mods(b, {'mods': req['finishes']})
        log += flog
    if req['sirens']:                                   # the roof light bar of parked police cars (EXPERIMENTAL)
        b, slog = _apply_sirens(b, req)
        log += slog
    if not req['add'] and not req['give'] and not req['plates'] and not req['upgrades'] and not req['untag'] and not req['owners'] and not req['moves']:
        if specs_on:                                    # switch to police spec after mods/sirens/plates/upgrades
            b, plog = _apply_specs(b, dict(req, specs=specs_on))
            log += plog
        if req['autosave'] and len(b) > AUTOSAVE_MAX:
            raise fl.FeatureError('autosave_too_big')
        return b, log
    s = fl.Save(b)
    t = s.text(SEC_INV)
    v = _view(t)
    if req['moves']:                                    # parked cars into other spots (MOVING CARS; EXPERIMENTAL)
        try:
            recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
            if not isinstance(recs, list):
                raise ValueError
        except (KeyError, ValueError, TypeError, money.SaveError):
            raise fl.FeatureError('garage_layout')
        moves_plan = _plan_moves(req, v, recs)
    else:
        moves_plan = []
    if moves_plan:
        t, v = _write_moves(t, v, moves_plan)
        s.set_text(SEC_INV, t)
        rec_by_id = {}
        for i, rec in enumerate(recs):
            if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
                rec_by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
        for r, old, new, _g in moves_plan:
            mh, _m, _sm = _display_model(r, recs, rec_by_id)
            key = r['cols'][V_KEY] & M32
            log.append({'what': 'garage', 'step': 'move', 'model': fl.hexid(mh) if mh is not None else None,
                        'key': fl.hexid(key) if key else None, 'guid': '%016x' % (r['guid'] & M64),
                        'from': _spot_id(*old), 'to': _spot_id(*new), 'experimental': True, 'tested': False,
                        'label': 'Vehicle moved (experimental): %s (%s, spot %d to %s, spot %d)' % (
                            model_label(mh) if mh is not None else fl.hexid(r['item']),
                            property_label(old[0]), old[2] + 1, property_label(new[0]), new[2] + 1)})
    # the red tag of cars an editor added: one bit of their VehicleBitSets, cleared first, in place (RED TAG)
    untag = _plan_untag(req, s, v)
    if untag:
        t, v = _write_untag(t, v, untag)
        s.set_text(SEC_INV, t)
        for r, old, new in untag:
            par = v['by_guid'][r['parent_guid']]
            cont = v['by_guid'][par['parent_guid']]
            mh = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
            log.append({'what': 'garage', 'step': 'untag', 'model': fl.hexid(mh) if mh is not None else None,
                        'key': fl.hexid(r['cols'][V_KEY]), 'from': old, 'to': new, 'experimental': True,
                        'label': 'Red tag cleared: %s (%s, spot %d)' % (model_label(mh) if mh is not None else fl.hexid(r['item']),
                                                                       property_label(v['by_guid'][cont['parent_guid']]['item']),
                                                                       SPOT_INDEX[r['slot']] + 1)})
    owners_plan = _plan_owners(req, v)
    if owners_plan:
        t, v = _write_owners(t, v, owners_plan)
        s.set_text(SEC_INV, t)
        for r, old, new in owners_plan:
            mh = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
            log.append({'what': 'garage', 'step': 'owner', 'model': fl.hexid(mh) if mh is not None else None,
                        'key': fl.hexid(r['cols'][V_KEY]) if r['cols'][V_KEY] else 'guid:%016x' % (r['guid'] & M64),
                        'from': OWNER_LABEL.get(old & M32, fl.hexid(old)), 'to': OWNER_LABEL.get(new & M32, fl.hexid(new)),
                        'label': 'Registered character: %s' % (model_label(mh) if mh is not None else fl.hexid(r['item']))})
    ctx = _context(s, v)
    gives, adds = _plan(req, v, ctx)
    plates = _plan_plates(req, s, v)
    upgrades = _plan_upgrades(req, s, v)
    if not gives and not adds and not plates and not upgrades:
        out = s.build() if (untag or owners_plan or moves_plan) else b
        if specs_on:                                    # switch to police spec last, after moves/owners/plates/upgrades
            out, plog = _apply_specs(out, dict(req, specs=specs_on))
            log += plog
        if req['autosave'] and len(out) > AUTOSAVE_MAX:
            raise fl.FeatureError('autosave_too_big')
        return out, log
    rows, records, objects = _build(v, ctx, gives, adds, upgrades)
    for o in objects:                                   # TRUNKS OF ADDED CARS: the added car's own trunk edit, by its GUID
        if o['what'] == 'vehicle' and o['add'].get('trunk_edit'):
            req['_added_trunks'].append(dict(o['add']['trunk_edit'], guid=o['rows'][0]['guid'] & M64))
    _item_check(len(v['items']), len(rows))
    if len(v['vehicles']) + sum(1 for r in rows if r['list'] == 2) > MAX_VEHICLES and rows:
        raise fl.FeatureError('vehicle_limit')
    # inventory
    if rows:
        t2, new_parents, items, main, veh = _write_inventory(t, v, rows)
        _verify_inventory(t2, v, _expected_inventory(v, main, veh, new_parents, items))
        s.set_text(SEC_INV, t2)
    # vehicle records: plate and upgrade edits in place, then new donor records
    if records or plates or upgrades:
        vt = s.text(SEC_VEH)
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        footer = _record_footer(old)
        vt2, edited = _write_record_edits(vt, old, plates, upgrades) if (plates or upgrades) else (vt, {})
        vt2 = _write_records(vt2, records, footer=footer) if records else vt2
        whole2 = fl.payload(vt2, SEC_VEH)
        new = whole2[K_RECORDS]
        expect = list(old)
        for idx, (raw_bytes, crc) in edited.items():
            expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                            K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
        want = []
        for key, d, plate, number in records:
            raw, crc = _record_raw_bytes(d, plate, footer=footer, key=key, number=number)
            want.append({K_REC_ID: key, K_REC_VER: 1, K_REC_CRC: crc, K_REC_BYTES: {'$content': 'char_array', '$data': list(raw)}})
        changed = [new[idx] for idx in edited] + new[len(old):]
        if new != expect + want or {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS} \
                or any(zlib.crc32(bytes(r[K_REC_BYTES]['$data'])) & M32 != r[K_REC_CRC] & M32 for r in changed) \
                or any(record_plate(bytes(new[p['index']][K_REC_BYTES]['$data']))[2] != p['new'] for p in plates) \
                or any(set(record_words(bytes(new[p['index']][K_REC_BYTES]['$data'])) or ()) & gpl.PLATE_TEXT_WORDS
                       for p in plates) \
                or any(not set(u['words']).issubset(record_words(bytes(new[u['index']][K_REC_BYTES]['$data'])) or ()) for u in upgrades):
            raise fl.FeatureError('verify_failed')
        # an added car's mods (MODS): each slot asked holds exactly the part asked (or none for the stock), no tracker
        by_key = {r[K_REC_ID] & M32: r for r in new[len(old):]}
        for o in objects:
            a = o.get('add')
            if not a or not a.get('mods') or not o['key']:
                continue
            got = record_words(bytes(by_key[o['key']][K_REC_BYTES]['$data'])) or ()
            sw = _slot_words(a['model'], got)
            want = _check_mods(a['model'], a['mods'])
            if any(sw[sl] != ([w] if w is not None else []) for sl, (w, _i) in want.items()) or set(got) & set(TRACKER_WORDS):
                raise fl.FeatureError('verify_failed')
        s.set_text(SEC_VEH, vt2)
        for p in plates:
            r = v['by_guid'][p['guid']]
            mh = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
            log.append({'what': 'garage', 'step': 'plate', 'model': fl.hexid(mh) if mh is not None else None, 'key': fl.hexid(p['key']),
                        'label': 'Plate: %s (%s, spot %d)' % (model_label(mh) if mh is not None else fl.hexid(r['item']),
                                                              property_label(p['property']), p['spot'] + 1),
                        'from': p['from'], 'to': p['to'], 'plateWordDropped': p['word']})
        for u in upgrades:
            r = v['by_guid'][u['guid']]
            mh = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
            log.append({'what': 'garage', 'step': 'upgrade', 'model': fl.hexid(mh) if mh is not None else None, 'key': fl.hexid(u['key']),
                        'label': 'Upgrades: %s (%s, spot %d)' % (model_label(mh) if mh is not None else fl.hexid(r['item']),
                                                                 property_label(u['property']), u['spot'] + 1),
                        'from': '', 'to': ', '.join(UPGRADES[k]['label'] for k in u['add']),
                        'upgrades': list(u['add']), 'experimental': True})
    # unlock lists, stats, ledger for the properties
    changes = {}
    prop_log = {}
    for pid in gives:
        p = PROPERTIES[pid]
        entry = {'what': 'garage', 'step': 'property', 'property': fl.hexid(pid), 'kind': p['kind'],
                 'label': 'Property given: ' + property_label(pid), 'from': '', 'to': 'owned',
                 'experimental': p['kind'] in EXPERIMENTAL_KINDS, 'counted': p['counted'], 'catalog': None, 'ledger': None,
                 'rows': len(next(o for o in objects if o['what'] == 'property' and o['pid'] == pid)['rows'])}
        hits = ctx['unlock'].get(pid) or []
        if p['state'] is not None and len(hits) == 1:
            n, sec, pos, old = hits[0]
            if old != p['state']:
                changes.setdefault(n, []).append((pos, old, p['state']))
                entry['catalog'] = {'section': fl.hexid(sec), 'from': old, 'to': p['state']}
        prop_log[pid] = entry
    if changes:
        before = {n: json.loads(s.secs[n]) for n in changes}
        _write_unlock(s, changes)
        for n, edits in changes.items():
            doc = before[n]
            data = doc[fl.CODE][fl.key(s.ents[n][0])][K_UNLOCK_STATES]['$data']
            for pos, old, new in edits:
                data[pos] = new
            if json.loads(s.secs[n]) != doc:
                raise fl.FeatureError('verify_failed')
    st = fl.Stats(s.text(fl.STATS))
    counted = sum(1 for pid in gives if PROPERTIES[pid]['counted'])
    if counted:
        old = st.value('propertiesowned')
        if old is not None:
            st.set('propertiesowned', 0, old + counted, 'Properties owned')
    for o in objects:
        if o['what'] in ('vehicle', 'edition_car'):
            name = MODELS[o['add']['model']]['name']
            row = st.row('ownednow', name + '_base_spec') if name else None
            if row is not None and row['type'] == 'bool' and row['value'] is False:
                st.set('ownednow', name + '_base_spec', True, '%s owned now' % model_label(o['add']['model']))
    sold = [pid for pid in gives if PROPERTIES[pid]['sold']] if req['ledger'] else []
    if sold:
        lt = s.text(SEC_LEDGER)
        book = _ledger(lt)
        checking = book[money.LEDGER_CHECKING]
        real = [e for e in checking if e.get(money.K_OWNER) in (LUCIA, LUCIA + 1)]
        if real:
            last = max(real, key=lambda e: e[money.K_ENTRY])
            next_id = max(e[money.K_ENTRY] for L in K_LEDGER_LISTS for e in book.get(L, []) if isinstance(e, dict)) + 1
            entries = [_ledger_entry(next_id + i, last[money.K_BALANCE]) for i in range(len(sold))]
            drop = max(0, len(checking) + len(entries) - LEDGER_CAP)
            lt2 = _write_ledger(lt, entries, drop)
            book2 = _ledger(lt2)
            want = checking[drop:] + [json.loads(x) for x in entries]
            if book2[money.LEDGER_CHECKING] != want or {k: x for k, x in book2.items() if k != money.LEDGER_CHECKING} != \
                    {k: x for k, x in book.items() if k != money.LEDGER_CHECKING}:
                raise fl.FeatureError('verify_failed')
            s.set_text(SEC_LEDGER, lt2)
            for i, pid in enumerate(sold):
                prop_log[pid]['ledger'] = {'entry': next_id + i, 'amount': 0, 'balance': last[money.K_BALANCE],
                                           'dropped': checking[i][money.K_ENTRY] if i < drop else None}
        else:
            for pid in sold:
                prop_log[pid]['ledger'] = 'skipped: the ledger has no entry yet'
    for pid in gives:
        log.append(prop_log[pid])
    for o in objects:
        a = o.get('add')
        if not a:
            continue
        mh = a['model']
        m = MODELS[mh]
        sh = a.get('shared')
        if sh:                                          # SHARED CARS
            g = a['garage']
            name = vn.text(sh['n1'], sh['n2'])
            plate = plate_text(sh['plate'])
            log.append({'what': 'garage', 'step': 'shared', 'model': fl.hexid(mh), 'key': fl.hexid(o['key']),
                        'label': 'Shared car added: %s%s (%s%s, spot %d of %d), plate %s' % (
                            model_label(mh), ' "%s"' % name if name else '', property_label(g['pid']),
                            ', parking' if g['ambient'] else '', a['k'] + 1, g['capacity'], plate or 'picked by the game'),
                        'from': '', 'to': 'added', 'spot': o['spot'], 'property': fl.hexid(g['pid']), 'record': 'shared',
                        'plate': plate, 'appName': name, 'words': len(sh['build']['parts']), 'rows': len(o['rows']),
                        'experimental': True, 'tested': True})
            continue
        so = a.get('standout')
        d = (so or (_police_build(mh, a.get('variant')) if a.get('police') else _armed_or_donor(mh, a))) if a['mode'] == 'donor' else None
        rec = {'source': d['source'], 'words': d['words'], 'bytes': d['bytes'], 'upgrades': list(d['upgrades']), 'note': d['note']} if d else None
        plate = plate_text(a['plate'] or DONOR_BYTES) if d else None
        # PLATE WORD: the build's plate_text word, taken out when the add names a plate
        word = next((fl.hexid(w) for w in _build_words(d) if w in gpl.PLATE_TEXT_WORDS), None) \
            if d and a['plate'] is not None else None
        if o['what'] == 'edition_car':
            e = EDITIONS[mh]
            log.append({'what': 'garage', 'step': 'edition_car', 'model': fl.hexid(mh), 'name': m['name'], 'tag': 'edition', 'edition': e['edition'],
                        'label': 'Edition car added: %s (%s)' % (model_label(mh), e['edition']), 'from': '',
                        'to': 'delivered' if o['key'] else 'waiting for delivery', 'garage': fl.hexid(e['garage']),
                        'record': a['mode'], 'donor': rec, 'plate': plate, 'plateWordDropped': word, 'trunk': e['trunk'],
                        'rows': len(o['rows'])})
        else:
            g = a['garage']
            log.append({'what': 'garage', 'step': 'vehicle', 'model': fl.hexid(mh), 'name': m['name'], 'tag': m['tag'],
                        'label': 'Vehicle added: %s%s (%s%s, spot %d of %d)' % (
                            so['name'] if so else model_label(mh),
                            ((' (%s, police look)' % gpv.BY_KEY[a['variant']]['label']) if a.get('variant')
                             else ' (police look)' if a.get('police') else
                             ' (called with ScooterBrothers as %s%s)' % (model_label(a['slot_model']), ', armed' if a.get('armed') else '')
                             if a.get('slot_model') else '')
                            + (' (police spec)' if a.get('police_spec') else ''),
                            property_label(g['pid']),
                            ', parking' if g['ambient'] else '', a['k'] + 1, g['capacity']),
                        'from': '', 'to': 'added', 'spot': o['spot'], 'property': fl.hexid(g['pid']), 'record': a['mode'],
                        'donor': rec, 'plate': plate, 'plateWordDropped': word, 'trunk': m['trunk'] or None,
                        'rows': len(o['rows']), 'police': bool(a.get('police')),
                        'variant': fl.hexid(a['variant']) if a.get('variant') else None,
                        'mods': {sl: fl.hexid(w) if w is not None else None for sl, w in a['mods']} if a.get('mods') else None,
                        'standout': fl.hexid(so['key']) if so else None,
                        'slotModel': fl.hexid(a['slot_model']) if a.get('slot_model') else None,
                        'armed': bool(a.get('armed')),
                        'policeSpec': bool(a.get('police_spec')),
                        'experimental': bool(so) or bool(a.get('slot_model')) or g['ambient'] or PROPERTIES[g['pid']]['kind'] in EXPERIMENTAL_KINDS
                        or (a.get('police_spec') and mh not in POLICE_SPEC_PS5) or _gamebuild_gated(mh, d)
                        or bool(a.get('variant') and gpv.BY_KEY[a['variant']].get('experimental'))})
    txt, slog = st.apply()
    if slog:
        s.set_text(fl.STATS, txt)
    log += slog
    out = s.build()
    # the compendium: every owned model is discovered in game-written saves; add the ones it lacks, with their counters
    if any(o.get('add') for o in objects):
        import vehicles_compendium as vc
        listed = vc._listed(fl.Save(out).text(vc.SEC))
        names = []
        for o in objects:
            if o.get('add'):
                n = MODELS[o['add']['model']]['name']
                if n in vc.PAGE_OF and n not in vc.NOT_OFFERED and vc.key_of(n) not in listed and n not in names:
                    names.append(n)
        if names:
            import checklist
            out, clog = vc.apply(out, {'count': 'all', 'models': names})
            if not any(x.get('what') == 'compendium_vehicles' and x.get('added') == len(names) for x in clog):
                raise fl.FeatureError('verify_failed')
            log += [dict(x, what='completion', step=x.get('what')) if x.get('what') == 'compendium_vehicles' else x for x in clog]
            out, klog = checklist.apply(out, {'overall': 'recompute'})
            log += [dict(x, what='completion', step=x.get('what'), label='100% completion') for x in klog]
    shared = [o for o in objects if (o.get('add') or {}).get('shared')]
    if shared:
        _verify_shared(out, shared)
    if specs_on:                                        # switch to police spec last, after plates and upgrades
        out, plog = _apply_specs(out, dict(req, specs=specs_on))
        log += plog
    if req['autosave'] and len(out) > AUTOSAVE_MAX:     # app.py checks every Autosave edit by its slot; a caller that has no
        raise fl.FeatureError('autosave_too_big')       # slot says "autosave": true to get the same check here
    return out, log


# ---------------------------------------------------------------- shared cars (SHARED CARS; vehicleshare.py)
def _shared_rows(v, r):
    """[(item, slot, equipped, quantity)] of the rows directly under a vehicle row, in GUID order, as a share has them."""
    return [(c['item'] & M32, c['slot'] & M32, bool(c['eq']), c['qty']) for c in sorted(v['kids'].get(r['guid'], ()), key=lambda x: x['guid'])
            if c['list'] == 1]


def _same_shared(v, ctx, row, sh):
    """True when a parked vehicle row is the shared car already: its model, preset, app name, rows, record words and
    plate as the share would write them (so applying the same edit again changes nothing)."""
    c = row['cols']
    if row['item'] != MODELS[sh['model']]['item'] or c[V_PRESET] & M32 != sh['build']['preset'] or \
            c[V_B3] & M32 != sh['n1'] or c[V_A5] & M32 != sh['n2'] or _shared_rows(v, row) != list(sh['rows']):
        return False
    entry = ctx['records'].get(c[V_KEY] & M32)
    raw = _record_raw(entry) if entry else None
    p = record_plate(raw) if raw else None
    return bool(p) and p[2] == sh['plate'] and tuple(record_words(raw) or ()) == tuple(sh['build']['parts']) and \
        struct.unpack_from('<I', raw, 16)[0] == sh['build']['spec']


def _verify_shared(out, objects):
    """Every shared car reads back from the written save as the share asked: one vehicle row under its new SaveKey, of
    the model's item, at the spot planned, PARKED_BITS, no owner, the preset and app name of the share, exactly the
    share's rows under it (item, slot, equipped, quantity, in order, nothing under them), and one garage-form record of
    the model and spec with exactly the share's words (less the plate_text words when a plate was written) and plate."""
    s = fl.Save(out)
    v = _view(s.text(SEC_INV))
    recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    for o in objects:
        a, key = o['add'], o['key']
        sh, mh = a['shared'], a['model']
        rows = [r for r in v['vehicles'] if (r['cols'][V_KEY] & M32) == key]
        hits = [x for x in recs if isinstance(x, dict) and isinstance(x.get(K_REC_ID), int) and x[K_REC_ID] & M32 == key]
        if len(rows) != 1 or len(hits) != 1:
            raise fl.FeatureError('verify_failed')
        r, c = rows[0], rows[0]['cols']
        raw = _record_raw(hits[0])
        p = record_plate(raw) if raw else None
        kids = sorted(v['kids'].get(r['guid'], ()), key=lambda x: x['guid'])
        if r['item'] != MODELS[mh]['item'] or r['slot'] != SPOT[a['k']] or c[V_PARK] & M32 != SPOT[a['k']] or \
                c[V_PROP] & M32 != a['garage']['pid'] or c[V_BITS] != PARKED_BITS or c[V_OWNER] != 0 or \
                c[V_PRESET] & M32 != sh['build']['preset'] or c[V_B3] & M32 != sh['n1'] or c[V_A5] & M32 != sh['n2'] or \
                any(k['list'] != 1 or v['kids'].get(k['guid']) for k in kids) or _shared_rows(v, r) != list(sh['rows']) or \
                p is None or p[0] != 'garage' or p[2] != sh['plate'] or \
                tuple(record_words(raw) or ()) != tuple(sh['build']['parts']) or \
                struct.unpack_from('<II', raw, 16) != (sh['build']['spec'], mh):
            raise fl.FeatureError('verify_failed')


# ---------------------------------------------------------------- read
def read(b):
    """What the Garage part can do with a save: its vehicles, its garages and their spots, every property with its
    kind and whether the save owns it, the catalogue with each model's tag and donor, the edition cars, the budgets."""
    s = fl.Save(b)
    out = {'feature': FEATURE, 'problem': None, 'risk': 'experimental', 'size': len(b), 'autosaveMax': AUTOSAVE_MAX,
           'itemLimit': ITEM_LIMIT, 'itemReserve': ITEM_RESERVE, 'itemMax': ITEM_BUDGET, 'itemHeadroom': ITEM_HEADROOM,
           'itemSeen': getattr(money, 'ITEM_SEEN', ITEM_BUDGET), 'maxVehicles': MAX_VEHICLES,
           'upgrades': {'supported': list(UPGRADE_ORDER),
                        'items': [{'id': k, 'label': UPGRADES[k]['label'], 'category': UPGRADES[k]['category'],
                                   'detail': UPGRADES[k]['detail']} for k in UPGRADE_ORDER],
                        'experimental': True, 'tested': True, 'why': UPGRADES_NOTE},
           'trunkCatalog': dict(TRUNK_CATALOG, items=_trunk_items()),
           'trunks': {'supported': 'the model\'s own size only', 'why': 'No game-written row gives a model another trunk size.'},
           'plates': {'length': PLATE_LEN, 'half': PLATE_HALF, 'gap': PLATE_GAP, 'chars': PLATE_CHARS, 'donor': plate_text(DONOR_BYTES)},
           # the phone app's name words (vehiclenames.py), in the game's order: the app name of a shared car is picked here
           'appNames': [{'hash': fl.hexid(h), 'text': en, 'list': 'first' if label.startswith('VEH_NAME_') else 'last'}
                        for label, h, en in vn.NAMES],
           'share': {'experimental': True, 'tested': True},
           # the warning the page puts on a crash-prone card (CRASH_WARN_MODELS / CRASH_WARN_POLICE_SPEC and the
           # ScooterBrothers calls): calm, with a keep-a-backup line (dev_scratch/research/tested-matrix.md)
           'crashWarnText': CRASH_WARN_TEXT,
           # 1.57.0: the warning on an added road car players report crashes when ScooterBrothers delivers it
           'crashWarnCallText': CRASH_WARN_CALL_TEXT,
           # VEHICLE STATS (vehstats.py): the performance part words by slot and level, for the page's estimated stat
           # bars, and the condition edit (CONDITION: repair, refuel and clean a car out in the world)
           'perfWords': vst.perf_words(),
           'condition': {'experimental': True, 'tested': False}}
    # PAINT FINISH (1.57.0; EXPERIMENTAL, not tested on a PS5): the finishes the page offers
    out['paintFinishes'] = {'experimental': True, 'tested': False, 'items': paint_finishes()}
    out['standouts'] = []
    for (mh, preset), recipe in standout.offered():
        try:
            row = _standout_build(mh, preset, recipe)
        except fl.FeatureError:
            continue
        # look: a game configuration look (GAME CONFIGURATION LOOKS), config its configuration number for the 3D view
        out['standouts'].append({'model': fl.hexid(mh), 'preset': fl.hexid(preset), 'name': row['name'],
                                 'bytes': row['bytes'], 'children': len(row['children']),
                                 'registered': bool(row['children'] and row['children'][0][1] == S_REGISTRATION),
                                 'plate': standout.PLATES.get((mh, preset)), 'image': standout.picture(mh, preset),
                                 'look': (mh, preset) in standout.CONFIG_LOOKS, 'config': standout.config(mh, preset),
                                 # GAME VARIANTS (1.54.0): a standout from the game's data, not tested on a PS5; its note,
                                 # and whether it is called with ScooterBrothers rather than driven out (oversized)
                                 'game': (mh, preset) in standout.GAME, 'note': standout.note(mh, preset),
                                 'oversized': (mh, preset) in gvar.OVERSIZED,
                                 # 1.57.0: a look first found through a player's own save (the Anime Akane): its card says so
                                 'fromSave': (mh, preset) in gvar.FROM_SAVE,
                                 'mmParts': ''.join('%08x' % (w & 0xffffffff) for w in (recipe.get('parts') or ()) if isinstance(w, int)),
                                 # 1.55.0: an aircraft standout, added only called with ScooterBrothers (called); a
                                 # mission version's look (mission: the version's model hash for the 3D view, and
                                 # dropped: how many of its parts only another model has, left out)
                                 'called': standout.called(mh, preset),
                                 # CRASH-PRONE: a called aircraft standout is in the ScooterBrothers call category
                                 # players report can crash on call, so its card shows crashWarnText (a warning only)
                                 'crashWarn': standout.called(mh, preset),
                                 **({'mission': fl.hexid(mi[0]), 'dropped': mi[1]}
                                    if (mi := standout.mission(mh, preset)) else {'mission': None, 'dropped': 0})})
    try:
        v = _view(s.text(SEC_INV))
        ctx = _context(s, v)
    except fl.FeatureError as e:
        out['problem'] = str(e)
        v = ctx = None
    owned_models = set()
    mod_models = set()
    if v is not None:
        taken = _taken(v)
        out['items'] = len(v['items'])
        out['itemsFree'] = max(0, _item_cap(len(v['items'])) - len(v['items']))
        vehicles = []
        main_garage = {(g['pid'], g['ambient']) for g in _garages(v)}
        try:
            recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
            recs_list = recs if isinstance(recs, list) else []
            cars = _plates(v, recs_list)
            ups = _upgrades(v, recs_list, cars)
            trackers = _car_trackers(v, recs_list)
            car_mods = _car_mods(v, recs_list, cars)
            car_sirens = _car_sirens(v, recs_list, cars)
            car_specs = _car_specs(v, recs_list, cars)
        except (KeyError, ValueError, TypeError, money.SaveError):
            recs_list, cars, ups, trackers, car_mods, car_sirens, car_specs = [], {}, {}, {}, {}, {}, {}
        rec_by_id = {}
        for i, rec in enumerate(recs_list):
            if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
                rec_by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
        tags = _untag_state(v, _record_numbers(s))
        for r in v['vehicles']:
            par = v['by_guid'].get(r['parent_guid'])
            mh_inv = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
            owned_models.add(mh_inv)
            mh, modded, slot_model = _display_model(r, recs_list, rec_by_id)
            # a police car the game parked under its police spec item (0x4e72e665 is the Gauntlet Hellfire's): named
            # after its model, "(police)"; its model stays unknown to the rest (it is not that model's own item)
            police_of = J(gp.POLICE_ITEMS[r['item']]) if mh_inv is None and r['item'] in gp.POLICE_ITEMS else None
            where = 'garage' if par is not None and par['slot'] == S_GARAGE else \
                'exclusive' if par is v['exclusive'] else 'impound' if r['cols'][V_IMPOUND] else 'storage'
            # the spot it stands in: a garage car's own garage_0N (an impound lot's is no spot), an edition car's property
            # and spot (the garage's, else the parking's: the car takes that spot in both, see _taken)
            spot_id = None
            if where == 'garage':
                cont = v['by_guid'].get(par['parent_guid'])
                prop = v['by_guid'].get(cont['parent_guid']) if cont else None
                if prop is not None and PROPERTIES.get(prop['item'], {}).get('kind') == 'impound':
                    where = 'impound'                   # a car the police took, in an impound lot's garage
                elif prop is not None and r['slot'] in SPOT_INDEX:
                    spot_id = _spot_id(prop['item'], cont['slot'] == S_AMBIENT, SPOT_INDEX[r['slot']])
            elif r['cols'][V_PROP] and (r['cols'][V_PARK] & M32) in SPOT_INDEX:
                pid = r['cols'][V_PROP] & M32
                spot_id = _spot_id(pid, (pid, False) not in main_garage and (pid, True) in main_garage, SPOT_INDEX[r['cols'][V_PARK] & M32])
            storage = None
            if where == 'storage':
                pitem = par['item'] if par is not None else None
                storage = 'personal' if pitem == VEHICLE_STORAGE_PERSONAL else 'pool' if pitem == VEHICLE_STORAGE_POOL else 'other'
            serial = r['cols'][V_SERIAL] & M32
            tracked = bool(serial and serial in ctx['tracked_serials'])
            ow = r['cols'][V_OWNER] & M32
            owner = 'jason' if ow == OWNER_JASON else 'lucia' if ow == OWNER_LUCIA else None
            up = ups.get(r['guid'])
            m_info = MODELS.get(mh_inv) if mh_inv is not None else None
            installed_parts = _installed_parts(m_info['name'] if m_info else None, v['kids'].get(r['guid'], ()))
            label = (model_label(police_of) if police_of in MODELS else gp.POLICE_ITEMS[r['item']]) + ' (police)' \
                if police_of is not None else model_label(mh) if mh is not None else fl.hexid(r['item'])
            pvar = _police_variant(r, recs_list, rec_by_id)
            move_why = _move_why(v, r, main_garage, recs_list, rec_by_id)
            # SHARED CARS: why a car can't be shared (vehicleshare.export refuses the same), None when it can
            # VEHICLE STATS and CONDITION (vehstats.py): the performance parts its record holds, and the fuel, dirt and
            # damage of a street-form record; conditionWhy: 'parked' (the garage form holds none), 'no_record',
            # 'shared' (two rows name the record) or 'layout'
            key_r = r['cols'][V_KEY] & M32
            idx_r = rec_by_id.get(key_r, []) if key_r else []
            raw_r = _record_raw(recs_list[idx_r[0]]) if len(idx_r) == 1 else None
            tl_r = record_tlvs(raw_r) if raw_r is not None else None
            words_r = record_words(raw_r) if raw_r is not None else None
            perf_r = vst.perf(words_r) if words_r is not None else None
            cond_r = vst.condition(raw_r, tl_r) if tl_r else None
            cond_why = 'no_record' if not key_r else \
                'shared' if len(idx_r) > 1 or sum(1 for x in v['vehicles'] if x['cols'][V_KEY] & M32 == key_r) > 1 else \
                'layout' if tl_r is None else 'parked' if len(tl_r) == 1 else 'layout' if cond_r is None else None
            share_why = 'share_not_parked' if where != 'garage' or spot_id is None else \
                'read_only' if ':ambient' in spot_id or modded else 'vehicle_active' if tracked else \
                'share_no_record' if not (cars.get(r['guid']) or {}).get('key') else \
                'model_held_back' if mh_inv in HELD_BACK else 'share_edition_car' if mh_inv in EDITIONS else None
            vehicles.append({'model': fl.hexid(mh) if mh is not None else None, 'item': fl.hexid(r['item']),
                             'label': label, 'where': where,
                             'storage': storage, 'guid': '%016x' % (r['guid'] & M64), 'tracked': tracked,
                             'modded': modded, 'slotModel': slot_model, 'owner': owner,
                             'policeOf': fl.hexid(police_of) if police_of is not None else None,
                             # a police look (Police Tempesta, Police '19 Buffalo, or a police variant; POLICE LOOK)
                             'policeLook': pvar is not None or _is_police_look(r, recs_list, rec_by_id),
                             # a police variant (POLICE VARIANTS): its key and its name
                             'policeVariant': fl.hexid(pvar['key']) if pvar else None,
                             'policeVariantLabel': pvar['label'] if pvar else None,
                             # its tracker (TRACKERS): 'advanced', 'integrated' or None, and whether "untrack" can take it
                             # out (a parked car) or why not (REMOVE TRACKER)
                             'trackerKind': (trackers.get(r['guid']) or {}).get('kind'),
                             'trackerEdit': r['guid'] in trackers and trackers[r['guid']]['why'] is None,
                             'trackerWhy': trackers[r['guid']]['why'] if r['guid'] in trackers else None,
                             # 1.56.0 (GitHub #196): a car in a safehouse's parking whose tracker "untrack" takes out
                             # with "experimental" (trackerWhy 'parking')
                             'trackerExp': r['guid'] in trackers and trackers[r['guid']]['why'] == 'parking',
                             # a model Save Garage no longer adds (HELD BACK): the page says so on the car, with Remove
                             'heldBack': HELD_BACK.get(mh_inv),
                             # the red tag (RED TAG in the module notes): TAG_BIT in its VehicleBitSets, and whether Save
                             # Garage may clear it (a car an editor added) or why not
                             'tagged': r['guid'] in tags, 'untagEdit': tags.get(r['guid'], 'x') is None,
                             'untagWhy': tags.get(r['guid']) if r['guid'] in tags else None,
                             'property': fl.hexid(r['cols'][V_PROP]) if r['cols'][V_PROP] else None,
                             'spot': SPOT_INDEX.get(r['cols'][V_PARK] & M32), 'spotId': spot_id, 'record': bool(r['cols'][V_KEY]),
                             'key': (cars.get(r['guid']) or {}).get('key'), 'plate': (cars.get(r['guid']) or {}).get('plate'),
                             # the plate_text word its record holds, if any (PLATE WORD): the game shows that word's plate
                             'plateWord': (cars.get(r['guid']) or {}).get('word'),
                             'plateEdit': bool(cars.get(r['guid'])) and cars[r['guid']]['why'] in PLATE_EDIT,
                             'plateWhy': (cars.get(r['guid']) or {'why': 'layout'})['why'],
                             # 'set', 'placeholder' (the game's BOB  RU: it picks a plate when the car comes out) or 'none'
                             'plateState': (cars.get(r['guid']) or {}).get('state', 'none'),
                             # a plate change PS5-tested for this kind of record (a garage-form record with a plate)
                             'plateTested': (cars.get(r['guid']) or {}).get('tested', True),
                             'plateReverts': (cars.get(r['guid']) or {}).get('reverts', False),
                             'upgradeEdit': bool(up) and not up['why'],
                             'upgradeWhy': (up or {'why': 'layout'})['why'],
                             'upgrades': {'installed': up['installed'], 'canAdd': up['canAdd'], 'blocked': up['blocked']} if up and not up['why'] else None,
                             'installedParts': installed_parts,
                             # its visible mods (MODS; EXPERIMENTAL): whether the mod editor can change them, why not
                             # (not_parked, no_record, shared, street_record, layout or no_slots) and, when it can, the
                             # record's words (less tracker words) and per slot the part fitted (None: the stock) and the
                             # shop item under the car for it
                             'modEdit': r['guid'] in car_mods and car_mods[r['guid']]['why'] is None,
                             'modWhy': (car_mods.get(r['guid']) or {'why': 'layout'})['why'],
                             'mods': _mods_view(car_mods.get(r['guid'])),
                             # PAINT FINISH (1.57.0; EXPERIMENTAL): the finish its paint type words are, and whether
                             # "finishes" can change it (edit) or why not (why: a MODS why, paint_layout, paint_pns)
                             'paintFinish': _finish_view(_finish_state(car_mods.get(r['guid']), v, r)),
                             'sirenEdit': r['guid'] in car_sirens and car_sirens[r['guid']]['why'] is None,
                             'sirenWhy': (car_sirens.get(r['guid']) or {'why': 'layout'})['why'],
                             'siren': _siren_view(car_sirens.get(r['guid'])),
                             # POLICE SPEC (#155): whether the record is on the model's police spec, and whether it can
                             # be switched (specEdit; specWhy why not), PS5-tested for the model (specTested)
                             'policeSpec': bool((car_specs.get(r['guid']) or {}).get('police')),
                             'specEdit': (car_specs.get(r['guid']) or {'why': 'layout'})['why'] is None,
                             'specWhy': (car_specs.get(r['guid']) or {'why': 'layout'})['why'],
                             'specTested': (car_specs.get(r['guid']) or {}).get('model') in POLICE_SPEC_PS5,
                             # OWNERS: a car in a garage spot whose registration is one the game writes there
                             'ownerEdit': bool(r['cols'][V_PROP]) and (r['cols'][V_PARK] & M32) in SPOT_INDEX
                             and not r['cols'][V_IMPOUND] and ow in OWNER_LABEL,
                             # MOVING CARS: whether "moves" can put this car in another spot, or why not (_move_why)
                             'moveEdit': move_why is None, 'moveWhy': move_why,
                             # a standout look: moved only within the indoor spots of standard garages (_move_spot_ok)
                             'moveStandard': (r['cols'][V_PRESET] & M32) in standout.BY_PRESET,
                             # the phone app's name (NameOptions1/2, vehiclenames.py): the text and the two words
                             'appName': vn.text(r['cols'][V_B3], r['cols'][V_A5]),
                             'nameWords': [fl.hexid(r['cols'][V_B3] & M32), fl.hexid(r['cols'][V_A5] & M32)],
                             'trunk': _trunk_view(v, r),
                             'shareable': share_why is None, 'shareWhy': share_why,
                             'perf': perf_r, 'condition': cond_r, 'conditionEdit': cond_why is None,
                             'conditionWhy': cond_why, 'repairCost': vst.repair_cost(r['cols'][V_REPAIR])})
            if mh is not None:
                mod_models.add(mh)
        out['vehicles'] = vehicles
        out['untag'] = {'count': sum(1 for x in tags.values() if x is None), 'experimental': True, 'tested': False}
        # RECORD NUMBERS (1.58.0): cars whose record number another record of the save has, and which "renumber" changes
        try:
            clashes = _number_clashes(v, recs_list)
        except (KeyError, ValueError, TypeError):
            clashes = []
        groups = []
        for c in clashes:
            mem = []
            for m in c['members']:
                mh = _record_model(m['raw'])
                p = record_plate(m['raw'])
                r = m['row']
                mem.append({'key': fl.hexid(m['key']), 'model': fl.hexid(mh) if mh is not None else None,
                            'label': model_label(mh) if mh is not None else fl.hexid(m['key']),
                            'plate': plate_text(p[2]) if p else None, 'kind': m['kind'], 'renumber': m['renumber'],
                            'guid': '%016x' % (r['guid'] & M64) if r else None})
            groups.append({'number': c['number'], 'members': mem})
        out['numberClashes'] = {'groups': groups, 'count': sum(1 for c in clashes for m in c['members'] if m['renumber']),
                                'experimental': True, 'tested': False}
        spots = []
        for g in _garages(v):
            for k in range(g['capacity']):
                spots.append({'id': _spot_id(g['pid'], g['ambient'], k), 'property': fl.hexid(g['pid']), 'label': property_label(g['pid']),
                              'garage': 'garage_0%d' % g['capacity'], 'ambient': g['ambient'], 'index': k,
                              'free': (g['pid'], g['ambient'], k) not in taken,
                              'experimental': g['ambient']})
        out['spots'] = spots
        out['freeSpots'] = sum(1 for x in spots if x['free'] and not x['experimental'])
        st = fl.Stats(s.text(fl.STATS))
        po = st.value('propertiesowned')
        rule = sum(1 for pid in v['owned'] if pid in PROPERTIES and PROPERTIES[pid]['counted'])
        out['propertiesOwned'] = {'value': po, 'rule': rule, 'consistent': po == rule}
    # REMOVING A GARAGE (#313): for each owned property, whether it can be removed, who gave it, the cars in the way
    removal, out['garageRemoval'] = {}, {'experimental': True, 'tested': False, 'ledger': None}
    if v is not None:
        _lt, book = _ledger_or_none(s)
        ev = _ledger_evidence(book)
        origins = _garage_origins(v, ctx, ev)
        for pid in v['owned']:
            if pid in PROPERTIES:
                pl = _unown_plan(v, recs_list, pid, origins)
                removal[pid] = {'removable': pl['removable'], 'why': pl['why'], 'detail': pl['detail'],
                                'reason': _unown_refusal(pid), 'origin': pl['origin'], 'evidence': pl['evidence'],
                                'cars': pl['cars'], 'rows': len(pl['rows'])}
        out['garageRemoval']['ledger'] = {'zero': len(ev['zero']), 'paid': [-e[money.K_DELTA] for e in ev['paid']],
                                          'complete': ev['complete'], 'entries': ev['entries']}
    props = []
    for pid, p in PROPERTIES.items():
        o = v['owned'].get(pid) if v else None
        st_ = (ctx['unlock'].get(pid) or [None])[0] if ctx else None
        props.append({'id': fl.hexid(pid), 'kind': p['kind'], 'label': property_label(pid), 'name': p['name'],
                      'owned': o is not None, 'layoutOk': o['shape_ok'] if o else None,
                      'experimental': p['kind'] in EXPERIMENTAL_KINDS, 'layout': p['layout'],
                      'garages': [{'garage': 'garage_0%d' % GARAGES[c[3]], 'ambient': c[1] == S_AMBIENT}
                                  for c in p['containers'] if c[3] in GARAGES],
                      'catalog': st_[3] if st_ else None, 'counted': p['counted'], 'sold': p['sold'],
                      'storyGiven': p['storyGiven'], 'removal': removal.get(pid)})
    out['properties'] = props
    cat = []
    police = set(police_models())
    for mh, m in MODELS.items():
        if mh in HELD_BACK:
            continue                                    # not offered at all (HELD BACK)
        d = _donor(mh, False)
        child_rows = _vehicle_child_rows(mh)
        cat.append({'model': fl.hexid(mh), 'name': m['name'], 'label': m['label'], 'class': m['class'], 'tag': m['tag'],
                    'seen': m['seen'], 'trunk': m['trunk'], 'trunkFrom': TRUNK_FROM.get(mh), 'edition': m['edition'] or None,
                    'reason': m['reason'],
                    # an add-on's car whose add-on this save shows no sign of: added only with experimental
                    # (edition_not_owned, EDITION ADD-ON CARS in the module notes)
                    'editionMissing': bool(m['tag'] == 'edition' and m['edition'] and v is not None
                                           and not _has_edition(v, m['edition'])),
                    'owned': mh in owned_models, 'special': mh in SPECIAL_VEHICLES and d is not None,
                    # added on its own (record 'auto') it would go in without a record: refused unless experimental
                    # (no_parts_record), as it spawns without wheels (CARS WITHOUT A RECORD in the module notes)
                    'noRecord': _record_mode({'model': mh, 'edition': False, 'record': 'auto'}) == 'none',
                    'childRows': len(child_rows),
                    # the police look (POLICE LOOK in the module notes): added with "police": true;
                    # the rows and record bytes it writes, for the page's estimate
                    'policeLook': mh in police,
                    'policeRows': len(_written_child_rows(mh, True)) if mh in police else None,
                    'policeBytes': _police_build(mh)['bytes'] if mh in police else None,
                    # the police variants of the model (POLICE VARIANTS), added without experimental since 1.51.0
                    'policeVariants': [{'id': fl.hexid(x['key']), 'label': x['label'], 'ps5': x['ps5'],
                                        'rows': len(_written_child_rows(mh, True, x['key'])),
                                        'bytes': _police_build(mh, x['key'])['bytes'],
                                        'stripped': [n for n, _ in x['stripped'] if n != 'marker'],
                                        'roofBar': list(x['roof_bar']), 'slicktop': x['slicktop'], 'kind': x['kind'],
                                        'config': x['config'], 'standout': x['preset'] is not None,
                                        'unmarked': bool(x.get('unmarked')), 'experimental': bool(x.get('experimental'))}
                                       for x in gpv.of_model(mh) if _police_build(mh, x['key']) is not None],
                    'registered': any(slot == S_REGISTRATION for _, slot, _ in child_rows),
                    # POLICE SPEC (#155): the model has a <model>_police_spec an add can put its record on
                    'policeSpec': mh in POLICE_SPEC and d is not None, 'policeSpecTested': mh in POLICE_SPEC_PS5,
                    # GAME VARIANTS: its record is the game's own configuration (no save held one), EXPERIMENTAL
                    'gameBuild': bool(d and d.get('source') == 'gamedata'),
                    'gameBuildConfig': d.get('configNumber') if d and d.get('source') == 'gamedata' else None,
                    'donor': {'source': d['source'], 'words': d['words'], 'bytes': d['bytes'], 'upgrades': list(d['upgrades']),
                              'note': d['note']} if d else None,
                    'editionCar': EDITIONS[mh]['edition'] if mh in EDITIONS else None,
                    # AIRCRAFT CALLED WITH SCOOTERBROTHERS: an aircraft or other CALLABLE model that can take a road car's
                    # slot (it has a record), and a road car that can lend its slot ("slotModel")
                    'callable': mh in CALLABLE and d is not None, 'slotCar': mh in SLOT_CARS,
                    # WIDER CALLS: a class only the experimental wider calls take (CALLABLE_EXP); the page shows the
                    # crash warning on it
                    'callableExp': mh in CALLABLE_EXP and d is not None,
                    # CRASH-PRONE (CRASH_WARN_MODELS / CRASH_WARN_POLICE_SPEC): players report the game can crash when
                    # this is spawned, or when this model is spawned on police spec; the card shows crashWarnText. The
                    # ScooterBrothers call warning rides the "callable" flag above (the whole call category is reported
                    # crash-prone), so it is not repeated here. A warning only; nothing about what is written changes.
                    'crashWarn': mh in CRASH_WARN_MODELS, 'crashWarnSpec': mh in CRASH_WARN_POLICE_SPEC,
                    # 1.57.0: an added road car players report crashes when ScooterBrothers delivers it (CRASH_WARN_CALL);
                    # the Add card shows crashWarnCallText
                    'crashWarnCall': mh in CRASH_WARN_CALL,
                    # ARMED BUILDS: the configuration "armed": true writes on a call, with its weapon-mount parts
                    'armed': {'config': garm.ARMED[mh]['configNumber'],
                              'weapons': [fl.hexid(w) for w in garm.ARMED[mh]['weapons']]}
                             if mh in garm.ARMED and mh in CALLABLE and d is not None else None})
    out['catalogue'] = cat
    out['slotDefault'] = fl.hexid(SLOT_DEFAULT)
    # the mod editor's slots and options (MODS; EXPERIMENTAL): for the models of the save's cars, and which models Add a
    # car can add with a record
    # car can add with a record (addModels; their slots come from mod_catalogue, the /api/garage/mods route, to keep
    # this payload small)
    out['mods'] = dict(mod_catalogue(sorted(mod_models)),
                       addModels=[c['model'] for c in cat if not c['noRecord'] and not c['edition'] and gmods.slots(int(c['model'], 16))])
    out['sirens'] = {'experimental': True, 'tested': False,
                     'options': [{'hash': fl.hexid(h), 'name': name} for h, name in gp.ROOF_BARS],
                     # LIGHTS AND SIREN (1.54.0): per police model the game's liveries (by department), light pattern
                     # sets and siren sound part (garagepolicekit), and the departments' names
                     'departments': dict(gpk.DEPARTMENTS),
                     'kits': {fl.hexid(mh): {'sound': fl.hexid(k['sound'][0]) if k['sound'] else None,
                                             'liveries': [{'hash': fl.hexid(w), 'departments': list(ds)} for w, ds in k['liveries']],
                                             'lights': [{'hash': fl.hexid(w), 'colours': col, 'patterns': n, 'departments': list(ds)}
                                                        for w, col, n, ds in k['lights']]}
                              for mh, k in gpk.MODELS.items()}}
    out['policeLooks'] = police_looks()                  # the Police & emergency section (POLICE AND EMERGENCY SECTION)
    # the Experimental special-vehicle set, in a fixed curated order: only the ones that still have a donor record, each
    # flagged with whether a PS5 has shown it. The UI offers these on their own, never mixed into the normal car list.
    out['special'] = [{'model': fl.hexid(mh), 'tested': mh in SPECIAL_PS5_TESTED}
                      for mh in SPECIAL_VEHICLES if _donor(mh, False) is not None]
    eds = []
    for mh, e in EDITIONS.items():
        have = v is not None and any(r['slot'] == e['slot'] and v['by_guid'].get(r['parent_guid']) is v['exclusive'] for r in v['vehicles'])
        eds.append({'model': fl.hexid(mh), 'name': e['model'], 'label': model_label(mh), 'edition': e['edition'],
                    'garage': fl.hexid(e['garage']), 'garageLabel': property_label(e['garage']), 'owned': have,
                    'donor': bool(e['donor']),
                    # added only with experimental (edition_not_delivered): the GTA+ Elegy, issue #85
                    'experimental': mh in EDITION_EXPERIMENTAL,
                    # its edition garage holds only this car (EDITION_GARAGE_ONLY): the page warns before removing it
                    'garageOnly': mh in EDITION_GARAGE_ONLY})
    out['editionCars'] = eds
    out['tags'] = dict(Counter(m['tag'] for m in MODELS.values()))
    out['tracker'] = gt.read(b)                          # TRACKER REMOVAL: 'available', 'unlocked', 'done', 'too_early' or 'layout'
    return out


def fill_plan(b, models=None, unseen=False):
    """The "own every vehicle" request the game can hold: {'add': [{'model': hex}, ...], 'left': n, 'skipped': [...]} for
    apply(), listing the catalogue's models the save doesn't own, up to the free garage spots (the first free spot of
    each is picked by apply) and the phone's 40-vehicle limit. Models with a donor record come first (they are the cars
    the game can deliver), then the ones with an upgraded donor; with unseen=True also the models that would go in
    without a record (they spawn without wheels, so apply() takes them only with experimental: no_parts_record) and the
    rest that no game-written garage shows. Edition cars, special vehicles and cars the save already owns are left out;
    models limits it to those hashes. Nothing is written: read the plan, then call apply() with it."""
    r = read(b)
    if r.get('problem'):
        raise fl.FeatureError(r['problem'])
    want = None if models is None else {_hexid(x, 'bad_request') for x in models}
    owned = {c['model'] for c in r['catalogue'] if c['owned']}
    room = min(r['freeSpots'], MAX_VEHICLES - len(r['vehicles']))
    ranked = []
    for c in r['catalogue']:
        mh = int(c['model'], 16)
        if c['owned'] or c['special'] or c['tag'] == 'edition' or (want is not None and mh not in want):
            continue
        if (c['tag'] == 'garage_unseen' or c['noRecord'] or c['gameBuild']) and not unseen:
            continue                                    # experimental only: never in a game garage, no record to add, or
            # only the game's configuration (GAME VARIANTS)
        ranked.append((0 if c['donor'] and (c['donor']['source'] == 'native' or not c['donor']['upgrades']) else 1 if c['donor'] else 2, c['label'], c['model']))
    ranked.sort()
    picks = ranked[:max(0, room)]
    return {'add': [{'model': m} for _, _, m in picks], 'left': len(ranked) - len(picks), 'room': max(0, room),
            'withRecord': sum(1 for k, _, _ in picks if k < 2), 'owned': len(owned)}
