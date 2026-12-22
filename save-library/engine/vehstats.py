# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""What a GTA VI save holds about a car's performance and condition, and the one condition edit Save Garage makes
(garage.py CONDITION; findings in dev_scratch/research/vehstats/01-findings.md, read 10 Dec 2026 from the 30 distinct
decrypted saves gen_garagedata.py reads: 180 distinct records, 179 of them in the street form).

PERFORMANCE: what the save stores is the parts, never a number. A car's record (Vehicles section 7e56d644) holds one
  part word per slot; the performance slots are the engine (Engine Upgrade Stage 1 to 4, the electric cars' Motor Upgrade
  Stage 1 to 4), the transmission (Levels 1 to 3), induction (Turbo Upgrade, Supercharger Upgrade, and the blowers and
  filters the shop sells as looks) and boost (Nitrous or KERS). Of 180 distinct game-written records, 71 hold at least one
  of these words and none holds two of one slot. The game's shop sells nothing else for performance: no brakes upgrade
  (the brake disc items have no shop name), no armour, no bulletproof tyres (no item, no text for either in the game's
  English text), and the suspension setups (lift kits, stances) are held as a row under the car with no word in the
  record (2 rows seen, as tyres are), a shape Save Garage doesn't write. Handling (speed, grip, brake force) is the
  model's own record in the game's data (handling PSO, joined by the model's handlingId): no save holds a car's own
  handling, so there is nothing to override.
  PERF: {part word: (slot, level)}: the words of the four slots by the names the game's item catalogue (catalog_sp,
  its English text) gives them, and cmn_statmod_engine1 to 4 by their joaat (no shop name). perf() reads a record's
  words into levels for the page's estimated stat bars (ui/app.js VEHICLE STATS); three engine-slot words the catalogue
  names nothing (94e099b5, 1d0c2cd7, 6824b465) are not counted.

CONDITION: only a record in the STREET form (tags 2 to 9 besides the plate: a car out in the world, mostly the
  characters' personal cars) holds any. The garage form, which the game writes for a car parked in a garage spot, is the
  parts and the plate alone (229 of 408 records read), so a parked car has no fuel, dirt or damage in the save at all.
  In a street record (tags as gen_garagedata.parse reads them; flags 0, 1, 1, 1, 0, 0, 0, 0 on all 179):
  * tag 5 (flag 1): its first float is the fuel left, 0 to 1 of the tank. Proven by the refuel stat: between A4 and A5
    numpurchased.vehiclerefuel rose by 1 and lifetimemoneyspent.vehiclerefuel by 42 while the Baller ST-D's float went
    0.209 to 0.658, and between B7as_b and SARC0007 the stat went 0 to 1 while the '70 Ganado's went 0.457 to 0.846; it
    falls between saves as a car is driven (Ganado 0.645 to 0.457) and is 1.0 on a car the game has just made. The rest
    of tag 5 is who owns it and where it was (ownership flags, a world position, a time).
  * tag 6 (flag 0, 12 bytes): u32, the hash of default_veh_dirt_definition (947ec73d), and a float: the dirt, 0 clean
    (the Allander at 0.000) up to the model's dirtLevelMax (vehicles.json model_info). 36 cars the game had not yet made
    in the world hold ffffffff, 0 and something else instead; those are left alone.
  * tags 2, 3, 4, 8 and 9: damage. Tag 2 a list of deformation points (0x10, a count, vec3s), tag 3 the parts knocked
    off (a count and their bones: bumper_f e7a4b1f5), tag 4 scratches and holes by bone, tag 8 the parts' health (a count
    and (bone, float) pairs: bodyshell, engine, bonnet, boot, windscreen, headlights), tag 9 the wheels. The game's own
    repair writes them as REPAIRED below and leaves fuel and dirt as they were: the Baller ST-D between A2 and A3 (its
    vehicle row's RepairCosts 785 to 0), the Allander between A6b and A6c_as, and the Baller again between A5 and A5as.
  The vehicle row's RepairCosts column (garage.V_REPAIR) holds a dollar figure that follows the damage on a street car
  (Comet S2 1150, then 505 after a part repair; the Baller 785, then 0) and stays on a parked one; some rows hold a
  large number with an impound value beside it (289560590, 576059957), which is not a price and is left alone.
  No odometer or mileage is stored per car (the distance stats are per character).

THE EDIT (restore(); EXPERIMENTAL, not tested on a PS5): repair writes the five damage tags in the REPAIRED form and,
  where the row's RepairCosts is a price (1 to REPAIR_COST_MAX), sets it to 0, as the game's repair did; refuel sets the
  fuel float to 1.0 (a fresh car's); clean sets the dirt float to 0.0 when tag 6 is the dirt form. Every other byte of
  the record is kept; its length word and CRC are worked out again by the caller. A garage-form record has nothing of
  this, so it is never edited (read_only)."""
import struct

M32 = 0xffffffff
DIRT_DEF = 0x947ec73d                                   # joaat('default_veh_dirt_definition')
FUEL_TAG, DIRT_TAG = 5, 6
DAMAGE_TAGS = (2, 3, 4, 8, 9)
# the damage tags as the game writes them for a car it has repaired (and for a car never damaged): tag 2 the empty
# deformation list (version 0x10, no points), the others an empty count
REPAIRED = {2: struct.pack('<IIII', 0x10, 0, 0, 0), 3: bytes(4), 4: bytes(4), 8: bytes(4), 9: bytes(4)}
# the other empty tag 2 the game writes (63 records, a car it hasn't damaged since it made it): undamaged too
EMPTY_DEFORM = bytes(16)
REPAIR_COST_MAX = 100000                                # RepairCosts above this aren't a price (see the notes)

ENGINE, TRANSMISSION, INDUCTION, BOOST = 'engine', 'transmission', 'induction', 'boost'
# PERF: the performance part words (see the notes): engine stages by the catalogue's names ("Engine Upgrade Stage N",
# the electric cars' "Motor Upgrade Stage N") and cmn_statmod_engine1-4 (13910c13 21d5a89c eab2ba57 390a5705, joaat),
# transmission levels, the two induction parts named as upgrades, and the two boosts
_PERF = (
    (ENGINE, 1, '13910c13 1d07c02c 1e8930a1 71f2d7bb 77b196af a6445f6c ad4b8624 b5a62d4f c0b22743 d11fcc53 e138dc3e'),
    (ENGINE, 2, '1046941c 202b6be6 21d5a89c 84e1fd99 86eb3522 8824d259 a06346e5 a80762f2 b2780acf df3a6888 efeb79a3'),
    (ENGINE, 3, '04bf7d0e 11edcf6b 194a586e 2711e7f7 55231e1c 78871b1f 93cc2db7 a4136f72 ba45b69a c2fb98da eab2ba57'),
    (ENGINE, 4, '05f7b77f 2894c4fc 2d588206 390a5705 659a0d44 83fd8e1a 86e837e1 af0083dc b46a82a2 d4aa3c37 ee815092'),
    (TRANSMISSION, 1, 'fb581211'),
    (TRANSMISSION, 2, '31ca7ef5'),
    (TRANSMISSION, 3, '20d4dd0a'),
    (INDUCTION, 'turbo', '03b0dbd7'),
    (INDUCTION, 'supercharger', 'a543027c'),
    (BOOST, 'nitrous', '587b20f4'),
    (BOOST, 'kers', '1b6f6504'),
)
PERF = {int(w, 16): (slot, level) for slot, level, ws in _PERF for w in ws.split()}


def perf(words):
    """The performance parts a record's words hold: {'engine': 0-4, 'transmission': 0-3, 'induction': None | 'turbo' |
    'supercharger', 'boost': None | 'nitrous' | 'kers'} (0 or None: the stock part)."""
    out = {ENGINE: 0, TRANSMISSION: 0, INDUCTION: None, BOOST: None}
    for w in words or ():
        hit = PERF.get(w & M32)
        if hit:
            out[hit[0]] = hit[1]
    return out


def perf_words():
    """{8-hex word: [slot, level]} for the page (the stat bars follow the Mod shop's picks as they change)."""
    return {'%08x' % w: [s, lv] for w, (s, lv) in sorted(PERF.items())}


def _by_tag(raw, tlvs):
    """{tag: (offset, length, flag)} of a street-form record's TLVs, or None for any other form (the garage form, or a
    record without exactly one of each of tags 2 to 9)."""
    if not tlvs:
        return None
    tags = [t for t, _, _, _ in tlvs]
    if tags != [2, 3, 4, 5, 6, 7, 8, 9]:
        return None
    return {t: (off, n, flag) for t, off, n, flag in tlvs}


def condition(raw, tlvs):
    """What the record holds of the car's condition: None for the garage form (a parked car: the save holds none), else
    {'fuel': 0..1 or None, 'dirt': 0..1 or None, 'damaged': bool}. tlvs: garage.record_tlvs(raw)."""
    t = _by_tag(raw, tlvs)
    if t is None:
        return None
    off, n, _ = t[FUEL_TAG]
    fuel = struct.unpack_from('<f', raw, off)[0] if n >= 4 else None
    if fuel is not None and not 0.0 <= fuel <= 1.0:
        fuel = None
    off, n, _ = t[DIRT_TAG]
    dirt = None
    if n == 12 and struct.unpack_from('<I', raw, off + 4)[0] == DIRT_DEF:
        dirt = struct.unpack_from('<f', raw, off + 8)[0]
        if not 0.0 <= dirt <= 1.0:
            dirt = None
    damaged = False
    for tag in DAMAGE_TAGS:
        off, n, _ = t[tag]
        data = raw[off:off + n]
        if data != REPAIRED[tag] and not (tag == 2 and data == EMPTY_DEFORM):
            damaged = True
    return {'fuel': None if fuel is None else round(fuel, 4), 'dirt': None if dirt is None else round(dirt, 4),
            'damaged': damaged}


def restore(raw, tlvs, repair=False, refuel=False, clean=False):
    """The record with the car repaired, refuelled and/or cleaned (THE EDIT in the notes): bytes, with the length word
    at offset 0 set again (the CRC is the caller's). The record as it was when there is nothing to change; None for a
    record not in the street form."""
    t = _by_tag(raw, tlvs)
    if t is None:
        return None
    cond = condition(raw, tlvs)
    out = bytearray()
    pos = 42 + 4 * struct.unpack_from('<H', raw, 38)[0]
    out += raw[:pos]
    for tag, off, n, flag in tlvs:
        data = bytearray(raw[off:off + n])
        if repair and tag in DAMAGE_TAGS and cond['damaged']:
            data = bytearray(REPAIRED[tag])
        elif refuel and tag == FUEL_TAG and cond['fuel'] is not None:
            struct.pack_into('<f', data, 0, 1.0)
        elif clean and tag == DIRT_TAG and cond['dirt'] is not None:
            struct.pack_into('<f', data, 8, 0.0)
        out += struct.pack('<III', tag, len(data), flag) + data
    end = tlvs[-1][1] + tlvs[-1][2]
    out += raw[end:]
    struct.pack_into('<I', out, 0, len(out))
    return bytes(out)


def repair_cost(value):
    """The RepairCosts cell as a price, or None when it isn't one (0, or one of the large values; see the notes)."""
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 < value <= REPAIR_COST_MAX else None
