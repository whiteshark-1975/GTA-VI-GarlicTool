# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Remove owned clothing (1.52.0, issue #129; Save Garage feature module, the Wardrobe and gear section; EXPERIMENTAL,
not tested on a PS5).

WHY
  A save that got every garment (Unlock all clothing, Add everything, or another editor) can leave a mission nothing to
  give or sell: Thrillbillies' "Buy a new outfit at the merch stall" found the whole stall owned (TempleKa, #129). This
  lets a player mid-playthrough take garments back out of Lucia's or Jason's wardrobe, picked one by one or all at once,
  instead of going back to an old backup.

WHAT IT CHANGES
  Only wardrobe rows: items.remove_garments takes out each picked garment's row (wardrobe list 4, under the wardrobe
  container, nothing under it, not worn), renumbers Items, keeps every other token as the game wrote it, checks the
  result value by value and checks the text outside the edited inventories is unchanged. The unlock lists are left as
  they are: an unowned garment is at 0, 2, 14 or 15 in game-written saves (weaponunlocks.py, GARMENTS), so its state
  doesn't say whether it is owned.

STORY GARMENTS (1.53.0, issue #129: in 1.52.0 every story garment was kept, the Mud Club stall's 44 among them, so the
  feature couldn't do what it was made for; TempleKa found it)
  A story garment the story only sells is removed like any other: the catalogue marks these "shop" (itemcatalog.py,
  tools/gen_storyitems.py, REMOVABLE), today the Mud Club merch stall's 44 (Lucia 23, Jason 21). The story gives none of
  them and no mission or scene dresses a character in them, so taking one out puts it back on the stall's shelf, which
  is what Thrillbillies' "Buy a new outfit at the merch stall" needs; a player past Thrillbillies loses only what they
  bought there. status lists them again under 'shop' ({'mudstall': [<8 hex>]}) for the page's Mud Club button.
  Every other story garment stays: the story gives it, and once given the game doesn't give it again, so a mission that
  needs it later (Bird in the Hand's wardrobe step, say) may stop.

NEVER REMOVED (status leaves them out; a pick of one is refused, not_offered, and nothing is written)
  * a garment tagged story that the story gives (tools/gen_storyitems.py), so every story garment but the "shop" ones;
  * a garment the character has on (EquippedFlags true; items.remove_garments refuses that too, garment_worn);
  * a garment one of the character's saved outfits holds (PlayerSavedOutfits, outfits.py), so no outfit loses a piece;
  * the armour vest (items.VEST_GARMENTS: World > armour has its own remove) and anything the catalogue doesn't call
    clothing for that character (body rows, saved-outfit slots, hair, cosmetics);
  * a row not laid out as the game writes a bought garment (another list, another parent, rows under it).

WORN BUT NOT MARKED WORN (1.58.0, 'wornFix'; items.py WORN NOW: olireed's T-shirt ticked as worn under a Hawaiian shirt
  after "add all clothes", and picking it left Jason shirtless)
  status lists under 'wornUnmarked' the garments the outfit the character has on holds (its IncludedKits) whose
  wardrobe rows are all not worn (EquippedFlags false): a pair the game never writes for clothing, left by a bulk add of
  1.57.0 or earlier when the story had dressed the character in a garment it hadn't given yet. {'wornFix': [who]} takes
  those rows out (items.remove_garments, as above), so the wardrobe is as the game wrote it before the add: the garment
  stays on, no longer listed. Story garments too (the story hadn't given it yet: had it, the game would have marked the
  row worn), but never one a saved outfit holds (that outfit would lose a piece) and never one with a row marked worn.
  Unlock all clothing gives it again once the character wears something else. Experimental, not tested on a PS5.

choice: {'remove': [{'owner': 'lucia' | 'jason', 'item': '<8 hex>'}, ...]} or {'all': ['lucia', 'jason']} (every
garment status offers for those characters, the Mud Club merch among them), or both; 'wornFix': ['lucia', 'jason']
too.
REFUSED (FeatureError, nothing written): bad_request, not_offered, items_layout, garment_worn, inventory_damaged,
verify_failed.
RISK: experimental (not tested on a PS5).
"""
import featurelib as fl
import guns
import items
import money
import outfits

FEATURE = 'removeClothing'
KEPT_WHY = ('story', 'worn', 'outfit', 'other')


def _outfit_garments(b):
    """{who: set of garment hashes its saved outfits hold}; {} for a character whose outfits can't be read (then nothing
    of theirs is offered: it can't be told which garments an outfit needs)."""
    try:
        t = fl.Save(b).text(outfits.SEC)
        spans = outfits._layout(t)
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {}
    out = {}
    for who in ('lucia', 'jason'):
        recs = outfits._slots(t, spans[who])
        out[who] = {int(g, 16) for rec in recs.values() for g, _ in outfits._what(rec)[2]}
    return out


def story_kept(item):
    """True for a garment tagged story that the story gives (kept); False for the story's 'shop' garments (the Mud Club
    stall's, removable) and for every garment not tagged story."""
    e = items.ITEMS.get(item) or {}
    return 'story' in e.get('tg', ()) and not e.get('shop')


def _clothing(item, who):
    c = items.ITEMS.get(item)
    return c is not None and c['l'] == 4 and items.WHO_CODE[who] in c['c'] and item not in items.VEST_GARMENTS


def _plan(inv, who, in_outfits):
    """(offered item hashes, {why: count} kept, kept item hashes) for one character's inventory."""
    v = guns._view(inv, who)
    wl = inv[items.K_WARDROBE]
    if not isinstance(wl, dict) or tuple(wl) != items.WARDROBE_COLUMNS:
        raise fl.FeatureError('items_layout')
    flags = items._column(wl[items.F])
    parents_in_use = {r['parent_guid'] for r in v['rows'] if r['parent_guid'] != r['guid']}
    offered, kept, kept_ids = set(), dict.fromkeys(KEPT_WHY, 0), set()
    for r in v['rows']:
        if r['list'] != 4 or not _clothing(r['item'], who):
            continue
        parent = v['by_guid'].get(r['parent_guid'])
        if story_kept(r['item']):
            kept['story'] += 1
        elif r['pos'] >= len(flags) or flags[r['pos']] is not False:
            kept['worn'] += 1
        elif r['item'] in in_outfits:
            kept['outfit'] += 1
        elif r['guid'] in parents_in_use or parent is None or parent['item'] != items.WARDROBE:
            kept['other'] += 1
        else:
            offered.add(r['item'])
            continue
        kept_ids.add(r['item'])
    # an item twice (two rows of one garment) goes with both rows, as remove_garments takes it; one of them kept keeps it
    return offered - kept_ids, kept, kept_ids


def _unmarked(inv, who, kits, in_outfits):
    """The garments (item hashes) of WORN BUT NOT MARKED WORN in one character's inventory: clothing whose kit is among
    `kits` (the outfit the character has on), each row of it in the wardrobe list under the wardrobe container with
    nothing under it and EquippedFlags false, and not in a saved outfit."""
    if not kits:
        return set()
    v = guns._view(inv, who)
    wl = inv[items.K_WARDROBE]
    if not isinstance(wl, dict) or tuple(wl) != items.WARDROBE_COLUMNS:
        raise fl.FeatureError('items_layout')
    flags = items._column(wl[items.F])
    parents_in_use = {r['parent_guid'] for r in v['rows'] if r['parent_guid'] != r['guid']}
    good, bad = set(), set()
    for r in v['rows']:
        if r['item'] not in kits:
            continue
        parent = v['by_guid'].get(r['parent_guid'])
        if (r['list'] == 4 and _clothing(r['item'], who) and r['item'] not in in_outfits and r['pos'] < len(flags)
                and flags[r['pos']] is False and r['guid'] not in parents_in_use and parent is not None
                and parent['item'] == items.WARDROBE):
            good.add(r['item'])
        else:
            bad.add(r['item'])
    return good - bad


def status(b):
    """{who: {'items': [<8 hex>], 'count', 'kept': {story, worn, outfit, other}, 'shop': {group: [<8 hex>]},
    'wornUnmarked': [<8 hex>]} | {'problem': code}}. Read only. 'shop': the offered story garments a mission's shop
    sells, by group ('mudstall'), only the groups with some. 'wornUnmarked': WORN BUT NOT MARKED WORN."""
    return {w: {k: v for k, v in p.items() if k != 'keptItems'} for w, p in _status(b).items()}


def _status(b):
    """status() with each character's kept item hashes too ('keptItems')."""
    try:
        _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {w: {'problem': 'items_layout'} for w, _, _ in items.CHARACTERS}
    worn_in = _outfit_garments(b)
    on = items.worn_kits(b)
    out = {}
    for who, _, nth in items.CHARACTERS:
        if who not in worn_in:
            out[who] = {'problem': 'outfits_layout'}
            continue
        try:
            offered, kept, kept_ids = _plan(invs[nth], who, worn_in[who])
            unmarked = _unmarked(invs[nth], who, on.get(who), worn_in[who])
        except fl.FeatureError as e:
            out[who] = {'problem': str(e)}
            continue
        except (IndexError, KeyError, TypeError):
            out[who] = {'problem': 'items_layout'}
            continue
        shop = {}
        for h in offered:
            g = items.ITEMS[h].get('shop')
            if g and 'story' in items.ITEMS[h]['tg']:
                shop.setdefault(g, []).append('%08x' % h)
        out[who] = {'items': sorted('%08x' % h for h in offered), 'count': len(offered), 'kept': kept,
                    'shop': {g: sorted(v) for g, v in shop.items()}, 'keptItems': kept_ids,
                    'wornUnmarked': sorted('%08x' % h for h in unmarked)}
    return out


def apply(b, choice):
    """Take the picked garments out (see the module docstring) -> (new bytes, log)."""
    if not isinstance(choice, dict) or not choice or set(choice) - {'remove', 'all', 'wornFix'}:
        raise fl.FeatureError('bad_request')
    picks, every, fix = choice.get('remove', []), choice.get('all', []), choice.get('wornFix', [])
    if (not isinstance(picks, list) or not isinstance(every, list) or not isinstance(fix, list)
            or any(w not in items.NTH for w in every + fix)):
        raise fl.FeatureError('bad_request')
    want = {}
    for e in picks:
        if not isinstance(e, dict) or set(e) != {'owner', 'item'} or e['owner'] not in items.NTH:
            raise fl.FeatureError('bad_request')
        want.setdefault(e['owner'], set()).add(items._hex(e['item']))
    if not want and not every and not fix:
        return b, []
    st = _status(b)
    targets = {}
    for who in set(want) | set(every) | set(fix):
        info = st.get(who) or {}
        if 'problem' in info:
            raise fl.FeatureError('items_layout' if info['problem'] == 'outfits_layout' else info['problem'])
        offered = {int(h, 16) for h in info['items']}
        for h in want.get(who, ()):
            if h in offered:
                continue
            if not _clothing(h, who):
                raise fl.FeatureError('not_offered', '%s is not clothing %s can have: only clothing is removed'
                                      % (items._what(h), items.NAME[who]))
            if story_kept(h):
                raise fl.FeatureError('not_offered', '%s is kept: the story gives it, and the game won\'t give it again, '
                                      'so a mission that needs it could stop' % items._what(h))
            if h in info['keptItems']:
                raise fl.FeatureError('not_offered', '%s is kept: it is being worn, in a saved outfit, or not stored the '
                                      'way the game stores a bought garment' % items._what(h))
            # else: not owned (gone already, or never had it): nothing to do
        unmarked = {int(h, 16) for h in info.get('wornUnmarked', ())} if who in fix else set()
        targets[who] = (offered if who in every else set()) | (want.get(who, set()) & offered) | unmarked
    targets = {w: hs for w, hs in targets.items() if hs}
    if not targets:
        return b, []
    s = fl.Save(b)
    t2, removed = items.remove_garments(s.text(money.SEC_INV), targets)
    if not removed:
        return b, []
    s.set_text(money.SEC_INV, t2)
    out = s.build()
    fixed = {w: sorted('%08x' % h for h in set(hs) if '%08x' % h in st[w].get('wornUnmarked', ()) and w in fix)
             for w, hs in removed.items()}
    log = [{'what': 'items', 'label': 'Clothing removed (%s)' % items.NAME[w], 'from': '', 'to': len(set(hs)),
            'character': w, 'removed': {'clothing': len(set(hs))}, 'rows': len(hs),
            **({'step': 'wornFix', 'wornFix': fixed[w], 'experimental': True} if fixed[w] else {})}
           for w, hs in sorted(removed.items())]
    log[0]['bytes'] = len(out) - len(b)
    return out, log
