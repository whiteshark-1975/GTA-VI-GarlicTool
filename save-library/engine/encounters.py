# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Street encounters that won't come back (Save Garage feature module, the Completion tab's Experiments, 1.58.0;
GitHub #193): put the cooldown records of one kind of street encounter back to 0, so the game can start it again.
EXPERIMENTAL: the Dumpster Lawyer was tested on an Xbox by a player, nothing on a PS5; only with choice
{'experimental': True}.

THE REPORT (GitHub #193, AnthonyDB90, Xbox, 11 Dec 2026)
  After the Dumpster Lawyer's three variations (refused drugs, the cigarette, hiding in his dumpster) he never came back.
  In the raw parameter editor, Cooldowns > FamilyCooldowns held six records for his family (FamilyNames 977476081,
  0x3a4319f1, VariationIndices 0 to 2 by Categories 1 and 2), each with ExpireTimes 4294967295 (0xFFFFFFFF). He set the
  six ExpireTimes to 0, deleted nothing and left FamilyEngagement as it was. On the Xbox the lawyer came up again at
  once when approaching a dumpster, and hiding in his dumpster worked again. Not known yet: whether the weapon reward
  (the Dumpster K17 MCD) comes again, and what a PS5 does.

WHERE IT LIVES (section Cooldowns 749dffa7, CodeSaveBlock wrapper)
  CooldownGroups c7328abf {Names, ExpireTimes}: not read or written here (gangs.py: a gang location joins it after a
  visit).
  FamilyCooldowns 4eaa5ba8: four parallel typed arrays, one record per index:
    FamilyNames 126c38b0 (int_array): the encounter family, joaat of its script name (dumpsterped = 0x3a4319f1);
    ExpireTimes 3fe7456c (int_array): when the record's cooldown ends; 0xFFFFFFFF never ends, 0 is free;
    VariationIndices 2db5fcdb (char_array) and Categories 3e37b632 (char_array): which record of the family it is.
  FamilyEngagement 4355c489 {FamilyNames, AttractCounts 781a1d67, EngageCounts da3b659a, ExhaustCounts 144f6d73}: how
  often each family drew the player in; read for the page only, never written.
  In the 20 game-written saves of the owner's playthroughs (research_scratch/features/saves) the four arrays always have
  the same length (26 to 301 records), every family has one to four records, and 0xFFFFFFFF holds for whole families
  (the Dumpster Lawyer's two records from A5 on, nervousclerk, mistakenvalet, ...), while others hold running times.

THE FAMILY OFFERED (FAMILIES, 1.58.0: the Dumpster Lawyer only)
  Only a family someone has tested is offered: the Dumpster Lawyer. Every other family in the save is counted on the
  page as 'other encounter families' (how many, their records, how many never end), read only, with no names and
  nothing to pick. 18 of them have script names in the community GTA 6 hash database whose joaat matches the save's
  hash (nervousclerk 0xdea69078, mistakenvalet 0xab4596f9, armoredcarrobbery 0x6a20753b, ...); they stay out until one
  is tested.

WHAT IT WRITES ({'experimental': True, 'families': ['3a4319f1', ...]})
  For each family picked, every FamilyCooldowns record of it whose ExpireTimes is 0xFFFFFFFF gets ExpireTimes 0. That is
  all: no record is added, removed or moved, a record on a running cooldown keeps its time (the game ends it), and
  FamilyNames, VariationIndices, Categories, FamilyEngagement, CooldownGroups and every other section stay byte for byte.
  The read-back checks that the parsed section is the old one with exactly those ExpireTimes changed, every other
  section is unchanged, and a second run changes nothing. A family with nothing blocked changes nothing.
  Refused (FeatureError, nothing written): bad_request, experimental_off, not_offered (any family but those in FAMILIES),
  layout_changed (the arrays aren't the shape above), verify_failed.
"""
import json

import featurelib as fl
import heistprep

FEATURE = 'encounters'
SEC = 0x749dffa7                                   # Cooldowns
K_FC, K_FE = '$0x4eaa5ba8', '$0x4355c489'          # FamilyCooldowns, FamilyEngagement
K_NAMES, K_EXPIRE = '$0x126c38b0', '$0x3fe7456c'   # FamilyNames, ExpireTimes
K_VAR, K_CAT = '$0x2db5fcdb', '$0x3e37b632'        # VariationIndices, Categories
K_ATTRACT, K_ENGAGE, K_EXHAUST = '$0x781a1d67', '$0xda3b659a', '$0x144f6d73'
NEVER = 0xffffffff                                 # ExpireTimes that never ends
# family hash -> (script name, name on the page, tested). The page shows the names as they are (data-no-i18n).
FAMILIES = {
    0x3a4319f1: ('dumpsterped', 'Dumpster Lawyer', 'xbox'),        # GitHub #193, AnthonyDB90 on an Xbox
}
DUMPSTER = 0x3a4319f1


def _ints(t, obj, k, signed=False):
    """(object start, [int]) of the typed array k in the object at obj; layout_changed for anything else."""
    s, _ = fl.member(t, obj, k)
    _, toks = fl.typed_values(t, s)
    try:
        vals = [int(x) for x in toks]
    except ValueError:
        raise fl.FeatureError('layout_changed')
    if any(not (-0x80000000 if signed else 0) <= v <= NEVER for v in vals):
        raise fl.FeatureError('layout_changed')
    return s, vals


def _table(t):
    """The FamilyCooldowns records and the FamilyEngagement counters of a Cooldowns section text:
    (ExpireTimes object start, names, expires, variations, categories, {family: (attract, engage, exhaust)})."""
    fc, _ = fl.walk(t, fl.CODE, fl.key(SEC), K_FC)
    _, names = _ints(t, fc, K_NAMES)
    es, expires = _ints(t, fc, K_EXPIRE)
    _, var = _ints(t, fc, K_VAR, True)
    _, cat = _ints(t, fc, K_CAT, True)
    if not len(names) == len(expires) == len(var) == len(cat):
        raise fl.FeatureError('layout_changed')
    eng = {}
    try:
        fe, _ = fl.walk(t, fl.CODE, fl.key(SEC), K_FE)
        _, fn = _ints(t, fe, K_NAMES)
        cols = [_ints(t, fe, k, True)[1] for k in (K_ATTRACT, K_ENGAGE, K_EXHAUST)]
        if all(len(c) == len(fn) for c in cols):
            eng = {h: tuple(c[i] for c in cols) for i, h in enumerate(fn)}
    except (fl.FeatureError, IndexError, KeyError):
        eng = {}                                    # the counters are only shown; the reset doesn't need them
    return es, names, expires, var, cat, eng


def _state(e):
    return 'never' if e == NEVER else 'free' if e == 0 else 'timed'


def _family(h, names, expires, var, cat, eng):
    script, name, tested = FAMILIES[h]
    rows = [{'index': i, 'variation': var[i], 'category': cat[i], 'expires': expires[i], 'state': _state(expires[i])}
            for i, n in enumerate(names) if n == h]
    count = {k: sum(1 for r in rows if r['state'] == k) for k in ('never', 'timed', 'free')}
    e = eng.get(h)
    return {'id': fl.hexid(h), 'script': script, 'name': name, 'tested': tested, 'records': len(rows), **count,
            'canReset': count['never'] > 0, 'rows': rows,
            'engagement': {'attract': e[0], 'engage': e[1], 'exhaust': e[2]} if e else None}


def read(b):
    """The street encounters of this save (GET /api/completion's 'encounters'): the family offered (the Dumpster Lawyer,
    listed even with no records yet) with its records and how many never end ('never'), are on a running cooldown
    ('timed') or are free; and the other encounter families, counted only ('others': families, records, never)."""
    try:
        _, names, expires, var, cat, eng = _table(fl.Save(b).text(SEC))
    except (fl.money.SaveError, ValueError, KeyError, IndexError):
        return {'feature': FEATURE, 'families': [], 'problem': 'layout_changed', 'risk': 'experimental'}
    fams = [_family(h, names, expires, var, cat, eng) for h in FAMILIES]
    other = [i for i, n in enumerate(names) if n not in FAMILIES]
    return {'feature': FEATURE, 'families': fams, 'records': len(names),
            'others': {'families': len({names[i] for i in other}), 'records': len(other),
                       'never': sum(1 for i in other if expires[i] == NEVER)},
            'risk': 'experimental'}


def _choice(choice):
    if choice is None:
        return []
    if not isinstance(choice, dict) or set(choice) - {'experimental', 'families'}:
        raise fl.FeatureError('bad_request')
    fams = choice.get('families') or []
    if not isinstance(fams, list) or not all(isinstance(x, str) for x in fams):
        raise fl.FeatureError('bad_request')
    out = []
    for x in fams:
        try:
            h = int(x, 16)
        except ValueError:
            raise fl.FeatureError('bad_request')
        if h not in FAMILIES:
            raise fl.FeatureError('not_offered', x)
        if h not in out:
            out.append(h)
    if out and choice.get('experimental') is not True:
        raise fl.FeatureError('experimental_off', 'street encounter resets are experimental')
    return out


def apply(b, choice):
    """choice: {'experimental': True, 'families': [family hash as 8 hex digits]}. -> (new bytes, log): one log line per
    family with a record changed, listing each record. Refusals: see the module docstring."""
    fams = _choice(choice)
    if not fams:
        return b, []
    s = fl.Save(b)
    before = s.text(SEC)
    es, names, expires, var, cat, eng = _table(before)
    change = [i for i, n in enumerate(names) if n in fams and expires[i] == NEVER]
    if not change:
        return b, []
    t = before
    for i in change:
        t = fl.typed_set(t, es, i, b'%d' % NEVER, b'0')
    # read back: the parsed section is the old one with exactly those ExpireTimes at 0, every other byte where it was
    d0, d1 = json.loads(before), json.loads(t)
    arr = d0[fl.CODE][fl.key(SEC)][K_FC][K_EXPIRE]['$data']
    for i in change:
        arr[i] = 0
    _, names2, expires2, var2, cat2, eng2 = _table(t)
    if d0 != d1 or (names2, var2, cat2, eng2) != (names, var, cat, eng) or any(expires2[i] for i in change):
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t)
    out = s.build()
    heistprep._others_unchanged(b, out, SEC, t)
    log = []
    for h in fams:
        rows = [i for i in change if names[i] == h]
        if rows:
            log.append({'what': 'encounters', 'label': 'Street encounter reset: %s (experimental)' % FAMILIES[h][1],
                        'family': fl.hexid(h), 'from': len(rows), 'to': 0, 'experimental': True,
                        'records': [{'index': i, 'variation': var[i], 'category': cat[i], 'from': NEVER, 'to': 0} for i in rows]})
    return out, log
