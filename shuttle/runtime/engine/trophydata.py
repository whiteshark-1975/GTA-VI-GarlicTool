# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""GTA VI story-mode trophy list, and the save progress each one depends on (Save Garage data module).

WHAT THIS IS FOR
  The Trophies tab lets a player set the in-save progress VALUES that count toward a trophy to their done state,
  because Save Garage already edits those (Completion checklist lines, the stunt counters, the map reveal). It does
  NOT unlock the PSN trophy and never touches trophy or PSN system data: it only sets the save so the game awards the
  trophy the next time it checks, exactly like the Completion feature. A trophy that can't be set that way is listed
  with a short reason instead.

WHERE THE LIST COMES FROM
  Public trophy guides (PSNProfiles-style lists, PowerPyx, GTABase, ofzenandcomputing, keengamer), cross-referenced;
  working notes in research_scratch/trophies/notes.md. 55 trophies at launch, no GTA Online / online trophies. Names
  and requirements are the game's own wording (shown untranslated, like mission and stat names elsewhere).

HOW A TROPHY MAPS TO EDITABLE DATA (no new save writes; only existing primitives)
  back is how the trophy's progress is read and set:
    ('line', key, need, unit)  one Completion checklist line (checklist.LINES / the Completion tab's line pick); the
                               game's own total for that line is >= the trophy's threshold, so completing the line
                               satisfies it. need is the trophy's own threshold for the progress readout (None = the
                               whole line). Applied in the UI with the same setLine() the Completion tab uses.
    ('stunts', need)           mark every stunt group done (savedit.stunt_edits), as the Completion tab's stunts do.
    ('levels', attr, level)    both characters' strength level to the top (levels.py, the World tab's levels). Unused
                               since 1.49.0: Personal Best is 'gym' now, because levels.py stops Jason's strength at 3
                               (a written top level gets stuck in the game), so his last level comes from the gym.
    ('fog',)                   reveal the whole map and mark every named region visited (fog.py; the World tab's
                               "Reveal the map"). The World tab can also leave one region for the game to uncover.
    None                       not settable here; reason holds why (the UI shows the text for the reason kind).
  PROFILE AWARDS (the whole list at once, challenges.apply_awards)
    The challenges section holds 54 profile-wide awards that follow the console profile (a new playthrough starts with
    the old one's): 54 is the 55 trophies without the Platinum, and all three 100% reference saves hold all 54 complete
    (a fresh story save holds 2). Their ids are unnamed, so which award is which trophy is not known: they are set
    together, never one per trophy, and read() reports how many are done in 'awards'. Same save-side-only rule: nothing
    here touches the console's trophy system.
  Every line key below is a real checklist line that a feature module can complete; tests check that, and that the
  UI can apply each one. Nothing here writes trophy/PSN data, money-spend counters, or story-mission progress.
"""
from collections import namedtuple

PLATINUM, GOLD, SILVER, BRONZE = 'platinum', 'gold', 'silver', 'bronze'

# A trophy. back: see the module docstring. reason: the kind of "can't set it here" (REASONS), or None when settable.
Trophy = namedtuple('Trophy', 'id name grade hidden req back reason')

# Reasons a trophy can't be set from the save. The text for each lives in the UI (translated); keep these kinds and
# the UI's TROPHY_REASON map in step (a test checks it).
REASONS = (
    'story',     # a story / character / stranger mission: progress is spread across many values, play it
    'platinum',  # the Platinum: the console grants it once every other trophy is earned
    'hundred',   # a true 100%: needs the whole checklist, including lines that can't be set
    'oneoff',    # a one-off moment or a particular way of playing; the save keeps no value to set
    'money',     # spend or buy it in the game (the Money tab helps)
    'waink',     # the save doesn't record which WAiNK spots are scanned
    'gangs',     # a gang clear is written in several places and hands out rewards
    'mirror',    # the Criminal Profile looks like the trophy mirror, never edited
    'gym',       # the last strength level comes from the gym: Save Garage stops Jason's strength one below the top
    'cards',     # a set counts when a pickup completes it (numcollected.sportcardsetscompleted); cards marked found
                 # don't (GitHub #121, PS5: every card marked found, the trophy stayed at 0 of 3)
)


def _s(id, name, grade, req, back, hidden=False):
    """A settable trophy (back is not None)."""
    return Trophy(id, name, grade, hidden, req, back, None)


def _n(id, name, grade, req, reason, hidden=False):
    """A trophy that can't be set here; reason is one of REASONS."""
    return Trophy(id, name, grade, hidden, req, None, reason)


# The 55 launch trophies, in the game's list order. Settable ones (12) map to an existing edit; the rest give a reason.
TROPHIES = (
    _n('vice_got_a_price', 'Vice Got a Price!', PLATINUM, 'Earn every other trophy in the game.', 'platinum'),
    _n('just_like_paradise', 'Just Like Paradise', BRONZE, 'Finish the opening mission, Gone Fishing.', 'story', hidden=True),
    _n('paradise_lost', 'Paradise Lost', BRONZE, 'Finish Chapter 1 of the story.', 'story', hidden=True),
    _n('tits_ass_drug_money', 'T**s Ass Drug Money', BRONZE, 'Finish Chapter 2 of the story.', 'story', hidden=True),
    _n('vice_city_baby', 'Vice City, Baby!', BRONZE, 'Finish Chapter 3 of the story.', 'story', hidden=True),
    _n('top_of_the_world_ma', 'Top Of The World, Ma', BRONZE, 'Finish Chapter 4 of the story.', 'story', hidden=True),
    _n('you_gotta_know', 'You Gotta Know When to Get Off', GOLD, 'Finish the final story mission.', 'story', hidden=True),
    _n('trust', 'Trust', BRONZE, 'Finish the mission Breakfast Run.', 'story', hidden=True),
    _n('break_the_bank', 'Break the Bank', BRONZE, 'Finish The Cartel Heist.', 'story', hidden=True),
    _n('family_matters', 'Family Matters', BRONZE, "Finish the mission Child's Play.", 'story', hidden=True),
    _n('dwnfall', 'DWNFALL', BRONZE, 'Finish the mission Headliners.', 'story', hidden=True),
    _n('hi_jacked', 'Hi-Jacked', BRONZE, 'Finish the mission VCIA Takedown.', 'story', hidden=True),
    _n('snow_storm', 'Snow Storm', BRONZE, 'Finish the mission Operation Savage Glory.', 'story', hidden=True),
    _n('a_long_road', 'A Long Road', GOLD, 'Reach 100% completion.', 'hundred'),
    _s('cunning_stunts', 'Cunning Stunts', SILVER, 'Complete 250 unique stunts across Leonida.', ('stunts', 250)),
    _n('master_of_none', 'Master of None', BRONZE, 'Play one round of every activity type on the map.', 'oneoff'),
    _s('the_shootist', 'The Shootist', SILVER, 'Earn a gold medal at every shooting-range challenge.', ('line', 'shootingranges', None, 'count')),
    _s('top_fun', 'Top Fun', BRONZE, 'Win a drone race at each Top Fun venue.', ('line', 'drones', None, 'count')),
    _s('earn_cash_not_kudos', 'Earn Cash, Not Kudos', BRONZE, 'Win 20 different races.', ('line', 'races', 20, 'count')),
    _n('baited_my_tackle', 'Baited My Tackle', BRONZE, 'Beat Cal in his fishing challenge.', 'oneoff', hidden=True),
    _s('stick_fiddler', 'Stick Fiddler', BRONZE, 'Finish any one arcade game.', ('line', 'videogames', 1, 'count')),
    _n('road_to_rehabilitation', 'Road to Rehabilitation', BRONZE, "Finish Andy's last mission.", 'story', hidden=True),
    _n('this_was_no_boat_accident', 'This Was No Boat Accident', BRONZE, "Finish Kenton's last mission.", 'story', hidden=True),
    _n('the_lone_rider', 'The Lone Rider', BRONZE, "Finish Billy's last mission.", 'story', hidden=True),
    _n('strangers_and_freaks', 'Strangers & Freaks', SILVER, 'Finish eight stranger mission strands.', 'story'),
    _n('supply_and_demand', 'Supply & Demand', BRONZE, "Finish Randy's last mission.", 'story', hidden=True),
    _n('spin_on_this', 'Spin On This!', BRONZE, "Finish Tyrone's last mission.", 'story', hidden=True),
    _s('positive_mental_attitude', 'Positive Mental Attitude', BRONZE, 'Meditate at every meditation spot.', ('line', 'meditation', None, 'count')),
    _s('fair_game', 'Fair Game', BRONZE, 'Hunt a unique animal for Bret.', ('line', 'bret', 1, 'count')),
    # not 'line cardsets' since 1.50.0 (GitHub #121, BrokenGPU on a PS5): with all 480 cards marked found the
    # Collections menu showed them, the cards still lay on the map, a set completed by picking up a duplicate kept the
    # trophy at 0 of 3, and no card or card set was in the inventory to pawn. 1.56.0: numcollected.3207163f is
    # sportcardsetscompleted, 3 in VIC for its three sets completed in play and 0 after a pickup on a swept save, so the
    # game counts a set only when a pickup completes it; collectibles2 CARDS BACK (experimental) reopens one player per
    # set on a swept save for that pickup. Not set here: the counter alone has no cards behind it.
    _n('dont_touch_my_deck', "Don't Touch My Deck", SILVER, 'Collect and complete three full card sets.', 'cards'),
    _n('you_wainker', 'You WAiNKer!', SILVER, 'Use the WAiNK app at 100 different spots.', 'waink'),
    _s('one_last_thing', 'One Last Thing', BRONZE, "Complete 50 of the map's challenges.", ('line', 'challenges', 50, 'count')),
    _n('hot_together', 'Hot Together', BRONZE, 'Reach 4 stars with your partner, then lose the cops together.', 'oneoff'),
    _n('retail_therapy', 'Retail Therapy', BRONZE, 'Chain three shop robberies without the wanted level dropping.', 'oneoff'),
    _s('whip_it_good', 'Whip It Good', BRONZE, 'Get in or scan 100 different vehicles.', ('line', 'vehicles', 100, 'count')),
    _n('gunslinger', 'Gunslinger', BRONZE, 'Line up five kills inside one Combat Focus.', 'oneoff'),
    _n('catch_me_if_you_can', 'Catch Me If You Can', BRONZE, 'Steal a departing passenger jet at the airport.', 'oneoff', hidden=True),
    _n('challenging_tank', 'Challenging Tank', BRONZE, 'Steal a Rhino tank and use it in combat.', 'oneoff', hidden=True),
    _n('sneakthief', 'Sneakthief', BRONZE, 'Clear a jewelry store with no alarms or witnesses.', 'oneoff'),
    _s('maximum_withdrawal', 'Maximum Withdrawal', SILVER, 'Crack five bank vaults and get away each time.', ('line', 'vaults', 5, 'count')),
    _n('a_classic_blitz_play', 'A Classic Blitz Play', BRONZE, 'Hit an armored truck and lose the pursuit.', 'oneoff'),
    _s('the_goodtime_state', 'The Goodtime State', BRONZE, 'Reveal every region of the map.', ('fog',)),
    _n('pest_control', 'Pest Control', BRONZE, 'Hit one illegal operation for every gang.', 'gangs'),
    _n('in_the_beginning', 'In The Beginning…', BRONZE, 'Order a cocktail overlooking Ocean Beach.', 'oneoff', hidden=True),
    _n('capital_offense', 'Capital Offense', BRONZE, 'Drive a car through a showroom window.', 'oneoff', hidden=True),
    _n('lets_go_bowling', "Let's Go Bowling", BRONZE, 'Rob the Kolt & Associates bowling alley and escape.', 'oneoff', hidden=True),
    _n('personal_best', 'Personal Best', BRONZE, 'Max out Strength for both Jason and Lucia.', 'gym', hidden=True),
    _n('actions_speak_louder', 'Actions Speak Louder', BRONZE, 'Reach 500 actions that change your Criminal Profile.', 'mirror', hidden=True),
    _n('bad_luck_i_guess', 'Bad Luck, I Guess', BRONZE, 'Succeed at something on a second attempt.', 'oneoff', hidden=True),
    _n('the_truth_is_out_there', 'The Truth Is Out There', BRONZE, 'Find a strange event in Leonida.', 'oneoff', hidden=True),
    _n('ten_pin', 'Ten Pin', BRONZE, 'Take out a target with a melee drive-by.', 'oneoff', hidden=True),
    _s('dime_on_the_dollar', 'Dime on the Dollar', BRONZE, 'Launder $250,000 in Marked Bills through your contacts.', ('line', 'markedbills', 250000, 'dollars')),
    _n('treat_yo_self', 'Treat Yo Self', BRONZE, 'Spend $100,000 across the shops in the game.', 'money'),
    _n('little_boxes', 'Little Boxes', BRONZE, 'Buy every garage property on the map.', 'money'),
    _n('on_the_spot', 'On the Spot', BRONZE, 'Register ten vehicles through Scooter Bros.', 'oneoff'),
)

GRADE_ORDER = {PLATINUM: 0, GOLD: 1, SILVER: 2, BRONZE: 3}


def _plan(back):
    """What the UI applies for a settable trophy, in the vocabulary its draft already speaks (setLine / setStunts /
    the map reveal). None for a trophy that can't be set."""
    if not back:
        return None
    if back[0] == 'line':
        return {'lines': [back[1]], 'stunts': False, 'fog': False, 'levels': None}
    if back[0] == 'stunts':
        return {'lines': [], 'stunts': True, 'fog': False, 'levels': None}
    if back[0] == 'fog':
        return {'lines': [], 'stunts': False, 'fog': True, 'levels': None}
    if back[0] == 'levels':
        return {'lines': [], 'stunts': False, 'fog': False, 'levels': {w: {back[1]: back[2]} for w in ('lucia', 'jason')}}
    raise ValueError('unknown backing %r' % (back,))


def plan_for(trophy):
    return _plan(trophy.back)


def settable_line_keys():
    """Every checklist line key a settable trophy relies on (for tests and sanity checks)."""
    return sorted({t.back[1] for t in TROPHIES if t.back and t.back[0] == 'line'})


# ---------------------------------------------------------------- reading a save's current state
def _line_state(ln, need):
    """(state, detail) for a line-backed trophy from a checklist line dict, or ('unknown', None) if the line is missing.
    need is the trophy's own threshold (None = the whole line). state: done / partial / none."""
    if not ln:
        return 'unknown', None
    value, of, pct = ln.get('value'), ln.get('of'), ln.get('percent')
    full = of if need is None else need
    if need is not None and isinstance(value, (int, float)):
        done = value >= need
    else:                                           # "whole line": the game's total reached (percent or counter)
        done = bool(ln.get('done')) or (pct is not None and pct >= 100.0) or (
            isinstance(value, (int, float)) and of and value >= of)
    started = (isinstance(value, (int, float)) and value > 0) or (pct is not None and pct > 0)
    state = 'done' if done else ('partial' if started else 'none')
    return state, {'value': value if isinstance(value, (int, float)) else None, 'of': full}


def read(b):
    """Every trophy with its current state in this save. Read only: nothing is written. The state of settable trophies
    comes from the Completion checklist, the stunt counter and the map (each read on its own, so one that can't be read
    yet just leaves that trophy's state 'unknown'). A dict ready to serialise for /api/trophies."""
    import money
    lines, stunts, fog_state, overall, lv, awards = {}, None, None, None, None, None
    try:
        import checklist
        ck = checklist.read(b, items=False)
        lines = {l['key']: l for l in ck['lines']}
        overall = ck.get('overall')
    except Exception:
        pass
    try:
        import savedit
        stunts = savedit.stunts(savedit.section(b, money.SEC_STAT))
    except Exception:
        stunts = None
    try:
        import fog
        fog_state = fog.read(b)
    except Exception:
        fog_state = None

    try:
        import levels
        lv = levels.read(b)
        if lv.get('problem'):
            lv = None
    except Exception:
        lv = None
    try:
        import challenges
        awards = challenges.read_awards(b)
    except Exception:
        awards = None

    out = []
    for t in TROPHIES:
        row = {'id': t.id, 'name': t.name, 'grade': t.grade, 'hidden': t.hidden, 'req': t.req,
               'settable': t.back is not None, 'plan': _plan(t.back), 'reason': t.reason,
               'state': None, 'detail': None, 'tested': t.back is not None and t.back[0] != 'levels'}
        if t.back and t.back[0] == 'line':
            _, key, need, unit = t.back
            row['state'], row['detail'] = _line_state(lines.get(key), need)
            if row['detail']:
                row['detail']['unit'] = unit
        elif t.back and t.back[0] == 'stunts':
            need = t.back[1]
            if stunts is None or stunts.get('uniqueTotal') is None:
                row['state'] = 'unknown'
            else:
                u = stunts['uniqueTotal']
                row['state'] = 'done' if u >= need else ('partial' if u > 0 else 'none')
                row['detail'] = {'value': u, 'of': need, 'unit': 'count'}
        elif t.back and t.back[0] == 'levels':
            _, attr, top = t.back
            vals = [c['levels'][attr]['value'] for c in lv['characters']] if lv else []
            if len(vals) != 2:
                row['state'] = 'unknown'
            else:
                got = sum(min(v, top) for v in vals)
                row['state'] = 'done' if min(vals) >= top else ('partial' if got > 0 else 'none')
                row['detail'] = {'value': got, 'of': 2 * top, 'unit': 'count'}
        elif t.back and t.back[0] == 'fog':
            if not fog_state:
                row['state'] = 'unknown'
            else:
                regions, total = fog_state.get('regions'), fog_state.get('mapTotal')
                # a whole map, as the game writes it, also has every named region marked visited (fog.py)
                whole = regions is not None and total and regions >= total and not fog_state.get('visitedMissing')
                row['state'] = 'done' if whole else ('partial' if regions else 'none')
                row['detail'] = {'value': regions, 'of': total, 'unit': 'count'}
        elif t.id == 'a_long_road' and overall is not None:        # not settable, but show the figure the game reads
            now = overall.get('stored') if overall.get('stored') is not None else overall.get('computed')
            if now is not None:
                row['state'] = 'done' if now >= 100.0 else ('partial' if now > 0 else 'none')
                row['detail'] = {'value': now, 'of': 100, 'unit': 'percent'}
        out.append(row)

    settable = [r for r in out if r['settable']]
    summary = {'total': len(out), 'settable': len(settable),
               'settableDone': sum(1 for r in settable if r['state'] == 'done'),
               'byGrade': {g: sum(1 for t in TROPHIES if t.grade == g) for g in (PLATINUM, GOLD, SILVER, BRONZE)}}
    return {'trophies': out, 'summary': summary, 'overall': overall, 'awards': awards}
