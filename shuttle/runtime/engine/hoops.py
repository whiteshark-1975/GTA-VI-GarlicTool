# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Basketball hoops found and scored (Save Garage feature module). Checklist line 'BASKETBALL HOOPS x / 90'.

WHAT IT CHANGES
  Stats section 0635cbd9 (owner story000):
    * hoopfound.basketballhoopN / hoopscored.basketballhoopN (BoolData, N = 0..99) -> true for the chosen hoops;
    * hoopfound / hoopscored.basketballhoopalllocations (UInt32) += hoops newly marked; the checklist line reads the
      scored one;
    * hoopfound / hoopscored.basketballhoops<county>county (UInt32, five counties) += hoops newly marked in that county
      ('Vice-Dale Hoops x / y' and so on on the SPORTS page);
    * totalprogressmade.basketballhoopalllocations = float32(min(scored, 90) / 90) * 100;
    * totalprogressmade (no qualifier), the overall 100% figure, through checklist.refresh_overall.
  Section e4fcc5fa, table UniqueCollectibles (keys / timestampsSec / stateFlags): each newly scored hoop whose entry is
  still (0, 0) becomes (1, 5), the value the game wrote for the one hoop it scored.
  Challenges section 3000010d: incomplete trackers whose score is a counter equal to the old value follow it (none
  in the saves; the SPORTS challenge 9f75f7b8 holds per-county 'true' conditions, which are left for the game).
  The basketball page's scoring stats (choice['shots'] = 'floor', the default; 1.49.0, hotcrispy):
    * timesscored.basketball ('Shots') and timesscored.basketballshot ('Jump shots') are raised by the same amount to
      the number of hoops scored, when they are below it; timesscored.basketballlayup ('Layups') stays as it is;
    * streakbest.basketballscore ('Streak') becomes 1 when it is 0 and a hoop is scored.
    A scored hoop is a made basket: in every game-written save Shots = Jump shots + Layups, Shots >= the hoops scored
    and Streak <= Shots (A4 -> A5: the first hoop came with 3 jump shots and a streak of 3). An edit that only marks
    hoops leaves 100 hoops with, say, 8 shots, which no game save shows. Raising to that floor makes the page agree
    with itself and nothing more: the real shot count, the layups and the best streak are the player's and stay.
  The Eris challenge (choice['eris'] = True, the default): with all 100 hoops scored, the bool
  challengescompleted.basketball ('Eris challenge complete' on the basketball page) false -> true. No game-written save
  on hand has every hoop scored, so what the game requires for it was inferred: it is the one basketball challenge
  flag, and the hoops are the page's only goal. Tested on a PS5 (owner, 4 Dec 2026, Apply again on the End of the Road
  save): the basketball page read 100/100, Jump shots 100, Shots 100, and the Eris challenge ticked. Its log entry was
  flagged experimental ('hoops_experimental') until then; it is an ordinary stat entry now.
  All of this also runs when no hoop is new, so Apply again on a save whose hoops an older version scored writes it.
  Discovery section 940e954d (choice['map'] = 'complete', the default; pull request #96, Flailes): each county whose
  hoops are all scored gets its map category basketball_<county>county completed the way the game ends a category
  (discovery.py, 'move': record removed, Name in Discovered). This also runs when no hoop is new, so a save whose
  hoops were all scored by an earlier edit gets its map categories completed too. Vice-Dale and Mariana always;
  Kelly, Leonard and Lummox only once the game has made their record in the save (discovery.UNCONFIRMED: no save
  has shown their names yet).

EVIDENCE FROM THE SAVES
  * A4 -> A5 (playthrough A): hoopfound 42 and 59 -> true, hoopscored 59 -> true; hoopfound.alllocations 0 -> 2 and
    hoopscored.alllocations 0 -> 1; hoopfound.vicedale 0 -> 2, hoopscored.vicedale 0 -> 1 (the other counties stay 0);
    totalprogressmade.basketballhoopalllocations 0 -> 1.111111 (= 1/90 in float32); the stats screen showed
    'BASKETBALL HOOPS 1 / 90'. In e4fcc5fa the key joaat('basketballhoop59') went from (0, 0) to (1, 5); the found-only
    hoop 42 kept (0, 0). All later game saves keep exactly this state.
  * The game text names the counters ('~b~Vice-Dale Hoops~b~ ~1~ / ~2~', Mariana, Lummox, Kelly, Leonard), the trophy
    'Score a basketball shot at all 100 hoops in Leonida', and the checklist asks for 90. The totals (~2~) are filled
    in at run time and are not in the save or the text.
  * Map markers (a player's saves, PS5, 3 Dec 2026): the map doesn't follow the stats or the table: with all 100
    hoops at hoopscored true and (1, 5), every marker stayed. What it likely follows are the Discovery categories
    basketball_<county>county (discovery.py): a test shot at a Vice-Dale hoop created basketball_vicedalecounty with
    1 of 49 bits; Mariana's category has 1 of 18 bits for an earlier real shot (also in another player's game-written
    save). After all five categories were completed ('move'), the save was loaded and saved on the PS5 twice and every
    name stayed in Discovered; whether the markers then went was not checked yet. Vice-Dale and Mariana are seen in
    game-written records; Kelly, Leonard and Lummox follow the name pattern and the county totals.
  * Owner's saves (checked on merge): each game-written save with one hoop scored has one bit set in Vice-Dale's or
    Mariana's category; a save an earlier Save Garage marked has all 100 scored and Vice-Dale still at 1 / 49.

COUNTY OF EACH HOOP (not in the save; public guides, 25 Nov 2026, searched with game terms only)
  * Per-hoop mapping: three hoop maps number the hoops 0..99 (the game's own basketballhoopN numbering: 0-based, and
    scattered across counties, unlike the guides' page order) and agree on every hoop they list: retrobroker.com
    (all 100), mapmaster.io (90 numbered, 9 named) and tracker.gg (search excerpt: Lummox 2, 24, 39, 65, 97). It is a
    partition of 0..99 into Vice-Dale 49, Mariana 18, Kelly 14, Leonard 14, Lummox 5.
  * Totals: PowerPyx lists the 100 hoops in its own page order under 'Mariana County (18)', 'Vice-Dale County (49)',
    'Leonard County (14)', 'Kelly County (14)', 'Lummox County (5)': the same five totals, counted independently.
  * Check against the save: the two hoops the game recorded (42, 59) are both Vice-Dale in the mapping, as the game's
    county counters say. That is the only save-side check (a 24% chance by luck alone), so the mapping is graded
    'likely'. 'all' only needs the totals: every county counter ends at its total whatever the per-hoop split.

LIMITS
  * The (1, 5) table value is copied from the one scored hoop; the meaning of timestamp 1 is unknown.
  * The scoring stats are a floor, not a history: the shot count is raised to the hoops scored, not to the shots a
    player would have taken; 'shots': 'skip' leaves them. The Eris flag: 'eris': False leaves it.
  * 'county_counters': 'skip' (the old behaviour) leaves every county counter unchanged.
  * A county with some hoops scored keeps its map record as it is: which bit is which hoop is not known, so single
    bits are not set. 'map': 'skip' leaves the map alone.
  * Which county is complete follows the per-hoop county map above (likely); with every hoop scored all five are.
  * Kelly, Leonard and Lummox: their category names are the pattern's guess, so with no record of theirs in the save
    their markers are left (read() shows them as 'unconfirmed'). One real hoop shot in such a county makes the
    record; the next edit then completes it.

RISK: medium (three sections; per-hoop counties from third-party maps, checked against one game-written example).
Apply again (shots and the Eris challenge) tested on a PS5 on 4 Dec 2026, as above.
"""
import challenges
import checklist
import discovery
import featurelib as fl

FEATURE = 'hoops'
SEC_TABLES = 0xe4fcc5fa
N_HOOPS = 100
FOR_100 = 90
ALL = 'basketballhoopalllocations'
COUNTIES = (('basketballhoopsmarianacounty', 'Mariana'), ('basketballhoopsvicedalecounty', 'Vice-Dale'),
            ('basketballhoopslummoxcounty', 'Lummox'), ('basketballhoopskellycounty', 'Kelly'),
            ('basketballhoopsleonardcounty', 'Leonard'))
LABEL = dict(COUNTIES)
_BY_COUNTY = {
    'basketballhoopsvicedalecounty': (0, 3, 8, 10, 14, 15, 16, 17, 18, 19, 20, 23, 25, 26, 27, 28, 29, 32, 34, 36, 42, 52, 54,
                                      55, 57, 58, 59, 62, 63, 64, 67, 69, 71, 72, 73, 74, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88,
                                      89, 94, 98),
    'basketballhoopsmarianacounty': (1, 5, 6, 9, 11, 13, 33, 35, 37, 40, 41, 43, 44, 47, 48, 60, 95, 96),
    'basketballhoopskellycounty': (4, 7, 22, 31, 45, 50, 53, 68, 75, 77, 90, 91, 92, 93),
    'basketballhoopsleonardcounty': (12, 21, 30, 38, 46, 49, 51, 56, 61, 66, 70, 76, 78, 99),
    'basketballhoopslummoxcounty': (2, 24, 39, 65, 97),
}
COUNTY_OF = {n: q for q, ns in _BY_COUNTY.items() for n in ns}
# the county's map category in the Discovery section: basketball_<county>county, one bit per hoop (discovery.py)
MAP_CATEGORY = {q: fl.joaat('basketball_%s' % q[len('basketballhoops'):]) for q in _BY_COUNTY}
COUNTY_TOTALS = {q: len(ns) for q, ns in _BY_COUNTY.items()}     # 49 / 18 / 14 / 14 / 5 (PowerPyx headings agree)
GAME_WRITTEN_COUNTY = {42: 'basketballhoopsvicedalecounty', 59: 'basketballhoopsvicedalecounty'}   # A4 -> A5
KNOWN_COUNTY = COUNTY_OF                  # kept for callers of the old interface
SCORED_ENTRY = (1, 5)                     # (timestampsSec, stateFlags) the game wrote for the scored hoop 59
SHOTS, JUMP_SHOTS = ('timesscored', 'basketball'), ('timesscored', 'basketballshot')      # the page's Shots, Jump shots
LAYUPS = ('timesscored', 'basketballlayup')                                             # Layups (never changed)
STREAK = ('streakbest', 'basketballscore')
ERIS = ('challengescompleted', 'basketball')    # bool: the basketball page's 'Eris challenge complete' (PS5-tested)
K_UNIQUE, K_KEYS, K_TIME, K_FLAGS = fl.key('UniqueCollectibles'), fl.key('keys'), fl.key('timestampsSec'), fl.key('stateFlags')


def hoop_name(n):
    return 'basketballhoop%d' % n


def _table(t):
    """Positions and values of the UniqueCollectibles columns: {col: (obj_start, tokens)}."""
    s, _ = fl.walk(t, fl.CODE, fl.key(SEC_TABLES), K_UNIQUE)
    cols = {}
    for k, vs, ve in fl.members(t, s):
        if k in (K_KEYS, K_TIME, K_FLAGS):
            cols[k] = (vs, fl.typed_values(t, vs)[1])
    if len(cols) != 3 or len({len(v[1]) for v in cols.values()}) != 1:
        raise fl.FeatureError('layout_changed')
    return cols


def _hoop_index(cols):
    keys = [int(x) & fl.M32 for x in cols[K_KEYS][1]]
    pos = {k: i for i, k in enumerate(keys)}
    return {n: pos.get(fl.joaat(hoop_name(n))) for n in range(N_HOOPS)}


def _map(s):
    """{county qualifier: 'complete' | 'not_started' | (bits set, bits)} of the counties' map categories, or None when
    the save has no Discovery section."""
    if not any(e[0] == discovery.SEC for e in s.ents):
        return None
    names, recs = discovery._state(s.text(discovery.SEC))
    done = set(names)
    return {q: 'complete' if h in done else (recs[h]['found'], recs[h]['bits']) if h in recs else 'not_started'
            for q, h in MAP_CATEGORY.items()}


def _map_to_complete(state, scored):
    """The map categories of the counties whose hoops are all scored and whose category isn't complete yet, and that
    may be written (discovery.writable_collectible: an unconfirmed name only once the game made its record)."""
    if state is None:
        return []
    return [MAP_CATEGORY[q] for q, ns in _BY_COUNTY.items()
            if discovery.writable_collectible(state[q], MAP_CATEGORY[q]) and all(n in scored for n in ns)]


def read(b):
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    t = s.text(SEC_TABLES)
    cols = _table(t)
    idx = _hoop_index(cols)
    hoops = []
    for n in range(N_HOOPS):
        i = idx[n]
        entry = None if i is None else [int(cols[K_TIME][1][i]), int(cols[K_FLAGS][1][i])]
        hoops.append({'n': n, 'name': hoop_name(n), 'found': bool(st.value('hoopfound', hoop_name(n), default=False)),
                      'scored': bool(st.value('hoopscored', hoop_name(n), default=False)), 'table': entry,
                      'county': LABEL[COUNTY_OF[n]]})
    counters = {}
    for kind in ('hoopfound', 'hoopscored'):
        flag = 'found' if kind == 'hoopfound' else 'scored'
        c = {'all': st.value(kind, ALL)}
        per = {}
        for q, label in COUNTIES:
            c[label] = st.value(kind, q)
            per[label] = sum(1 for x in hoops if x[flag] and COUNTY_OF[x['n']] == q)
        n_true = sum(1 for x in hoops if x[flag])
        c['consistent'] = c['all'] == n_true and c['all'] == sum(c[label] or 0 for _, label in COUNTIES)
        c['countiesMatchMap'] = all(c[label] == per[label] for _, label in COUNTIES)
        counters[flag] = c
    scored = counters['scored']['all']
    mp = _map(s)
    todo = _map_to_complete(mp, {x['n'] for x in hoops if x['scored']})
    return {'feature': FEATURE, 'hoops': hoops,
            'found': sum(1 for x in hoops if x['found']), 'scored': sum(1 for x in hoops if x['scored']), 'total': N_HOOPS,
            'possible': [x['n'] for x in hoops if not (x['found'] and x['scored'])],
            'counters': counters, 'countyTotals': {LABEL[q]: n for q, n in COUNTY_TOTALS.items()},
            'checklist': {'label': 'BASKETBALL HOOPS', 'value': scored, 'of': FOR_100},
            'percent': st.value('totalprogressmade', ALL),
            'countyKnown': sorted(COUNTY_OF), 'countySource': 'public hoop maps (likely); 42 and 59 checked against the save',
            'map': None if mp is None else {
                LABEL[q]: {'category': fl.hexid(MAP_CATEGORY[q]), 'state': v if isinstance(v, str) else 'partial',
                           'bits': None if isinstance(v, str) else list(v),
                           'confirmed': MAP_CATEGORY[q] not in discovery.UNCONFIRMED or not isinstance(v, str)}
                for q, v in mp.items()},
            'mapToComplete': len(todo),
            'shots': {'shots': st.value(*SHOTS), 'jumpShots': st.value(*JUMP_SHOTS), 'layups': st.value(*LAYUPS),
                      'streak': st.value(*STREAK), 'floor': sum(1 for x in hoops if x['scored'])},
            'eris': st.value(*ERIS),
            'risk': 'medium',
            'notes': ['Scoring every hoop gives the 100% checklist row (90 needed), the all-hoops total and every county total.',
                      "Each hoop's county comes from public hoop maps (they agree with each other and with the two hoops the "
                      'game recorded); the county totals 49/18/14/14/5 are confirmed by an independent guide.',
                      'A county whose hoops are all scored gets its map category completed (the hoop markers '
                      'stayed on the map without it). Kelly, Leonard and Lummox only once the game has made theirs.']}


def apply(b, choice):
    """choice: {'hoops': 'all' | [N...], 'scored': True, 'county_counters': 'update' | 'skip', 'map': 'complete' |
    'skip', 'shots': 'floor' | 'skip', 'eris': True | False} -> (new bytes, log). 'scored': False marks hoops found
    only. 'skip' leaves the county counters unchanged (logged). 'map': 'complete' (default) completes the map category
    of every county whose hoops are all scored. 'shots' and 'eris': the scoring stats and the Eris flag (docstring)."""
    choice = choice or {}
    want = choice.get('hoops', 'all')
    if want != 'all' and (isinstance(want, (str, bytes)) or not hasattr(want, '__iter__')):
        raise fl.FeatureError('bad_request')
    nums = list(range(N_HOOPS)) if want == 'all' else sorted({int(x) for x in want})
    if any(not 0 <= n < N_HOOPS for n in nums):
        raise fl.FeatureError('unknown_hoop')
    mode = choice.get('county_counters', 'update')
    if mode not in ('update', 'skip'):
        raise fl.FeatureError('bad_request')
    map_mode = choice.get('map', 'complete')
    if map_mode not in ('complete', 'skip'):
        raise fl.FeatureError('bad_request')
    do_score = choice.get('scored', True)
    shots_mode = choice.get('shots', 'floor')
    eris = choice.get('eris', True)
    if shots_mode not in ('floor', 'skip') or not isinstance(eris, bool):
        raise fl.FeatureError('bad_request')
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    new_found = [n for n in nums if not st.value('hoopfound', hoop_name(n), default=False)]
    new_scored = [n for n in nums if do_score and not st.value('hoopscored', hoop_name(n), default=False)]
    scored = {n for n in range(N_HOOPS) if st.value('hoopscored', hoop_name(n), default=False)} | set(new_scored)
    extras = _scoring_plan(st, len(scored), shots_mode, eris)
    if not new_found and not new_scored and not extras:
        return _complete_map(b, scored, map_mode, [])
    log, moved = [], {}

    def put(kind, q, new, label):
        old = st.value(kind, q)
        st.set(kind, q, new, label)
        moved[(fl.joaat(kind), fl.joaat(q), fl.joaat('story000'))] = (old, new)

    for kind, new in (('hoopfound', new_found), ('hoopscored', new_scored)):
        for n in new:
            if not st.set(kind, hoop_name(n), True, '%s %d' % (kind, n)):
                raise fl.FeatureError('layout_changed')
        if not new:
            continue
        put(kind, ALL, st.value(kind, ALL) + len(new), kind + ': all locations')
        if mode == 'skip':
            log.append({'what': 'county_counters_skipped', 'kind': kind, 'hoops': len(new)})
            continue
        by_county = {}
        for n in new:
            by_county[COUNTY_OF[n]] = by_county.get(COUNTY_OF[n], 0) + 1
        for q, add in sorted(by_county.items()):
            put(kind, q, st.value(kind, q) + add, '%s: %s hoops' % (kind, LABEL[q]))
    if new_scored:
        st.set('totalprogressmade', ALL, fl.pct32(st.value('hoopscored', ALL), FOR_100), 'Basketball hoops, part of 100% completion')
    for (base, q), new, label, exp in extras:
        old = st.value(base, q)
        if not st.set(base, q, new, label):
            raise fl.FeatureError('layout_changed')
        moved[(fl.joaat(base), fl.joaat(q), fl.joaat('story000'))] = (old, new)
        if exp:
            log.append({'what': 'hoops_experimental', 'stat': '%s.%s' % (base, q), 'from': old, 'to': new,
                        'experimental': True})
    checklist.refresh_overall(st)
    # incomplete challenge trackers on the moved counters (activities2 rule)
    import activities2
    ct = s.text(challenges.SEC)
    ct2, tlog = activities2.mirror_trackers(ct, moved)
    if ct2 != ct:
        s.set_text(challenges.SEC, ct2)
    log += tlog
    txt, slog = st.apply()
    s.set_text(fl.STATS, txt)
    log += slog
    # the e4fcc5fa entry of every newly scored hoop: both columns rewritten once, old tokens checked
    t = s.text(SEC_TABLES)
    cols = _table(t)
    idx = _hoop_index(cols)
    times, flags = list(cols[K_TIME][1]), list(cols[K_FLAGS][1])
    changed = False
    for n in new_scored:
        i = idx[n]
        if i is None:
            log.append({'what': 'table_entry_missing', 'hoop': n})
            continue
        cur = (int(times[i]), int(flags[i]))
        if cur == SCORED_ENTRY:
            continue
        if cur != (0, 0):
            log.append({'what': 'table_entry_kept', 'hoop': n, 'value': list(cur)})
            continue
        times[i], flags[i] = b'%d' % SCORED_ENTRY[0], b'%d' % SCORED_ENTRY[1]
        changed = True
        log.append({'what': 'table_entry', 'hoop': n, 'to': list(SCORED_ENTRY)})
    if changed:
        spans = []
        for k, toks in ((K_TIME, times), (K_FLAGS, flags)):
            span, old = fl.typed_values(t, cols[k][0])
            if len(old) != len(toks):
                raise fl.FeatureError('verify_failed')
            spans.append((span, toks))
        for (a, e), toks in sorted(spans, key=lambda x: -x[0][0]):     # later span first keeps earlier offsets valid
            t = t[:a] + b','.join(toks) + t[e:]
        s.set_text(SEC_TABLES, t)
    return _complete_map(s.build(), scored, map_mode, log)


def _scoring_plan(st, n_scored, shots_mode, eris):
    """[((base, qualifier), new value, label, experimental)] for the basketball page's scoring stats and the Eris flag
    (see the docstring), only the rows that change; rows the save lacks are left out."""
    out = []
    shots, jump, streak = st.value(*SHOTS), st.value(*JUMP_SHOTS), st.value(*STREAK)
    if shots_mode == 'floor' and n_scored and isinstance(shots, int) and isinstance(jump, int) and shots < n_scored:
        add = n_scored - shots
        out.append((SHOTS, shots + add, 'Basketball: shots', False))
        out.append((JUMP_SHOTS, jump + add, 'Basketball: jump shots', False))
    if shots_mode == 'floor' and n_scored and isinstance(streak, int) and streak < 1:
        out.append((STREAK, 1, 'Basketball: best streak', False))
    if eris and n_scored >= N_HOOPS and st.value(*ERIS) is False:
        out.append((ERIS, True, 'Basketball: Eris challenge complete', False))     # PS5-tested, 4 Dec 2026
    return out


def _complete_map(b, scored, mode, log):
    """(bytes, log) with the map category of every county whose hoops are all scored completed (discovery 'move')."""
    if mode == 'skip':
        return b, log
    todo = _map_to_complete(_map(fl.Save(b)), scored)
    if not todo:
        return b, log
    out, dlog = discovery.complete_collectible(b, todo)
    return out, log + dlog
