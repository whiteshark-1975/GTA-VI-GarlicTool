# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Shooting range rewards (Save Garage feature module, the Completion tab's Experiments, 1.57.0): give the rewards the
game hands out for gold at the shooting ranges to a save whose 42 courses read gold but which never got them (Discord
"Firing Range", sviviid, 10 Dec 2026: "They show on the map as all gold but I don't have any of the rewards").
Experimental, not tested on a PS5; only with choice {'experimental': True}.

THE GAP
  Save Garage's shooting ranges line (activities2.py) writes every course's medal, the counters and the courses' own
  records, which is what the Progress page and the map read. The rewards are a separate grant the game makes from the
  range's own script when a challenge ends: sauronshotdogs (#117, PS5) got them only after starting and failing a
  challenge at each range. A player who doesn't do that has gold everywhere and none of the rewards.

WHAT THE REWARDS ARE (the game's award catalogue, catalog_awards_sp: root 94f14fc3, map 43b7248b)
  Twelve awards, none with an item, money or garment in it (their item tree c53812ff is empty): each only unlocks
  entries in the unlock lists, with the flags UF_VISIBLE (d86924b3), UF_UNLOCKED (02589ef2) and UF_PURCHASABLE
  (74e82225), so the rewards become things to buy or apply at the range's store, as the game's help texts say ("You've
  unlocked a new gun wrap / weapon kit at Griffin Shooting Range", "a new material which can be bought or applied at
  the shooting range store"). REWARDS below: the exclusive Pocketblast DSG (Griffin, "Get gold in all Griffin ranges")
  and Nightmare KZ-59 (Rodgers Ranch) with their gun and ammo, the Stainless Steel, Gold Plating and Bronze Plating
  finishes (four ids each), five gun wraps, the Griffin Range Adept tattoo (both characters) and a second tattoo pair
  with no name in the game's text. The two "give" awards of the exclusive guns (e15eae81, 14994e3a) are the purchase,
  not the reward, and the Hillinger M306 TMR award 7ca7119e that also sits in these saves is a story award (the game's
  scripts stuntpromoterlaunchpartyintro and introplaneshepherdintro name it): neither is written.

HOW A GAME-WRITTEN SAVE RECORDS ONE (70 distinct decrypted saves on the development machine, read only)
  * The award id in AwardIds ($0x767f4a33 / $0x1234eb01, count 1 in $0x1085b437) of the character who was playing when
    it was won, once for the whole save: all twelve under Jason in the 100% save VIC (and its copies), split between
    Lucia (seven) and Jason (five) in saves/SARC0001 (85%, every course won in play). Never twice, never on both.
  * Each id the award unlocks at state 15 in the unlock lists (weaponunlocks.py THE UNLOCK LISTS) in those two saves.
    Ids listed before at 0 go to 15 (the tattoos: 0 in every other save); ids not listed before are added at 15 (the
    finishes, wraps and exclusive kits are in no other save's lists at all); the base guns and ammo, already listed at
    14 (visible, unlocked, purchasable), stay at 14.
  * No other save holds any of the twelve: not the two whose 42 golds Save Garage wrote (scores 0), not the save
    Save Garage 1.36 left at 42 silver, not a 45% save with 2 gold, 2 silver and 6 bronze.
  So the twelve go with all 42 courses at gold. Which award answers which smaller goal (one range, one venue) isn't
  recorded anywhere we can read, so they are only given when every course reads gold.

THE UNLOCK LISTS' ORDER (new here; the reason this is experimental)
  The lists are the game's map of unlock id -> state, written in the order of its slots: by the id's low 16 bits
  (0x7cb117e3 sits between 0x122217e0 and 0xdb44180c), with a few ids one or two places off where two share a slot.
  The block (BlockIndex 0 or 1) is by the same key: block 0 holds low 16 bits up to 0x88cf, block 1 from 0x88fb, in
  every one of the 70 saves (3,055 to 3,202 ids). VIC's twelve rewards sit exactly there. An added id goes in that
  block, before the first id whose low 16 bits are larger. Whether the game reads an added id back has not been seen on
  a PS5: the state change of an id already listed is PS5-tested (weaponunlocks.py), the AwardIds append is the shape
  guns.py writes for standout weapons (vyriith's saves), the insertion is not.

WHAT IT WRITES ({'experimental': True, 'give': 'all'})
  For each reward whose award id neither character's AwardIds holds, when all 42 courses read gold (in the save as
  it is, so a Completion edit that wins them in the same save counts): the award id appended to the AwardIds of the
  character the save was made as, with a count of 1 (guns._write_kits, the standout writer); each id it unlocks raised
  to 15 where it is listed without all three flags (state | 15), added at 15 where it isn't listed, and left alone
  where it already has them. Nothing is removed or moved; a reward already given is never given again, so applying it
  again changes nothing. Checked after: every changed section parses to exactly the planned lists and AwardIds, every
  other section is byte for byte the same.

REFUSED (FeatureError): bad_request, experimental_off, range_not_gold (rewards missing and a course below gold),
  range_character (the save doesn't say who it was made as), range_rewards_layout (an inventory without AwardIds, or
  unlock lists not in blocks 0 and 1), unlock_layout, guns_layout, verify_failed.

PS5 TEST that settles it: a save with every course at gold and no rewards (any save Save Garage completed the ranges
  on), this edit applied, then in the game: the Griffin and Rodgers Ranch stores sell the Pocketblast DSG and the
  Nightmare KZ-59, the weapon workshop offers Gold Plating and the five wraps, the tattoo parlour has Griffin Range
  Adept; then saved and sent back, to see what the game keeps.
  Checked on the development machine: on the two saves whose golds Save Garage wrote, every one of the 27 unlock ids
  lands in the block, between the same two neighbours, and at the state VIC's game-written lists hold it (the one
  difference, the second tattoo pair's Jason id at 14 in VIC, is the "new" flag the game drops once it is seen).
"""
import json

import activities2 as A
import challenges
import featurelib as fl
import guns
import money

FEATURE = 'rangeRewards'
OWNED = 15                      # the state the game gives an id an award unlocks (new, visible, unlocked, purchasable)
FLAGS = 14                      # visible, unlocked and purchasable: an id holding these already is left alone
BLOCK0_MAX, BLOCK1_MIN = 0x88cf, 0x88fb      # the unlock lists' blocks by the id's low 16 bits (THE UNLOCK LISTS' ORDER)
K_IDS, K_STATES, K_BLOCK = challenges.K_UNLOCK_IDS, challenges.K_UNLOCK_STATES, '$0x56585b94'
PICK = {'experimental': True, 'give': 'all'}

# (award id, the game's name or None, kind, the ids it unlocks), from the game's award catalogue (WHAT THE REWARDS ARE);
# kind: gun (an exclusive gun, with its base gun and ammo), finish, wrap (a camo), tattoo (one id per character)
REWARDS = (
    (0x0bf0ba90, 'Pocketblast DSG', 'gun', (0x21c5830f, 0x3b209582, 0x6c7d23b8)),       # Griffin's exclusive
    (0xea4df887, 'Nightmare KZ-59', 'gun', (0x0d05319f, 0x5dd5e66d, 0x619a96e0)),       # Rodgers Ranch's exclusive
    (0xd5b837eb, 'Stainless Steel', 'finish', (0x1b24390f, 0x40a4e837, 0x49bec8f8, 0xbf23b9b4)),
    (0xba8df3b2, 'Gold Plating', 'finish', (0x10ada8f2, 0x7cb117e3, 0xafbd4838, 0xc2198643)),
    (0x148edd82, 'Bronze Plating', 'finish', (0x1396d48f, 0x98bae716, 0xb776ec38, 0xe6d657ac)),
    (0x1f8c7cee, 'Triggered', 'wrap', (0x51b9222f,)),
    (0xc6a9fc86, 'Urban Zebra', 'wrap', (0x9d42c684,)),
    (0x15f7e9f1, 'Blood Marks', 'wrap', (0xa05055a1,)),
    (0xb0668c5b, 'Underground Camo', 'wrap', (0xa3e0dec4,)),
    (0x43e73c7a, 'Blood Moon', 'wrap', (0xb4e1bd58,)),
    (0xc6746711, 'Griffin Range Adept', 'tattoo', (0x0b405a7c, 0x1d4dfe97)),
    (0xb84b4abf, None, 'tattoo', (0x0274b368, 0xf80a9e94)),                               # no name in the game's text
)
AWARDS = {a: ('%s (%s)' % (name, kind) if name else 'unnamed ' + kind, ids) for a, name, kind, ids in REWARDS}


def _gold(s):
    """How many of the 42 courses read gold in the stats."""
    st = fl.Stats(s.text(fl.STATS))
    return sum(1 for _, r, t in A._courses() if (st.value('highestmedal', t, r) or 0) >= A.GOLD)


def _given(invs):
    """{award id: who} for the rewards in either character's AwardIds; FeatureError range_rewards_layout when a
    character's inventory has no AwardIds."""
    out = {}
    for who, _, nth in guns.CHARACTERS:
        aw = guns._award_ids(invs[nth], missing_ok=True)
        if aw is None:
            raise fl.FeatureError('range_rewards_layout')
        for a in aw[0]:
            if a in AWARDS:
                out.setdefault(a, who)
    return out


def _blocks(s):
    """{block index: (section index, [ids], [states])} of the unlock lists; FeatureError range_rewards_layout when
    blocks 0 and 1 aren't both there, unlock_layout when a list isn't as weaponunlocks reads it."""
    import weaponunlocks
    weaponunlocks._lists(s)                                   # the lists' own checks (unlock_layout)
    out = {}
    for n, (e, t) in enumerate(zip(s.ents, s.secs)):
        if K_IDS.encode() not in t:
            continue
        pl = json.loads(t)[fl.CODE][fl.key(e[0])]
        blk = pl.get(K_BLOCK)
        if not isinstance(blk, int) or isinstance(blk, bool) or blk in out:
            raise fl.FeatureError('range_rewards_layout')
        out[blk] = (n, [x & fl.M32 for x in pl[K_IDS].get('$data', [])], list(pl[K_STATES].get('$data', [])))
    if 0 not in out or 1 not in out or not out[0][1] or not out[1][1]:
        raise fl.FeatureError('range_rewards_layout')
    return out


def block_of(u):
    """The unlock-list block an id goes in (THE UNLOCK LISTS' ORDER), or None for the gap no saved id falls in."""
    lo = u & 0xffff
    return 0 if lo <= BLOCK0_MAX else 1 if lo >= BLOCK1_MIN else None


def _plan(s):
    """(gold, {award: who} given, [awards to give], {block: (section, new ids, new states)} changed, raised, added)."""
    _, invs = guns._inventories(s.text(money.SEC_INV))
    given = _given(invs)
    todo = [a for a, _, _, _ in REWARDS if a not in given]
    blocks = _blocks(s)
    where = {u: (blk, i) for blk, (_, ids, _) in blocks.items() for i, u in enumerate(ids)}
    new = {blk: (n, list(ids), list(st)) for blk, (n, ids, st) in blocks.items()}
    raised, added = [], []
    for a in todo:
        for u in AWARDS[a][1]:
            if u in where:
                blk, i = where[u]
                old = new[blk][2][i]
                if old & FLAGS != FLAGS:
                    new[blk][2][i] = old | OWNED
                    raised.append((u, old, old | OWNED))
            elif u not in (x for x, _, _ in added):
                blk = block_of(u)
                if blk is None:
                    raise fl.FeatureError('range_rewards_layout')
                added.append((u, blk, OWNED))
    for u, blk, state in added:                      # before the first id whose low 16 bits are larger
        _, ids, st = new[blk]
        pos = next((i for i, x in enumerate(ids) if x & 0xffff > u & 0xffff), len(ids))
        ids.insert(pos, u)
        st.insert(pos, state)
    changed = {blk: v for blk, v in new.items() if v[1] != blocks[blk][1] or v[2] != blocks[blk][2]}
    return _gold(s), given, todo, changed, raised, added


def read(b):
    """The shooting range rewards of this save (GET /api/completion's 'rangeRewards'): each reward and whether it was
    given, the courses at gold, and whether this edit can give the rest ('canGive'). Read only."""
    base = {'feature': FEATURE, 'risk': 'experimental', 'total': len(REWARDS), 'courses': len(A.COURSE_IDS)}
    try:
        s = fl.Save(b)
        gold, given, todo, _, _, _ = _plan(s)
    except fl.FeatureError as e:
        return dict(base, gold=0, given=0, missing=0, rewards=[], eligible=False, canGive=False, problem=str(e))
    except (money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return dict(base, gold=0, given=0, missing=0, rewards=[], eligible=False, canGive=False, problem='range_rewards_layout')
    rewards = [{'id': fl.hexid(a), 'name': name, 'kind': kind, 'given': a in given, 'character': given.get(a)}
               for a, name, kind, _ in REWARDS]
    eligible = gold >= len(A.COURSE_IDS)
    return dict(base, gold=gold, given=len(given), missing=len(todo), rewards=rewards, eligible=eligible,
                canGive=eligible and bool(todo), problem=None)


def _write_lists(s, changed):
    """Rewrites each changed block's two arrays in place; {section index: the parsed section expected}."""
    expect = {}
    for blk, (n, ids, st) in changed.items():
        t = s.secs[n]
        doc = json.loads(t)
        pl = doc[fl.CODE][fl.key(s.ents[n][0])]
        mem = {k: a for k, a, _ in fl.members(t, fl.walk(t, fl.CODE, fl.key(s.ents[n][0]))[0])}
        id_span, id_toks = challenges._typed(t, mem[K_IDS], 'int_array')
        st_span, st_toks = challenges._typed(t, mem[K_STATES], 'char_array')
        if id_span is None or st_span is None or len(id_toks) != len(st_toks):
            raise fl.FeatureError('range_rewards_layout')
        signed = any(x.startswith(b'-') for x in id_toks)      # write ids the way this list already does
        old = {x & fl.M32: tok for x, tok in zip((int(v) for v in id_toks), id_toks)}
        new_ids = [old.get(u) or (b'%d' % (u - (1 << 32) if signed and u & 0x80000000 else u)) for u in ids]
        new_st = [b'%d' % v for v in st]
        edits = sorted([(id_span, b','.join(new_ids)), (st_span, b','.join(new_st))], key=lambda x: -x[0][0])
        for (a, z), rep in edits:
            t = t[:a] + rep + t[z:]
        s.secs[n] = t
        pl[K_IDS]['$data'] = [int(x) for x in new_ids]
        pl[K_STATES]['$data'] = list(st)
        expect[n] = doc
    return expect


def apply(b, choice):
    """choice: {'experimental': True, 'give': 'all'}. -> (new bytes, log). Refusals: see the module docstring."""
    if not isinstance(choice, dict) or set(choice) - {'experimental', 'give'} or choice.get('give') not in ('all', None):
        raise fl.FeatureError('bad_request')
    if not choice.get('give'):
        return b, []
    if choice.get('experimental') is not True:
        raise fl.FeatureError('experimental_off', 'the shooting range rewards are experimental')
    s = fl.Save(b)
    gold, given, todo, changed, raised, added = _plan(s)
    if not todo:
        return b, []
    if gold < len(A.COURSE_IDS):
        raise fl.FeatureError('range_not_gold', '%d of %d courses at gold' % (gold, len(A.COURSE_IDS)))
    try:
        who = guns._active_character(b)
    except fl.FeatureError:
        raise fl.FeatureError('range_character')
    t = s.text(money.SEC_INV)
    _, invs = guns._inventories(t)
    views = {who: guns._view(invs[guns.NTH[who]], who)}
    t2, _ = guns._write_kits(t, invs, views, {who: {'rows': [], 'off': [], 'awards': list(todo)}})
    s.set_text(money.SEC_INV, t2)
    expect = _write_lists(s, changed)
    expect[s.index(money.SEC_INV)] = json.loads(t2)
    out = s.build()
    challenges._verify(b, out, expect)
    g2, given2, todo2, changed2, _, _ = _plan(fl.Save(out))              # read back: nothing left to give or raise
    if todo2 or changed2 or set(given2) != set(given) | set(todo) or any(given2[a] != who for a in todo):
        raise fl.FeatureError('verify_failed')
    return out, [{'what': 'range_rewards', 'label': 'Shooting range rewards given (experimental)', 'from': len(given),
                  'to': len(given) + len(todo), 'character': who, 'rewards': [AWARDS[a][0] for a in todo],
                  'awards': [fl.hexid(a) for a in todo], 'raised': {fl.hexid(u): [o, n] for u, o, n in raised},
                  'added': [fl.hexid(u) for u, _, _ in added], 'experimental': True}]
