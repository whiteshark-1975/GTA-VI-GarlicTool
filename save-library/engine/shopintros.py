# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Mod shop intros (Save Garage feature module, the Completion tab's Experiments, 1.57.0): record the first-visit
tutorial of every mod shop as already seen, so it doesn't come up again. Experimental, not tested on a PS5; only with
choice {'experimental': True}.

WHERE IT LIVES (ScriptSaveBlock 24d043f2 / ScriptShops 7459c1a4 / 45a134ec)
  ShopIntroTutorialSaveData 0328bf05: [{ShopId 94c33bd6 ({"$data":"0x%08x"}), TutorialSeenCount 36671760}], one row per
  mod shop whose intro the player has seen. ScriptShops' other lists (overrides, disabled shops) are never written here.

WHAT THE GAME DOES (73 distinct decrypted saves)
  Written exactly two ways. With no intro seen, the list is the one empty row the game writes for an empty list:
  [{"$0x94c33bd6":{"$data":"0x00000000"},"$0x36671760":0}] (46 saves). Otherwise one row per shop, TutorialSeenCount 1
  (109 rows, never another value), up to 8 rows, in the order the shops were visited, and never with the empty row
  beside them. Only mod shops appear: 13 ids, every one a modshop_* / bikemodshop_* key of the game's files with its
  name in the game text (gamelabels.QUALIFIER_LABELS).

WHAT IT WRITES ({'experimental': True, 'mark': 'all'})
  A row {ShopId, TutorialSeenCount 1}, written byte for byte as the game writes one, for each shop in SHOPS the list
  doesn't have: after the rows already there (which stay byte for byte and in order), or in place of the empty row.
  Rows are only ever added; none is removed, moved or changed. A list in any other shape (another key, a count other
  than 1, the empty row next to real ones, a shop twice) is left alone (layout_changed). The read-back checks that the
  parsed list is the old one plus exactly the new rows, every other byte of the section and every other section is
  unchanged, and a second run changes nothing.
  SHOPS is the 13 shops seen in game-written saves. bikemodshop_fh_shl_01_sg16424 (Ledford Motorcycle Workshop,
  9f69e448) has the same kind of key in the game's files but no save of ours has its row, so it is left out.

RISK: experimental, not tested on a PS5. Whether the shop then skips its intro, or the game shows it again, needs a PS5
test; the intro may also be where the game explains the shop for the first time.
"""
import json

import featurelib as fl
import gamelabels
import heistprep

FEATURE = 'shopIntros'
SEC = 0x7459c1a4                                   # ScriptShops
SCRIPT, INNER = '$0x24d043f2', '$0x45a134ec'
K_INTROS = '$0x0328bf05'                           # ShopIntroTutorialSaveData
K_SHOP, K_SEEN = '$0x94c33bd6', '$0x36671760'      # ShopId, TutorialSeenCount
EMPTY_ROW = b'{"$0x94c33bd6":{"$data":"0x00000000"},"$0x36671760":0}'
ROW = b'{"$0x94c33bd6":{"$data":"0x%08x"},"$0x36671760":1}'
# the mod shops, by key: joaat(key) -> key (names from the game text via gamelabels); rows are added in this order
SHOPS = {0xa50a3046: 'bikemodshop_ss_68_sg16430', 0x80ab3a7b: 'bikemodshop_tw10_01_sg19210',
         0x43a5885a: 'modshop_id_19_sg59150', 0x4af2946e: 'modshop_id_21_sg16439', 0xfab575e7: 'modshop_ky_24_sg23838',
         0xb141812b: 'modshop_lo_rtrk_02_sg23884', 0x22818a74: 'modshop_nb_rnf_01_sg81681',
         0xf780caa4: 'modshop_nm_03_sg23945', 0x9acba35c: 'modshop_nm_05b_sg16427', 0xa18dfe8c: 'modshop_sn_35_sg12665',
         0x7ccf6b5b: 'modshop_ss_25_sg12394', 0x668b6175: 'modshop_tw10_07d_sg10573', 0xa12c7e4e: 'modshop_tw4_30_sg14917'}


def name(h):
    return gamelabels.QUALIFIER_LABELS.get(h) or SHOPS.get(h) or fl.hexid(h)


def _list(t):
    """((list start, list end), [(row start, row end)], [shop id], empty) of ShopIntroTutorialSaveData. empty: the list
    is the game's one empty row. Raises FeatureError layout_changed for any shape the game doesn't write."""
    inner_s, _ = fl.walk(t, SCRIPT, fl.key(SEC), INNER)
    ls, le = fl.member(t, inner_s, K_INTROS)
    els = fl.elements(t, ls)
    if t[ls:le] != b'[' + b','.join(t[x:y] for x, y in els) + b']':
        raise fl.FeatureError('layout_changed')           # not the compact array the game writes
    if len(els) == 1 and t[els[0][0]:els[0][1]] == EMPTY_ROW:
        return (ls, le), els, [], True
    ids = []
    for x, y in els:
        m = fl.members(t, x)
        if [k for k, _, _ in m] != [K_SHOP, K_SEEN] or t[m[1][1]:m[1][2]] != b'1':
            raise fl.FeatureError('layout_changed')
        h = heistprep._id(t, m[0][1])
        if not h or t[x:y] != ROW % h:
            raise fl.FeatureError('layout_changed')
        ids.append(h)
    if not ids or len(set(ids)) != len(ids):
        raise fl.FeatureError('layout_changed')
    return (ls, le), els, ids, False


def read(b):
    """The mod shop intros of this save (GET /api/completion's 'shopIntros'): each shop in SHOPS, whether its intro is
    recorded as seen, and how many aren't ('missing')."""
    try:
        _, _, ids, _ = _list(fl.Save(b).text(SEC))
    except (fl.money.SaveError, ValueError, KeyError, IndexError):
        return {'feature': FEATURE, 'shops': [], 'missing': 0, 'problem': 'layout_changed', 'risk': 'experimental'}
    have = set(ids)
    shops = [{'id': fl.hexid(h), 'name': name(h), 'seen': h in have} for h in SHOPS]
    return {'feature': FEATURE, 'shops': shops, 'seen': sum(1 for x in shops if x['seen']),
            'missing': sum(1 for x in shops if not x['seen']), 'risk': 'experimental'}


def apply(b, choice):
    """choice: {'experimental': True, 'mark': 'all'}. -> (new bytes, log). Refusals: bad_request, experimental_off,
    layout_changed, verify_failed."""
    if not isinstance(choice, dict) or set(choice) - {'experimental', 'mark'} or choice.get('mark') not in ('all', None):
        raise fl.FeatureError('bad_request')
    if not choice.get('mark'):
        return b, []
    if choice.get('experimental') is not True:
        raise fl.FeatureError('experimental_off', 'mod shop intros are experimental')
    s = fl.Save(b)
    before = s.text(SEC)
    (ls, le), els, ids, empty = _list(before)
    add = [h for h in SHOPS if h not in set(ids)]
    if not add:
        return b, []
    keep = [] if empty else [before[x:y] for x, y in els]
    t = before[:ls] + b'[' + b','.join(keep + [ROW % h for h in add]) + b']' + before[le:]
    # read back: the bytes outside the list unchanged, the list the old rows plus exactly the new ones, in order
    _, _, ids2, empty2 = _list(t)
    if empty2 or ids2 != ids + add or t[:ls] != before[:ls] or t[len(t) - (len(before) - le):] != before[le:]:
        raise fl.FeatureError('verify_failed')
    d0, d1 = json.loads(before), json.loads(t)
    rows = [] if empty else d0[SCRIPT][fl.key(SEC)][INNER][K_INTROS]
    d0[SCRIPT][fl.key(SEC)][INNER][K_INTROS] = rows + [{K_SHOP: {'$data': '0x%08x' % h}, K_SEEN: 1} for h in add]
    if d0 != d1:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t)
    out = s.build()
    heistprep._others_unchanged(b, out, SEC, t)
    return out, [{'what': 'shop_intros', 'label': 'Mod shop intros seen', 'from': len(ids), 'to': len(ids) + len(add),
                  'shops': [name(h) for h in add], 'experimental': True}]
