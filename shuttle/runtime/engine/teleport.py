# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Teleport: choose where the player loads in (Save Garage feature module, experimental; the Teleport tab).

WHERE THE GAME KEEPS THE PLAYER'S POSITION (82 different saves, 80 with a player, at 37 different places)
  Twice, as x/y/z floats written '%.6f', with no heading:
    * PlayerPed section e528fe31 (code block): {$0x4e97df33: ped model (joaat 'player_lucia' or 'player_jason',
      unsigned), Position: {$x, $y, $z}, fHealth, ...};
    * ScriptInitialSpawn section ec2a7ce9 (script block): $0x45a134ec / InitialSpawnSaveData / LastSavePosition
      {$x, $y, $z}, next to LastPlayerCharacter (the same model hash, signed) and LastTimeOfDay.
  The two are within 1.82 m of each other in every save (the ped's spot and where the spawn script last placed it).
  Only the character the save was made as has a position: the other one is placed by the story.
  Positions are world metres, x east, y north, z up; a saved z is the player's root, about 1 m above the floor.

WHAT IT CHANGES
  Both positions are set to the same x/y/z, each number replaced in place (jsonedit, '%.6f'), nothing else. A save
  that is already at that spot (both copies, to the written digits) is left as it is. Three ways to choose:
    * {'marker': {'x', 'y'[, 'level']}}: a point placed on the 3D map. Its height comes from the ground grid (ground()
      below): the walkable surface at street level in its 8 m cell ('street', the default), the lowest one ('lowest':
      a canal path, an underpass, a basement) or the highest ('upper': an upper floor, a roof), plus LIFT (1.5 m).
    * {'spot': id}: one of teleportdata.SPOTS, where the game itself loaded a player in (save spots) or the ground at
      places the game recorded crimes at (1 m above the floor), written as it is.
    * {'custom': {'x', 'y', 'z'}}: x and y must have walkable ground (ground() refuses them otherwise), z is the
      user's own, LIFT is added to it, and it may not be more than BELOW_M under the cell's lowest walkable surface.

THE GROUND GRID (ui/map/ground.bin.gz, written by tools/gen_teleportmap.py from map data derived from the game's
files; the page reads the same file, so the map shows the height this module writes)
  8 m cells over bounds() (x -9840..2576, y -8184..9712). For each: the walkable navmesh surface at street level, how
  far the lowest is below it and the highest above it (0.1 m steps). Street level is the cell's lowest surface, except
  in a cell with several levels whose lowest is well under the ground around it (a canal path, an underpass): there the
  neighbourhood's typical ground decides (gen_teleportmap.streets). Water is walkable navmesh too (at about z 0), so a
  cell that is water on the game's water map and at about sea level is marked water, and a pier, a deck or a bridge
  over it keeps only an upper surface.
  The lift: a save's z is the player's root, about 1 m above the floor. At the 26 save spots of teleportdata (where the
  game itself loaded a player in), the 8 m street level + 1 m was 0.15 m under the saved z (median), 17 of them a
  little under; + 1.5 m puts 19 of 26 within 1 m (median 0.35 m above: a short drop) and leaves only the 6 on upper
  floors under it, which 'upper' covers. (The 16 m lowest + 1 m of the first version: 0.26 m under, 19 under.) The
  crime-record spots (kind 'ground') sit about 1.5 m higher still: their z already had 1 m added to a recorded
  position that seems to be the ped's own, so they don't decide the lift.
  ground() says how sure it is (confidence):
    * ground: at street level;
    * shore: at most SHORE_Z m up within SHORE_CELLS cells of water: may be the beach or shallow water;
    * lower, upper: the lowest or the highest surface, asked for and different from street level (else street level,
      and 'same' says so);
    * deck: 'upper' in a cell a motorway or a main road runs through (see ROAD DECKS).
  ROAD DECKS (owner's PS5 test, 5 Dec 2026, saves built by the 1.50.0 engine): a street-level marker (x -1107, y 223,
  z 3.3) loaded Jason on that street. An upper-level marker at x -1048, y -552, z 30.9, picked as a rooftop, loaded
  him under a bridge at the Tequesta river and highway interchange. That cell's highest walkable surface, 29.4 m, is
  not a roof: the game's road graph has an elevated Highway there at 29.4 to 29.5 m, flat over the 5 x 5 cells around,
  over a car park at 1.7 m. So the height written was the road deck's own (not its underside), and the game moved the
  player off the highway to the ground under it when the save loaded (as it moved Lucia off the water at Slam Dunk).
  The grid now marks the cells a motorway or a main road runs through, and an upper surface there is 'deck', which the
  page warns about; nothing else changes.
  REFUSED: teleport_water (the water itself, and no pier or bridge there for 'upper'), teleport_no_ground (no walkable
  surface in the cell: off the map, or ground nobody can stand on), out_of_range (outside bounds()).

REFUSED (FeatureError, nothing written): the three above; teleport_below_ground (a custom z more than BELOW_M under
  the lowest walkable surface); teleport_no_player (PlayerPed is zeroed: no character and position 0,0,0, as in 2 of
  the saves); teleport_character (PlayerPed's model isn't Lucia or Jason, or isn't LastPlayerCharacter); bad_request
  (an unknown spot, or a marker or custom position that isn't numbers); layout_changed (the sections aren't shaped as
  above); verify_failed (the read-back differs).

RISK: experimental. A wrong height can drop the player or put them under the map; an interior or a mission-only area
may be closed when the game loads; a save made during a mission may put the player back where the mission needs them;
the car the player parked stays where it was.

1.49.0 held it back (savedit.TELEPORT was False) while the owner redesigned it; 1.50.0 turns it on, in its own tab
with a 3D map of the ground grid.

PS5 TEST (owner, 4 Dec 2026, End of the Road, saved as Lucia; the spot asked for was "Save spot: Slam Dunk", x -6237.4,
y 5785.4, z 0.6): Lucia loaded at a roadside spot in Kelly County, near the spot but not exactly on it, and Jason, on
switching, at his own position in Vice City. Only the active character's position is saved (the two copies above,
both for LastPlayerCharacter), so a teleport moves that character alone and the other one keeps wherever the story or
the game last put them. A marker placed on the map, and the grid's heights, haven't been tried on a PS5 yet.
"""
import array
import gzip
import json
import math
import struct
import sys
from pathlib import Path

import featurelib as fl
import jsonedit as je
import teleportdata

FEATURE = 'teleport'
PED, SPAWN = 0xe528fe31, 0xec2a7ce9
SCRIPT = '$0x24d043f2'
K_MODEL, K_POS = '$0x4e97df33', '$0x0c928991'
K_SPAWN_DATA, K_LAST_POS, K_LAST_CHAR = '$0xdee94c27', '$0x2118c848', '$0x72f469e2'
AXES = ('$x', '$y', '$z')
CHARACTERS = {fl.joaat('player_lucia'): 'lucia', fl.joaat('player_jason'): 'jason'}
GRID_FILE = Path(getattr(sys, '_MEIPASS', None) or Path(__file__).resolve().parent.parent) / 'ui' / 'map' / 'ground.bin.gz'
LIFT = 1.5                     # added to the surface (a marker) or to a custom z: see THE GROUND GRID
HIGH = 30.0                    # a save spot this high up is likely inside a building
SHORE_Z = 1.0                  # walkable ground at most this high near a water cell is 'shore'
SHORE_CELLS = 2                # ... within this many cells (16 m)
BELOW_M = 3.0                  # a custom z may be at most this far under the cell's lowest walkable surface
Z_RANGE = (-100.0, 1000.0)     # a custom z
LEVELS = ('street', 'lowest', 'upper')
NONE, WATER = 0, 1             # grid codes; any other code v is z = (v - 4000) / 10
ROAD_BIT = 0x8000              # in the grid's UP: a motorway or a main road runs through the cell (a road deck above?)
SPOTS = {s[0]: s for s in teleportdata.SPOTS}
_GRID = {}


def _planes(raw, at, n):
    """n u16 values stored as two byte planes (all low bytes, then all high bytes) from offset at."""
    lo, hi = raw[at:at + n], raw[at + n:at + 2 * n]
    if len(hi) != n:
        raise fl.FeatureError('layout_changed')
    b = bytearray(2 * n)
    b[0::2], b[1::2] = lo, hi                      # little-endian u16
    a = array.array('H', bytes(b))
    if sys.byteorder == 'big':
        a.byteswap()
    return a


def grid():
    """The ground grid, read once: {'cell', 'w', 'h', 'x_min', 'y_max', 'street', 'down', 'up'} (row-major, north row
    first; tools/gen_teleportmap.py, GROUND)."""
    if not _GRID:
        raw = gzip.decompress(GRID_FILE.read_bytes())
        if raw[:4] != b'SGGR':
            raise fl.FeatureError('layout_changed')
        ver, cell, w, h, x_min, y_max = struct.unpack_from('<HHHHii', raw, 4)
        n = w * h
        if ver != 2 or len(raw) != 20 + 6 * n:
            raise fl.FeatureError('layout_changed')
        street, down, up = (_planes(raw, 20 + 2 * n * k, n) for k in range(3))
        _GRID.update(cell=cell, w=w, h=h, x_min=x_min, y_max=y_max, street=street, down=down, up=up)
    return _GRID


def bounds():
    """The part of the map a marker or a custom x/y can be: the grid's box (and Z_RANGE for a custom z)."""
    g = grid()
    return {'x': (float(g['x_min']), float(g['x_min'] + g['w'] * g['cell'])),
            'y': (float(g['y_max'] - g['h'] * g['cell']), float(g['y_max'])), 'z': Z_RANGE}


def _ped_path():
    return [fl.CODE, fl.key(PED)]


def _spawn_path():
    return [SCRIPT, fl.key(SPAWN), '$0x45a134ec', K_SPAWN_DATA]


def _num(tok):
    try:
        return float(tok)
    except ValueError:
        raise fl.FeatureError('layout_changed')


def _pos(t, path):
    """(x, y, z) floats and their raw tokens at path (an object {$x, $y, $z})."""
    try:
        if set(k for k, _ in je.members(t, path)) != set(AXES):
            raise fl.FeatureError('layout_changed')
        toks = tuple(je.get(t, path + [a]) for a in AXES)
    except je.PathError as e:
        raise fl.FeatureError('layout_changed') from e
    return tuple(_num(x) for x in toks), toks


def _state(s):
    """Both positions and the character, after the checks under REFUSED; raises FeatureError."""
    ped, spawn = s.text(PED), s.text(SPAWN)
    try:
        model = int(je.get(ped, _ped_path() + [K_MODEL])) & fl.M32
        last = int(je.get(spawn, _spawn_path() + [K_LAST_CHAR])) & fl.M32
    except (je.PathError, ValueError) as e:
        raise fl.FeatureError('layout_changed') from e
    pos, ptok = _pos(ped, _ped_path() + [K_POS])
    sp, stok = _pos(spawn, _spawn_path() + [K_LAST_POS])
    if not model or not any(pos):
        raise fl.FeatureError('teleport_no_player')
    if model not in CHARACTERS or model != last:
        raise fl.FeatureError('teleport_character')
    return {'character': CHARACTERS[model], 'ped': pos, 'spawn': sp, 'tokens': (ptok, stok)}


def label(spot):
    """A spot's English name: 'Save spot: <mission> 2', 'Bank 3'."""
    _, _, what, n, kind = spot[:5]
    name = ('Save spot: ' + what if what else 'Save spot') if kind == 'save' else what
    return '%s %d' % (name, n) if n else name


def _spot_dict(x):
    sid, area, what, n, kind, px, py, pz = x
    return {'id': sid, 'area': area, 'what': what, 'n': n, 'kind': kind, 'label': label(x), 'x': px, 'y': py, 'z': pz,
            'high': kind == 'save' and pz > HIGH}


def nearest(x, y):
    """(spot, metres on the map) of the offered spot nearest to x, y."""
    best = min(teleportdata.SPOTS, key=lambda p: math.hypot(p[5] - x, p[6] - y))
    return best, math.hypot(best[5] - x, best[6] - y)


def _number(v):
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


def _z(v):
    return round((v - 4000) / 10.0, 1)


def ground(x, y, level='street'):
    """Where a marker at x, y puts the player (see THE GROUND GRID above) -> {'x', 'y'; 'level': as asked; 'surface': the
    height stood on; 'z': with the lift; 'street', 'low', 'high': the cell's street-level, lowest and upper surface
    (None where it has none; 'low' and 'high' also None when they are the street level); 'confidence': 'ground' |
    'shore' | 'lower' | 'upper' | 'deck'; 'deck': the upper surface is probably a road on a bridge or an overpass (see
    ROAD DECKS); 'same': the level asked has no surface of its own here, so street level is used}.
    Raises FeatureError bad_request, out_of_range, teleport_water or teleport_no_ground."""
    if not (_number(x) and _number(y)) or level not in LEVELS:
        raise fl.FeatureError('bad_request')
    g, B = grid(), bounds()
    if not (B['x'][0] <= x < B['x'][1] and B['y'][0] < y <= B['y'][1]):
        raise fl.FeatureError('out_of_range')
    c, r = int((x - g['x_min']) // g['cell']), int((g['y_max'] - y) // g['cell'])
    i = r * g['w'] + c
    s, d, u = g['street'][i], g['down'][i], g['up'][i]
    deck = bool(u & ROAD_BIT)
    u &= ~ROAD_BIT
    if s == WATER:
        if level != 'upper' or not u:
            raise fl.FeatureError('teleport_water')
        street, low, high = None, None, _z(u)
    elif s == NONE:
        raise fl.FeatureError('teleport_no_ground')
    else:
        street, low, high = _z(s), _z(s - d) if d else None, _z(s + u) if u else None
    want = {'street': street, 'lowest': low, 'upper': high}[level]
    same = want is None
    surface = street if same else want
    if level == 'upper' and not same:
        conf = 'deck' if deck else 'upper'
    elif level == 'lowest' and not same:
        conf = 'lower'
    elif surface <= SHORE_Z and _near_water(g, c, r):
        conf = 'shore'
    else:
        conf = 'ground'
    return {'x': float(x), 'y': float(y), 'level': level, 'surface': surface, 'z': round(surface + LIFT, 2),
            'street': street, 'low': low, 'high': high, 'deck': deck and high is not None, 'confidence': conf, 'same': same}


def _near_water(g, c, r):
    k = SHORE_CELLS
    for rr in range(max(0, r - k), min(g['h'], r + k + 1)):
        for cc in range(max(0, c - k), min(g['w'], c + k + 1)):
            if g['street'][rr * g['w'] + cc] == WATER:
                return True
    return False


def read(b):
    out = {'feature': FEATURE, 'risk': 'experimental', 'spots': [_spot_dict(x) for x in teleportdata.SPOTS],
           'areas': list(teleportdata.AREA_ORDER), 'bounds': bounds(), 'lift': LIFT, 'belowM': BELOW_M, 'shoreZ': SHORE_Z,
           'cell': grid()['cell'], 'problem': None}
    try:
        st = _state(fl.Save(b))
    except fl.FeatureError as e:
        out['problem'] = str(e)
        return out
    x, y, z = st['spawn']
    spot, dist = nearest(x, y)
    out.update(character=st['character'], position={'x': x, 'y': y, 'z': z},
               ped={'x': st['ped'][0], 'y': st['ped'][1], 'z': st['ped'][2]},
               apart=round(math.dist(st['ped'], st['spawn']), 2), area=teleportdata.area_of(x, y),
               nearest=dict(_spot_dict(spot), distance=round(dist, 1)))
    return out


MARKER_LABEL = {'ground': 'Map marker at street level', 'shore': "Map marker at the water's edge",
                'lower': 'Map marker on the lowest level', 'upper': 'Map marker on an upper floor or roof',
                'deck': 'Map marker on a road deck (bridge or overpass)'}


def _target(choice):
    """((x, y, z), label) for a choice; raises FeatureError."""
    if not isinstance(choice, dict) or len(choice) != 1:
        raise fl.FeatureError('bad_request')
    if 'marker' in choice:
        c = choice['marker']
        if not isinstance(c, dict) or not {'x', 'y'} <= set(c) <= {'x', 'y', 'level'}:
            raise fl.FeatureError('bad_request')
        g = ground(c['x'], c['y'], c.get('level', 'street'))
        return (g['x'], g['y'], g['z']), MARKER_LABEL[g['confidence']]
    if 'spot' in choice:
        x = SPOTS.get(choice['spot']) if isinstance(choice['spot'], str) else None
        if not x:
            raise fl.FeatureError('bad_request')
        return (x[5], x[6], x[7]), '%s, %s' % (x[1], label(x))
    c = choice.get('custom')
    if not isinstance(c, dict) or set(c) != {'x', 'y', 'z'}:
        raise fl.FeatureError('bad_request')
    if not all(_number(c[a]) for a in ('x', 'y', 'z')):
        raise fl.FeatureError('bad_request')
    x, y, z = (float(c[a]) for a in ('x', 'y', 'z'))
    if not Z_RANGE[0] <= z <= Z_RANGE[1]:
        raise fl.FeatureError('out_of_range')
    g = ground(x, y, 'lowest')                     # out_of_range, teleport_water, teleport_no_ground
    floor = g['surface']
    if z < floor - BELOW_M:
        raise fl.FeatureError('teleport_below_ground')
    return (x, y, z + LIFT), 'Custom position'


def apply(b, choice):
    """choice: {'marker': {'x', 'y'[, 'upper']}} (a point on the map, its height from ground()), {'spot': id} (one of
    teleportdata.SPOTS) or {'custom': {'x', 'y', 'z'}} -> (new bytes, log). See WHAT IT CHANGES and REFUSED above.
    A second run finds both positions there already and changes nothing."""
    target, label = _target(choice)
    s = fl.Save(b)
    st = _state(s)
    toks = tuple(je.fmt_float(v + 0.0) for v in target)
    if st['tokens'] == (toks, toks):
        return b, []
    for h, path in ((PED, _ped_path() + [K_POS]), (SPAWN, _spawn_path() + [K_LAST_POS])):
        t = s.text(h)
        for a, tok in zip(AXES, toks):
            t = je.put(t, path + [a], tok)
        s.set_text(h, t)
    out = s.build()
    after = _state(fl.Save(out))                   # read back: both copies at the spot, the character as it was
    want = tuple(float(x) for x in toks)
    if after['ped'] != want or after['spawn'] != want or after['character'] != st['character']:
        raise fl.FeatureError('verify_failed')
    p = json.loads(fl.Save(out).text(PED))[fl.CODE][fl.key(PED)][K_POS]
    if (p['$x'], p['$y'], p['$z']) != want:
        raise fl.FeatureError('verify_failed')
    fmt = lambda v: '%.1f, %.1f, %.1f' % v
    return out, [{'what': 'world', 'label': 'Load-in position', 'from': fmt(st['spawn']), 'to': '%s (%s)' % (label, fmt(want))}]
