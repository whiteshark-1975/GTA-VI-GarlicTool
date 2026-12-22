# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Radio track unlocks (Save Garage feature module, the World tab; board card gta-main-55): turn on the story-gated
radio tracks a save already lists as locked, and (1.57.0) unlock The Vault Radio. Experimental, not tested on a PS5.

WHERE IT LIVES (ScriptSaveBlock 24d043f2 / ScriptRadioFlow 1ed95b5e / 45a134ec)
  UnlockedRadioTrackListSaveData bc15b440: [{StationId 3a1b32bb, TrackId 30712217 (both {"$data":"0x%08x"}),
  Unlocked fc48fc80 (true / false)}]. 9 rows early in the story, up to 128 late on. Most tracks are listed under two
  stations. UnlockedRadioStationSaveData 9628c93b: [{StationId 3a1b32bb}], the stations unlocked on their own (1.57.0,
  THE VAULT below). Ordinary songs have no row: their playlists live in the audio data, so only these story-gated tracks
  can be turned on, and only the ones the save lists.

WHAT THE GAME DOES (the owner's playthrough, backups 20261124 SARC0000 -> SARC0005, game-written)
  Rows are only ever appended; earlier rows keep their place. Unlocked changes in place both ways: c2faf71c/d3413af0
  went from false to true (SARC0004 -> SARC0005), and VCRR's talk episodes (station a7e557a1; their TrackIds are
  joaat('rad_talk_eaf_NNN')) go from true back to false after they air. Across 152 saves, VCRR holds 1,328 of the
  1,474 rows at false; the other stations hold a few each (Flash FM, Vice City FM, V-Rock and others).

WHAT IT WRITES ('unlock': 'music' or 'all')
  'music': every row at false whose station isn't VCRR gets true, in place; 'all': VCRR's talk episodes too (the game
  locks them again after they air, so they may simply be locked again). Only the word false of those rows changes to
  true; the rows, their order and every other byte of the section stay as they are. The read-back checks that the list
  is the old one with exactly those rows changed, and that every other section is unchanged. A second run changes
  nothing.

THE VAULT (1.57.0, {'vault': True})
  The Vault Radio (station 914c61b6, radio_the_vault; its music is in the audio data, so it never has track rows) is the
  one station unlocked on its own: the game unlocks it with its playlist poster. Across 73 distinct decrypted saves the
  station list is always one row, written exactly one of two ways: [{"$0x3a1b32bb":{"$data":"0x00000000"}}] (64 saves:
  no station, the empty row the game writes for an empty list, as it does in ScriptShops) or
  [{"$0x3a1b32bb":{"$data":"0x914c61b6"}}] (9 saves, from Chapter 3 on). The edit turns the first into the second, in
  place: the eight hex digits 00000000 become 914c61b6, so the list is byte for byte the game-written one and nothing
  else in the section moves. A list in any other shape is left alone (layout_changed); one that has the station already
  changes nothing. The poster's collectible key and its 100% line (collectibles2.py, playlists) are not touched.

RISK: experimental, not tested on a PS5. The write is the game's own (a row flipped in place); the game's radio script
may lock a track again on load, and a story-gated track may play before its story moment.
"""
import json

import featurelib as fl
import heistprep

FEATURE = 'radio'
SEC = 0x1ed95b5e                                   # ScriptRadioFlow
SCRIPT, INNER = '$0x24d043f2', '$0x45a134ec'
K_TRACKS = '$0xbc15b440'                           # UnlockedRadioTrackListSaveData
K_STATION, K_TRACK, K_ON = '$0x3a1b32bb', '$0x30712217', '$0xfc48fc80'
K_STATIONS = '$0x9628c93b'                         # UnlockedRadioStationSaveData
VCRR = 0xa7e557a1
VAULT = 0x914c61b6                                 # The Vault Radio (radio_the_vault)
NO_STATION = b'[{"$0x3a1b32bb":{"$data":"0x00000000"}}]'      # the station list as the game writes it, empty
VAULT_ON = b'[{"$0x3a1b32bb":{"$data":"0x%08x"}}]' % VAULT     # ... and with The Vault Radio unlocked
# station names from the game text (RADIO_*) and the hash database's station keys
STATIONS = {0x48548c26: 'Media Player', 0x89290e4e: 'Flash FM', 0xa7e557a1: 'VCRR', 0xc93a6878: 'V-Rock',
            0xf7aa5da0: 'Vice City FM', 0xbd4f1e73: 'Honey FM', 0xa9a65866: 'Cocoteo FM', 0x5869fb39: 'The Chamber 106.6',
            0xcbecb4f9: 'Stockyard FM', 0xef31c3e4: 'Kaleidoscope FM', 0xf3992334: 'AfroBank FM', 0xbd3ee99f: 'Gloriana Blues Radio',
            0x6c585bec: 'Emotion 98.3', 0x52d5c2c4: 'Symphony FM', 0x1e46dd6f: 'Radio La Ola', 0xf2082835: 'Back Country Radio',
            0xcbc02b72: 'Dirty South Classics', 0x914c61b6: 'The Vault Radio'}


def _rows(t):
    """(list start, [(station, track, unlocked, (value start, value end) of Unlocked)])."""
    inner_s, _ = fl.walk(t, SCRIPT, fl.key(SEC), INNER)
    lst, _ = fl.member(t, inner_s, K_TRACKS)
    out = []
    for s, e in fl.elements(t, lst):
        m = fl.members(t, s)
        if sorted(k for k, _, _ in m) != sorted((K_STATION, K_TRACK, K_ON)):
            raise fl.FeatureError('layout_changed')
        v = {}
        for k, vs, ve in m:
            if k == K_ON:
                tok = t[vs:ve]
                if tok not in (b'true', b'false'):
                    raise fl.FeatureError('layout_changed')
                v[k] = (tok == b'true', (vs, ve))
            else:
                v[k] = heistprep._id(t, vs)
        out.append((v[K_STATION], v[K_TRACK], v[K_ON][0], v[K_ON][1]))
    return lst, out


def _stations(t):
    """(start, end) of UnlockedRadioStationSaveData and The Vault Radio's state there: 'off' (the game's empty row),
    'on' (the game's row with the station) or None (another shape: left alone)."""
    inner_s, _ = fl.walk(t, SCRIPT, fl.key(SEC), INNER)
    vs, ve = fl.member(t, inner_s, K_STATIONS)
    return (vs, ve), {NO_STATION: 'off', VAULT_ON: 'on'}.get(t[vs:ve])


def read(b):
    """The radio track rows of this save (GET /api/world's 'radio'): per station its rows and how many are locked, and
    whether The Vault Radio is unlocked ('vault': {'unlocked', 'canUnlock'})."""
    try:
        t = fl.Save(b).text(SEC)
        _, rows = _rows(t)
    except (fl.money.SaveError, ValueError, KeyError, IndexError):
        return {'feature': FEATURE, 'stations': [], 'problem': 'layout_changed', 'risk': 'experimental'}
    try:
        state = _stations(t)[1]
    except (fl.FeatureError, ValueError, IndexError):
        state = None
    by = {}
    for st, _, on, _ in rows:
        x = by.setdefault(st, {'id': fl.hexid(st), 'name': STATIONS.get(st), 'rows': 0, 'locked': 0, 'talk': st == VCRR})
        x['rows'] += 1
        x['locked'] += not on
    stations = sorted(by.values(), key=lambda x: (x['talk'], x['name'] is None, x['name'] or '', x['id']))
    music = sum(x['locked'] for x in stations if not x['talk'])
    talk = sum(x['locked'] for x in stations if x['talk'])
    vault = {'id': fl.hexid(VAULT), 'name': STATIONS[VAULT], 'unlocked': state == 'on', 'canUnlock': state == 'off',
             'problem': None if state else 'layout_changed'}
    return {'feature': FEATURE, 'stations': stations, 'rows': len(rows), 'lockedMusic': music, 'lockedTalk': talk,
            'vault': vault, 'risk': 'experimental'}


def apply(b, choice):
    """choice: {'unlock': 'music' | 'all', 'vault': True}, either or both. -> (new bytes, log). Refusals: bad_request,
    layout_changed (the station list isn't one of the game's two shapes), verify_failed."""
    if not isinstance(choice, dict) or set(choice) - {'unlock', 'vault'} or choice.get('unlock') not in ('music', 'all', None) \
            or choice.get('vault') not in (True, False, None):
        raise fl.FeatureError('bad_request')
    if not choice.get('unlock') and not choice.get('vault'):
        return b, []
    talk = choice.get('unlock') == 'all'
    s = fl.Save(b)
    before = s.text(SEC)
    _, rows = _rows(before)
    pick = [i for i, (st, _, on, _) in enumerate(rows) if not on and (talk or st != VCRR)] if choice.get('unlock') else []
    vault = False
    if choice.get('vault'):
        (vs, ve), state = _stations(before)
        if state is None:
            raise fl.FeatureError('layout_changed')
        vault = state == 'off'
    if not pick and not vault:
        return b, []
    t = before
    if vault:                                      # the same length (only the station id's hex digits change), so the
        t = t[:vs] + VAULT_ON + t[ve:]             # track spans below still hold
    for i in reversed(pick):                       # from the end, so the earlier spans hold
        vs2, ve2 = rows[i][3]
        t = t[:vs2] + b'true' + t[ve2:]
    _, rows2 = _rows(t)
    want = [(st, tr, on or i in set(pick)) for i, (st, tr, on, _) in enumerate(rows)]
    if [(st, tr, on) for st, tr, on, _ in rows2] != want or len(t) != len(before) - len(pick):
        raise fl.FeatureError('verify_failed')
    if vault and _stations(t)[1] != 'on':
        raise fl.FeatureError('verify_failed')
    d0, d1 = json.loads(before), json.loads(t)
    for d in (d0, d1):
        inner = d[SCRIPT][fl.key(SEC)][INNER]
        for r in inner[K_TRACKS]:
            r[K_ON] = None
        if vault:
            inner[K_STATIONS] = None
    if d0 != d1:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t)
    out = s.build()
    heistprep._others_unchanged(b, out, SEC, t)
    log = []
    if pick:
        n_talk = sum(1 for i in pick if rows[i][0] == VCRR)
        log.append({'what': 'radio', 'label': 'Locked radio tracks', 'from': len([r for r in rows if not r[2]]),
                    'to': len([r for r in rows2 if not r[2]]), 'unlocked': len(pick) - n_talk, 'talk': n_talk})
    if vault:
        log.append({'what': 'radio_station', 'label': 'Radio station: ' + STATIONS[VAULT], 'station': fl.hexid(VAULT),
                    'from': 'locked', 'to': 'unlocked'})
    return out, log
