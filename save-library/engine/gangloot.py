"""Hideout-specific loot matches. See chapter 18 for evidence and open labels."""
TASKS = {
    "2e7a0f25": {"2c63ad9b": {"internal": "fishingshacksuniqueweapon", "label": "Kingfishers W-22"}},
    "3953cce8": {"62f59685": {"internal": "koltworksafe", "label": "Safe"}},
    "2c2805fa": {
        "81a945f4": {
            "internal": "m7weedgrowfindweapon",
            "label": "Marabunta Grande Type 9 SMG"
        },
        "5b7d3198": {
            "internal": "m7weedgrowfindvehicle",
            "label": "Albany Verdant Buccaneer"
        },
        "98716d44": {
            "internal": "m7weedgrowopensafe",
            "label": "Safe"
        },
        "d4144a19": {
            "internal": "m7weedgrowwarehousesafe",
            "label": "Warehouse safe"
        }
    },
    "4b3cabc3": {
        "912d0830": {
            "internal": "industrialweedgrowuniqueweapon",
            "label": "Chronic Vatra"
        },
        "8c8b252d": {
            "internal": "industrialweedgrowuniquevehicle",
            "label": "Vapid Cultivator Sandking"
        },
        "bc990401": {
            "internal": "industrialweedgrowsafe",
            "label": "Office safe"
        }
    },
    "9571600d": {
        "e1d1ffbe": {
            "internal": "carwashuniqueweapon",
            "label": "Final Chapter Shortstraw Shotgun"
        },
        "375f5d10": {
            "internal": "carwashuniquevehicle",
            "label": "Bravado Devil's Rope Gauntlet"
        },
        "e7a57fa9": {
            "internal": "carwashsafe",
            "label": "Garage office safe"
        }
    },
    "ae66d898": {
        "1e41eb1b": {
            "internal": "recordingstudiouniqueweapon",
            "label": "San4San K17 Pistol"
        },
        "57a15e80": {
            "internal": "recordingstudiovehicle",
            "label": "Buckingham Bourbon Windsor"
        },
        "a803df63": {
            "internal": "recordingstudiosafe",
            "label": "Recording room safe"
        }
    },
    "c6168629": {
        "6f7b4ead": {
            "internal": "graffitilabshotgun",
            "label": "Hostile Super400 Shotgun"
        },
        "4a78efa9": {
            "internal": "graffitilabsafe",
            "label": "Office safe"
        }
    },
    "5fe3c3ea": {
        "c71099d7": {
            "internal": "weaponsexportuniqueweapon",
            "label": "GRX 556 Assault Rifle"
        },
        "0dfe598f": {
            "internal": "weaponsexportuniquevehicle",
            "label": "Canis Gunrunner Kamacho"
        },
        "e882001f": {
            "internal": "weaponsexportuniquewatchcollectible",
            "label": "Crowex Octane Midas"
        },
        "e2f46dde": {
            "internal": "weaponsexportuniquesafe",
            "label": "Office safe"
        }
    },
    "4058221e": {
        "40b5d76a": {
            "internal": "cmp_drgkp_uniqueweapon",
            "label": "Kingpin Heathen Assault Rifle"
        },
        "37d50f8d": {
            "internal": "cmp_drgkp_uniquevehicle",
            "label": "Progen Royal Ruby Emerus"
        },
        "c6e7fcb8": {
            "internal": "cmp_drgkp_armorysafe1",
            "label": "Armoury safe 1"
        },
        "b48f5807": {
            "internal": "cmp_drgkp_armorysafe2",
            "label": "Armoury safe 2"
        }
    }
}

# English text table core/0898. The source and exceptions are in chapter 18.
TEXT_LABELS = {
    0x07f7d07a: 'Safe',
    0x207afff4: 'Steal the collectible vehicle',
    0x2ac63ae1: 'Safe',
    0x3486022e: 'Locked Safe',
    0x35c2bad6: 'Unique Variant',
    0x37704fa0: 'Supercar',
    0x55ae97e0: 'Locked Safe',
    0x62594b3e: 'Rob the safe',
    0x709d847a: 'Rob the safe',
    0x71611173: 'Safe',
    0x75bdc074: 'Motel Room Safe',
    0x7655311f: 'Office Safe',
    0x8081672c: 'Unique Variant',
    0x9ba583f2: 'Locked safe',
    0x9ca9a3d6: 'Office Safe',
    0x9d77d30c: 'Locked Safe',
    0x9e0d9d1c: 'Garage Safe',
    0xa0cc8099: 'Rob the safe',
    0xa19135fb: 'Closet Safe',
    0xb28b2416: 'Steal the collectible weapon',
    0xc0e4c7ba: 'Armory Safe',
    0xc7887cc1: 'Locked Safe',
    0xdaeefb4e: 'Custom Shotgun',
    0xdd720568: 'Custom Motorcycle',
    0xf86189e0: 'Custom Shotgun',
}

INFERRED = {}

# Owner + label -> task. Generic labels recur, so both IDs must match.
SITE_TASKS = {
    (0x2e7a0f25, 0x111243ee): "2c63ad9b",
    (0x3953cce8, 0xb6fb4e0f): "62f59685",
    # Hog Stars vehicle-only pickup. The original UI string says Custom Motorcycle.
    (0x9571600d, 0xdd720568): "375f5d10",
    # Leonida rifle-only and vehicle-only saves independently confirm both labels.
    (0x5fe3c3ea, 0xfd6b9053): "c71099d7",
    (0x5fe3c3ea, 0x39a9bae8): "0dfe598f",
    (0x4058221e, 0x37704fa0): "37d50f8d",
    (0x4058221e, 0x8081672c): "40b5d76a",
    (0x5fe3c3ea, 0x9654ebf3): "e882001f",
    (0x5fe3c3ea, 0x709d847a): "e2f46dde",
    (0x4b3cabc3, 0x06986915): "8c8b252d",
    (0x4b3cabc3, 0x15c91700): "912d0830",
    (0x2c2805fa, 0x207afff4): "5b7d3198",
    (0x2c2805fa, 0xb28b2416): "81a945f4",
    (0xae66d898, 0x06986915): "57a15e80",
    (0xae66d898, 0x35c2bad6): "1e41eb1b",
    (0x9571600d, 0xdaeefb4e): "e1d1ffbe",
    (0xc6168629, 0xf86189e0): "6f7b4ead",
}



