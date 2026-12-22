# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Complete challenges (Save Garage feature module).

THE 212 SAVED CHALLENGES (section 3000010d Challenges: codeVersion + savedChallengeSets[11])
  * 8 sets x 10 = the 80 challenges of the CHALLENGES menu, in menu order (category order is alphabetical, as on
    screen): f5d004cf COMBAT, 073d2400 CRIMINAL, 8d42de3f EXPLORATION, b246908b FITNESS, 10ee1f26 SHOPPING,
    c7cd04f0 SPORTS, afab26e8 SURVIVAL, fa3d2fd7 VEHICLE. Each has a stats counter challengescompleted.<set id>.
    Evidence: the first challenge of every category matches the screenshots' done/not-done state (Speed Kills done,
    Mugging not, ...), FITNESS #1 'Gym Member' completed exactly when the first gym membership was bought (A0->A1),
    and the linked progress stats fit the categories (holdups -> CRIMINAL, vehicle mods -> SHOPPING, a hoop row ->
    SPORTS, fish and animals -> SURVIVAL, wheelies and top speed -> VEHICLE).
  * 348d4be2 (54): profile-wide awards. A fresh playthrough (B7as_a) starts with exactly the 23 completions of the
    other playthrough, so these follow the console profile (very likely the trophy mirror). Not edited.
  * e7c89bfd (16): per-save goals with per-character progress (swim/run distances since a baseline). Not edited.
  * d6d53427 (62): the cheat unlock trackers, one per cheat ('Spawns a Bravado Banshee. To unlock: Complete all combat
    challenges.' and so on: 5-of-10 and all-10 per category, one for all challenges, plus others linked to stunt,
    money and collection stats). Completed only on request, by apply_cheats (see CHEATS below); see also MIRRORS.

WHAT IT CHANGES
  For each chosen menu challenge that is not complete (section 3000010d):
    * isComplete false -> true;
    * pSaveParam -> {"$type":"0x209f39e2"} (the empty parameter). In all 3,240 challenge records of the 20 saves
      every complete challenge has exactly this parameter, and in every completion seen the game replaced the
      progress parameter with it.
  Stats (0635cbd9, owner story000):
    * challengescompleted.<set> += completed in that set; challengescompleted (no qualifier) += total completed.
      In every game save the set counters equal the completed records and the total equals their sum.
    * totalprogressmade.challengescompleted = float32(total / 70) * 100, capped at 100 ('CHALLENGES COMPLETED
      x / 70' on the 100% checklist; 70 of the 80 are needed).
  MIRRORS: any incomplete tracker whose (sub-)parameter points at challengescompleted.<set or total>/story000 and
  whose score equals the old counter gets the new counter as its score (216 of 216 such scores in the saves equal
  the counter). The trackers themselves are not completed.
  Counters change by the number completed rather than being recomputed, so values edited earlier are kept (the PS5
  kept an edited total of 1000 as-is).

NOT CHANGED: the progress stats a challenge watched (kills, mods, distances...), challengecompletedbits (mission
challenges), the three non-menu sets (the cheat trackers only by apply_cheats, on their own), rewards, and the overall
100% figure (its weights can't be derived).

RISK: medium-high. Completion flags and counters are exactly what the game writes, but the category rewards (vehicle
spawns) are granted by the game's own completion event and may not unlock; the game might also re-check a tracker
only when its stat changes again.

CHEATS (read_cheats, apply_cheats: the Completion tab's cheat list)
  GTA VI's cheats are rewards. The game's text has 62, each '<what it does>. To unlock: <how>.' (65 texts: three
  give the distance in feet and in metres). Set d6d53427 holds one tracker per cheat, and its pSaveParam follows the
  stat the condition counts. 39 trackers are matched to their cheat:
    * 23 by the stat they watch (CHEATS): litonfire.enemy (burn 100 enemies), killsorknockouts.melee, kills.runover,
      numworkoutscompleted, stuntscompleted.stuntjumps, drawbridgejump, survivedfreefalls, totalcaught.fish,
      totalmeditations, robbed.shop/withpartner, stolen.copveh, lifetimemoneyspent.alcohol, lifetimemoneyearned
      .soldfence and .soldvehicles, successfulhits.allgangs/withpartner, numpartneractivities, playing time holding
      hands and with the partner, headshots.enemy, evadedwantedlevel.level3 and explosivedamagehits.enemy. Where two
      cheats count the same stat, the game completed the one with the lower target as the stat passed it:
      headshots.enemy 73 -> 104 (100), soldfence $194,005 -> $276,465 ($250,000), evadedwantedlevel.level3 17 -> 25
      (25 times, so the other is 50) and explosivedamagehits.enemy 17 -> 21 (20 enemies, so the other is 100).
    * 1 by a sum: 2185857e keeps exploded.aircraft + landcraft + watercraft in every save ('Blow up 100 vehicles').
    * 15 by the menu challenge counters: 'Complete all challenges' follows all eight, and each category but sports has
      two trackers on its challengescompleted counter, one for 5 challenges and one for all 10. No category has
      reached 5 in any save, so which of the two is which can't be told: they are completed together (CHEAT_PAIRS).
  The other 23 trackers held no progress in any save (the sports pair among them: no sports challenge was ever done),
  so which is which can't be told either. Together they are the 23 cheats left (CHEATS_UNMATCHED), completed only all
  at once. Cheat names are the game's own; vehicle spawns go by the vehicle.
  Completing a tracker writes what the game writes when a condition is met: isComplete true and the empty parameter,
  nothing else. No counter or 100% line counts these trackers (challengescompleted equals the menu challenges done in
  every save), so the checklist is unchanged. Tested on a PS5, a completed tracker alone doesn't unlock its cheat.
  Using a cheat in the game turns off trophies and saving for that session (the game's own warning).

  UNLOCKING (cheatdata.py: 61 cheats from EizoVoid's GTA-VI-61-CheatCodes-Unlocker, GPL-3.0, tested by its author on a
  PS5, plus Super Jump's recovered unlock id 0x5469bc9c). The game also keeps
  each cheat's unlock state in the save's unlock lists: the CodeSaveBlocks sections holding an UnlockItemHashArray
  (int_array of ids) and an UnlockItemPackedDataArray (char_array, one state per id), 6df5d2cf and 7f587594 (038b7dfc
  and 84ca8078 are empty). It sets bit 2 of the state (0 -> 2) in the same step as it completes the tracker: in every
  save checked bit 2 is set exactly for the cheats whose tracker is complete (up to 4 a save; the earlier finding that
  only 6df5d2cf flips missed 7f587594, which holds 26 of the 62). A marker in the same lists, ca39875f, is 0 before the
  story ends and 15 after; bit 2 of it lets the cheats be used before the ending, and as it is shared it can also show
  menus kept for after the story. The mapping gives all 62 cheats their unlock id, tracker and buttons, and agrees with
  every match above: the pairs and the 23 unmatched are now told apart (CHEAT_TEXT), and the names are the game's (its
  help texts give each effect with the same buttons).
  apply_cheats({'cheats': 'all' | [unlock or tracker ids], 'story_flag': bool}): each chosen cheat gets state |= 2 and
  its tracker completed as above; the marker gets |= 2 only with story_flag. The states are spliced into the lists'
  text (a state whose width changes, 9 -> 11, is handled the same way). Checked after: every changed section parses to
  the original with exactly those values changed, and every other section is byte for byte the same; applying it again
  changes nothing. The older {'trackers': ...} completes trackers only, as before.
  REFUSED: cheats_layout (the set isn't the 62 known trackers, or a record has keys other than the game writes, or a
  parameter that isn't an object; or the unlock lists aren't two typed arrays of the same length at the top of a
  CodeSaveBlocks section, or one of the 62 ids or the marker isn't in them exactly once), not_editable (a record of
  another set in 'cheats'), unknown_challenge, bad_request, verify_failed.
  RISK: experimental; EizoVoid tested the 61-cheat unlock on a PS5, while Super Jump (0x5469bc9c,
  unlock_cheat_player_jump_super) and Save Garage's own run haven't been tested on a PS5 yet.
"""
import json
import re

import cheatdata
import featurelib as fl

FEATURE = 'challenges'
SEC = 0x3000010d
FOR_100 = 70
TOTAL = 80
EMPTY_PARAM = b'{"$type":"0x209f39e2"}'
K_SETS, K_SETID, K_LIST = fl.key('savedChallengeSets'), fl.key('challengeSetId'), fl.key('savedChallenges')
K_PARAM, K_ID, K_DONE = fl.key('pSaveParam'), fl.key('challengeId'), fl.key('isComplete')
K_SCORE, K_SRC, K_SUB = fl.key('score'), fl.key('sourceId'), fl.key('saveParams')
K_BASE, K_ITEM, K_SCOPE = fl.key('BaseId'), fl.key('ItemId'), fl.key('Scope')
B_COUNTER = fl.joaat('challengescompleted')
STORY = fl.joaat('story000')

CATEGORIES = (
    (0xf5d004cf, 'combat', 'Combat'), (0x073d2400, 'criminal', 'Criminal'), (0x8d42de3f, 'exploration', 'Exploration'),
    (0xb246908b, 'fitness', 'Fitness'), (0x10ee1f26, 'shopping', 'Shopping'), (0xc7cd04f0, 'sports', 'Sports'),
    (0xafab26e8, 'survival', 'Survival'), (0xfa3d2fd7, 'vehicle', 'Vehicle'),
)
CATEGORY_OF = {sid: (k, label) for sid, k, label in CATEGORIES}
OTHER_SETS = {
    0x348d4be2: ('profile_awards', 'Profile-wide awards (carried into new playthroughs; likely the trophy mirror)'),
    0xe7c89bfd: ('goals', 'Per-save goals with per-character progress'),
    0xd6d53427: ('reward_trackers', 'Per-save cheat unlock trackers (completed on their own: read_cheats, apply_cheats)'),
}
# First challenge of each category, from the stats screens (title, description).
KNOWN = {
    0x624b005d: ('Speed Kills', 'Kill 3 enemies in under 30 seconds.'),
    0x9cc2329b: ('Mugging', 'Rob 5 pedestrians.'),
    0x8244cf1e: ('WAiNK Locations', 'Scan any 4 landmarks, curiosities, or sculptures with WAiNK.'),
    0xd5dae49d: ('Gym Member', 'Become a member at any gym.'),
    0xc58c59c7: ('Vehicle Modder', 'Make 5 modifications to your vehicle using a mod shop.'),
    0xa3649639: ('Basketball Rookie', 'Score a basketball shot at 3 different hoops in a day.'),
    0x2621d002: ('Alligator Kills', 'Kill 3 wild alligators.'),
    0x450d7231: ('Vehicle Discovery', 'Examine or discover 6 different vehicles.'),
}
REWARDS = {   # game text: 'Spawns a <vehicle>. To unlock: Complete 5 / all <category> challenges.'
    'combat': ('Speeder 700 GT', 'Bravado Banshee'), 'criminal': ('Maibatsu Sanchez', 'Western Zombie Bobber'),
    'exploration': ('Nagasaki Sea Sparrow', 'Nagasaki Carbon RS'), 'fitness': ('Tuff BMX', "'65 Vapid Dominator"),
    'shopping': ('Maibatsu Boomazoom', 'Truffade Thrax'), 'sports': ('Vapid Stanier G2 Taxi', 'Brimstone Golfer'),
    'survival': ('Airboat 09', 'Hauners Rhino Tank'), 'vehicle': ('Lapwing Mallard', 'Progen Emerus'),
    'all': ('Hauners P-996 LAZER',),
}

# ---------------------------------------------------------------- cheats (set d6d53427; see CHEATS in the docstring)
CHEAT_SET = 0xd6d53427
CHEAT_RECORDS = 62
CHEAT_RECORD_KEYS = {'$type', K_ID, K_DONE, K_PARAM}
# tracker -> (the game's name for the cheat, or None for a vehicle spawn; what it does; how to unlock it), in the
# game's words (metric where it gives both). In the order the Completion tab lists them.
CHEATS = {
    0xa976680f: (None, 'Spawns a Hauners P-996 LAZER.', 'Complete all challenges.'),
    0x0c7d4ae2: ('Super Jump', 'Increases the height of your jump by 10x with no fall damage.',
                 'Jump a vehicle 15 meters or more over a drawbridge 50 times.'),
    0x91a70a6b: ('No Fall Damage', 'You are immune to fall damage.', 'Survive a freefall from 12 meters 20 times.'),
    0x1c461386: ('Unlimited Focus', 'Focus never runs out.', 'Get 100 headshot kills on enemies.'),
    0x33ac72c7: ('Body Armor', 'Adds body armor to your loadout.', 'Complete 100 workouts.'),
    0x731194da: ('Drunk', 'Instantly makes you and your partner drunk.', 'Spend $2,500 on alcohol.'),
    0x93c167e8: ('$250,000', 'Instantly gives you $250,000.', 'Make $250,000 from fenced goods.'),
    0xb47e7a74: ('Incendiary Ammo', 'All ammo is incendiary.', 'Burn 100 enemies with fire damage.'),
    0x4d256389: ('Explosive Shotgun', 'Adds a Mason & Keen Shortstraw to your loadout that fires explosive shells.',
                 'Hit 100 enemies with explosive damage.'),
    0x2185857e: ('Hauners H-AT', 'Adds a Hauners H-AT to your loadout.', 'Blow up 100 vehicles.'),
    0x7251a43b: ('Attack Force', 'Bullets and melee attacks launch targets on impact.', 'Kill or knock out 100 enemies with melee attacks.'),
    0x9b29a915: ('Vehicle Force', 'Vehicle collisions launch targets.', 'Kill 25 enemies with a vehicle.'),
    0x357874b7: ('Exploding Balls', 'Sports balls explode on impact.', 'Hit 20 enemies with explosive damage.'),
    0x25f5ca4f: ('Unlimited Nitrous', 'Nitrous and fuel never runs out on vehicles.', 'Complete 50 stunt jumps.'),
    0xeb403ceb: ('Raise Heat Level', 'Raises your level of heat across the map.', 'Lose a 3-star wanted level 25 times.'),
    0x6ea8045f: ('Raise Wanted Level', 'Raises your wanted level across the map.', 'Lose a 3-star wanted level 50 times.'),
    0x95f34935: ('Golden Hour', 'Applies a golden filter with a widescreen aspect ratio.', 'Spend 4 hours holding hands.'),
    0x38d30eda: ('Dollhouse', 'Applies a vivid filter with a narrow aspect ratio.', 'Spend 8 hours with your partner.'),
    0xb0f97f25: ('Pinhole', 'Applies a pinhole camera filter.', 'Clear 25 gang operations with your partner.'),
    0x6683ea3b: ('Videotape', 'Applies a videotape-style filter.', 'Complete 50 activities with your partner.'),
    0x4664be1b: ('Faded Glory', 'Applies a color CRT TV filter.', 'Rob 50 stores with your partner.'),
    0x303291b7: ('Fisheye', 'Applies a fisheye filter.', 'Catch 100 fish.'),
    0x5ae6671e: ('Fast Forward', 'Applies a motion blur and accelerates cloud movements.', 'Complete 50 meditations.'),
    0x0bfc4957: ('Hellscape', 'Turns the world red and orange with a heat haze.', 'Steal 100 cop vehicles.'),
    0x5428c585: ('Dark Mirror', 'Flips the world upside down and turns it black.', 'Make $500,000 selling vehicles.'),
}
# A menu category's two trackers (5 challenges, all 10) and their cheats; the save can't tell which tracker is which
# (cheatdata.py does).
CHEAT_PAIRS = {
    'combat': ((0xd40c07aa, 0xc2737d73), (('Spawns a Speeder 700 GT.', 'Complete 5 combat challenges.'),
                                          ('Spawns a Bravado Banshee.', 'Complete all combat challenges.'))),
    'criminal': ((0xd67c8051, 0x9896d0e2), (('Spawns a Maibatsu Sanchez.', 'Complete 5 criminal challenges.'),
                                            ('Spawns a Western Zombie Bobber.', 'Complete all criminal challenges.'))),
    'exploration': ((0x73049a44, 0x6ca2e622), (('Spawns a Nagasaki Sea Sparrow.', 'Complete 5 exploration challenges.'),
                                               ('Spawns a Nagasaki Carbon RS.', 'Complete all exploration challenges.'))),
    'fitness': ((0x69d73f42, 0x95e3faca), (('Spawns a Tuff BMX.', 'Complete 5 fitness challenges.'),
                                           ("Spawns a '65 Vapid Dominator.", 'Complete all fitness challenges.'))),
    'shopping': ((0xfb6c7959, 0xe9902a97), (('Spawns a Maibatsu Boomazoom.', 'Complete 5 shopping challenges.'),
                                            ('Spawns a Truffade Thrax.', 'Complete all shopping challenges.'))),
    'survival': ((0xf01756a3, 0xfbd6b7fe), (('Spawns an Airboat 09.', 'Complete 5 survival challenges.'),
                                            ('Spawns a Hauners Rhino Tank.', 'Complete all survival challenges.'))),
    'vehicle': ((0x81b4c218, 0x71d02e27), (('Spawns a Lapwing Mallard.', 'Complete 5 vehicle challenges.'),
                                           ('Spawns a Progen Emerus.', 'Complete all vehicle challenges.'))),
}
# The 23 trackers that held no progress in any save, and the 23 cheats they are between them (cheatdata.py tells
# which is which).
CHEATS_UNMATCHED_IDS = (
    0x45114a22, 0xab40ebc9, 0x69ea7515, 0xe7fb8d9d, 0x03ace5ed, 0xce2b3393, 0xcc6427bc, 0x869e9aa8, 0x5d5dc42e, 0xccda9645,
    0x3ad12871, 0xe29bc6d2, 0x9a79a2b4, 0x676be3fa, 0xd7c77713, 0x6ae016a0, 0xc77c2c46, 0x9f3bdbaa, 0x8194a05c, 0x7f9c9c6c,
    0x1bb8d4be, 0x54a75aa0, 0xfe29adb2)
CHEATS_UNMATCHED = (
    (None, 'Spawns a Vapid Stanier G2 Taxi.', 'Complete 5 sports challenges.'),
    (None, 'Spawns a Brimstone Golfer.', 'Complete all sports challenges.'),
    (None, 'Spawns an Interstate Ambulance.', 'Discover the Interstate Ambulance in the Progress menu.'),
    (None, 'Spawns an MTL Pumper.', 'Discover the MTL Pumper in the Progress menu.'),
    (None, 'Spawns an HVY Bulldozer.', 'Discover the HVY Bulldozer in the Progress menu.'),
    (None, 'Spawns an Inflatable Flamingo.', 'Destroy 50 cocaine flamingos.'),
    ('Parachute', 'Adds a parachute to your loadout.', 'Complete 50 skydives or base jumps from 91.5 meters or higher.'),
    ('All Explosive Weapons', 'Adds all explosive weapons to your loadout with full ammo.', 'Throw 100 grenades.'),
    ('Exploding Bottles', 'All bottles explode when damaged.', 'Throw 100 molotovs.'),
    ('Max Ammo', 'Fills all ammo to maximum.', 'Win 25 bronze medals or higher at shooting ranges.'),
    ('Infinite Ammo', 'Ammo never runs out.', 'Win 25 silver medals or higher at shooting ranges.'),
    ('No Reload', 'Ammo never runs out with no need to reload.', 'Win 25 gold medals at shooting ranges.'),
    ('Repair Vehicle', 'Fully repairs your current vehicle.',
     'Get 1st place in 10 races at Gellhorn Raceway, Thrillbilly Mud Club, and Boone Speedway.'),
    ('Move Time Forward', 'Moves the time of day forward.', 'Find 10 collectible watches.'),
    ('Pause Time of Day', 'Pauses the current time of day.', 'Find 20 collectible watches.'),
    ('Cycle Weather', 'Adjusts the weather conditions.', 'Reveal the entire map.'),
    ('Pixel Art', 'Applies a pixelated filter.', 'Make $250,000 selling collectibles.'),
    ('Neon Jungle', 'Applies neon highlights to the world.', 'Discover all 16 Girlypop Vehicles.'),
    ('Yesteryear', 'Applies a black & white CRT TV filter.', 'Discover the Ridgway.'),
    ('Migraine', 'Applies a blurred, distorted filter.', 'Survive 6 minutes with a 6-star wanted level.'),
    ('Bubblegum', 'Turns the world purple and yellow with sparkling highlights.', 'Find all 24 collectible cards for the Vice City Flamingos.'),
    ('Powdered Sugar', 'Turns the world white with sparkling highlights.', 'Scan all space debris with WAiNK.'),
    ('Cataclysm', 'Fills the world with murky smoke.', "Discover Martha's Vamos in the Progress menu."),
)
CHEAT_IDS = frozenset(CHEATS) | {i for ids, _ in CHEAT_PAIRS.values() for i in ids} | frozenset(CHEATS_UNMATCHED_IDS)


def _hexval(t, s, e):
    """Value of {"$data":"0x...."} at t[s:e]."""
    for k, a, z in fl.members(t, s):
        if k == '$data':
            return int(t[a + 1:z - 1], 16) & fl.M32
    raise fl.FeatureError('layout_changed')


def _scores(t, ps, pe):
    """Score spans inside a pSaveParam object: [(score_start, score_end, (base, item, scope))]."""
    out = []
    if t[ps] != ord('{'):
        return out
    mem = {k: (a, z) for k, a, z in fl.members(t, ps)}
    if K_SUB in mem:
        for a, z in fl.elements(t, mem[K_SUB][0]):
            out += _scores(t, a, z)
    if K_SCORE in mem and K_SRC in mem and t[mem[K_SRC][0]] == ord('{'):
        src = {k: (a, z) for k, a, z in fl.members(t, mem[K_SRC][0])}
        if K_BASE in src:
            key = tuple(_hexval(t, *src[k]) for k in (K_BASE, K_ITEM, K_SCOPE))
            out.append((mem[K_SCORE][0], mem[K_SCORE][1], key))
    return out


def _records(t):
    """[{set, index, id, done, rec, param, done_span}] in text order."""
    s, _ = fl.walk(t, fl.CODE, fl.key(SEC), K_SETS)
    out = []
    for a, z in fl.elements(t, s):
        mem = {k: (x, y) for k, x, y in fl.members(t, a)}
        sid = _hexval(t, *mem[K_SETID])
        for i, (ra, rz) in enumerate(fl.elements(t, mem[K_LIST][0])):
            rm = {k: (x, y) for k, x, y in fl.members(t, ra)}
            done = t[rm[K_DONE][0]:rm[K_DONE][1]]
            if done not in (b'true', b'false'):
                raise fl.FeatureError('layout_changed')
            out.append({'set': sid, 'index': i, 'id': _hexval(t, *rm[K_ID]), 'done': done == b'true', 'rec': (ra, rz),
                        'param': rm[K_PARAM], 'done_span': rm[K_DONE]})
    return out


def _label(r):
    if r['id'] in KNOWN:
        return KNOWN[r['id']][0]
    cat = CATEGORY_OF.get(r['set'])
    return '%s challenge %d' % (cat[1], r['index'] + 1) if cat else 'Challenge %08x' % r['id']


def read(b):
    s = fl.Save(b)
    t = s.text(SEC)
    st = fl.Stats(s.text(fl.STATS))
    recs = _records(t)
    cats = []
    for sid, k, label in CATEGORIES:
        rs = [r for r in recs if r['set'] == sid]
        items = []
        for r in rs:
            sc = _scores(t, *r['param'])
            prog = None
            if sc and not r['done']:
                a, z, (bb, ii, oo) = sc[0]
                prog = {'score': t[a:z].decode(), 'stat': '%08x/%08x/%08x' % (bb, ii, oo)}
            items.append({'id': fl.hexid(r['id']), 'n': r['index'] + 1, 'title': _label(r),
                          'description': KNOWN.get(r['id'], (None, None))[1], 'done': r['done'], 'progress': prog})
        done = sum(1 for r in rs if r['done'])
        counter = st.value(B_COUNTER, sid)
        cats.append({'id': fl.hexid(sid), 'key': k, 'label': label, 'done': done, 'of': len(rs), 'counter': counter,
                     'consistent': counter == done, 'rewards': REWARDS.get(k), 'challenges': items})
    total = st.value(B_COUNTER, 0)
    other = []
    for sid, (k, label) in OTHER_SETS.items():
        rs = [r for r in recs if r['set'] == sid]
        other.append({'id': fl.hexid(sid), 'key': k, 'label': label, 'done': sum(1 for r in rs if r['done']), 'of': len(rs),
                      'editable': sid == CHEAT_SET})
    return {'feature': FEATURE, 'categories': cats,
            'done': sum(c['done'] for c in cats), 'of': TOTAL,
            'possible': [i['id'] for c in cats for i in c['challenges'] if not i['done']],
            'counter': {'value': total, 'consistent': total == sum(c['counter'] or 0 for c in cats)},
            'checklist': {'label': 'CHALLENGES COMPLETED', 'value': total, 'of': FOR_100},
            'percent': st.value('totalprogressmade', 'challengescompleted'),
            'otherSets': other, 'records': len(recs), 'risk': 'medium-high',
            'notes': ['Completes menu challenges the way the game records them and keeps the counters and the 100% row in step.',
                      'Category rewards (vehicle spawns) are granted by the game when it completes a challenge itself; they may not unlock.',
                      'Only the eight menu categories are completed here; the cheat trackers are completed on their own (apply_cheats), and the profile awards and goals are read-only.']}


def apply(b, choice):
    """choice: {'challenges': [hex ids]} or {'categories': ['combat', ...] | 'all'}, or both (1.58.0, GitHub #308: the
    page's whole categories plus single challenges ticked one by one; the two together, each challenge once)
    -> (new bytes, log). Completing only: a challenge already done is left as it is."""
    choice = choice or {}
    s = fl.Save(b)
    t = s.text(SEC)
    recs = _records(t)
    menu = [r for r in recs if r['set'] in CATEGORY_OF]
    picked = set()
    if 'challenges' in choice:
        if not isinstance(choice['challenges'], (list, tuple)):
            raise fl.FeatureError('unknown_challenge')
        want = {fl.h(x if isinstance(x, int) else ('0x' + x if not x.startswith('0x') else x)) for x in choice['challenges']}
        known_ids = {r['id'] for r in recs}
        if want - known_ids:
            raise fl.FeatureError('unknown_challenge')
        if any(r['id'] in want and r['set'] not in CATEGORY_OF for r in recs):
            raise fl.FeatureError('not_editable')
        picked = want
    if 'categories' in choice or 'challenges' not in choice:
        cats = choice.get('categories', 'all')
        keys = {k for _, k, _ in CATEGORIES} if cats == 'all' else set(cats)
        if keys - {k for _, k, _ in CATEGORIES}:
            raise fl.FeatureError('unknown_category')
        picked |= {r['id'] for r in menu if CATEGORY_OF[r['set']][0] in keys}
    targets = [r for r in menu if r['id'] in picked and not r['done']]
    if not targets:
        return b, []
    st = fl.Stats(s.text(fl.STATS))
    per_set = {}
    for r in targets:
        per_set[r['set']] = per_set.get(r['set'], 0) + 1
    new_counter, log = {}, []
    for sid, n in per_set.items():
        cur = st.value(B_COUNTER, sid)
        if cur is None:
            raise fl.FeatureError('layout_changed')
        new_counter[sid] = (cur, cur + n)
        st.set(B_COUNTER, sid, cur + n, 'Challenges completed: ' + CATEGORY_OF[sid][1])
    cur = st.value(B_COUNTER, 0)
    new_counter[0] = (cur, cur + len(targets))
    st.set(B_COUNTER, 0, cur + len(targets), 'Challenges completed')
    st.set('totalprogressmade', 'challengescompleted', fl.pct32(cur + len(targets), FOR_100), 'Challenges, part of 100% completion')
    # text edits: completed records, then mirrored tracker scores; applied from the end of the text backwards
    edits = []
    done_ids = {r['id'] for r in targets}
    for r in targets:
        edits.append((r['done_span'][0], r['done_span'][1], b'true'))
        edits.append((r['param'][0], r['param'][1], EMPTY_PARAM))
        log.append({'what': 'challenge', 'id': fl.hexid(r['id']), 'category': CATEGORY_OF[r['set']][0], 'n': r['index'] + 1, 'title': _label(r)})
    for r in recs:
        if r['done'] or r['id'] in done_ids:
            continue
        for a, z, (bb, ii, oo) in _scores(t, *r['param']):
            if bb != B_COUNTER or oo != STORY or ii not in new_counter:
                continue
            old, new = new_counter[ii]
            tok = t[a:z]
            if tok != b'%d' % old:
                log.append({'what': 'tracker_kept', 'id': fl.hexid(r['id']), 'score': tok.decode(), 'counter': old})
                continue
            edits.append((a, z, b'%d' % new))
            log.append({'what': 'tracker_score', 'id': fl.hexid(r['id']), 'set': fl.hexid(r['set']), 'from': old, 'to': new})
    edits.sort(key=lambda x: -x[0])
    last = len(t) + 1
    for a, z, new in edits:
        if z > last:
            raise fl.FeatureError('layout_changed')
        t = t[:a] + new + t[z:]
        last = a
    s.set_text(SEC, t)
    txt, slog = st.apply()
    s.set_text(fl.STATS, txt)
    return s.build(), log + slog


# ---------------------------------------------------------------- cheats
_HEX8 = re.compile(r'(?:0x)?([0-9a-fA-F]{8})')
# The unlock lists (UNLOCKING in the docstring, cheatdata.py): ids and their states, one each per entry.
K_UNLOCK_IDS, K_UNLOCK_STATES = fl.key('UnlockItemHashArray'), fl.key('UnlockItemPackedDataArray')  # c17a88eb, d681b464
_UNLOCK_KEYS = tuple(b'"%s"' % k.encode() for k in (K_UNLOCK_IDS, K_UNLOCK_STATES))
_INT, _BYTE = re.compile(rb'-?[0-9]+'), re.compile(rb'[0-9]{1,3}')
MARKER, UNLOCKED = cheatdata.STORY_MARKER, cheatdata.UNLOCKED
BY_UNLOCK = {c[1]: c for c in cheatdata.CHEATS}           # unlock id -> (name, unlock id, tracker id, buttons)
BY_TRACKER = {c[2]: c for c in cheatdata.CHEATS}


def _cheat_texts():
    """{tracker id: (what it does, how to unlock it)} for the 62 cheats, from the tables above: CHEATS by its tracker,
    else the text of the cheat's pair or of the unmatched that has the cheat's name or spawns its vehicle."""
    out = {}
    for name, _, tr, _ in cheatdata.CHEATS:
        spawns = ('Spawns a %s.' % name, 'Spawns an %s.' % name)
        if tr in CHEATS:
            found = [CHEATS[tr][1:]]
        else:
            found = [(e, u) for ids, texts in CHEAT_PAIRS.values() if tr in ids for e, u in texts if e in spawns]
            found += [(e, u) for n, e, u in CHEATS_UNMATCHED if tr in CHEATS_UNMATCHED_IDS and (n == name or e in spawns)]
        if len(found) == 1:
            out[tr] = found[0]
    return out


CHEAT_TEXT = _cheat_texts()


def _cheat_records(t):
    """{tracker id: record} of the 62 cheat trackers, after checking the set; raises FeatureError('cheats_layout')."""
    try:
        recs = [r for r in _records(t) if r['set'] == CHEAT_SET]
    except (fl.FeatureError, KeyError, ValueError, IndexError):
        raise fl.FeatureError('cheats_layout')
    ids = {r['id'] for r in recs}
    if len(recs) != CHEAT_RECORDS or ids != CHEAT_IDS:
        raise fl.FeatureError('cheats_layout')
    for r in recs:
        if {k for k, _, _ in fl.members(t, r['rec'][0])} != CHEAT_RECORD_KEYS or t[r['param'][0]] != ord('{'):
            raise fl.FeatureError('cheats_layout')
    return {r['id']: r for r in recs}


def _typed(t, i, content):
    """(span of the inside of "$data", or None when the array is empty; [tokens]) of the typed array object at t[i],
    which must be a "$content" of this kind with nothing but its "$data"."""
    mem = {k: (a, z) for k, a, z in fl.members(t, i)}
    if not set(mem) <= {'$content', '$data'} or t[slice(*mem['$content'])] != b'"%s"' % content.encode():
        raise fl.FeatureError('cheats_layout')
    return fl.typed_values(t, i)


def _unlock_lists(s):
    """Where the 62 cheats and the story marker sit in the unlock lists, after checking the lists:
    ({id: (section index, position, state)}, {section index: (span of the states' "$data" inside, [state tokens])}).
    Every section naming either key must hold both, once each, at the top of its CodeSaveBlocks payload; the two must
    be an int_array and a char_array of the same length; and each of the 62 ids and the marker must be in them exactly
    once, with a state from 0 to 255. Raises FeatureError('cheats_layout')."""
    want = set(BY_UNLOCK) | {MARKER}
    found, lists = {}, {}
    try:
        for n, (e, t) in enumerate(zip(s.ents, s.secs)):
            if not any(k in t for k in _UNLOCK_KEYS):
                continue
            if any(t.count(k) != 1 for k in _UNLOCK_KEYS):
                raise fl.FeatureError('cheats_layout')
            mem = {k: a for k, a, _ in fl.members(t, fl.walk(t, fl.CODE, fl.key(e[0]))[0])}
            _, ids = _typed(t, mem[K_UNLOCK_IDS], 'int_array')
            span, states = _typed(t, mem[K_UNLOCK_STATES], 'char_array')
            if len(ids) != len(states):
                raise fl.FeatureError('cheats_layout')
            for i, tok in enumerate(ids):
                if not _INT.fullmatch(tok) or not -0x80000000 <= int(tok) <= fl.M32:
                    raise fl.FeatureError('cheats_layout')
                u = int(tok) & fl.M32                   # the ids as unsigned 32-bit values
                if u in want:
                    if u in found or not _BYTE.fullmatch(states[i]) or int(states[i]) > 255:
                        raise fl.FeatureError('cheats_layout')
                    found[u] = (n, i, int(states[i]))
            lists[n] = (span, states)
    except (fl.FeatureError, KeyError, ValueError, IndexError):
        raise fl.FeatureError('cheats_layout')
    if set(found) != want:
        raise fl.FeatureError('cheats_layout')
    return found, lists


def _cheat_entries():
    """[(key, kind, tracker ids, cheats)] in the order the Completion tab lists them: the category pairs, the trackers
    matched one by one, then the 23 that can only be completed together."""
    cheat = lambda n, e, u: {'name': n, 'effect': e, 'unlock': u}
    out = [(k, 'pair', ids, [cheat(None, e, u) for e, u in texts]) for k, (ids, texts) in CHEAT_PAIRS.items()]
    out += [(fl.hexid(i), 'single', (i,), [cheat(*c)]) for i, c in CHEATS.items()]
    out.append(('unmatched', 'unmatched', CHEATS_UNMATCHED_IDS, [cheat(*c) for c in CHEATS_UNMATCHED]))
    return out


def _cheat_of(i):
    """What a tracker unlocks, for the log: the cheat's name (or what it does), or None."""
    if i in BY_TRACKER:
        return BY_TRACKER[i][0]
    return (CHEATS[i][0] or CHEATS[i][1]) if i in CHEATS else None


def read_cheats(b):
    s = fl.Save(b)
    t = s.text(SEC)
    try:
        recs, problem = _cheat_records(t), None
        found, _ = _unlock_lists(s)
    except fl.FeatureError as e:
        recs, found, problem = {}, {}, str(e)
    entries, cheats = [], []
    if not problem:
        for key, kind, ids, cs in _cheat_entries():
            entries.append({'key': key, 'kind': kind, 'ids': [fl.hexid(i) for i in ids], 'of': len(ids),
                            'done': sum(1 for i in ids if recs[i]['done']), 'cheats': cs})
        for name, u, tr, buttons in cheatdata.CHEATS:
            state = found[u][2]
            effect, how = CHEAT_TEXT.get(tr, (None, None))
            cheats.append({'name': name, 'id': fl.hexid(u), 'tracker': fl.hexid(tr), 'buttons': list(buttons),
                           'effect': effect, 'condition': how, 'state': state, 'unlocked': bool(state & UNLOCKED),
                           'trackerDone': recs[tr]['done']})
    marker = found.get(MARKER)
    return {'feature': 'cheats', 'set': fl.hexid(CHEAT_SET), 'records': len(recs), 'of': CHEAT_RECORDS,
            'done': sum(1 for r in recs.values() if r['done']), 'entries': entries, 'problem': problem,
            'matched': len(CHEATS) + 2 * len(CHEAT_PAIRS), 'risk': 'tested',
            'cheats': cheats, 'unlocked': sum(1 for c in cheats if c['unlocked']),
            'storyFlag': None if marker is None else {'id': fl.hexid(MARKER), 'state': marker[2], 'set': bool(marker[2] & UNLOCKED)}}


def _complete_trackers(t, targets):
    """(the challenges section's text with these tracker records completed the way the game completes one, the
    parsed section it must then be)."""
    edits = []
    for r in targets:
        edits += [(r['done_span'][0], r['done_span'][1], b'true'), (r['param'][0], r['param'][1], EMPTY_PARAM)]
    new = t
    for a, z, rep in sorted(edits, key=lambda x: -x[0]):          # from the end, so the earlier spans stay valid
        new = new[:a] + rep + new[z:]
    expect, done = json.loads(t), {r['id'] for r in targets}
    for st in expect[fl.CODE][fl.key(SEC)][K_SETS]:
        if int(st[K_SETID]['$data'], 16) == CHEAT_SET:
            for rec in st[K_LIST]:
                if int(rec[K_ID]['$data'], 16) in done:
                    rec[K_DONE] = True
                    rec[K_PARAM] = json.loads(EMPTY_PARAM)
    return new, expect


def _verify(b, out, expect):
    """The rebuilt save must be the same container with every section byte for byte as it was, except the sections in
    expect ({section index: parsed section}), which must parse to exactly that."""
    o, n = fl.Save(b), fl.Save(out)
    table = 16 + 20 * len(o.ents)
    if len(o.ents) != len(n.ents) or any(x[:3] != y[:3] for x, y in zip(o.ents, n.ents)) or o.gaps != n.gaps \
            or o.tail != n.tail or o.head[:16] != n.head[:16] or o.head[table:] != n.head[table:]:
        raise fl.FeatureError('verify_failed')
    for i, (x, y) in enumerate(zip(o.secs, n.secs)):
        if (json.loads(y) != expect[i]) if i in expect else x != y:
            raise fl.FeatureError('verify_failed')


def _chosen_cheats(want, t):
    """The cheatdata rows a 'cheats' choice names ('all', or a list of unlock or tracker ids), in cheatdata's order."""
    if want == 'all':
        return list(cheatdata.CHEATS)
    if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
        raise fl.FeatureError('bad_request')
    pick, others = set(), None
    for x in want:
        m = _HEX8.fullmatch(x)
        if not m:
            raise fl.FeatureError('bad_request')
        i = int(m.group(1), 16)
        c = BY_UNLOCK.get(i) or BY_TRACKER.get(i)
        if c is None:                   # a menu challenge or an award: not one of the 62
            others = others or {r['id'] for r in _records(t)}
            raise fl.FeatureError('not_editable' if i in others else 'unknown_challenge')
        pick.add(c[1])
    return [c for c in cheatdata.CHEATS if c[1] in pick]


def apply_cheats(b, choice):
    """choice: {'cheats': 'all' | [unlock or tracker ids], 'story_flag': bool} -> (new bytes, log). Each chosen cheat
    gets bit 2 of its unlock state and its tracker completed (isComplete true, the empty parameter); with story_flag
    true the story marker gets bit 2 too. Nothing else changes, and applying the result again changes nothing.
    The older {'trackers': 'all' | [tracker ids]} completes the chosen trackers only, as before."""
    if not isinstance(choice, dict):
        raise fl.FeatureError('bad_request')
    if set(choice) == {'trackers'}:
        return _apply_trackers(b, choice['trackers'])
    flag = choice.get('story_flag', False)
    if 'cheats' not in choice or not set(choice) <= {'cheats', 'story_flag'} or not isinstance(flag, bool):
        raise fl.FeatureError('bad_request')
    s = fl.Save(b)
    t = s.text(SEC)
    recs = _cheat_records(t)
    found, lists = _unlock_lists(s)
    if s.index(SEC) in lists:
        raise fl.FeatureError('cheats_layout')
    chosen = _chosen_cheats(choice['cheats'], t)
    states = {u: (found[u][2], found[u][2] | UNLOCKED) for _, u, _, _ in chosen if not found[u][2] & UNLOCKED}
    if flag and not found[MARKER][2] & UNLOCKED:
        states[MARKER] = (found[MARKER][2], found[MARKER][2] | UNLOCKED)
    trackers = sorted((recs[tr] for _, _, tr, _ in chosen if not recs[tr]['done']), key=lambda r: r['rec'][0])
    if not states and not trackers:
        return b, []
    expect = {}                                     # section index -> the parsed section it must become
    if trackers:
        i = s.index(SEC)
        s.secs[i], expect[i] = _complete_trackers(t, trackers)
    per = {}
    for u, (old, new) in states.items():
        n, pos, _ = found[u]
        per.setdefault(n, []).append((pos, old, new))
    for n, edits in per.items():                    # each list's states re-joined, so a token may change width
        txt = s.secs[n]
        span, toks = lists[n]
        toks = list(toks)
        doc = json.loads(txt)
        data = doc[fl.CODE][fl.key(s.ents[n][0])][K_UNLOCK_STATES]['$data']
        for pos, old, new in edits:
            if toks[pos] != b'%d' % old or data[pos] != old:
                raise fl.FeatureError('verify_failed')
            toks[pos], data[pos] = b'%d' % new, new
        s.secs[n] = txt[:span[0]] + b','.join(toks) + txt[span[1]:]
        expect[n] = doc
    out = s.build()
    _verify(b, out, expect)
    s2 = fl.Save(out)                               # read back: the chosen cheats unlocked and complete, the marker as asked
    recs2, (found2, _) = _cheat_records(s2.text(SEC)), _unlock_lists(s2)
    if any(not found2[u][2] & UNLOCKED or not recs2[tr]['done'] for _, u, tr, _ in chosen) \
            or bool(found2[MARKER][2] & UNLOCKED) != bool(flag or found[MARKER][2] & UNLOCKED):
        raise fl.FeatureError('verify_failed')
    log, completed = [], {r['id'] for r in trackers}
    for name, u, tr, _ in chosen:
        st = states.get(u)
        if st or tr in completed:
            log.append({'what': 'cheat', 'id': fl.hexid(u), 'tracker': fl.hexid(tr), 'cheat': name,
                        'label': ('Cheat unlocked: ' if st else 'Cheat tracker completed: ') + name,
                        'state': list(st) if st else None, 'trackerCompleted': tr in completed})
    if MARKER in states:
        log.append({'what': 'story_flag', 'id': fl.hexid(MARKER), 'label': 'Cheats usable before the story ends',
                    'state': list(states[MARKER])})
    return out, log


def _apply_trackers(b, want):
    """The older choice {'trackers': 'all' | [tracker ids]}: each chosen tracker that isn't complete gets isComplete
    true and the empty parameter; the unlock lists aren't touched."""
    s = fl.Save(b)
    t = s.text(SEC)
    recs = _cheat_records(t)
    if want == 'all':
        ids = set(CHEAT_IDS)
    else:
        if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
            raise fl.FeatureError('bad_request')
        ids, others = set(), None
        for x in want:
            m = _HEX8.fullmatch(x)
            if not m:
                raise fl.FeatureError('bad_request')
            i = int(m.group(1), 16)
            if i not in CHEAT_IDS:
                others = others or {r['id'] for r in _records(t)}
                raise fl.FeatureError('not_editable' if i in others else 'unknown_challenge')
            ids.add(i)
    targets = sorted((recs[i] for i in ids if not recs[i]['done']), key=lambda r: r['rec'][0])
    if not targets:
        return b, []
    new, expect = _complete_trackers(t, targets)
    # read back: the chosen trackers complete with the empty parameter, everything else exactly as it was
    done = {r['id'] for r in targets}
    if json.loads(new) != expect or {i for i, r in _cheat_records(new).items() if r['done']} != {i for i, r in recs.items() if r['done']} | done:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, new)
    log = [{'what': 'cheat', 'id': fl.hexid(r['id']), 'label': 'Cheat tracker completed', 'cheat': _cheat_of(r['id'])} for r in targets]
    return s.build(), log


# ---------------------------------------------------------------- profile awards (the Trophies tab)
AWARD_SET = 0x348d4be2
AWARD_COUNT = 54                  # every game-written save holds exactly these 54, one per trophy but the Platinum
# A complete award holds the empty parameter (so does every one of the 54 records in a 100% save). An incomplete award
# holds the empty parameter or an unmet progress condition, in one of the two shapes the game writes: a single stat
# threshold (type 3423802967: threshold + stat source) or an all-of list of such sub-conditions (type 4011723164,
# carried by the one award that needs several stats at once). Across every real played save checked these were the only
# non-empty shapes and no complete award ever carried one. Completing an award writes the empty parameter whatever shape
# it held; an incomplete award in any other shape is one this version doesn't understand, so it is refused and nothing
# is written. The 100% reference saves this was first built against are all complete, so they never showed a condition.
_CONDITIONS = (b'{"$type":3423802967,', b'{"$type":4011723164,')


def _awards(t):
    """The profile-award records in text order. Raises layout_changed when the set isn't the 54 unique records this
    expects or a complete award isn't empty, and award_condition when an incomplete award carries a progress condition
    in a shape this version doesn't recognize (so a real save is refused rather than completed on an unknown layout)."""
    aw = [r for r in _records(t) if r['set'] == AWARD_SET]
    if len(aw) != AWARD_COUNT or len({r['id'] for r in aw}) != AWARD_COUNT:
        raise fl.FeatureError('layout_changed')
    for r in aw:
        p = t[r['param'][0]:r['param'][1]]
        if p == EMPTY_PARAM:
            continue
        if r['done']:
            raise fl.FeatureError('layout_changed')                # a complete award always holds the empty parameter
        if not any(p.startswith(c) for c in _CONDITIONS):
            raise fl.FeatureError('award_condition')               # incomplete award, a progress condition we don't know
    return aw


def read_awards(b):
    """{'done', 'of', 'awards': [{'id', 'done'}], 'problem'}: the 54 profile-wide awards, which follow the console
    profile (a new playthrough starts with the old one's) and are very likely the in-save mirror of the trophy list.
    Read only."""
    try:
        aw = _awards(fl.Save(b).text(SEC))
    except (fl.FeatureError, KeyError, ValueError, IndexError) as e:
        return {'done': None, 'of': AWARD_COUNT, 'awards': [], 'problem': str(e)}
    return {'done': sum(1 for r in aw if r['done']), 'of': AWARD_COUNT,
            'awards': [{'id': fl.hexid(r['id']), 'done': r['done']} for r in aw], 'problem': None}


def apply_awards(b, choice):
    """choice: {'awards': 'all' | [hex ids]} -> (new bytes, log). Each chosen award that isn't complete gets isComplete
    true and the empty parameter, exactly what the 100% reference saves hold for all 54. No stat counts them, so nothing
    else changes; applying the result again changes nothing. Only the 54 records of the awards set are touched: any
    other layout is refused, and the result is checked section by section against what it must parse to."""
    if not isinstance(choice, dict) or set(choice) != {'awards'}:
        raise fl.FeatureError('bad_request')
    want = choice['awards']
    s = fl.Save(b)
    t = s.text(SEC)
    aw = _awards(t)
    if want == 'all':
        ids = {r['id'] for r in aw}
    else:
        if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
            raise fl.FeatureError('bad_request')
        ids = set()
        for x in want:
            m = _HEX8.fullmatch(x)
            if not m:
                raise fl.FeatureError('bad_request')
            ids.add(int(m.group(1), 16))
        if ids - {r['id'] for r in aw}:
            raise fl.FeatureError('unknown_challenge')
    targets = sorted((r for r in aw if r['id'] in ids and not r['done']), key=lambda r: r['rec'][0])
    if not targets:
        return b, []
    edits = []
    for r in targets:
        edits += [(r['done_span'][0], r['done_span'][1], b'true'), (r['param'][0], r['param'][1], EMPTY_PARAM)]
    new = t
    for a, z, rep in sorted(edits, key=lambda x: -x[0]):
        new = new[:a] + rep + new[z:]
    expect, done = json.loads(t), {r['id'] for r in targets}
    for st in expect[fl.CODE][fl.key(SEC)][K_SETS]:
        if int(st[K_SETID]['$data'], 16) == AWARD_SET:
            for rec in st[K_LIST]:
                if int(rec[K_ID]['$data'], 16) in done:
                    rec[K_DONE] = True
                    rec[K_PARAM] = json.loads(EMPTY_PARAM)
    s.set_text(SEC, new)
    out = s.build()
    _verify(b, out, {s.index(SEC): expect})
    after = _awards(fl.Save(out).text(SEC))           # read back: the chosen ones complete, the others as they were
    was = {r['id']: r['done'] for r in aw}
    if [r['id'] for r in after] != [r['id'] for r in aw] or any(r['done'] != (was[r['id']] or r['id'] in done) for r in after):
        raise fl.FeatureError('verify_failed')
    return out, [{'what': 'award', 'id': fl.hexid(r['id']), 'label': 'Profile award completed'} for r in targets]
