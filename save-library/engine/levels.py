# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Lucia's and Jason's strength, cardio and focus levels (Save Garage feature module, shown on the World tab).

The names are the game's own: its text has "Strength Leveled Up", "Cardio Leveled Up" and "Focus Leveled Up".

WHY TWO PLACES
  The game keeps each of these levels twice. A level changed only in the stats comes back as it was once the save
  loads, because the game takes the copy in ScriptCharacterPhysique (reported by ShujiJaeger in
  HelloMoon-1/save-garage#4). So both copies are set together.

WHAT IT CHANGES (each value is replaced in place after its old token is checked; everything else stays as written)
  * ScriptCharacterPhysique, script section 46f14889, at ScriptSaveBlock $0x24d043f2 / $0x46f14889 / $0x45a134ec: one
    record per character, $0x149f1b42 Lucia and $0x6e3c5198 Jason. Each holds three level/points pairs as plain ints:
    strength $0x2c4379f2 / $0x6d5fdcac, cardio $0x381bd0ae / $0xbbacaf36 and focus $0xd3de8c6b / $0x168792d9. The
    chosen level is written, and when it changes its points go to 0, the start of the level, as after a level-up in
    the game. Leaving them would keep progress made toward a different level (focus points reach 156 within level
    1), which could move the level again as soon as the game counts them. The floats, timestamps and lists beside
    them stay as the game wrote them.
  * The same record's $0x98a91935, the body value: 4 x strength + weight (THE BODY below). Strength and weight are
    written with it, so that every copy agrees as in a game-written save (BODY STUCK below), and a level that moves
    has its sessions counter ($0x9e5680ec strength, $0x62d12a89 cardio) set to 0, as the game does at a level-up.
  * Stats section 0635cbd9: currentlevel.muscle, currentlevel.cardio and currentlevel.focus for charlucia and charjason.
    For cardio and focus numlevelups is set too, so that currentlevel = numlevelups - numleveldowns, as it is in every
    save of the owner's two playthroughs. The game doesn't keep that as a rule (in the 100% save cardio went up 5 and 4
    times and down 4 times to reach 3), so this only keeps the counters plausible. Strength is set straight by the
    story in places, so its counters are left alone.

EVIDENCE (dev_scratch/check_levels_module.py: the 22 distinct game saves of the research set, 44 character records)
  * Cardio and focus agree between the two copies in all 44 records, strength in 40. The other four are Jason's
    strength (physique 1 or 2 where the stats say 3 or 0); which copy the game shows there isn't known, so both are
    set alike here.
  * The level/points pairs: the points fall back when a level goes up (Lucia's cardio 1 with 55 points, then 2 with
    0) and are always 0 for strength.
  * Levels count from 0. The reporter of HelloMoon-1/save-garage#4 checked the menus: five strength levels, four of
    cardio and focus, so the highest values are 4, 3 and 3 (Lucia's story-set strength 4 shows as full). Game saves
    hold strength 0 to 4, cardio and focus 0 to 2.
  * $0x149f1b42 is Lucia and $0x6e3c5198 Jason: the levels line up with charlucia's and charjason's stats that way
    round in every save. Strength and cardio go down: numleveldowns for cardio is 4 for each character in the 100% save
    (and 0 in all of the owner's saves); focus has never gone down in a save.
  * $0x98a91935: floor(value / 4) = the strength level in 93 of the 96 records of the 48 saves checked; the three
    others are edits (the mega save's two at 12 for level 4, and Save Garage's own level edit before it wrote this).

JASON'S STRENGTH STOPS AT 3 (level 4 on the page)
  A player who set Jason's strength to 4 (level 5) with Save Garage reported it stuck there in the game: low muscle on
  the body, small bugs at the gym, and no way back down to level 4 (Discord, Jonaaa20). No game-written save shows
  Jason reaching 4 through the gym, so the rest of what the game writes with it isn't known: the record's other
  fields ($0x9e5680ec, $0x62d12a89, the float $0xd8540c1f) follow no pattern with the level across the research saves,
  and the only Jason records at 4 are edits (the mega save and a Discord save at progress 12, Save Garage's own at 16).
  Lucia's 4 is written by the story itself (progress 16, and the game later took her down to 2 with progress 8), so
  hers stays. So Jason's strength is offered up to 3, the last level a game save shows with a consistent set, and the
  game's own gym work takes him to the top (the Personal Best trophy then comes from the game too).

LUCIA'S MUSCLE LOOK (research only, 1.50.0; nothing here writes it)
  Report: strength maxed with Save Garage, Jason looks muscular, Lucia doesn't. No Lucia-only muscle or weight value was
  found: her ScriptCharacterPhysique record has the same fields as Jason's and this module writes the same ones for
  both; $0xd8540c1f (-50 to 53, often equal for both) doesn't follow strength and is most likely the Fitness app's
  calorie balance; PlayerAppearance (base record 3db5f65a) holds only kits; the stats keep only the level counters.
  PlayerCharacter (22a87829) attributeSet $0x749dbb9e slot 29, one copy per character, follows strength, and this
  module never writes it. By floor($0x98a91935 / 4): 0 -> 40, 1 -> 60, 2 -> 80, 3 -> 90 and 4 -> 100 for Lucia, 3 -> 100
  for Jason (each reaches 100 at the top of its own scale), and it goes down with it (Lucia's story-set 4 at 100, then
  80 when the game took her down to 2). That holds in 129 of the 134 records of the 67 distinct research saves, the
  level rule in 122; the misses are edits. The user's edited save that matches the report holds Lucia at 4 with
  $0x98a91935 12 and slot 29 at 90, Jason at 4 with 12 and 100: Jason at the top of his scale, Lucia at her level 3's.
  Follow-up (1.50.0, docs/physique-notes.md has the tables and the PS5 test plan):
  * In the one unedited playthrough where Lucia's strength went 0 -> 4 -> 2, the only values that rise and fall with it
    are the level, $0x98a91935, currentlevel.muscle, slot 29 and her health capacity (slots 0/30, set by the story
    too). Nothing in PlayerAppearance does. No body-shape preset id or muscle control hash is in any save, in any form.
  * someasshole's TwistIt notes (read as data): on a PS5 the stats page shows $0x98a91935 as Body Shape and Muscle (0
    Lean/Low, 8 Ripped/High, 12 Shredded/Max), and slots 28 and 29 written by hand (160 in 29, out of range) changed
    nothing and were written back by the game on its next save. So slot 29 is most likely derived, and writing it
    alone would be undone; this module already moves $0x98a91935 with the strength level.
  * Game data: none of the presets on Lucia's 272 outfits gives her any back, shoulder, chest or arm muscle; Jason's
    base on 226 outfits is muscular (biceps 1.0, back 0.9). The preset table has graded Jason-shaped presets no outfit
    uses, and nothing like them for Lucia. No data file maps strength to a preset or a control.
  So nothing is written for the look: which value the body follows, if any, waits for the PS5 test in the notes. If
  Lucia looks the same at every value while Jason changes, her look is the game's art and no save edit changes it.

WEIGHT (1.52.0, vitherenegade on Discord: "The weight option is missing; maxing out the strength restored my chars to
  very low weight")
  The game keeps a weight level beside strength, cardio and focus, in the same two places:
  * the physique record's $0x1f03ac22, with $0x08afad69 beside it as strength has its points (0 in every save), and
  * the stats currentlevel.weight, numlevelups.weight and numleveldowns.weight for charlucia and charjason (the stat
    name 'weight' is the qualifier of the same three stats as muscle, cardio and focus).
  Evidence (149 distinct decrypted saves on the development machine, 184 character records with both): the record and
  currentlevel.weight agree in all of them, and currentlevel = numlevelups - numleveldowns in all of them. The game
  writes 0 and 1: one record holds 1 (Lucia, early in the owner's first playthrough), 35 records show the weight went
  up once and back down once, and none is above 1.
  $0x98a91935 is not strength alone but the body: 4 x strength + weight. In 183 records the weight is 0 and the value is
  4 x the strength level; the one record at weight 1 holds 1 at strength 0, the "1 at level 0" noted above. The stats
  page shows $0x98a91935 as Body Shape and Muscle (someasshole's PS5 test: 0 Lean, 8 Ripped, 12 Shredded). So a
  strength edit that wrote 4 x the level (every version before 1.52.0) set the weight part to 0: the "very low weight"
  of the report. Muscle is the strength level and isn't separate from it.
  What is written: the weight level in the record ($0x08afad69 to 0 when it moves, as the points of the other levels),
  currentlevel.weight, numlevelups.weight so that currentlevel = numlevelups - numleveldowns, and $0x98a91935 as
  4 x strength + weight. Setting strength now keeps the weight in $0x98a91935 (4 x the new level + the record's weight
  level), so maxing strength no longer takes the weight away, and choosing the weight it shows puts back a weight part
  an older strength edit removed (read() reports that as weight 'inShape' differing from its value). Offered from 0 to
  WEIGHT_MAX, the highest the game writes; the page counts from 1, as the other levels. A save whose record or stats
  don't hold the weight is offered no weight control, and its strength is written as before.
  RISK: experimental, not tested on a PS5. Whether the body follows the record, the stats or $0x98a91935 isn't known;
  all three are written alike. 1.53.0 (THE BODY, BODY STUCK below): the game writes weight 0 to 3, and the body value
  is written from the record's strength.

WEIGHT OUT OF RANGE (1.52.1; Patch on Discord: "Weight level 4 of 2", vitherenegade: the body doesn't change)
  1.52.0 read a record weight up to 3 and showed it as it was ("4 of 2"), and a strength edit kept that 3 in
  $0x98a91935. 1.52.1 brought every weight it wrote into 0..WEIGHT_MAX, but a strength edit on such a save then wrote
  4 x strength + 1 while the record and the stats still held 3: three copies that disagree. 3 is a weight the game
  writes (THE BODY): WEIGHT_MAX is 3 from 1.53.0, and the body repair below replaces Put it back in range.

THE BODY (1.53.0, docs/physique-notes.md "The body value and its copies")
  $0x98a91935 = 4 x strength + weight, weight 0 to 3: in 197 of the 210 character records of the 105 distinct
  decrypted saves on the development machine (the other 13 are edits: 12 at strength 4, another editor's maximum, in
  10; Save Garage's old level-only edit; Jason's 16 at strength 3 twice), and in every record of vitherenegade's own
  playthrough (Lucia 3, 7, 11 at strength 0, 1, 2 with weight 3; Jason 3 and 6 at weight 3 and 2). It is the stats
  page's Body Shape (someasshole: 0 Lean, 8 Ripped, 12 Shredded). The copies beside it: the strength and weight levels
  in the record, currentlevel.muscle and currentlevel.weight (with numlevelups - numleveldowns = the weight) in the
  stats, and two attribute slots of PlayerCharacter the game works out from the body value: slot 29 (40, 60, 80, 90,
  100 for Lucia's strength 0 to 4; 40, 60, 80, 100 for Jason's 0 to 3) and slot 14, BodyWeight by the game's own name
  (40, 60, 80, 100 for weight 0 to 3). Up to 1.53.1 those slots were left to the game; 1.54.0 writes them with the
  body value (THE LOOK below). The strength and weight points are 0 in every
  game-written record.
  How the game moves it (vitherenegade's saves before and after a gym session, 6 Dec): Lucia's strength 1 -> 2 took
  the body value 7 -> 11 (+4, the weight part kept), currentlevel.muscle and numlevelups.muscle +1, slot 29 60 -> 80,
  her health capacity 80 -> 90, and set $0x9e5680ec 2 -> 0 and cleared her workout list $0xbb2bc1be; Jason's
  cardio level-up (0 -> 1) set $0x62d12a89 2 -> 0. So $0x9e5680ec and $0x62d12a89 count the sessions toward the next
  strength and cardio level (0 to 2), and a level-up starts them again (METER).
  What the game doesn't do: work the body value out again from the levels. His "The End of the Road" save holds
  Lucia at strength 4 and weight 3 (both at the top) with the body value 0, and slots 29 and 14 at 40 (worked out from
  the 0), through many game saves after the edit (lists and timestamps moved on). The game only moves the body value
  when a level moves, and neither level can rise past its top, so that body stays at 0: low muscle, low fat, stuck.

BODY STUCK (1.53.0; vitherenegade, ChibakoShiba and Patch on Discord: after Save Garage changed strength or weight the
  characters can't gain or lose weight or muscle in the game)
  The cause: a body value that doesn't equal 4 x strength + weight, left by an edit, which the game then never puts
  right. Save Garage wrote such values: up to 1.51.0 every strength edit wrote 4 x strength, dropping a weight the
  game had given; 1.52.0's weight edit wrote 4 x (the body value's own strength part) + weight, so on a body value
  already at 0 it wrote 0 or 1 whatever the strength ("Weight 1 = low fat and low muscle"); 1.52.1 took a real weight
  of 3 for out of range and wrote 4 x strength + 1 beside 3 in the record and the stats; older versions wrote Jason's
  strength 4 (the body value 16, past his scale). A level at its top adds to it: the game has nothing left to add.
  Now every strength or weight write (a level, 'weight', or 'body') writes the body as a game-written save holds it:
  the strength in both copies, the weight (0 to WEIGHT_MAX) in the record and the stats (numlevelups so that ups -
  downs = the weight), $0x98a91935 = 4 x strength + weight from the record's levels, the strength and weight points
  0, and a level that moves has its sessions counter (METER) set to 0, as at a game level-up. The calorie balance
  $0xd8540c1f, the timestamps and the lists stay as the game wrote them; the attribute slots 14 and 29 are written
  from 1.54.0 (THE LOOK).
  read() gives each character 'body' with the 'problems' found (above_top, body_value, weight_range, weight_copies,
  points) and 'pick', the strength the repair keeps (the record's, at most the top). 'body': n in the choice is
  "Repair body after an edit" at strength n, keeping the record's weight; read()['repair'] and repair() use the pick.
  The result is read back and must have no problems left, or verify_failed. A save without the weight in the record
  and the stats is refused 'body' and 'weight' (levels_layout). A second run changes nothing.
  RISK: experimental, not tested on a PS5. It writes the states game-written saves hold. Strength 4 for Lucia and 3
  for Jason with a weight above 0 (the body values 17 to 19, 13 to 15) are in no game-written save here, so the
  page suggests a strength below the top, which also leaves the gym room to raise it.

THE LOOK (1.54.0; brickeymichael and vitherenegade on Discord, 7 Dec, PS5, 1.53.1: after a weight edit or a repair
  "it resets everything to low no matter if you pick 1-4", and the double chin and chubby face a heavy character had
  are gone after using the tool)
  1.53.0 wrote the body value and the levels the way the game holds them, but left PlayerCharacter's attribute slots 29
  (muscle) and 14 (BodyWeight, the executable's name) to the game. In every game-written save of the 112 distinct
  decrypted saves (224 character records) both follow the body value: slot 29 = MUSCLE_LOOK[body value // 4] and
  slot 14 = WEIGHT_LOOK[body value % 4]; the only saves where they don't are edits (slot 14 at 99 from the Skills edit
  or another editor, Jason's body value 16). The stuck save holds both at 40 beside the body value 0 while the levels
  read 4 and 3, so they come from the body value, not from the levels. The game does rewrite them: a save edited to
  slot 14 = 99 (Skills) came back in the next Autosave with 40 for both characters and nothing else moved (the other
  skill slots kept 99). When it does that isn't in any save: if it is only at a later point and the body is drawn from
  the slots until then, a body value written alone keeps the old look, the stuck body's 40 and 40, low fat and low
  muscle whatever weight was picked, which is what both players saw.
  So every strength or weight write, and the repair, now sets slots 29 and 14 to the values a game-written save holds
  for the written strength and weight, the same values the game works out itself (nothing changes for a save the game
  already put right). read() reports 'look' among a body's problems where they differ, and the repair is offered then.
  A save without PlayerCharacter, or a character whose slots 14 and 29 aren't whole numbers there, is written as in
  1.53.0.
  Skills (player.py) no longer raise slot 14. The game still moves the weight with food and exercise ("Times weight
  gained" and "lost" in the stats: one of vitherenegade's Lucias gained 13 times and lost 9), so a picked weight is a
  starting point, not a lock.
  RISK: experimental, not tested on a PS5. What would settle it: the edited save and the next game save after loading
  it (slots and body value), and a photo of the body and the stats page right after loading and again after an in-game
  day.

TOP OF THE SCALE (1.57.0; blackcat0173 on Discord, 10 Dec: after Save Garage edits, "even working out regularly keeps
  them at low muscle and a lean body", both characters, Lucia given her fifth strength level before Making Gainz)
  Up to 1.56 a strength at the top (Lucia 4, Jason 3) was written beside any weight: "Max all" kept the weight, a weight
  choice was taken at any strength, and the repair kept the record's weight at the top, so Save Garage wrote the body
  values 17 to 19 for Lucia and 13 to 15 for Jason. No game-written save holds one (THE BODY's RISK note; 93 distinct
  decrypted saves checked again for this report, 186 records): every record at the top strength has the weight 0
  (Lucia 16, Jason 12), and the story does the same when it gives Lucia her last level in Making Gainz (strength 0 to 4
  counted as one level-up, the weight 1 to 0 counted as a level-down, the body value 1 to 16, slot 29 100, the calorie
  balance -50). A body value past the scale is drawn low by the game: Jason's 16 (Save Garage's old strength 4) came
  back from the game with slot 29 at 40, low muscle, in the game's own later saves of it. With the strength at the top
  and the weight already above 0, neither level can rise, so the game has no step left to move such a body.
  So the weight written with the top strength is 0, the shape of every game-written record there, in every write: a
  strength set to the top, "Max all", a weight choice (clamped, logged as written; the page offers no higher weight
  there), and the repair at the top. read() reports 'top_weight' among a body's problems where the record's strength
  is at (or past) the top with a weight above 0, or the body value is past 4 x the top, and the repair's pick is then
  one level below the top: the weight is kept and the gym can raise strength again (picking the top writes weight 0).
  The weight counters only grow, as the game's do: a lower weight (or cardio or focus level) adds to numleveldowns
  where up to 1.56 numlevelups was taken down.
  Not changed, reported only: the time of day (world.py) can set the clock back by up to a day while the physique
  record's last-update time $0x119dc4e7 (equal to the clock in 174 of the 186 records, the other 12 all after a time
  of day edit) and the workout windows in $0x539625d9 stay ahead of it; the game reaches them again within that
  in-game day. Lucia's strength 4 before Making Gainz is in no game-written save (the highest there is 3), but the
  mission writes 4 itself, the same top shape as above.
  RISK: experimental, not tested on a PS5. What would settle it: the locked save as sent back, then Repair body at the
  suggested level, one gym level-up and one "Weight gained" in the game, and the next save after each.

REPAIR (repair(), and the World tab's fix): a save that holds Jason's strength above 3 in either copy, or a body value
  past level 3, gets the consistent level 3 state, the one a game save holds at that level (BODY STUCK above), and
  every body whose copies disagree is written as above at the record's strength and weight (one level below the top
  for a body past the scale, TOP OF THE SCALE). That is the same write as choosing those levels, so running it again
  changes nothing.

REFUSED (FeatureError, nothing written): levels_layout (a record, level or stat isn't where or what this module
  expects), out_of_range (also Jason's strength above 3), weight_withdrawn (a weight choice while WEIGHT_OFFERED is
  off), bad_request, verify_failed.

RISK: experimental. Not tested on a PS5 yet.
"""
import json
import re

import featurelib as fl
import growth

FEATURE = 'levels'
SEC = 0x46f14889                                     # ScriptCharacterPhysique
PATH = ('$0x24d043f2', fl.key(SEC), '$0x45a134ec')   # ScriptSaveBlock / the section / the per-character records
RECORD = {'lucia': '$0x149f1b42', 'jason': '$0x6e3c5198'}
OWNER = {'lucia': 'charlucia', 'jason': 'charjason'}
NAME = {'lucia': 'Lucia', 'jason': 'Jason'}
ATTRS = ('muscle', 'cardio', 'focus')
LEVEL = {'muscle': '$0x2c4379f2', 'cardio': '$0x381bd0ae', 'focus': '$0xd3de8c6b'}
POINTS = {'muscle': '$0x6d5fdcac', 'cardio': '$0xbbacaf36', 'focus': '$0x168792d9'}
PROGRESS = '$0x98a91935'                             # the body value: 4 x strength + weight (THE BODY above)
LEVEL_MAX = {'muscle': 4, 'cardio': 3, 'focus': 3}   # counted from 0: five strength levels, four of cardio and focus
# what Save Garage writes, per character: Jason's strength stops at 3 (JASON'S STRENGTH STOPS AT 3 above)
CHAR_MAX = {'lucia': dict(LEVEL_MAX), 'jason': dict(LEVEL_MAX, muscle=3)}
LABEL = {'muscle': 'Strength', 'cardio': 'Cardio', 'focus': 'Focus'}
KEEP_COUNTS = ('cardio', 'focus', 'weight')          # currentlevel = numlevelups - numleveldowns
WEIGHT_LEVEL, WEIGHT_POINTS = '$0x1f03ac22', '$0x08afad69'   # the weight level and its points (WEIGHT above)
WEIGHT_MAX = 3                                       # the highest weight level a game-written save holds (THE BODY)
WEIGHT_AT_TOP = 0                                    # the weight with the top strength level (TOP OF THE SCALE)
WEIGHT_OFFERED = True                                # 1.53.0: written with the body (BODY STUCK); False refuses it
# the sessions done toward the next level (0 to 2), set back to 0 by the game at a level-up (THE BODY)
METER = {'muscle': '$0x9e5680ec', 'cardio': '$0x62d12a89'}
# THE LOOK (1.54.0): PlayerCharacter's attribute slots the game works out from the body value, written with it
SLOT_MUSCLE, SLOT_WEIGHT = 29, 14                    # slot 14 is BodyWeight by the game's own name
MUSCLE_LOOK = {'lucia': (40, 60, 80, 90, 100), 'jason': (40, 60, 80, 100)}   # by strength (body value // 4)
WEIGHT_LOOK = (40, 60, 80, 100)                      # by weight (body value % 4)
_INT = re.compile(rb'-?(?:0|[1-9][0-9]*)')


def _token(t, who, k):
    try:
        s, e = fl.walk(t, *PATH, RECORD[who], k)
    except (fl.FeatureError, IndexError):
        raise fl.FeatureError('levels_layout')
    if not _INT.fullmatch(t[s:e]):
        raise fl.FeatureError('levels_layout')
    return (s, e), int(t[s:e])


def _physique(t):
    """{character: {attribute: {'level': (span, value), 'points': (span, value)}}}, strength also with 'progress', or
    levels_layout."""
    out = {who: {a: {'level': _token(t, who, LEVEL[a]), 'points': _token(t, who, POINTS[a])} for a in ATTRS}
           for who in RECORD}
    for who in RECORD:
        out[who]['muscle']['progress'] = _token(t, who, PROGRESS)
        for a, k in METER.items():                    # optional: a record without it keeps the rest
            try:
                out[who][a]['meter'] = _token(t, who, k)
            except fl.FeatureError:
                out[who][a]['meter'] = None
        try:                                          # the weight (WEIGHT): optional, a save without it keeps the rest
            out[who]['weight'] = {'level': _token(t, who, WEIGHT_LEVEL), 'points': _token(t, who, WEIGHT_POINTS)}
        except fl.FeatureError:
            out[who]['weight'] = None
    return out


def _load(b):
    """(Save, physique tokens, Stats) or levels_layout."""
    s = fl.Save(b)
    try:
        t = s.text(SEC)
    except fl.money.SaveError:                       # no ScriptCharacterPhysique section
        raise fl.FeatureError('levels_layout')
    ph = _physique(t)
    st = fl.Stats(s.text(fl.STATS))
    if any(st.row('currentlevel', a, o) is None for a in ATTRS for o in OWNER.values()):
        raise fl.FeatureError('levels_layout')
    for who in RECORD:                               # the weight only where the record and all three stats hold it
        w = ph[who]['weight']
        if w is not None and any(not isinstance(st.value(k, 'weight', OWNER[who]), int)
                                 for k in ('currentlevel', 'numlevelups', 'numleveldowns')):
            ph[who]['weight'] = None                 # any whole number is read: past WEIGHT_MAX it is out of range (repairable)
    return s, ph, st


def _looks(s):
    """{character: {slot: (span, value)}} for the two attribute slots of THE LOOK in PlayerCharacter, for each character
    whose attributes are where and what growth.py expects; a save without the section, or a character whose attributes
    look different, is left out (its body is written as before, without them)."""
    out = {}
    try:
        t = s.text(growth.SEC)
        start, _ = fl.walk(t, *growth.PATH)
        for es, _ in fl.elements(t, start):
            name = growth._hash(t, *fl.member(t, es, growth.K_NAME))
            who = next((w for w in RECORD if fl.h(w) == name), None)
            if who is None or who in out:
                continue
            data, tokens = fl.typed_values(t, fl.member(t, es, growth.K_ATTRS)[0])
            if data is None or len(tokens) <= max(SLOT_MUSCLE, SLOT_WEIGHT):
                continue
            spans, at = [], data[0]
            for tok in tokens:
                spans.append((at, at + len(tok)))
                at += len(tok) + 1
            if all(_INT.fullmatch(tokens[i]) for i in (SLOT_MUSCLE, SLOT_WEIGHT)):
                out[who] = {i: (spans[i], int(tokens[i])) for i in (SLOT_MUSCLE, SLOT_WEIGHT)}
    except (fl.money.SaveError, fl.FeatureError, IndexError, ValueError, KeyError):
        return {}
    return out


def _look_of(who, strength, weight):
    """The attribute slots a game-written save holds for that strength and weight (THE LOOK)."""
    return {SLOT_MUSCLE: MUSCLE_LOOK[who][strength], SLOT_WEIGHT: WEIGHT_LOOK[weight]}


def _in_range(v):
    return min(max(v, 0), WEIGHT_MAX)


def _weight_with(who, strength, weight):
    """The weight written beside that strength: WEIGHT_AT_TOP at the character's top strength (TOP OF THE SCALE)."""
    return WEIGHT_AT_TOP if strength >= CHAR_MAX[who]['muscle'] else weight


def _count(st, a, o, v, label):
    """currentlevel = numlevelups - numleveldowns for a level set to v, with both counters only growing, as the game's
    do: a higher level adds to the ups, a lower one to the downs (TOP OF THE SCALE). Rows the stats don't hold stay."""
    ups, downs = st.value('numlevelups', a, o), st.value('numleveldowns', a, o)
    if not isinstance(ups, int) or not isinstance(downs, int) or ups - downs == v:
        return
    if ups - downs < v:
        st.set('numlevelups', a, v + downs, label, owner=o)
    else:
        st.set('numleveldowns', a, ups - v, label, owner=o)


def _body(ph, st, who, look=None):
    """The body of a character whose record and stats hold the weight (THE BODY, BODY STUCK), or None:
    value ($0x98a91935), level (the record's strength), weight (the record's weight brought into 0..WEIGHT_MAX, the
    weight a repair keeps), pick (the strength a repair offers: the record's, at most the character's top, and one
    below the top for a body past the scale, TOP OF THE SCALE), expected (4 x pick + the weight written with it, what a
    repair writes), look (the attribute slots of THE LOOK as {'muscle', 'weight'}, None where they can't be read),
    problems (each way the copies differ from every game-written save) and needsRepair."""
    w = ph[who]['weight']
    if w is None:
        return None
    o = OWNER[who]
    lvl, prog, raw = ph[who]['muscle']['level'][1], ph[who]['muscle']['progress'][1], w['level'][1]
    stat, ups, downs = (st.value(k, 'weight', o) for k in ('currentlevel', 'numlevelups', 'numleveldowns'))
    top = CHAR_MAX[who]['muscle']
    problems = []
    if lvl > top or (st.value('currentlevel', 'muscle', o) or 0) > top or prog // 4 > top:
        problems.append('above_top')                 # Jason's strength 4 (JASON'S STRENGTH STOPS AT 3)
    if prog != 4 * lvl + raw:
        problems.append('body_value')                # the body value doesn't hold the record's strength and weight
    if not 0 <= raw <= WEIGHT_MAX or not 0 <= stat <= WEIGHT_MAX:
        problems.append('weight_range')              # a weight no game-written save holds
    if stat != raw or ups - downs != stat:
        problems.append('weight_copies')             # the stats' weight differs from the record's
    if ph[who]['muscle']['points'][1] or w['points'][1]:
        problems.append('points')                    # 0 in every game-written save
    if (lvl >= top and raw > WEIGHT_AT_TOP) or 4 * top + WEIGHT_AT_TOP < prog < 4 * (top + 1):
        problems.append('top_weight')                # the top strength with a weight: past the scale (TOP OF THE SCALE)
    pick, weight = min(lvl, top), _in_range(raw)
    shown = None
    if look:
        shown = {'muscle': look[SLOT_MUSCLE][1], 'weight': look[SLOT_WEIGHT][1]}
        want = _look_of(who, pick, weight)
        if any(look[i][1] != v for i, v in want.items()):
            problems.append('look')                  # the fat and muscle slots differ from the levels' (THE LOOK)
    if pick == top and weight > WEIGHT_AT_TOP:
        pick = top - 1                               # the weight kept, and room for the gym (TOP OF THE SCALE)
    return {'value': prog, 'level': lvl, 'weight': weight, 'pick': pick,
            'expected': 4 * pick + _weight_with(who, pick, weight), 'look': shown, 'problems': problems,
            'needsRepair': bool(problems)}


def read(b):
    try:
        sv, ph, st = _load(b)
        looks, problem = _looks(sv), None
    except fl.FeatureError as e:
        ph, st, looks, problem = None, None, {}, str(e)
    chars = []
    for who in RECORD:
        lv = {}
        if not problem:
            for a in ATTRS:
                lv[a] = {'value': ph[who][a]['level'][1], 'stat': st.value('currentlevel', a, OWNER[who]),
                         'max': CHAR_MAX[who][a]}
            prog = ph[who]['muscle']['progress'][1]
            lv['muscle'].update(progress=prog, progressConsistent=prog // 4 == lv['muscle']['value'])
            for a in ATTRS:                               # past what Save Garage writes: the repair takes it back
                top, x = CHAR_MAX[who][a], lv[a]
                x['stuck'] = x['value'] > top or (x['stat'] or 0) > top or (a == 'muscle' and prog // 4 > top)
        weight = body = None
        if not problem and ph[who]['weight'] is not None:
            wv = ph[who]['weight']['level'][1]
            stat = st.value('currentlevel', 'weight', OWNER[who])
            out = any(not 0 <= x <= WEIGHT_MAX for x in (wv, stat, prog % 4))
            weight = {'value': _in_range(wv), 'raw': wv, 'stat': stat, 'max': WEIGHT_MAX, 'outOfRange': out,
                      'inShape': prog % 4, 'consistent': prog % 4 == wv, 'bodyShape': prog}
            body = _body(ph, st, who, looks.get(who))
        chars.append({'key': who, 'name': NAME[who], 'levels': lv, 'weight': weight, 'body': body})
    return {'feature': FEATURE, 'characters': chars, 'max': LEVEL_MAX, 'charMax': CHAR_MAX, 'weightMax': WEIGHT_MAX,
            'weightOffered': WEIGHT_OFFERED, 'problem': problem, 'repair': _repair_choice(chars), 'risk': 'experimental'}


def _repair_choice(chars):
    """The choice that takes every level past what Save Garage writes back to its top and repairs every body whose
    copies differ from a game-written save's (BODY STUCK: at the record's strength, at most the top), or None."""
    out = {}
    for ch in chars:
        body = ch.get('body')
        for a, x in ch['levels'].items():
            if x.get('stuck') and not (a == 'muscle' and body):
                out.setdefault(ch['key'], {})[a] = CHAR_MAX[ch['key']][a]
        if body and body['needsRepair']:
            out.setdefault(ch['key'], {})['body'] = body['pick']
    return out or None


def _checked(choice):
    """choice: {'lucia': {'muscle': 0-4, 'cardio': 0-3, 'focus': 0-3, 'body': 0-4}, 'jason': {'muscle': 0-3, ...}};
    any part may be left out. 'body' is the repair (BODY STUCK) at that strength; with 'muscle' too, both must be the
    same level. 'weight': 0-3, written with the body (refused as weight_withdrawn while WEIGHT_OFFERED is off; written as
    WEIGHT_AT_TOP beside the top strength, TOP OF THE SCALE)."""
    if not isinstance(choice, dict) or not choice or set(choice) - set(RECORD):
        raise fl.FeatureError('bad_request')
    out = {}
    for who, c in choice.items():
        if not isinstance(c, dict) or set(c) - set(ATTRS) - {'weight', 'body'}:
            raise fl.FeatureError('bad_request')
        for a, v in c.items():
            if isinstance(v, bool) or not isinstance(v, int):
                raise fl.FeatureError('bad_request')
            if a == 'weight' and not WEIGHT_OFFERED:
                raise fl.FeatureError('weight_withdrawn')
            top = WEIGHT_MAX if a == 'weight' else CHAR_MAX[who]['muscle' if a == 'body' else a]
            if not 0 <= v <= top:
                raise fl.FeatureError('out_of_range')
            out.setdefault(who, {})[a] = v
        if 'body' in c and 'muscle' in c and c['body'] != c['muscle']:
            raise fl.FeatureError('bad_request')
    return out


def apply(b, choice):
    """choice as _checked takes it -> (new bytes, log). Both copies of each chosen level are set; a level that already
    holds the chosen value in both is left alone, so applying the same choice again changes nothing. In a save whose
    record and stats hold the weight, strength ('muscle' or 'body') and the weight are written together, the way a
    game-written save holds them (BODY STUCK): both strength copies, the weight in the record and the stats, the body
    value 4 x strength + weight, the points 0, and the weight 0 beside the top strength (TOP OF THE SCALE). A level that
    moves also has its sessions counter set to 0, as the game does at a level-up."""
    want = _checked(choice)
    s, ph, st = _load(b)
    if any(('body' in c or 'weight' in c) and ph[who]['weight'] is None for who, c in want.items()):
        raise fl.FeatureError('levels_layout', "this save doesn't hold the weight where the game keeps it")
    t = s.text(SEC)
    looks = _looks(s)
    edits, log, look_edits = [], [], []

    def meter(who, a):                                # a level moved: its sessions toward the next level start again
        m = ph[who][a].get('meter')
        if m is not None and m[1]:
            edits.append((m[0], 0))

    for who, c in want.items():
        o = OWNER[who]
        c = dict(c)
        if 'body' in c:
            c['muscle'] = c.pop('body')
        w = ph[who]['weight']
        if w is not None and ('weight' in c or 'muscle' in c):
            # the body (BODY STUCK): every copy as a game-written save holds it
            (span, now), (pspan, points) = ph[who]['muscle']['level'], ph[who]['muscle']['points']
            (wspan, raw), (wpspan, wpoints) = w['level'], w['points']
            prog_span, prog = ph[who]['muscle']['progress']
            sv = c.get('muscle', min(now, CHAR_MAX[who]['muscle']))
            wv = _weight_with(who, sv, c.get('weight', _in_range(raw)))   # 0 with the top strength (TOP OF THE SCALE)
            label, wlabel = 'Strength level (%s)' % NAME[who], 'Weight level (%s)' % NAME[who]
            stat_now, wstat = st.value('currentlevel', 'muscle', o), st.value('currentlevel', 'weight', o)
            ups, downs = st.value('numlevelups', 'weight', o), st.value('numleveldowns', 'weight', o)
            if now != sv:
                edits.append((span, sv))
                meter(who, 'muscle')
            if points:
                edits.append((pspan, 0))
            if raw != wv:
                edits.append((wspan, wv))
            if wpoints:
                edits.append((wpspan, 0))
            if prog != 4 * sv + wv:
                edits.append((prog_span, 4 * sv + wv))
            st.set('currentlevel', 'muscle', sv, label, owner=o)
            st.set('currentlevel', 'weight', wv, wlabel, owner=o)
            _count(st, 'weight', o, wv, wlabel)
            # THE LOOK: the muscle and fat slots the game works out from the body value, as it holds them
            moved = set()
            for i, v in _look_of(who, sv, wv).items() if who in looks else ():
                if looks[who][i][1] != v:
                    look_edits.append((looks[who][i][0], v))
                    moved.add(i)
            # each entry when its copies or its part of the body value move
            if now != sv or stat_now != sv or prog // 4 != sv or points or SLOT_MUSCLE in moved:
                log.append({'what': 'world', 'label': label, 'from': now + 1, 'to': sv + 1})
            if raw != wv or wstat != wv or ups - downs != wv or wpoints or prog % 4 != wv or SLOT_WEIGHT in moved:
                log.append({'what': 'world', 'label': wlabel, 'from': raw + 1, 'to': wv + 1})
            c.pop('muscle', None)
            c.pop('weight', None)
        for a, v in c.items():                        # cardio, focus, and strength in a save without the weight
            (span, now), (pspan, points) = ph[who][a]['level'], ph[who][a]['points']
            label = '%s level (%s)' % (LABEL[a], NAME[who])
            stat_now = st.value('currentlevel', a, o)
            if now != v:
                edits.append((span, v))
                meter(who, a)
                if points:
                    edits.append((pspan, 0))
            moved = False
            if a == 'muscle':                         # no weight in this save: 4 x the level, as before
                prog_span, prog = ph[who][a]['progress']
                if prog // 4 != v or prog % 4 > WEIGHT_MAX:
                    edits.append((prog_span, 4 * v))
                    moved = True
            st.set('currentlevel', a, v, label, owner=o)
            if a in KEEP_COUNTS:
                _count(st, a, o, v, label)
            if now != v or stat_now != v or moved:
                log.append({'what': 'world', 'label': label, 'from': now + 1, 'to': v + 1})
    if not log:
        return b, []
    for (vs, ve), v in sorted(edits, reverse=True):      # from the end, so the earlier spans stay valid
        t = fl.splice(t, vs, ve, b'%d' % v)
    json.loads(t)
    s.set_text(SEC, t)
    if look_edits:
        at = s.text(growth.SEC)
        for (vs, ve), v in sorted(look_edits, reverse=True):
            at = fl.splice(at, vs, ve, b'%d' % v)
        json.loads(at)
        s.set_text(growth.SEC, at)
    txt, _ = st.apply()
    s.set_text(fl.STATS, txt)
    out = s.build()
    after = read(out)                                     # read back: both copies hold the chosen levels, the body agrees
    if after['problem']:
        raise fl.FeatureError('verify_failed')
    for ch in after['characters']:
        c = dict(want.get(ch['key'], {}))
        if 'body' in c:
            c['muscle'] = c.pop('body')
        for a, v in c.items():
            if a == 'weight':                         # 0 where the strength written is the top (TOP OF THE SCALE)
                v = _weight_with(ch['key'], ch['levels']['muscle']['value'], v)
                if not ch['weight'] or ch['weight']['raw'] != v or ch['weight']['stat'] != v:
                    raise fl.FeatureError('verify_failed')
                continue
            if ch['levels'][a]['value'] != v or ch['levels'][a]['stat'] != v:
                raise fl.FeatureError('verify_failed')
            if a == 'muscle' and not ch['levels'][a]['progressConsistent']:
                raise fl.FeatureError('verify_failed')
        if ('muscle' in c or 'weight' in c) and ch['body'] is not None:
            body = ch['body']
            if body['needsRepair'] or body['value'] != 4 * ch['levels']['muscle']['value'] + ch['weight']['raw']:
                raise fl.FeatureError('verify_failed')
    return out, log


def repair(b):
    """-> (new bytes, log): read(b)['repair'] applied. A level past what Save Garage writes (Jason's strength above 3,
    in either copy or in the body value) goes back to the top it writes, and a body whose copies differ from a
    game-written save's is written as one (BODY STUCK) at the record's strength. A save with nothing to repair comes
    back as it was, with an empty log, so a second run changes nothing."""
    choice = read(b)
    if choice['problem']:
        raise fl.FeatureError(choice['problem'])
    return apply(b, choice['repair']) if choice['repair'] else (b, [])
