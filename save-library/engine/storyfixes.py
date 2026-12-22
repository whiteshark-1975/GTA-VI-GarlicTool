# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Experimental "Story fixes": repair a known story softlock in the save's story flow (Save Garage feature module, shown
in the Completion tab next to Missed events). Story mode only. One fix so far.

RAUL WON'T CALL LUCIA (Chapter 4, 'raulCall')
  After Heavy Lifting (and Photo/Shoot, with Abe's $75,000 fee paid) the story list says "Raul will call Lucia" under
  Raul's Plan, and the call never comes: calling Raul goes to voicemail, the Meet Raul marker for Making Gainz never
  appears and the planning room stays shut. Players are stuck at about 72-73 % story progress. Guides list many
  workarounds (finish Yasmani's jewelry jobs, the open Lucia jobs, pay Abe's fee, play as Lucia, save and fully close
  the game); few players report that any of them worked.

  The fix was shared on r/RockstarSupport by a PS5 player who tested it in the game, and a second player reported the
  same edit fixed their own save (author's username not known to us). In the story flow, flow entry 0x377F9929
  (931109161) is stored as a finished FlowNode in a stuck save, while in a working save just before Raul's call it is an
  active FlowCommand {Id 931109161, ActivationCount 1, TriggeredResults 0}. Moving it back re-arms the step: after
  loading, switch to Lucia and walk around for 2-3 minutes; Raul calls, Lucia calls Jason and Meet Raul appears.

WHERE IT LIVES (ScriptSaveBlock 24d043f2 / ScriptFlow d9851844 / 45a134ec / FlowSaveData b1c573d9)
  FlowCommandSaveData aabfe8db: [{Id e30a73b2, ActivationCount fd24cf9c, TriggeredResults 7c27f103}], the flow steps
  that are active; FlowNodeSaveData e528edb8: [{Id e30a73b2}], the steps that are finished. Both lists are sorted by Id
  as a signed 32-bit integer (all 106 game-written and edited saves checked), and no Id is ever in both.

WHAT OUR SAVES SHOW (research, 4 Dec 2026, 106 distinct decrypted saves on disk, read only)
  * A step goes from the command list to the node list when it finishes, never back: across the owner's playthrough A
    (A0 -> A6a) 270 steps moved command -> node and none moved node -> command. So a node is a finished step, and the
    edit undoes "finished" for exactly one step, something the game never does itself.
  * 0x377F9929 is in the owner's playthrough A only, as a FlowNode, from A2 (Chapter 4) on, and A2 already has Making
    Gainz done. That matches the fix: once Raul has called, the step is finished. Seven other players' saves past Chapter
    4 don't have the Id in either list (their story took another branch, or the step isn't written for them), so a save
    without it is not stuck by this bug as far as we can tell, and nothing is offered there.
  * No save on disk is stuck, and none is from between Heavy Lifting and Making Gainz, so the command's own record could
    not be copied from a game-written save of this step. The record we write has the shape of every game-written
    FlowCommand (the same three keys, in the save's own key order); ActivationCount 1 / TriggeredResults 0 is the most
    common value pair (84 k of 95 k records) and the one the fix's author read from a working save.

WHEN IT IS OFFERED (read()'s 'state')
  * 'stuck': Chapter 4 in progress (flowchapter4, no flowchapter4complete), Heavy Lifting done (completion record
    c78679a8), Making Gainz not done (no record 5184743f), and 0x377F9929 a FlowNode, not a FlowCommand. The only state
    the fix is applied in.
  * 'armed': 0x377F9929 is a FlowCommand: the game is waiting for the call (or the fix is already in). Nothing to do.
  * 'done': Making Gainz is done: Raul has called.
  * 'not_reached': before Chapter 4, or Heavy Lifting not done yet.
  * 'no_sign': in Chapter 4 after Heavy Lifting, but the save doesn't show this bug's sign (no 0x377F9929 anywhere). The
    call may still be on its way; this fix doesn't apply.
  * 'unknown': the chapter or the completion records can't be read.
  'photoShoot' says whether Photo/Shoot is done (guides say the call comes after it and Abe's fee); it is shown, not
  required.

WHAT IT WRITES (the ScriptFlow section only)
  Removes the one node record {"$0xe30a73b2":931109161} from FlowNodeSaveData and inserts one command record
  {Id 931109161, ActivationCount 1, TriggeredResults 0} in FlowCommandSaveData at its sorted place, as spliced text. It
  doesn't touch FlowVersion, the flow state, mission or completion records, ContentTags, contacts, timers, the lawyer
  fee or money; every other section of the save stays byte-for-byte as the game wrote it. The read-back checks that
  both lists are exactly the old ones with that one move, that both are still sorted with no duplicates, that every
  byte of the section outside the two lists is unchanged, and that every other section is unchanged.

RISK: experimental. Reported working on a PS5 by two players; not tested on our own PS5. Credit: a fix shared on
r/RockstarSupport.
"""
import json

import featurelib as fl
import socialposts

FEATURE = 'storyFixes'
SEC = 0xd9851844                                   # ScriptFlow
SCRIPT, INNER = '$0x24d043f2', '$0x45a134ec'       # ScriptSaveBlock wrapper, its payload
K_FLOW = '$0xb1c573d9'                             # FlowSaveData
K_STATE = '$0x34a340f1'                            # FlowStateSaveData (FlowVersion and the rest: never written)
K_CMDS = '$0xaabfe8db'                             # FlowCommandSaveData: active steps
K_NODES = '$0xe528edb8'                            # FlowNodeSaveData: finished steps
K_ID = '$0xe30a73b2'                               # Id
K_ACT = '$0xfd24cf9c'                              # ActivationCount
K_TRIG = '$0x7c27f103'                             # TriggeredResults
CMD_KEYS = (K_ID, K_ACT, K_TRIG)                   # the keys of every game-written FlowCommand record

# completion records (ScriptGameCompletion content ids = the mission's title text key)
HEAVY_LIFTING = 0xc78679a8
PHOTO_SHOOT = 0xb8033a30
MAKING_GAINZ = 0x5184743f

FIXES = [
    {'key': 'raulCall', 'name': 'Raul won’t call Lucia (Chapter 4)', 'flow': 0x377f9929, 'chapter': 4,
     'after': HEAVY_LIFTING, 'until': MAKING_GAINZ, 'activationCount': 1, 'triggeredResults': 0,
     'status': 'reported'},
]
BY_KEY = {f['key']: f for f in FIXES}


def _s32(x):
    x &= fl.M32
    return x - (1 << 32) if x & 0x80000000 else x


# ---------------------------------------------------------------- reading the flow lists
def _spans(t):
    """(commands array start, nodes array start, flow object start) in the ScriptFlow section text."""
    inner_s, _ = fl.walk(t, SCRIPT, fl.key(SEC), INNER)
    flow_s, _ = fl.member(t, inner_s, K_FLOW)
    cmds_s, _ = fl.member(t, flow_s, K_CMDS)
    nodes_s, _ = fl.member(t, flow_s, K_NODES)
    return cmds_s, nodes_s, flow_s


def _int(t, vs, ve):
    tok = t[vs:ve]
    if not tok or not tok.lstrip(b'-').isdigit():
        raise fl.FeatureError('layout_changed')
    return int(tok)


def _commands(t, cmds_s):
    """[(id signed, activation, triggered, (start, end), [keys in order])] of FlowCommandSaveData."""
    out = []
    for s, e in fl.elements(t, cmds_s):
        m = fl.members(t, s)
        keys = [k for k, _, _ in m]
        if sorted(keys) != sorted(CMD_KEYS):
            raise fl.FeatureError('layout_changed')
        v = {k: _int(t, vs, ve) for k, vs, ve in m}
        out.append((v[K_ID], v[K_ACT], v[K_TRIG], (s, e), keys))
    return out


def _nodes(t, nodes_s):
    """[(id signed, (start, end))] of FlowNodeSaveData."""
    out = []
    for s, e in fl.elements(t, nodes_s):
        m = fl.members(t, s)
        if [k for k, _, _ in m] != [K_ID]:
            raise fl.FeatureError('layout_changed')
        out.append((_int(t, m[0][1], m[0][2]), (s, e)))
    return out


def _lists(t):
    cmds_s, nodes_s, _ = _spans(t)
    return cmds_s, nodes_s, _commands(t, cmds_s), _nodes(t, nodes_s)


def _flow_state(t, fix):
    """'node', 'command', 'absent' or 'both' for the fix's flow Id, and its command values when it is one."""
    _, _, cmds, nodes = _lists(t)
    fid = _s32(fix['flow'])
    c = [x for x in cmds if x[0] == fid]
    n = [x for x in nodes if x[0] == fid]
    if len(c) > 1 or len(n) > 1 or (c and n):
        return 'both', None
    if c:
        return 'command', {'activationCount': c[0][1], 'triggeredResults': c[0][2]}
    return ('node' if n else 'absent'), None


def _state(ch, records, flow):
    """The fix's state from the chapter, the completion records and the flow Id's place (see WHEN IT IS OFFERED)."""
    if flow == 'both':
        return 'unknown'
    if records is not None and MAKING_GAINZ in records:
        return 'done'
    if flow == 'command':
        return 'armed'
    if ch is None or records is None:
        return 'unknown'
    cur, done = ch
    if done >= 4 or (cur or 0) > 4:
        return 'unknown'               # past Chapter 4 without Making Gainz: not a shape any save of ours has
    if (cur or 0) < 4 or HEAVY_LIFTING not in records:
        return 'not_reached'
    return 'stuck' if flow == 'node' else 'no_sign'


def read(b):
    """The story fixes of this save (GET /api/completion's 'storyFixes'): for each fix its 'state', whether it can be
    applied ('canFix'), the flow Id's place ('flow': node / command / absent), and what the save shows about the
    missions around it. 'chapter' is [chapter in progress, highest completed] or None."""
    s = fl.Save(b)
    try:
        t = s.text(SEC)
        _lists(t)
    except (fl.money.SaveError, ValueError, KeyError, IndexError):
        return {'feature': FEATURE, 'fixes': [], 'problem': 'layout_changed', 'risk': 'experimental'}
    ch = socialposts.chapter(s)
    records = socialposts._records(s)
    fixes = []
    for f in FIXES:
        flow, cmd = _flow_state(t, f)
        state = _state(ch, records, flow)
        fixes.append({'key': f['key'], 'name': f['name'], 'flowId': fl.hexid(f['flow']), 'flow': flow, 'command': cmd,
                      'state': state, 'canFix': state == 'stuck', 'status': f['status'], 'chapterWindow': f['chapter'],
                      'heavyLifting': None if records is None else f['after'] in records,
                      'photoShoot': None if records is None else PHOTO_SHOOT in records,
                      'makingGainz': None if records is None else f['until'] in records})
    return {'feature': FEATURE, 'fixes': fixes, 'risk': 'experimental', 'chapter': list(ch) if ch else None}


# ---------------------------------------------------------------- writing
def _array_without(t, arr_s, span):
    """t with the element at span removed from the array starting at arr_s, with its separating comma."""
    els = fl.elements(t, arr_s)
    i = els.index(span)
    if len(els) == 1:
        return fl.splice(t, span[0], span[1], b'')
    if i < len(els) - 1:                                     # drop the element and the comma after it
        return fl.splice(t, span[0], els[i + 1][0], b'')
    return fl.splice(t, els[i - 1][1], span[1], b'')        # the last one: drop the comma before it


def _array_insert(t, arr_s, at, rec):
    """t with rec inserted as element number `at` of the array starting at arr_s."""
    els = fl.elements(t, arr_s)
    if not els:
        return fl.splice(t, arr_s + 1, arr_s + 1, rec)
    if at < len(els):
        return fl.splice(t, els[at][0], els[at][0], rec + b',')
    return fl.splice(t, els[-1][1], els[-1][1], b',' + rec)


def _record(keys, fix):
    vals = {K_ID: _s32(fix['flow']), K_ACT: fix['activationCount'], K_TRIG: fix['triggeredResults']}
    return b'{' + b','.join(b'"%s":%d' % (k.encode(), vals[k]) for k in keys) + b'}'


def _sorted_unique(ids):
    return all(a < b for a, b in zip(ids, ids[1:]))


def apply(b, choice):
    """choice: {fix key: True}. -> (new bytes, log). Moves the fix's flow Id from FlowNodeSaveData to
    FlowCommandSaveData (see WHAT IT WRITES), only when read() says 'stuck'. A save where the step is already a command
    ('armed') is left as it is (no change, no log), so applying twice changes nothing. Refusals: 'unknown_fix' for a
    key we don't know, 'fix_not_applicable' (detail: the state) for every other state, 'layout_changed' when the flow
    lists don't look as expected, 'verify_failed' when the read-back finds anything but the one move."""
    choice = choice or {}
    if not isinstance(choice, dict):
        raise fl.FeatureError('bad_request')
    wanted = []
    for key, val in choice.items():
        if not val:
            continue
        if val is not True:
            raise fl.FeatureError('bad_request')
        if key not in BY_KEY:
            raise fl.FeatureError('unknown_fix')
        wanted.append(BY_KEY[key])
    if not wanted:
        return b, []
    s = fl.Save(b)
    before = s.text(SEC)
    ch = socialposts.chapter(s)
    records = socialposts._records(s)
    t = before
    log = []
    for fix in wanted:
        flow, _ = _flow_state(t, fix)
        state = _state(ch, records, flow)
        if state == 'armed':
            continue
        if state != 'stuck':
            raise fl.FeatureError('fix_not_applicable', detail=state)
        fid = _s32(fix['flow'])
        cmds_s, nodes_s, cmds, nodes = _lists(t)
        key_orders = {tuple(c[4]) for c in cmds} or {CMD_KEYS}   # the save's own key order (the game's, if empty)
        if len(key_orders) != 1:                                 # refuse a list with mixed key orders
            raise fl.FeatureError('layout_changed')
        keys = list(key_orders.pop())
        if not _sorted_unique([c[0] for c in cmds]) or not _sorted_unique([n[0] for n in nodes]):
            raise fl.FeatureError('layout_changed')
        node_span = next(sp for i, sp in nodes if i == fid)
        if t[node_span[0]:node_span[1]] != b'{"%s":%d}' % (K_ID.encode(), fid):
            raise fl.FeatureError('layout_changed')
        at = sum(1 for c in cmds if c[0] < fid)
        old_cmds = [(c[0], c[1], c[2]) for c in cmds]
        old_nodes = [n[0] for n in nodes]
        # the node list comes after the command list in the text: remove the node first, so the command spans hold
        if nodes_s < cmds_s:
            raise fl.FeatureError('layout_changed')
        t = _array_without(t, nodes_s, node_span)
        t = _array_insert(t, cmds_s, at, _record(keys, fix))
        # read back: the two lists are the old ones with exactly this move, still sorted, and nothing else changed
        new_cmds_s, new_nodes_s, new_cmds, new_nodes = _lists(t)
        want_cmds = old_cmds[:at] + [(fid, fix['activationCount'], fix['triggeredResults'])] + old_cmds[at:]
        if [(c[0], c[1], c[2]) for c in new_cmds] != want_cmds or [n[0] for n in new_nodes] != [n for n in old_nodes if n != fid]:
            raise fl.FeatureError('verify_failed')
        if any(tuple(c[4]) != tuple(keys) for c in new_cmds):
            raise fl.FeatureError('verify_failed')
        if not _sorted_unique([c[0] for c in new_cmds]) or not _sorted_unique([n[0] for n in new_nodes]):
            raise fl.FeatureError('verify_failed')
        if fid in {n[0] for n in new_nodes} or sum(1 for c in new_cmds if c[0] == fid) != 1:
            raise fl.FeatureError('verify_failed')
        log.append({'what': 'story_fix', 'fix': fix['key'], 'label': 'Story fix: ' + fix['name'], 'name': fix['name'],
                    'flowId': fl.hexid(fix['flow']), 'from': 'FlowNode', 'to': 'FlowCommand',
                    'activationCount': fix['activationCount'], 'triggeredResults': fix['triggeredResults']})
    if not log:
        return b, []
    # every byte of the section outside the two lists is unchanged, and the parsed section equals the original with
    # only the two lists differing
    c0, n0, _ = _spans(before)
    c1, n1, _ = _spans(t)
    if before[:c0] != t[:c1] or before[fl.value_end(before, c0):n0] != t[fl.value_end(t, c1):n1] \
            or before[fl.value_end(before, n0):] != t[fl.value_end(t, n1):]:
        raise fl.FeatureError('verify_failed')
    d0, d1 = json.loads(before), json.loads(t)
    f0 = d0[SCRIPT][fl.key(SEC)][INNER][K_FLOW]
    f1 = d1[SCRIPT][fl.key(SEC)][INNER][K_FLOW]
    for k in (K_CMDS, K_NODES):
        f0.pop(k), f1.pop(k)
    if d0 != d1:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t)
    out = s.build()
    # every other section is byte-for-byte the one the game wrote
    s2 = fl.Save(out)
    if len(s2.secs) != len(s.secs) or [e[0] for e in s2.ents] != [e[0] for e in fl.Save(b).ents]:
        raise fl.FeatureError('verify_failed')
    orig = fl.Save(b)
    idx = orig.index(SEC)
    for i, (x, y) in enumerate(zip(orig.secs, s2.secs)):
        if i == idx:
            if y != t:
                raise fl.FeatureError('verify_failed')
        elif x != y:
            raise fl.FeatureError('verify_failed')
    return out, log
