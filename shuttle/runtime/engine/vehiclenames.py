# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""The phone vehicle app's car names (Scooter Bros, Rename): data only, for the Garage's app name and vehicle share codes.

The app has no text field: a name is two words picked from the game's two fixed lists, VEH_NAME_1..56 and
VEH_LAST_NAME_1..63 (English text table; the German one changes only Mr. and Ms.). The save keeps them in the
vehicle row's columns NameOptions1 ($0xb3d46c50, garage.V_B3) and NameOptions2 ($0xa5a2cfed, garage.V_A5), one per
column, as the word's text label hash (joaat of the lower-case label) in a signed int32; 0 is no word (the car keeps its
model name). Read on the owner's saves (6 Dec 2026): (VEH_NAME_13, VEH_NAME_55) is "Dragway Turbo" and
(VEH_LAST_NAME_19, VEH_LAST_NAME_6) "Dream Car", so either column can hold a word of either list. Labels and hashes
come from the game's text tables (joaat-checked in tests/test_vehicle_share.py); the order below is the game's and is
the index a share code uses (1-based, 0 = no word), so it never changes.

NAMES: (label, hash, English) in the game's order, the 56 first words then the 63 last words.
GERMAN: the German text where it isn't the English."""

NAMES = (
    ('VEH_NAME_1', 0x75c53988, 'Betty'),
    ('VEH_NAME_2', 0x67b49d67, 'Big'),
    ('VEH_NAME_3', 0x7a6bc2d5, 'Boadicea'),
    ('VEH_NAME_4', 0xae14aa26, 'Bonito'),
    ('VEH_NAME_5', 0x2e2a2a4f, 'Burner'),
    ('VEH_NAME_6', 0x1f9a8d30, 'Busted'),
    ('VEH_NAME_7', 0x51ddf1b6, 'Car Pool'),
    ('VEH_NAME_8', 0x4319542d, 'Colonel'),
    ('VEH_NAME_9', 0x036054b4, 'Cranky'),
    ('VEH_NAME_10', 0xae2942ad, 'Daily'),
    ('VEH_NAME_11', 0x3086c762, 'Deadass'),
    ('VEH_NAME_12', 0x1e5122f7, 'Demolition'),
    ('VEH_NAME_13', 0x11020859, 'Dragway'),
    ('VEH_NAME_14', 0x82606b1c, 'Everyday'),
    ('VEH_NAME_15', 0x05197088, 'Flying'),
    ('VEH_NAME_16', 0xfad75c04, 'Frosty'),
    ('VEH_NAME_17', 0xe99eb993, 'Getaway'),
    ('VEH_NAME_18', 0x3f566501, 'Gnarly'),
    ('VEH_NAME_19', 0x072774ac, 'Greased-up'),
    ('VEH_NAME_20', 0xcc312a14, 'Highway'),
    ('VEH_NAME_21', 0xfb2387f8, 'Holy'),
    ('VEH_NAME_22', 0xe8dee36f, 'Jolly'),
    ('VEH_NAME_23', 0x8a0ba5ce, 'Juicy'),
    ('VEH_NAME_24', 0x77670085, 'Jumbo'),
    ('VEH_NAME_25', 0xc64e9e4f, "Lil'"),
    ('VEH_NAME_26', 0xb400f9b8, 'Love Fist'),
    ('VEH_NAME_27', 0x4ce1ab7b, 'Meat'),
    ('VEH_NAME_28', 0x427996ab, 'Menace'),
    ('VEH_NAME_29', 0x6d8aeccd, 'Midnight'),
    ('VEH_NAME_30', 0xeb2a66e6, 'Money'),
    ('VEH_NAME_31', 0x978fbfb6, 'Mr.'),
    ('VEH_NAME_32', 0x841a18cb, 'Ms.'),
    ('VEH_NAME_33', 0xb20974a9, 'Mucho'),
    ('VEH_NAME_34', 0xa04ed134, 'Nasty'),
    ('VEH_NAME_35', 0x4894a1c1, 'OG'),
    ('VEH_NAME_36', 0x3cf28a7d, "Ol'"),
    ('VEH_NAME_37', 0x6b57e747, 'Patrol'),
    ('VEH_NAME_38', 0x599943ca, 'Pretty'),
    ('VEH_NAME_39', 0x4c36291c, 'Road'),
    ('VEH_NAME_40', 0x3b0c0570, 'Rocket'),
    ('VEH_NAME_41', 0x549c3890, "Screamin'"),
    ('VEH_NAME_42', 0xf603fb61, 'Sleeper'),
    ('VEH_NAME_43', 0x083e9fd6, 'Slick'),
    ('VEH_NAME_44', 0x1168b22a, 'Slippery'),
    ('VEH_NAME_45', 0x23985689, 'Stanky'),
    ('VEH_NAME_46', 0xaf906e77, 'Street'),
    ('VEH_NAME_47', 0xbf430de0, 'Stunt'),
    ('VEH_NAME_48', 0xc881205c, 'Swamp'),
    ('VEH_NAME_49', 0xda6ec437, 'Sweaty'),
    ('VEH_NAME_50', 0x3989d4ec, 'Sweet'),
    ('VEH_NAME_51', 0x2b47b868, 'Swift'),
    ('VEH_NAME_52', 0xf2fbc7b9, 'Thick'),
    ('VEH_NAME_53', 0xe4b5ab2d, 'Tiny'),
    ('VEH_NAME_54', 0x2d49bc54, 'Tricked-out'),
    ('VEH_NAME_55', 0x001a61f6, 'Turbo'),
    ('VEH_NAME_56', 0xb81651ef, 'Wet'),
    ('VEH_LAST_NAME_1', 0xd6ec9374, '4x4'),
    ('VEH_LAST_NAME_2', 0xe92237df, 'Beast'),
    ('VEH_LAST_NAME_3', 0x3740541a, 'Beater'),
    ('VEH_LAST_NAME_4', 0x418e68b6, 'Bike'),
    ('VEH_LAST_NAME_5', 0xa213a9c7, 'Brick'),
    ('VEH_LAST_NAME_6', 0xf476ce8c, 'Car'),
    ('VEH_LAST_NAME_7', 0xfeb0e300, 'Champion'),
    ('VEH_LAST_NAME_8', 0xd12c07f7, 'Chaser'),
    ('VEH_LAST_NAME_9', 0x6d003f99, 'Chopper'),
    ('VEH_LAST_NAME_10', 0xbcafc855, 'Commuter'),
    ('VEH_LAST_NAME_11', 0x96dbfcaa, 'Convertible'),
    ('VEH_LAST_NAME_12', 0xa8499f89, 'Coupe'),
    ('VEH_LAST_NAME_13', 0x748137f5, 'Cowboy'),
    ('VEH_LAST_NAME_14', 0x85885a03, 'Cruiser'),
    ('VEH_LAST_NAME_15', 0x3fd24e98, 'Crusher'),
    ('VEH_LAST_NAME_16', 0x617091d4, 'Dancer'),
    ('VEH_LAST_NAME_17', 0x3d5f49b6, 'Dog'),
    ('VEH_LAST_NAME_18', 0x4ea0ec39, 'Donk'),
    ('VEH_LAST_NAME_19', 0x18da80ad, 'Dream'),
    ('VEH_LAST_NAME_20', 0xad91a8f9, 'Face'),
    ('VEH_LAST_NAME_21', 0x757eb8d0, 'Granny'),
    ('VEH_LAST_NAME_22', 0x67451c5d, 'Guzzler'),
    ('VEH_LAST_NAME_23', 0x5209f1e7, 'Hatchback'),
    ('VEH_LAST_NAME_24', 0x43d3557a, 'Hog'),
    ('VEH_LAST_NAME_25', 0x521ef215, 'Hot Rod'),
    ('VEH_LAST_NAME_26', 0x44c85768, 'Hustler'),
    ('VEH_LAST_NAME_27', 0x2e982b08, 'Killer'),
    ('VEH_LAST_NAME_28', 0x1f5e8c95, 'Lover'),
    ('VEH_LAST_NAME_29', 0xe73b9c4c, 'Lowrider'),
    ('VEH_LAST_NAME_30', 0x53baf439, 'Machine'),
    ('VEH_LAST_NAME_31', 0x10f16ea3, 'Mami'),
    ('VEH_LAST_NAME_32', 0x334fb363, 'Milker'),
    ('VEH_LAST_NAME_33', 0xeadba278, 'Mobile'),
    ('VEH_LAST_NAME_34', 0xdcfd06bb, 'Monster'),
    ('VEH_LAST_NAME_35', 0xd64df95d, 'Mudder'),
    ('VEH_LAST_NAME_36', 0xc8885dd2, 'Nightmare'),
    ('VEH_LAST_NAME_37', 0xd744fb4f, 'Papi'),
    ('VEH_LAST_NAME_38', 0xc59f5804, 'Pickup'),
    ('VEH_LAST_NAME_39', 0xb2f532b0, 'Racer'),
    ('VEH_LAST_NAME_40', 0xf389b2b4, 'Raider'),
    ('VEH_LAST_NAME_41', 0x009dccdc, 'Rear-ender'),
    ('VEH_LAST_NAME_42', 0x0e506841, 'Rider'),
    ('VEH_LAST_NAME_43', 0x9d0a85b7, 'Rig'),
    ('VEH_LAST_NAME_44', 0xaad4214a, 'Rizzler'),
    ('VEH_LAST_NAME_45', 0xd7447a2e, 'Roller'),
    ('VEH_LAST_NAME_46', 0xab0b21bc, 'Runner'),
    ('VEH_LAST_NAME_47', 0x73e13365, 'Rust Bucket'),
    ('VEH_LAST_NAME_48', 0xc97ddea1, 'Scooter'),
    ('VEH_LAST_NAME_49', 0x8fb6eb10, 'Scrambler'),
    ('VEH_LAST_NAME_50', 0x22a69965, 'Sedan'),
    ('VEH_LAST_NAME_51', 0x50d4f5c1, 'Slammer'),
    ('VEH_LAST_NAME_52', 0x3e4550a2, 'Smuggler'),
    ('VEH_LAST_NAME_53', 0xed77af04, 'Streaker'),
    ('VEH_LAST_NAME_54', 0xdbcb0bab, 'SUV'),
    ('VEH_LAST_NAME_55', 0x0925665f, 'Tank'),
    ('VEH_LAST_NAME_56', 0xf76fc2f4, 'Tin Can'),
    ('VEH_LAST_NAME_57', 0x22271856, 'Truck'),
    ('VEH_LAST_NAME_58', 0x3498bd39, 'Tuner'),
    ('VEH_LAST_NAME_59', 0x3ec2d18d, 'Van'),
    ('VEH_LAST_NAME_60', 0xcbbc6a66, 'Wagon'),
    ('VEH_LAST_NAME_61', 0xb9f546d8, 'Wheels'),
    ('VEH_LAST_NAME_62', 0x817055c3, 'Whip'),
    ('VEH_LAST_NAME_63', 0xaf5931a0, 'Widowmaker'),
)
GERMAN = {'VEH_NAME_31': 'Mister', 'VEH_NAME_32': 'Miss'}
BY_HASH = {h: (label, en) for label, h, en in NAMES}
INDEX = {h: i for i, (_, h, _) in enumerate(NAMES, 1)}


def word(h):
    """The English text of a name word by its hash (an int, signed or not), or None."""
    x = BY_HASH.get(h & 0xffffffff) if isinstance(h, int) else None
    return x[1] if x else None


def text(n1, n2):
    """The app name of a car from its two columns, the words joined by a space; None when neither holds a word."""
    ws = [w for w in (word(n1), word(n2)) if w]
    return ' '.join(ws) or None
