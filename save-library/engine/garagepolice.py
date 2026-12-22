# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
# The police part lists and the Tempesta rows below are adapted from Neon Tide (NeonTideVI/neon-tide, commit a0e5b85,
# neon-save-editor/src/builds.rs POLICE and MOD_ROWS, and vehicles.rs SERVICE), Copyright the Neon Tide contributors,
# GNU GPL-3.0-or-later. See CREDITS.md.
"""Police looks for the Garage: the game's own patrol-car parts on a normal car (Save Garage feature data, engine only;
used by garage.py). Tested on the owner's PS5 (1.45.0 build, confirmed 3 Dec 2026) on a save with Randy's "¡Dale
Mamba!" done. A player's PS5 (Discord, 1.49.0) showed his Police '19 Buffalo with a tracker that no mod shop would take:
its patrol list below holds the integrated tracker word 0x3a402c7e, and the Tempesta's rows the advanced tracker row
(0x2650b00f at slotid_vmod_tempesta_base_tracker 0x94e5b446). The lists stay as Neon Tide read them; since 1.50.0
garage.py writes neither tracker (garage.py TRACKERS, POLICE LOOK THE TRACKER).

WHAT A POLICE CAR IS IN A SAVE (what Neon Tide found, read from its code and changelog, never run)
  A vehicle record (Vehicles section 7e56d644) names a spec and a model and lists the car's parts (tag-1 words). The
  game has a second spec for 30 models, <model>_police_spec, and its patrol cars carry parts no civilian build has: the
  roof light bar of most of them (cmn_siren_roofbar1_02 0xb7ec0dd7 on the '19 Buffalo, cmn_siren_roofbar1_01 0x5d95d924
  on the Tempesta), the department's markings (a paint job, one part
  like any other) and a few unnamed police parts (POLICE_MARKERS are in every police list Neon Tide read). Neon Tide
  read the full part list of two patrol cars the game itself put on the street and that a player drove in a save: a
  Pegassi Tempesta (128 parts, the Vice Beach patrol car) and a '19 Bravado Buffalo (157 parts). Those two lists are
  the data here. One part of the Tempesta's list (0xbcd8a25f, advanced_tracker) is one Neon Tide and Save Garage leave
  out of every record they build (garage.OMITTED_PARTS), and since 1.50.0 the '19 Buffalo's integrated_tracker too.

  Neon Tide offers two ways to add one, and says what each did on a PS5 (CHANGELOG 0.5.10 to 0.5.18):
  * the POLICE BUILD: the record names <model>_police_spec. Its police Tempesta (0.5.17) "was delivered and driven",
    and its police Montagne "arrives as a police car, siren and lights working". But such a car is a police vehicle to
    the game: "unlike the police build, [the police look] takes fuel at a gas station and can be modded". The row's
    item is a second problem: only three police spec items are known to be taken by the phone (the Stanier G2, the
    '07 Buffalo and the Bison 1800); a '19 Buffalo listed under its guessed police item "did not show up in the game at
    all", so Neon Tide names the civilian car's item in the row and lets the record decide what is delivered.
  * the POLICE LOOK ON THE NORMAL CAR ("Police look, normal car", 0.5.17): the patrol car's parts, light bar and
    markings included, under the model's NORMAL spec, item and configuration. Tried in the game by Neon Tide: it is
    delivered, takes fuel and can be modded. 0.5.18 offers the Tempesta only this way, adds the rows a game-made
    Tempesta has under it (_MOD_ROWS) and gives the record a number of its own (bytes 24-25), and says "added
    Tempestas can be tuned".

WHAT SAVE GARAGE DOES WITH IT (garage.py, add with "police": true, only with "experimental": true)
  The police look, the way Neon Tide 0.5.18 builds it, parked in a garage spot like any added car: the model's normal
  spec, item and configuration, the patrol car's part list (police_parts) in a garage-form record with Save Garage's
  plate, and under the car the rows a game-made car of that model has where they are known (the Tempesta's, _MOD_ROWS),
  else the model's usual base wear and trunk rows. The police build (police spec) is NOT offered: Neon Tide's own PS5
  test says it takes no fuel and no mods, which is the very complaint ("can't customize") the Garage is fixing, and its
  row item is a guess for every model but three.

  Only models with both a police part list here and a model in garagedata.MODELS are offered: the Tempesta and the
  '19 Buffalo. Anything else is refused with no_police_build. It is Neon Tide's method, and its parked-in-a-garage
  form is Save Garage's; the owner's PS5 showed both cars with the look and fuelled on an end-of-story save.

0x4e72e665 (Helm board gta-main-40, 2 Dec 2026)
  The row a jailbroken player's save holds under item 0x4e72e665, with a record that names model 0x734c5e50, is not a
  modded custom model. 0x4e72e665 = joaat("vehiclespec_gauntlet4_police_spec_item"): the game's own police spec item of
  the Bravado Gauntlet Hellfire (gauntlet4, model 0x734c5e50), named by the pattern Neon Tide uses for service items
  (vehiclespec_<model>_<kind>_spec_item; gauntlet4 is in its SERVICE list). Its record's spec is 0x672d55bc =
  joaat("gauntlet4_police_spec"). So it is a police Gauntlet Hellfire, which read() now names as such (POLICE_ITEMS).
  It is not offered for adding: the save is third-party (a mod-menu save), the record has no light bar evidence of its
  own, and no game-written save of the owner holds one.
"""

# Every model the game has a <model>_police_spec for (Neon Tide's SERVICE list, vehicles.rs, "police" rows).
POLICE_MODELS = ('airgator', 'aleutian', 'ambulance2', 'apc', 'bison1800', 'bison900', 'blast', 'buffalo', 'buffalo6',
                 'burrito', 'coastguard', 'coquette4', 'dinghy', 'gauntlet4', 'granger', 'landstalker2', 'lowline',
                 'lurepredator', 'montagne', 'patriot3', 'rhino', 'rhode', 'riot', 'scorcher', 'skivvy', 'sovereign107',
                 'stanierg2', 'stockade', 'tempesta', 'verus')

_POLICE_PARTS = {
    0x1044926f: (   # tempesta: Pegassi Tempesta, police (read by Neon Tide from a patrol Tempesta driven in a save)
        0x3074256e, 0x56544852, 0x8725995c, 0xb3ee1d37, 0x502b23b2, 0x5f4312f0, 0xf805cc9d, 0x9aead1e9,
        0x9d6d6b4c, 0x842b1b08, 0xe476e880, 0xbbde1e93, 0x184dd2f3, 0xf33fd98e, 0x6fdfbf3f, 0xfb76ceb1,
        0xa54c4888, 0x4fd248b1, 0xbae6a806, 0xeceabcd5, 0x8b99f1d5, 0xbcae8fe5, 0xd892273a, 0xf61e7bb8,
        0xe5f0cdef, 0x812ff3fe, 0xaa45a056, 0x37691cad, 0x5d95d924, 0x105dbed7, 0x68a66f5c, 0xe98f6ca0,
        0x50caf167, 0x9286facc, 0xf9b66459, 0x94c04466, 0x5c01236e, 0xe4d3d6e9, 0xe5ae71eb, 0xf5a0cb8f,
        0x42e8c7cb, 0x7aded864, 0xfb5a0386, 0x984e7c00, 0x620d6c50, 0xf70234df, 0x6a601ae9, 0x2954c7e7,
        0x547568b0, 0x0d4b6f95, 0xf1cf0d89, 0xcf38e03f, 0x3a5e7f0c, 0xb0ce883c, 0xa86b1720, 0x8f6c99f0,
        0x86dc1a2a, 0xc90f0651, 0x18b078d1, 0x66579eb2, 0xfa62e35f, 0x8b1ea617, 0x8c8bc67f, 0xa47c7007,
        0x79af9353, 0xaf1f7f10, 0x5dbe22d4, 0xbeeaae72, 0x6e48e7fb, 0x97452b3f, 0xe0955b45, 0xf57e42d1,
        0x2e6744ee, 0x0cb1e248, 0x0d60b6ba, 0x33d650d9, 0xf8273c61, 0xf3228b66, 0x6f2fdc35, 0x73070847,
        0x9aa0f688, 0x2b2c47f5, 0xfae7257c, 0x5b57d780, 0xeecdd543, 0x8a50b79b, 0x1b246f88, 0x35ded11f,
        0xe7250c34, 0x4e5294cf, 0xf3424678, 0x68bc3b8f, 0x70ba620a, 0xde3bab4f, 0xc9248267, 0xf18eb3fd,
        0x2ea443fe, 0xce9f0cf4, 0xd10fed8f, 0x1fd97ccb, 0x80a43924, 0xed0e1eda, 0x0180c1fb, 0x6ea87d37,
        0xd2f9d6bd, 0x6dbc6f63, 0xf3518aa1, 0x16f1ee64, 0xe04db9f2, 0xa139da57, 0x876f6d18, 0x19f49b7b,
        0x83f17461, 0xde6c6db6, 0x3d6b5b2b, 0x951d9c0c, 0x4260a2ca, 0xa8f4ca22, 0xd8882d17, 0xb6831b62,
        0x232be68a, 0xeaa8af33, 0x1a0723f2, 0xbcd8a25f, 0x4dbcb422, 0x3bb5c845, 0xcaace9fb, 0x052ab420,
    ),
    0x36f2d2cf: (   # buffalo6: '19 Bravado Buffalo, police (read by Neon Tide from a patrol car the game put on the street)
        0xb1044309, 0xd50a2e64, 0x5497bf7d, 0xf3228b66, 0x4fd248b1, 0x8b1ea617, 0xdc4ac3ff, 0xfa62e35f,
        0x66579eb2, 0x93a45642, 0xc59a03ab, 0xc90f0651, 0x18b078d1, 0x26f620f5, 0xa47c7007, 0x28cfa1c2,
        0xb980334c, 0x84d34f89, 0xabafccff, 0x86dc1a2a, 0x547568b0, 0x8f6c99f0, 0xa86b1720, 0xb0ce883c,
        0xcf38e03f, 0x3a5e7f0c, 0xf1cf0d89, 0x16a89d3c, 0x2954c7e7, 0xb652a0bb, 0x81c0c69b, 0x683f9392,
        0xfdc9d78a, 0x19acf96a, 0xd2a86560, 0xcba0e700, 0x77f205b7, 0x39c92275, 0xdc70043b, 0xf8273c61,
        0xfdde2f44, 0x670f8d4c, 0x4b253772, 0x9f3e274a, 0x5dbe22d4, 0x6e48e7fb, 0x99f16c5d, 0x6e105158,
        0x68bc3b8f, 0x70ba620a, 0x0eac3be5, 0x0180c1fb, 0x9f2c2be3, 0xfb76ceb1, 0x6fdfbf3f, 0xf33fd98e,
        0xaf1f7f10, 0xbeeaae72, 0x2e64f7b5, 0xbbcb332c, 0xfb8e1b67, 0x72999fd2, 0x2c6f452a, 0x5e132e28,
        0x27aae761, 0x172cc303, 0xf95b2eb3, 0xaacce8a4, 0x1179bc01, 0xc387adfc, 0x4f1b49cc, 0xebf8b742,
        0x3a9b58ea, 0xc5ac62aa, 0x310bca53, 0xbc61f4c6, 0xe3ce7611, 0x119237e7, 0x708876eb, 0xebca8308,
        0x67d53b08, 0x6ea87d37, 0xd2f9d6bd, 0xf20d3e14, 0xeab2ba57, 0x31ca7ef5, 0x46564c08, 0x82a28e34,
        0x71b8a62b, 0x138a13f1, 0x7491b3a0, 0x9dbf0777, 0x80a306cf, 0x785d7af9, 0x78a686bb, 0xb5b05fd4,
        0x19e54102, 0x2a99048e, 0xbcf151cd, 0x674d1aa8, 0x89f88ab3, 0x5ecf4c3f, 0x1771567a, 0x13dfa405,
        0x4b52fc69, 0x09ad1256, 0x2798da69, 0x05f50f71, 0x7f8f4e97, 0x56544852, 0x5aa7d621, 0x0d98acea,
        0xdd737041, 0x74151025, 0x5131ca5f, 0x866734bd, 0xcc3b7d09, 0x3dc7f07d, 0x951d9c0c, 0x3d6b5b2b,
        0xde6c6db6, 0x83f17461, 0x19f49b7b, 0x876f6d18, 0xc7962957, 0x978b6c9f, 0x041746ac, 0x3a402c7e,
        0x1a0723f2, 0xeaa8af33, 0x232be68a, 0x96959320, 0x05945925, 0xbae6a806, 0xe98f6ca0, 0x454727a6,
        0xb7ec0dd7, 0xe367c789, 0x5a5c160c, 0xcd483452, 0xd063ced8, 0x82b443e2, 0xd9359958, 0x5efdceed,
        0xc3a8a3fb, 0xaf1cb339, 0x578ab018, 0x5603ac09, 0x1b295a4c, 0x56dfecd0, 0x882f98e8, 0x216d337a,
        0x04f82ca9, 0x6cd224d5, 0x9d6d6b4c, 0xbbde1e93, 0x9aead1e9,
    ),
    0x57a536c6: (   # lowline: Lowline, police (street patrol record already held in garagedata.DONORS, source='owner')
        0x964a9dd9, 0xf3228b66, 0xa7ce58b6, 0x17b64888, 0xd0998730, 0xa8b17be4, 0xfd9bdb81, 0x5497bf7d,
        0x8b1ea617, 0xdc4ac3ff, 0x4fd248b1, 0xfa62e35f, 0x3bb5c845, 0xc59a03ab, 0xc90f0651, 0x18b078d1,
        0x8c8bc67f, 0xa47c7007, 0xecc1b775, 0xa0a2d90d, 0xe52c579e, 0xd68406e6, 0xb980334c, 0x84d34f89,
        0xabafccff, 0x86dc1a2a, 0x0d4b6f95, 0x547568b0, 0x8f6c99f0, 0xa86b1720, 0xb0ce883c, 0x3a5e7f0c,
        0xf1cf0d89, 0x2954c7e7, 0xf99325a2, 0x42f9fbfd, 0x0aa235cb, 0xf3dd47ef, 0xb652a0bb, 0x81c0c69b,
        0xa63d93e7, 0x7062ded2, 0xd8f61c7f, 0x683f9392, 0xfdc9d78a, 0x1c06d296, 0xd2a86560, 0xcba0e700,
        0x77f205b7, 0x39c92275, 0xdc70043b, 0xfdde2f44, 0x670f8d4c, 0x4b253772, 0x5dbe22d4, 0x6e48e7fb,
        0x99f16c5d, 0xa56cd96e, 0x0eac3be5, 0x0180c1fb, 0x9f2c2be3, 0xcc3b7d09, 0x3dc7f07d, 0xfb76ceb1,
        0x6fdfbf3f, 0xf33fd98e, 0x07446f7b, 0xbe2ab100, 0x5efdceed, 0xc3a8a3fb, 0xf124d5aa, 0x3fee5791,
        0xf25d3737, 0xb72c8297, 0x2e64f7b5, 0x012658df, 0x9c603d28, 0xdb9eb53a, 0x2c6f452a, 0xcdd72d77,
        0x891a4de3, 0x172cc303, 0xf95b2eb3, 0xaacce8a4, 0x5b57d780, 0xc387adfc, 0x4f1b49cc, 0xe07e9b46,
        0xb8a8476e, 0xbc61f4c6, 0xe3ce7611, 0x02d41a6b, 0x708876eb, 0xfc702453, 0x67d53b08, 0x6ea87d37,
        0x21d5a89c, 0xfb581211, 0x46564c08, 0x82a28e34, 0x80dea2ce, 0x24d289d8, 0x79bd3c46, 0x9dbf0777,
        0x80a306cf, 0x785d7af9, 0x78a686bb, 0xb5b05fd4, 0x19e54102, 0x2a99048e, 0xbcf151cd, 0x674d1aa8,
        0x89f88ab3, 0x5ecf4c3f, 0x1771567a, 0x13dfa405, 0x4b52fc69, 0x09ad1256, 0x2798da69, 0x05f50f71,
        0x7f8f4e97, 0x56544852, 0x5aa7d621, 0xb3ee1d37, 0xfb5c0871, 0x74151025, 0x5131ca5f, 0x866734bd,
        0x951d9c0c, 0x3d6b5b2b, 0xde6c6db6, 0x83f17461, 0x19f49b7b, 0x876f6d18, 0xc7962957, 0x3a402c7e,
        0x1a0723f2, 0xb2bfa7a8, 0x232be68a, 0xb4172a23, 0x4ae8bda5, 0x9ccd770e, 0xbae6a806, 0xe98f6ca0,
        0x454727a6, 0xb7ec0dd7, 0x8d5b9a64, 0x4ecdcfa6, 0x5e87be7f, 0x7e6c0562, 0x9e57e129, 0xe4607688,
        0x882f98e8, 0x216d337a, 0x04f82ca9, 0x6cd224d5, 0x9d6d6b4c, 0xbbde1e93, 0x9aead1e9,
    ),
}
_MOD_ROWS = {
    0x1044926f: (   # tempesta: the rows under a Tempesta the game made, as Neon Tide read them (item, slot, equipped)
        (0x37055c7c, 0x23c538be, False),
        (0x2d8f078c, 0x9943c09c, False),
        (0x885c3821, 0xcf21a1b7, False),
        (0x522f96e6, 0xda287229, False),
        (0x2e213e8b, 0x7b80d2d4, False),
        (0xf3907540, 0x91687658, False),
        (0xe7481c10, 0x5e95f3a0, False),
        (0x05f395d2, 0xd193f1bb, False),
        (0x8c474378, 0xf65f2f60, False),
        (0xe3e36685, 0xfa57cb1b, False),
        (0x526d470e, 0x6f54fae9, False),
        (0xe6ea6d2c, 0x629e7636, False),
        (0xdb6bd880, 0x5758e788, False),
        (0x4b1fcfda, 0x1a4ef027, False),
        (0x2052f82b, 0xe990404c, False),
        (0x2650b00f, 0x94e5b446, False),
        (0x3be742c4, 0x9f6c488e, False),
        (0x36167500, 0x302c2bcd, False),
        (0x70818b4c, 0x4b251743, False),
        (0x96690f0b, 0xca95cb0f, False),
        (0x6a145445, 0x9b1c971f, False),
        (0x3b27b6db, 0x1d475b7f, False),
        (0x4ae65476, 0x1373dd63, False),
        (0x99d6475a, 0x46f48b43, False),
        (0x959bcd43, 0x2cae4214, False),
        (0xa6339ed2, 0x4428c120, False),
        (0x4b8259f1, 0x4d149c1b, False),
    ),
}

# Two unnamed parts that Neon Tide found in every police build it read (the police Montagne's configuration, the patrol
# '19 Buffalo, the patrol Tempesta) and in no civilian build: a check that a list here is a patrol car's. Each list also
# has one roof light bar part: the '19 Buffalo's cmn_siren_roofbar1_02 (0xb7ec0dd7), the Tempesta's cmn_siren_roofbar1_01
# (0x5d95d924); the bars differ, so neither is a marker (tests/test_garage_trackers.py checks both).
POLICE_MARKERS = (0xbae6a806, 0xe98f6ca0)

# The roof light bars the game's own police and emergency configurations use (garagepolicevariants roof_bar: 01 on the
# Tempestas and the Enforcer Coquette, 02 on most, 02_tinted_rb on the Alpha Bison, 03 and 05 on one each), named parts
# (joaat of the name; tests/test_garage_sirens.py checks it). garage.py LIGHTS AND SIREN swaps one for another on a
# police car (pull request #132 by NexusRisen; EXPERIMENTAL, not tested on a PS5): which bar the game draws on a model
# whose own configurations never use it isn't known.
ROOF_BARS = (
    (0x5d95d924, 'cmn_siren_roofbar1_01'),
    (0xb7ec0dd7, 'cmn_siren_roofbar1_02'),
    (0x60199928, 'cmn_siren_roofbar1_02_tinted_rb'),
    (0xe858eeb0, 'cmn_siren_roofbar1_03'),
    (0x2d16f82b, 'cmn_siren_roofbar1_05'),
)
ROOF_BAR_BY_HASH = dict(ROOF_BARS)


def _joaat(s):
    h = 0
    for c in s.lower().encode('utf-8'):
        h = (h + c) & 0xffffffff
        h = (h + (h << 10)) & 0xffffffff
        h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff
    h ^= h >> 11
    return (h + (h << 15)) & 0xffffffff


# The police spec item of each model, named the way the base spec's item is (vehiclespec_<model>_police_spec_item):
# {item hash: model name}. read() uses it to name a police car the game parked (0x4e72e665 is the Gauntlet Hellfire's).
# Only three of these are known to be taken by the phone in a row (see the notes): the rest are names, nothing more.
POLICE_ITEMS = {_joaat('vehiclespec_%s_police_spec_item' % m): m for m in POLICE_MODELS}
# the models with a police or emergency spec (and the Ambulance and Pumper, whose configurations are emergency ones)
POLICE_MODEL_HASHES = frozenset(_joaat(m) for m in POLICE_MODELS) | frozenset(_joaat(m) for m in ('ambulance', 'firetruk2'))


def police_parts(model_hash):
    """The patrol car's part list of a model (a tuple of 32-bit part hashes, as the game lists them), or None."""
    return _POLICE_PARTS.get(model_hash)


def mod_rows(model_hash):
    """The rows (item, slot, equipped) a game-made car of the model has under it, where they are known, or None."""
    return _MOD_ROWS.get(model_hash)
