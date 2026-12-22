# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""News articles on the phone (Save Garage feature module, the World tab, 1.57.0): mark every article the save already
holds as read. Experimental, not tested on a PS5.

WHERE IT LIVES (ScriptSaveBlock 24d043f2 / ScriptNewsApp 94038a79 / 45a134ec)
  NewsArticleSaveData fd98f03c: [{ArticleId 4e58752b ({"$data":"0x%08x"}), postFlags 6fe7bcc4 (0 or 1)}], one row per
  article the story has published so far: 58 rows early on, up to 292 late in the story. A sibling 0acab837 holds one
  more {ArticleId, postFlags} row (an empty id in most saves); it is never written here. The article titles are in the
  game text (the article's key + '_header', engine/textlabels.py).

WHAT THE GAME DOES (73 distinct decrypted saves, the owner's playthrough backups 20261124 SARC0000 -> SARC0005 among them)
  Rows are only ever appended (each save's list starts with the one before it, in order), and postFlags only goes from
  0 to 1, in place: never back, and no value other than 0 and 1 (14,265 rows: 13,819 at 0, 446 at 1). The articles at 1
  are mostly the ones about the player's own jobs (the bank, the art theft, the hospital), which the phone puts in front
  of the player; the same article is 0 in one save and 1 in another, so 1 is the article having been opened, not a kind
  of article.

WHAT IT WRITES ({'read': 'all'})
  Every postFlags 0 in NewsArticleSaveData becomes 1, in place: the same one-way change the game makes, and the same
  shape as the console-tested social post edit (socialposts.py: one integer of a game-written table set in place to a
  value the game writes, nothing else). No row is added, removed or moved, no article id changes, the sibling row and
  every other byte of the section stay as they are, and every other section is byte for byte the original. Applying it
  again changes nothing. Articles the story hasn't published yet are not added: their place in the list and what
  publishes them are the story's.

RISK: experimental, not tested on a PS5. The write is the game's own; the news app may show no "new" articles any more.
"""
import json

import featurelib as fl
import heistprep

FEATURE = 'news'
SEC = 0x94038a79                                   # ScriptNewsApp
SCRIPT, INNER = '$0x24d043f2', '$0x45a134ec'
K_ARTICLES = '$0xfd98f03c'                         # NewsArticleSaveData
K_ID, K_FLAGS = '$0x4e58752b', '$0x6fe7bcc4'       # ArticleId, postFlags
READ = 1                                           # the value the game writes once an article is opened


def _rows(t):
    """[(article id, flags, (flags start, flags end))] of NewsArticleSaveData, in order. Raises FeatureError
    layout_changed when a row isn't {ArticleId, postFlags} with postFlags 0 or 1, as every game-written save has it."""
    inner_s, _ = fl.walk(t, SCRIPT, fl.key(SEC), INNER)
    lst, _ = fl.member(t, inner_s, K_ARTICLES)
    out = []
    for s, _ in fl.elements(t, lst):
        m = fl.members(t, s)
        if [k for k, _, _ in m] != [K_ID, K_FLAGS]:
            raise fl.FeatureError('layout_changed')
        tok = t[m[1][1]:m[1][2]]
        if tok not in (b'0', b'1'):
            raise fl.FeatureError('layout_changed')
        out.append((heistprep._id(t, m[0][1]), int(tok), (m[1][1], m[1][2])))
    return out


def read(b):
    """The news articles of this save (GET /api/world's 'news'): how many the story has published and how many of
    those are unread."""
    try:
        rows = _rows(fl.Save(b).text(SEC))
    except (fl.money.SaveError, ValueError, KeyError, IndexError):
        return {'feature': FEATURE, 'articles': 0, 'unread': 0, 'problem': 'layout_changed', 'risk': 'experimental'}
    unread = sum(1 for _, f, _ in rows if f != READ)
    return {'feature': FEATURE, 'articles': len(rows), 'unread': unread, 'canMarkRead': unread > 0,
            'risk': 'experimental'}


def apply(b, choice):
    """choice: {'read': 'all'}. -> (new bytes, log). Refusals: bad_request, layout_changed, verify_failed."""
    if not isinstance(choice, dict) or set(choice) - {'read'} or choice.get('read') not in ('all', None):
        raise fl.FeatureError('bad_request')
    if not choice.get('read'):
        return b, []
    s = fl.Save(b)
    before = s.text(SEC)
    rows = _rows(before)
    pick = [i for i, (_, f, _) in enumerate(rows) if f != READ]
    if not pick:
        return b, []
    t = before
    for i in reversed(pick):                        # from the end, so the earlier spans hold
        vs, ve = rows[i][2]
        t = t[:vs] + b'%d' % READ + t[ve:]
    # read back: the same articles in the same order, exactly the picked ones now read, the text the same length (one
    # digit for one digit), and the parsed section equal to the old one but for those flags
    rows2 = _rows(t)
    if [(a, f) for a, f, _ in rows2] != [(a, READ) for a, _, _ in rows] or len(t) != len(before):
        raise fl.FeatureError('verify_failed')
    d0, d1 = json.loads(before), json.loads(t)
    for r in d0[SCRIPT][fl.key(SEC)][INNER][K_ARTICLES]:
        r[K_FLAGS] = READ
    if d0 != d1:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t)
    out = s.build()
    heistprep._others_unchanged(b, out, SEC, t)
    return out, [{'what': 'news', 'label': 'Unread news articles', 'from': len(pick), 'to': 0, 'read': len(pick)}]
