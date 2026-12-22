# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Optional tasks recorded as done: the tasks a save has on offer, written the way the game writes a finished one
(Save Garage feature module, EXPERIMENTAL; from pull request #128 by NexusRisen, reworked for 1.51.0).

The 100% checklist line OPTIONAL TASKS COMPLETED counts the optional tasks the game has recorded (tasks.py). tasks.py
explains why recording a task that wasn't played is not offered by default: its own state stays behind and its reward
is not given. This module is the opt-in experiment, limited to what game-written saves show:

WHICH TASKS (sidemissionsdata.py, built by tools/gen_sidemissions_manifest.py from 41 game-written saves of 9 players)
  * Only ids the game itself recorded as optional tasks (ScriptGameCompletion CompletionType 2 or 3) in a
    game-written save, with the type the game gave them. No id is guessed from a name list.
  * Never: choice groups (an either-or set of objectives where one completes and the others are withdrawn in the same
    second, such as the heist crew choices), the missables Missed events handles (No Paws Clause, Bad Driver!, the
    1010 x Grotti Collab, the detect-only objectives), or a story record (sidemissionsdata.REFUSED).
  * Only what this save has on offer, as the save itself says: a task that is an ambient objective is offered when its
    objective is there with State 1 or 2. State 0 means withdrawn (missed, or another option was taken) and no
    objective means not offered yet: both are refused. A task without an objective (a side mission) is offered when
    its map entry is there without the done bit (the pin the game shows); with none it is not offered yet. A record,
    objective or map entry already marked done without the rest is a shape the game doesn't write: refused.

WHAT IS WRITTEN PER TASK (the shape a finished task has in the game-written saves; tasks.py, WHAT THE GAME WRITES)
  * ScriptGameCompletion: the record {id, CompletionType}, inserted in signed-int32 order. Nothing else there changes.
  * ScriptAmbientObjective: the objective's State 3 and Flags | 0x41 (every finished objective in those saves has
    both bits), its record removed from the active list 0x94a3467d (which holds exactly the State 2 objectives in
    every game-written save). Its time field is left as it is.
  * Discovery: the map entry's done bit (0x80) added, or a new entry {id, 128} where the game-written saves have one.
  * Stats: highestmedal of the task's own owner row 0 -> 1 (passed) where the row exists; sidetaskscompleted raised to
    the recount of type 2 and 3 records (never lowered, the game's rule), its percentage and the 100% figure.
  ScriptFlow, ContentTags and every other section are left byte for byte.

CHECKED AFTER WRITING (verify): the rebuilt save is read again; every section other than the four above must be
identical, and the four must parse to exactly the expected result worked out on the parsed original (records,
objectives, active list, map entries, every stats row). Any difference raises verify_failed and nothing is saved.

TESTED: NexusRisen loaded a PS5 save with every task of his catalog recorded (Dec 2026): it loads and plays. Not
tested: whether the game still offers a recorded task, gives its reward, or carries on a side-mission strand. Hence
EXPERIMENTAL, PS5 saves only (app.py), and only with choice {'experimental': True}.

NEXUSRISEN'S PS5 RELOAD (his follow-up commit 138ed4c on pull request #128, 5 Dec 2026): after loading and saving
again on a PS5, the game kept every ScriptGameCompletion record written and all 40 Hit 'n' Run VC ContentPools
unlocks, and granted the series' own pool unlock 03c08e80 by itself. It pruned the Discovery FlagState entries written
for missions not played yet that ScriptFlow gates. So a map entry is only worth writing where the game already offers
the task: the rule above (a new entry only for an objective at State 1 or 2) stands, and nothing ahead of the story is
written. The same commit's other parts, reviewed for 1.51.0:
  * taken: the 42 shooting-range ContentIds, into the shooting ranges line (activities2.py, SHOOTING RANGE RECORDS),
    appended to the pools the game has made, dnf and failed pairs kept (the 100% saves keep them);
  * taken, narrowed: the gang operations three-way sync, as gangs.py's experimental 'Clear gang operations already
    found' (THE SAFE SUBSET): registered and found operations only, nothing seen left to take;
  * not taken: the 63 activity and race hub blips at 0x80 (activities2.py, EXTRAS 'never written': 0x80 is on every
    blip from the first saves on and marks nothing done; hubs not opened are missing or at 0x40, and are what the PS5
    prunes); the 14 liquor stores (robberies.py's liquor stores line already marks all 14, and the commit's call
    marked every robbery line); the 18 ambient objectives raised to State 3 whatever their state (4 of them are
    choice-group options refused above, the rest are not optional tasks any game-written save recorded); the
    'mapcheckmarks' mode and its whole-section JSON rewrites.
"""
import copy
import json

import checklist
import featurelib as fl
import sidemissionsdata as SMD
import socialposts
import tasks

FEATURE = 'sidemissions'
SEC_COMPLETION, SEC_DISCOVERY, SEC_AMBIENT = tasks.SEC_COMPLETION, tasks.SEC_DISCOVERY, tasks.SEC_AMBIENT
EDITED = (SEC_COMPLETION, SEC_DISCOVERY, SEC_AMBIENT, fl.STATS)
SCRIPT, INNER = tasks.SCRIPT, tasks.SCRIPT_INNER
K_RECORDS, K_ID, K_TYPE = tasks.K_RECORDS, tasks.K_ID, tasks.K_TYPE
K_FLAGSTATE, K_NAME, K_STATEFLAGS = tasks.K_FLAGSTATE, tasks.K_NAME, tasks.K_STATEFLAGS
K_AO, K_AO_ID, K_AO_FLAGS, K_AO_STATE = tasks.K_AO, tasks.K_AO_ID, tasks.K_AO_FLAGS, tasks.K_AO_STATE
K_ACTIVE = '$0x94a3467d'             # the active objectives' list: {Id, 0xbf79dde4}, exactly the State 2 ones
DONE_STATE, DONE_FLAGS, MAP_DONE = 3, 0x41, 0x80
OFFERED_STATES = (1, 2)
OPTIONAL_TYPES = (2, 3)
MAX_PICK = 400
STATUS = 'experimental'
TESTED = 'NexusRisen, PS5, Dec 2026: the save loads and plays. Not tested: rewards, re-offers, side-mission strands.'


def _id(v):
    return int(v['$data'], 16) & fl.M32 if isinstance(v, dict) else v & fl.M32


def _s32(x):
    return x - (1 << 32) if x & 0x80000000 else x


def _hexid(v):
    if isinstance(v, int) and not isinstance(v, bool):
        return v & fl.M32
    if isinstance(v, str):
        s = v.strip().lower()
        s = s[2:] if s.startswith('0x') else s
        if 1 <= len(s) <= 8 and all(c in '0123456789abcdef' for c in s):
            return int(s, 16)
    raise fl.FeatureError('bad_request', 'not a content id: %r' % (v,))


def _docs(s):
    """Parsed (records list, objectives payload, Discovery payload) of the save."""
    recs = tasks.script_payload(s.text(SEC_COMPLETION), SEC_COMPLETION)[K_RECORDS]
    ao = tasks.script_payload(s.text(SEC_AMBIENT), SEC_AMBIENT)
    disc = fl.payload(s.text(SEC_DISCOVERY), SEC_DISCOVERY)
    return recs, ao, disc


def _state(h, info, recs, objectives, pins):
    """(state, why) of one catalog task in this save."""
    if recs.get(h) in OPTIONAL_TYPES:
        return 'done', None
    if h in recs:
        return 'refused', 'story_record'
    ao = objectives.get(h)
    if ao is not None:
        if ao in OFFERED_STATES:
            return 'offered', None
        if ao == 0:
            return 'withdrawn', None          # missed, or another option was taken
        return 'refused', 'objective_state'   # State 3 with no record: not a shape the game writes
    if info['objective']:
        return 'not_offered', None            # its objective isn't there yet
    flags = pins.get(h)
    if flags is not None and flags & MAP_DONE:
        return 'refused', 'map_state'         # marked done on the map with no record
    if flags is not None and info['map']:
        return 'offered', None                # a side mission with its map pin up
    return 'not_offered', None


def _chapter(s):
    ch = socialposts.chapter(s)
    return (ch[0] or ch[1]) if ch else None


def _scan(b):
    s = fl.Save(b)
    recs_l, ao, disc = _docs(s)
    recs = {_id(e[K_ID]): e[K_TYPE] for e in recs_l}
    objectives = {_id(e[K_AO_ID]): e[K_AO_STATE] for e in ao.get(K_AO, [])}
    pins = {_id(e[K_NAME]): e[K_STATEFLAGS] for e in disc.get(K_FLAGSTATE, [])}
    chapter = _chapter(s)
    states = {h: _state(h, info, recs, objectives, pins) for h, info in SMD.TASKS.items()}
    return s, recs, chapter, states


def read(b):
    """The catalog's tasks with their state in this save: done, offered (can be recorded), withdrawn, not_offered,
    not_reached or refused; and the optional-tasks counter."""
    s, recs, chapter, states = _scan(b)
    st = fl.Stats(s.text(fl.STATS))
    rows = []
    for h, info in SMD.TASKS.items():
        state, why = states[h]
        rows.append({'id': fl.hexid(h), 'title': info['title'], 'kind': 'objective' if info['objective'] else 'mission',
                     'chapter': info['chapter'], 'players': info['players'], 'state': state, 'why': why})
    count = {}
    for r in rows:
        count[r['state']] = count.get(r['state'], 0) + 1
    return {'feature': FEATURE, 'status': STATUS, 'tested': TESTED, 'chapter': chapter, 'tasks': rows, 'count': count,
            'records': sum(1 for t in recs.values() if t in OPTIONAL_TYPES),
            'counter': st.value(*tasks.COUNTER), 'of': len(SMD.TASKS)}


def _picked(choice, states):
    """The ids to record: choice['tasks'] is 'offered' (every offered one) or a list of ids, each of which must be
    offered in this save."""
    want = choice.get('tasks')
    if want == 'offered':
        return [h for h, (st, _) in states.items() if st == 'offered']
    if not isinstance(want, list) or not want or len(want) > MAX_PICK:
        raise fl.FeatureError('bad_request', 'tasks must be "offered" or a list of 1 to %d ids' % MAX_PICK)
    out = []
    for v in want:
        h = _hexid(v)
        if h in SMD.REFUSED:
            raise fl.FeatureError('task_refused', '%s: %s' % (fl.hexid(h), SMD.REFUSED[h]))
        if h not in SMD.TASKS:
            raise fl.FeatureError('task_unknown', fl.hexid(h))
        state = states[h][0]
        if state == 'done':
            continue
        if state != 'offered':
            raise fl.FeatureError('task_' + state, fl.hexid(h))
        if h not in out:
            out.append(h)
    return out


def _ao_entry(t, start, end, flags):
    """An objective element with State 3 and the flags, the rest of its text (key order, time) as it was."""
    raw = t[start:end]
    fs, fe = fl.member(raw, 0, K_AO_FLAGS)
    ss, se = fl.member(raw, 0, K_AO_STATE)
    parts = sorted(((fs, fe, b'%d' % flags), (ss, se, b'%d' % DONE_STATE)), reverse=True)
    for a, z, v in parts:
        raw = raw[:a] + v + raw[z:]
    return raw


def _write(s, picked):
    """Text edits of the three sections; -> expected parsed (records, objectives payload, Discovery payload)."""
    pick = set(picked)
    recs_l, ao, disc = _docs(s)
    exp_recs, exp_ao, exp_disc = copy.deepcopy(recs_l), copy.deepcopy(ao), copy.deepcopy(disc)

    # ScriptGameCompletion: new records in signed-int32 order, the others' text untouched
    t = s.text(SEC_COMPLETION)
    arr_s, arr_e = fl.walk(t, SCRIPT, fl.key(SEC_COMPLETION), INNER, K_RECORDS)
    items = [(_id(json.loads(t[a:z])[K_ID]), t[a:z]) for a, z in fl.elements(t, arr_s)]
    have = {h for h, _ in items}
    for h in picked:
        if h in have:
            raise fl.FeatureError('verify_failed', 'record %s already there' % fl.hexid(h))
        raw = b'{"%s":{"$data":"0x%08x"},"%s":%d}' % (K_ID.encode(), h, K_TYPE.encode(), SMD.TASKS[h]['type'])
        items.append((h, raw))
        exp_recs.append({K_ID: {'$data': '0x%08x' % h}, K_TYPE: SMD.TASKS[h]['type']})
    items.sort(key=lambda x: _s32(x[0]))
    exp_recs.sort(key=lambda e: _s32(_id(e[K_ID])))
    s.set_text(SEC_COMPLETION, fl.splice(t, arr_s, arr_e, b'[' + b','.join(raw for _, raw in items) + b']'))

    # ScriptAmbientObjective: State 3 + Flags | 0x41 in place, the records out of the active list
    t = s.text(SEC_AMBIENT)
    arr_s, arr_e = fl.walk(t, SCRIPT, fl.key(SEC_AMBIENT), INNER, K_AO)
    out, changed = [], set()
    for a, z in fl.elements(t, arr_s):
        e = json.loads(t[a:z])
        h = _id(e[K_AO_ID])
        if h in pick:
            out.append(_ao_entry(t, a, z, e[K_AO_FLAGS] | DONE_FLAGS))
            changed.add(h)
        else:
            out.append(t[a:z])
    if changed:
        t = fl.splice(t, arr_s, arr_e, b'[' + b','.join(out) + b']')
        for e in exp_ao[K_AO]:
            if _id(e[K_AO_ID]) in changed:
                e[K_AO_STATE], e[K_AO_FLAGS] = DONE_STATE, e[K_AO_FLAGS] | DONE_FLAGS
    try:
        act_s, act_e = fl.walk(t, SCRIPT, fl.key(SEC_AMBIENT), INNER, K_ACTIVE)
    except (fl.FeatureError, KeyError, ValueError):
        act_s = None
    if act_s is not None:
        keep = [t[a:z] for a, z in fl.elements(t, act_s) if _id(json.loads(t[a:z])[K_AO_ID]) not in pick]
        if len(keep) != len(list(fl.elements(t, act_s))):
            t = fl.splice(t, act_s, act_e, b'[' + b','.join(keep) + b']')
            exp_ao[K_ACTIVE] = [e for e in exp_ao[K_ACTIVE] if _id(e[K_AO_ID]) not in pick]
    s.set_text(SEC_AMBIENT, t)

    # Discovery: the done bit on the task's map entry, or a new entry where the game-written saves have one
    t = s.text(SEC_DISCOVERY)
    arr_s, arr_e = fl.walk(t, fl.CODE, fl.key(SEC_DISCOVERY), K_FLAGSTATE)
    out, seen = [], set()
    for a, z in fl.elements(t, arr_s):
        raw = t[a:z]
        e = json.loads(raw)
        h = _id(e[K_NAME])
        seen.add(h)
        if h in pick and not e[K_STATEFLAGS] & MAP_DONE:
            vs, ve = fl.member(raw, 0, K_STATEFLAGS)
            raw = raw[:vs] + b'%d' % (e[K_STATEFLAGS] | MAP_DONE) + raw[ve:]
        out.append(raw)
    for e in exp_disc[K_FLAGSTATE]:
        if _id(e[K_NAME]) in pick:
            e[K_STATEFLAGS] |= MAP_DONE
    for h in picked:
        if h not in seen and SMD.TASKS[h]['map']:
            out.append(b'{"%s":{"$data":"0x%08x"},"%s":%d}' % (K_NAME.encode(), h, K_STATEFLAGS.encode(), MAP_DONE))
            exp_disc[K_FLAGSTATE].append({K_NAME: {'$data': '0x%08x' % h}, K_STATEFLAGS: MAP_DONE})
    s.set_text(SEC_DISCOVERY, fl.splice(t, arr_s, arr_e, b'[' + b','.join(out) + b']'))
    return exp_recs, exp_ao, exp_disc


def _norm(v):
    """Parsed JSON with every {"$data": hex} id lower-cased, for comparing."""
    if isinstance(v, dict):
        if set(v) == {'$data'} and isinstance(v['$data'], str):
            return {'$data': v['$data'].lower()}
        return {k: _norm(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_norm(x) for x in v]
    return v


def _stat_rows(txt):
    st = fl.Stats(txt)
    out = {}
    for k, (g, r) in st.where.items():
        out[k] = st.groups[g]['value'][r]
    return out


def verify(orig, out, expect, stat_changes):
    """Read the rebuilt save again and compare it with what was meant (expect: parsed records, objectives payload,
    Discovery payload; stat_changes: {(base, qual, owner) hashes: new value}). FeatureError('verify_failed')."""
    s0, s1 = fl.Save(orig), fl.Save(out)
    if len(s0.secs) != len(s1.secs):
        raise fl.FeatureError('verify_failed', 'section count')
    edited = {s0.index(x) for x in EDITED}
    for i, (a, z) in enumerate(zip(s0.secs, s1.secs)):
        if i not in edited and a != z:
            raise fl.FeatureError('verify_failed', 'section %d changed' % i)
    recs, ao, disc = _docs(s1)
    for name, got, want in (('records', recs, expect[0]), ('objectives', ao, expect[1]), ('map', disc, expect[2])):
        if _norm(got) != _norm(want):
            raise fl.FeatureError('verify_failed', name)
    ids = [_id(e[K_ID]) for e in recs]
    if ids != sorted(ids, key=_s32) or len(ids) != len(set(ids)):
        raise fl.FeatureError('verify_failed', 'record order')
    before, after = _stat_rows(s0.text(fl.STATS)), _stat_rows(s1.text(fl.STATS))
    if set(before) != set(after):
        raise fl.FeatureError('verify_failed', 'stats rows')
    for k, v in after.items():
        want = stat_changes.get(k, before[k])
        if isinstance(want, float) or isinstance(v, float):
            if fl.f32(float(v)) != fl.f32(float(want)):
                raise fl.FeatureError('verify_failed', 'stat %r' % (k,))
        elif v != want:
            raise fl.FeatureError('verify_failed', 'stat %r' % (k,))


def apply(b, choice=None):
    """choice: {'experimental': True, 'tasks': 'offered' | [content ids]} -> (new bytes, log). Every id must be offered
    in this save (read: state 'offered'); 'offered' takes them all. Refused: choice-group options, missables, ids not
    in the catalog, and any pick without experimental True."""
    if not isinstance(choice, dict):
        raise fl.FeatureError('bad_request')
    if choice.get('experimental') is not True:
        raise fl.FeatureError('experimental_off', 'recording optional tasks is experimental')
    s, recs, _, states = _scan(b)
    picked = _picked(choice, states)
    if not picked:
        return b, []                            # everything picked is already done
    expect = _write(s, picked)

    st = fl.Stats(s.text(fl.STATS))
    medals = 0
    for h in picked:
        if st.value('highestmedal', 0, h) == 0:
            st.set('highestmedal', 0, 1, 'Optional task %s passed' % fl.hexid(h), h)
            medals += 1
    before = sum(1 for t in recs.values() if t in OPTIONAL_TYPES)
    count = before + len(picked)
    cur = st.value(*tasks.COUNTER)
    if cur is not None and count > cur:
        st.set(tasks.COUNTER[0], tasks.COUNTER[1], count, 'Optional tasks completed')
    new_cnt = max(cur or 0, count)
    if st.value(*tasks.PCT) is not None:
        st.set(tasks.PCT[0], tasks.PCT[1], tasks.percent_for(new_cnt), 'Optional tasks, part of 100% completion')
    checklist.refresh_overall(st)
    A, Q, O = st.tables['base'], st.tables['qual'], st.tables['owner']
    stat_changes = {(A[c['base']], Q[c['qual']], O[c['owner']]): c['newValue'] for c in st.changes.values()}
    txt, slog = st.apply()
    if slog:
        s.set_text(fl.STATS, txt)
    out = s.build()
    verify(b, out, expect, stat_changes)
    log = [{'what': 'optional_tasks', 'label': 'Optional tasks recorded as done', 'from': before, 'to': count,
            'ids': [fl.hexid(h) for h in picked], 'medals': medals, 'confidence': STATUS}] + slog
    return out, log
