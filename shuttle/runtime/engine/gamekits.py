# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Gun recipes from the game's own item database, for guns.py: guns the gun shop sells whose default kit no game-written
save we have shows bought. Hashes and names only; nothing from a save.

WHERE THEY COME FROM
  The item database (story000.rpf/data/itemdatabase/catalog_sp.rpf/catalog_sp.zmt, the file tools/gen_gamenames.py
  reads) has a table (root map 5b78db8f) of the rows the game puts under a weapon it gives you: the weapon's default kit
  in its kit slot and, under the kit, one part per slot, each holding 1 and equipped. For the 44 guns whose recipe
  gundata.py and gunvariants.py took from game-written saves, the table gives that very recipe for 40 (kit, kit slot,
  every part and its slot); the other 4 differ by a part or two the saves had swapped or not yet had. So a gun the
  saves only show with a reward finish can be given the way the shop sells it.

RECIPES: weapon -> (kit, kit slot, ((part, part slot), ...)), gundata.py's shape, in the table's order (names, or hashes
  where the names aren't known).
LABELS: weapon hash -> the game's name for it (the item database's name label), for guns itemnames.py has no name for.
Not tested on a PS5 yet: offered with the other experimental guns.

  Hillinger M306 TMR (weaponspec_tacrifle_marksman_adv, the m14ebr model; NeoK182, 1.51.0). The game sells it in the
  gun shop (catalog_shop_sp lists it and its default kit). The saves we have only show it with the Black Eagle Import
  finish (weaponkit_tacrifle_marksman_adv_excon_puzzbew_01), an award (catalog_awards_sp), which gunvariants.py took
  as its recipe with no parts; this gives it the shop's default kit and its 10 parts instead.

  The other seven More guns with only a finish (1.53.0, PS5 test of 6 Dec 2026: "the guns didnt work i didnt see them").
  Kozlov KVGA-12, Hillinger Heathen, Girardi ES18, Scorpio Akulus, Goodwin Comshot 12, Fairview FF-50 and Shrewsbury
  SMS-01 came from gunvariants.py as "a story-given gun": the gun row with one reward, ex-con, import or featured
  finish equipped and no parts (the Kozlov with the Final Chapter kit, the Heathen with the Vice City kit). That shape
  only ever came from saves an editor wrote (the reference saves, Save Garage's own More guns). In the owner's PS5 test
  the Kozlov and the Heathen added that way weren't in the weapon wheel (no stored gun is: guns.py WHERE ADDED GUNS
  GO), though the game kept their rows and listed
  their finishes in OwnedWeaponsHistory when it saved again (the autosave of 19:42 that day). What the game writes for
  these guns:
  * the gun shop sells all seven (catalog_shop_sp names each gun and its _001 kit, as it does the TMR);
  * the item database's table gives each a default kit, in the slot every kit of that gun sits in
    (gunvariants.KIT_SLOT), with one part per slot, each 1 and equipped;
  * a player's game-written saves (one console's GUIDs throughout, six slots, 6 Dec 2026) hold the Girardi ES18 and
    the Scorpio Akulus as exactly that: the default kit equipped and its 9 and 5 parts, matching the table part for
    part, with no finish; and wherever a save holds one of the seven with a finish, the default kit carrying the parts
    is beside it (the owner's 1 Dec save, the 100% save), the finish not equipped.
  So each is now given the way the shop sells it, like the TMR, and a finish ("Every finish") goes beside it, not
  equipped, as in those saves. Its parts in Wardrobe and gear then have a kit to go under (items.py NO STANDARD KIT).
  Names are not known for these kits and parts, so they are hashes, as the item database has them.

  Five more shop guns and the Goodwin LMG 6's standard kit (1.55.0, dev_scratch/findings/vehicles-weapons.md items 1
  and 10). The Klose K17 MCD, AdB PD-90, Hillinger M306, Deever Tech GLR40 and Hauners H-AT RPG are sold in the gun
  shop and weren't on the Guns tab at all (NEW_155). Each recipe is the item database table's default kit, kit slot and
  parts, in the table's order. Checked part for part against the saves on this machine (read only, nothing copied):
  * the game-written 20261206-175125 SARC0002 holds Jason's M306 (a mission's loaned gun, slot b0d77466) with
    exactly this kit, slot and 8 parts, each 1 and equipped;
  * saves of unknown origin, with one console's GUIDs throughout (saves/SARC0001, SARC0002, SARC0009 and others), hold
    all five bought: the gun row as guns.py writes one, the default kit equipped and exactly these parts in this order,
    1 and equipped. The RPG has no parts; a few Jason rows hold extra parts the player bought (a camo, a sight), never
    fewer than these;
  * the Goodwin LMG 6 (GPMG): every game-written save holds the one the story gives, Francisco's LMG 6
    (weaponkit_heavy_gpmg_character_kordell_01) and no parts, which gunvariants.py took as its recipe; added that way
    in the 1.53.0 PS5 test it didn't reach the weapon wheel. The table's standard kit is a1bf5c2b with 10 parts, and
    saves/SARC0001 holds it beside Francisco's kit for both characters with exactly those 10 parts. So it now gets the
    shop's kit, like the seven above; "Every finish" adds Francisco's kit beside it, not equipped.
  Every one of them, like any added gun, is written stored, so it arrives in the car's trunk (guns.py WHERE ADDED GUNS
  GO). Not tested on a PS5.
"""

RECIPES = {
    'weaponspec_tacrifle_marksman_adv': ('weaponkit_tacrifle_marksman_adv_001', 'slotid_weaponkit_tacrifle_marksman_adv', (
        ('weaponmod_tacrifle_marksman_stock_modular_01', 'slotid_weaponmod_tacrifle_marksman_stock'),
        ('weaponmod_tacrifle_marksman_magazine_regular_01', 'slotid_weaponmod_tacrifle_marksman_magazine'),
        ('weaponmod_tacrifle_marksman_frame_modular_01', 'slotid_weaponmod_tacrifle_marksman_frame_adv'),
        ('weaponmod_tacrifle_marksman_pgrip_regular_01', 'slotid_weaponmod_tacrifle_marksman_pgrip'),
        ('weaponmod_tacrifle_marksman_hguard_modular_01', 'slotid_weaponmod_tacrifle_marksman_hguard_adv'),
        ('weaponmod_tacrifle_marksman_sight_regular_01', 'slotid_weaponmod_tacrifle_marksman_sight'),
        ('weaponmod_tacrifle_marksman_bolt_regular_01', 'slotid_weaponmod_tacrifle_marksman_bolt'),
        ('weaponmod_tacrifle_marksman_trigger_modular_01', 'slotid_weaponmod_tacrifle_marksman_trigger_adv'),
        ('weaponmod_tacrifle_marksman_muzzle_regular_01', 'slotid_weaponmod_tacrifle_marksman_muzzle'),
        ('weaponmod_tacrifle_marksman_barrel_regular_01', 'slotid_weaponmod_tacrifle_marksman_barrel'),
    )),
    # 1.53.0: the seven that came with only a finish (above); kit, kit slot and parts as the item database has them
    'weaponspec_shotgun_auto_default': (0xe0a915ad, 0x55c29e75, (          # Kozlov KVGA-12
        (0x16e7a6aa, 0x3be6c585),
        (0x1e3588d9, 0x1a4fa682),
        (0x1fa0df46, 0x3a0220bc),
        (0x67d0b629, 0xbf044503),
        (0x83105da7, 0x97848529),
        (0xa082f909, 0x97aef7d1),
        (0xb2678d98, 0xfe5ea24d),
        (0xc38af2b1, 0xecfab70e),
        (0xd2e3ffec, 0x23b49915),
        (0xea798e50, 0x529f9d5d),
        (0xf19afa3a, 0x7c007222),
    )),
    'weaponspec_autorifle_bullpup_default': (0xf1ed4101, 0xa4dbd8ca, (     # Hillinger Heathen
        (0x13229dd1, 0x94e13db5),
        (0x39ddc11d, 0x59b77b43),
        (0x3b3eb55d, 0x37cca895),
        (0x5cd36538, 0x5dbd085d),
        (0x6e7062a0, 0x939ef002),
        (0x70092165, 0x480546e9),
        (0x7549ab39, 0xd0c15a3b),
        (0x858771e4, 0xdbd3ca8f),
        (0xb7af74ed, 0xfb42d686),
        (0xd197dfd3, 0xb89af8b2),
    )),
    'weaponspec_pistol_military_burst': (0xda862409, 0x8dd79903, (         # Girardi ES18
        (0x2ae4a682, 0x56e2e477),
        (0x505e4b62, 0x741525ab),
        (0x5f5bc59f, 0x155872eb),
        (0x629f205a, 0xfcd39fe0),
        (0x67d95084, 0x747eb7eb),
        (0x8e5fdf83, 0xd819b52f),
        (0x9377e92e, 0x386173cc),
        (0xb9b8643e, 0x800eceb3),
        (0xee48726a, 0xe5120b4e),
    )),
    'weaponspec_revolver_heavy_default': (0xd964b0e1, 0x2522b031, (        # Scorpio Akulus
        (0x294483dd, 0x35bcef9d),
        (0x464ac00a, 0x8504d67a),
        (0x7888dd44, 0xf28d8856),
        (0x87be46d8, 0xee626bf6),
        (0x91a7607c, 0xb7349d3b),
    )),
    'weaponspec_shotgun_assault_default': (0xd4ca8a71, 0x6d6a06cf, (       # Goodwin Comshot 12
        (0x12e4ff6f, 0x84f73a2b),
        (0x25711c1f, 0x90ff1adf),
        (0x2fc69d3c, 0x47e821cc),
        (0x52c52d9c, 0xf5a9ce40),
        (0x60f61749, 0x3c958572),
        (0x68787a2a, 0x41c4a664),
        (0x74567ebf, 0x7bdaa6d8),
        (0xa4d5876a, 0x9998fa8a),
        (0xc925b138, 0x951b14ac),
        (0xdaca97b5, 0xdc37ece0),
        (0xe050acd5, 0x73bcd2e8),
    )),
    'weaponspec_sniper_heavy_default': (0x8b6e8985, 0x3339b2cd, (          # Fairview FF-50
        (0x0e01b3bc, 0x334cfbef),
        (0x267c1966, 0xd3cae0dd),
        (0x365d973a, 0x88ff161c),
        (0x3eeaa0f2, 0x89a83161),
        (0x449bb9d2, 0xf169c2c6),
        (0x517353fc, 0x7debef7d),
        (0x544ed262, 0x57625c88),
        (0xa140ad7e, 0x38120d6d),
        (0xc225ffb3, 0x26d668e6),
    )),
    'weaponspec_sniper_hunter_adv': (0x11e019aa, 0xe865fab8, (             # Shrewsbury SMS-01
        (0x0cdf0a9f, 0x65c4047b),
        (0xa18bc3b1, 0x1c2a61e1),
        (0xaeeeb143, 0x17e5a82d),
        (0xdfb3d1e8, 0xb15a34ad),
        (0xed009058, 0xc2922389),
    )),
    # 1.55.0: five shop guns the Guns tab didn't offer, and the GPMG's standard kit (above); the item database's rows
    'weaponspec_pistol_polymer_auto': (0xc8a93ddc, 0x7e3a4ebe, (           # Klose K17 MCD
        (0x14a423ce, 0xb5bac46e),                                           # the 24-round magazine
        (0x1f1e807f, 0xb580ddab),                                           # weaponmod_pistol_polymer_barrel_regular_01
        (0x2c5f7133, 0xac2fa8cb),                                           # weaponmod_pistol_polymer_slide_regular_01
        (0x3bff743d, 0xa22589b9),                                           # weaponmod_pistol_polymer_sight_regular_01
        (0x5ff0d82f, 0x0a8f7d14),                                           # weaponmod_pistol_polymer_trigger_regular_01
        (0x73e9e610, 0xf516f908),                                           # Full Auto
        (0xfd17e8ea, 0xcfe1986b),                                           # weaponmod_pistol_polymer_frame_regular_01
    )),
    'weaponspec_smg_assault_default': (0xbd4cc99d, 0x240e43d6, (          # AdB PD-90
        (0x01ce1635, 0x126d51dc),
        (0x4fcd4837, 0x0685733c),
        (0x52b9baa4, 0x2b99cee9),
        (0x6c3bd892, 0x611cbaf9),
        (0x76c78d85, 0x11df8310),
        (0xb4a7d269, 0xb738d1ce),
        (0xc4b8e144, 0x6844819b),
        (0xfb877597, 0xa57aa164),
        (0xfd54e5a5, 0x6cb52305),
    )),
    'weaponspec_tacrifle_marksman_default': (0x388f0b4f, 0x79eacd20, (    # Hillinger M306
        (0x18cfe777, 0x130043f4),
        (0x23be111d, 0xe1a080e9),
        (0x68a0ef81, 0xf24cefbb),
        (0x99b53598, 0xb0bd1888),
        (0xa1b8b575, 0x505f0d2c),
        (0xa6729db2, 0x4ca05bd2),
        (0xe060be6e, 0x14e01e0c),
        (0xff4df941, 0x03d6567c),
    )),
    'weaponspec_launched_grenade_default': (0x8a61ac9b, 0xdb6f4fa0, (     # Deever Tech GLR40
        (0x18f93dfd, 0xb489b2c3),
        (0x60abd50d, 0x742614ec),
        (0x904ae632, 0xcdd44c6d),
        (0xe03724f3, 0x20d21cdc),
    )),
    'weaponspec_launched_rpg_default': (0xba673de7, 0xd0685340, ()),       # Hauners H-AT RPG: the kit has no parts
    'weaponspec_heavy_gpmg_default': (0xa1bf5c2b, 'slotid_weaponkit_heavy_gpmg', (   # Goodwin LMG 6 (0x44fdad6b)
        (0x11c33723, 0x480b65aa),
        (0x1b31db19, 0x79a55ad3),
        (0x653c3a97, 0xd1cb4b44),
        (0x7045d3c4, 0xdf931412),
        (0x7f096f90, 0x40844537),
        (0x8093feb4, 0x36ff043e),
        (0x885dc69d, 0x8ad90b8e),
        (0x999903eb, 0xad5fbf30),
        (0xa79ef6c5, 0x504e40ab),
        (0xc08f7b81, 0x319de57a),
    )),
}
# the guns above that 1.55.0 added (the GPMG's recipe changed); guns.read marks them new and not tested on a PS5
NEW_155 = ('weaponspec_pistol_polymer_auto', 'weaponspec_smg_assault_default', 'weaponspec_tacrifle_marksman_default',
           'weaponspec_launched_grenade_default', 'weaponspec_launched_rpg_default', 'weaponspec_heavy_gpmg_default')

# the guns above that held only a finish before 1.53.0, with that finish (guns.read names one a save still holds that way)
FINISH_ONLY_BEFORE = {
    0x62315124: 0x79e5735b,       # Kozlov KVGA-12: weaponkit_shotgun_auto_reward_fchapter_01
    0x1cdd313e: 0x1cdb2cbb,       # Hillinger Heathen: weaponkit_autorifle_bullpup_shop_featured_01
    0xb46f4efe: 0xab657cd9,       # Girardi ES18: weaponkit_pistol_military_burst_reward_guardia_01
    0xa96d4140: 0xcfe4614a,       # Scorpio Akulus: weaponkit_revolver_heavy_reward_kfish_01
    0x8a47693c: 0xa634a68b,       # Goodwin Comshot 12: weaponkit_shotgun_assault_excon_discoklmg_01
    0xf6f083a9: 0x811509a3,       # Fairview FF-50: weaponkit_sniper_heavy_ie_murder_01
    0xc4e9d4ed: 0x9ba43839,       # Shrewsbury SMS-01: weaponkit_sniper_hunter_adv_ie_gunnt_01
    0xcf339c0d: 0xd6856f41,       # Hillinger M306 TMR (1.51.0): weaponkit_tacrifle_marksman_adv_excon_puzzbew_01
}

# the hashes of the names above, so a test can check them against the item database's own (catalog_sp, 5b78db8f)
HASHES = {
    'weaponkit_tacrifle_marksman_adv_001': 0x14212680,
    'slotid_weaponkit_tacrifle_marksman_adv': 0x15cab0cf,
    'weaponmod_tacrifle_marksman_stock_modular_01': 0x23526d59,
    'weaponmod_tacrifle_marksman_frame_modular_01': 0x3866518b,
    'slotid_weaponmod_tacrifle_marksman_frame_adv': 0xf05f4e82,
    'weaponmod_tacrifle_marksman_hguard_modular_01': 0x483d54b5,
    'slotid_weaponmod_tacrifle_marksman_hguard_adv': 0xf234daf9,
    'weaponmod_tacrifle_marksman_trigger_modular_01': 0xb5951bc6,
    'slotid_weaponmod_tacrifle_marksman_trigger_adv': 0x05a62561,
}

LABELS = {
    0xcf339c0d: 'Hillinger M306 TMR',
    0x62315124: 'Kozlov KVGA-12',
    0x1cdd313e: 'Hillinger Heathen',
    0xb46f4efe: 'Girardi ES18',
    0xa96d4140: 'Scorpio Akulus',
    0x8a47693c: 'Goodwin Comshot 12',
    0xf6f083a9: 'Fairview FF-50',
    0xc4e9d4ed: 'Shrewsbury SMS-01',
    # 1.55.0 (the item database's name labels, idb_weapon)
    0x58a6daa2: 'Klose K17 MCD',
    0x78f78bad: 'AdB PD-90',
    0xacbf3e81: 'Hillinger M306',
    0x7115d13a: 'Deever Tech GLR40',
    0x1fef3cbd: 'Hauners H-AT',
    0x517ab3f0: 'Molotov',                  # gundata.THROWN_155
    0x82ace2d4: 'Flash Grenade',
}
