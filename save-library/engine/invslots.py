# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Inventory slots: what takes a character's Items entries, and a cleanup of rows the game never uses (1.57.1; Save
Garage feature module, the Wardrobe and gear section's Tools & hair; the cleanup is EXPERIMENTAL, not tested on a PS5).

WHY
  sviviid (Discord, 1.56.0 and 1.57.0): Lucia had 5,891 Items entries, past the 5,792 Save Garage writes
  (money.item_cap), so every add was refused, a car for Jason too (the vehicles of both characters are in her
  inventory, garage.VEHICLES_NOTE), and the page only said to remove owned clothing she doesn't use. Nothing said what
  the 5,891 were, so there was no telling whether clothing could ever make enough room.

WHAT IT READS (status, read only)
  Per character, every row of its inventory sorted into the group it hangs under (GROUPS): clothing (garments under
  the wardrobe), looks (the wardrobe's other rows: hair, make-up, tattoos, nail polish, piercings, the body and saved
  outfit rows), weapons (the weapon container: guns, their kits, parts and finishes), vehicles (the property storages and
  the vehicle list: every vehicle and property of both characters, so Lucia's only), money (the bank accounts and the
  wallet) and other (pocket items, collectibles, phone and the rest). Rows are counted, not Items entries; in every
  save the inventory checks accept the two are the same (guns._view refuses an Items list that isn't one entry a row).

THE CLEANUP (apply, choice {'bankRows': ['lucia']}; experimental)
  Only rows the game is shown never to use, and none a player sees as an item: the money rows after the first under
  checking's own BuckMe boxes other than the 85,000 box (money.CHECKING_BOXES). The game spends only a box's first row
  and its spendable balance (stat 262) counts only those (money.py, from the game-written mega save and "100%" save);
  saves passed around with a "$1,000,000,000" bank hold 665 to 1,329 of them under the $1,500,000 box (BuckMe shows them
  as a "$1,000,000,000 limit"), all in Lucia's inventory. A bank edit already empties them (money._set_account); this
  sets the bank to what it holds without them (money.patch, which keeps the stats and the ledger in step) and then takes
  the emptied rows out (money._remove_rows, as the BuckMe repair takes out boxes), so BuckMe shows the money the game
  can spend. Offered only when the bank has no extra 85,000 stacks and no Family Savings boxes under it (their own
  edits handle those). Never touched: clothing, story items, anything worn or in a saved outfit, weapons, vehicles.
REFUSED (FeatureError, nothing written): bad_request, not_offered (nothing to clean for that character), verify_failed.
RISK: experimental (not tested on a PS5).
"""
import featurelib as fl
import guns
import items
import money

FEATURE = 'slotsCleanup'
GROUPS = ('clothing', 'looks', 'weapons', 'vehicles', 'money', 'other')
J = money.joaat
MONEY_ROOTS = frozenset({J('bank_checking'), J('bank_savings'), J('wallet'), money.PENDING_ACCOUNT})
VEHICLE_ROOTS = frozenset({money.PROPERTY_STORAGE, J('property_storage_impound')})
OWN_BOXES = frozenset(box for box, _, _ in money.CHECKING_BOXES) - {money.STACK_BOX}


def _groups(inv, who):
    """{group: rows} for one character's inventory (guns._view's checks first: FeatureError)."""
    v = guns._view(inv, who)
    by_guid = v['by_guid']
    memo = {}

    def group(r):
        path, g = [], r
        while True:
            if g['item'] == items.WARDROBE and g is not r:
                out = 'wardrobe'
            elif g['guid'] in memo:
                out = memo[g['guid']]
            elif g['guid'] == v['container']:
                out = 'weapons'
            elif g['item'] in MONEY_ROOTS or g['slot'] == money.BANKS_SLOT:
                out = 'money'
            elif g['item'] in VEHICLE_ROOTS or g['list'] == 2:
                out = 'vehicles'
            else:
                path.append(g)
                up = by_guid.get(g['parent_guid'])
                if up is not None and up['guid'] != g['guid'] and len(path) < 64:
                    g = up
                    continue
                out = 'other'
            break
        for x in path:
            if out != 'wardrobe':                     # the wardrobe's own row isn't under it
                memo[x['guid']] = out
        return out

    n = dict.fromkeys(GROUPS, 0)
    for r in v['rows']:
        k = group(r)
        if k == 'wardrobe':
            k = 'clothing' if (items.ITEMS.get(r['item']) or {}).get('k') == 'clothing' else 'looks'
        n[k] += 1
    return n, len(v['items'])


def _bank_plan(b):
    """{nth: (scan item, [extra row indices], their money)} for each inventory whose bank can be cleaned."""
    info = money.scan(b)
    ents, secs, _, _, _ = money._load(b)
    txt = secs[money._sec(ents, money.SEC_INV)]
    out = {}
    for it in info['items']:
        if it['kind'] != 'bank' or it['inv'] not in (0, 1) or not it.get('extraRows'):
            continue
        if it.get('stacks') or it.get('foreignBoxes'):
            continue                                  # the 85,000 stacks and the old Savings boxes have edits of their own
        v = money._inventory(txt, it['inv'])
        boxes = money._account(v, 'bank') or []
        rows = [r for x in boxes if x['box'] in OWN_BOXES for r in x['rows'][1:]]
        if any(money._children(v, r) for r in rows):
            continue                                  # only bare money rows are taken out
        out[it['inv']] = (it, rows, sum(v['qty'][r] for r in rows))
    return out


def status(b):
    """{who: {'items', 'cap', 'groups': {group: rows}, 'bankRows' (rows the cleanup takes out, 0 if none),
    'bankNow', 'bankAfter' (what BuckMe shows now and after it)} | {'problem': code}}. Read only."""
    try:
        _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {w: {'problem': 'items_layout'} for w, _, _ in guns.CHARACTERS}
    try:
        bank = _bank_plan(b)
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        bank = {}
    out = {}
    for who, _, nth in guns.CHARACTERS:
        try:
            groups, n = _groups(invs[nth], who)
        except fl.FeatureError as e:
            out[who] = {'problem': 'items_layout' if str(e) == 'guns_layout' else str(e)}
            continue
        except (IndexError, KeyError, TypeError):
            out[who] = {'problem': 'items_layout'}
            continue
        c = {'items': n, 'cap': money.item_cap(n), 'groups': groups, 'bankRows': 0}
        if nth in bank:
            it, rows, extra = bank[nth]
            c.update(bankRows=len(rows), bankNow=it['value'], bankAfter=it['value'] - extra)
        out[who] = c
    return out


def apply(b, choice):
    """choice: {'bankRows': ['lucia' | 'jason']} -> (new bytes, log). See the module docstring."""
    if not isinstance(choice, dict) or set(choice) - {'bankRows'} or not isinstance(choice.get('bankRows', []), list):
        raise fl.FeatureError('bad_request')
    whos = choice.get('bankRows') or []
    if any(w not in guns.NTH for w in whos):
        raise fl.FeatureError('bad_request')
    log = []
    for who in sorted(set(whos), key=lambda w: guns.NTH[w]):
        nth = guns.NTH[who]
        try:
            plan = _bank_plan(b).get(nth)
        except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
            plan = None                                # a bank this can't read: nothing offered for it
        if plan is None:
            raise fl.FeatureError('not_offered', '%s has no bank rows the game never uses' % guns.NAME[who])
        it, rows, extra = plan
        n0 = money.item_counts(b).get(nth)
        target = it['value'] - extra
        if extra:                                      # the money in them goes, as a bank edit to that amount takes it
            # (the bank edit may first give an own box that has none its money row, a few rows at most, and the
            # cleanup takes far more out, so it may go past the cap for that step: verified below)
            floor = dict(money._EDIT_START.get() or {})
            floor[who] = max(floor.get(who, 0), n0 + len(rows))
            with money.edit_start(floor):
                b, _ = money.patch(b, [{'inv': nth, 'idx': it['idx'], 'value': it['value'], 'newValue': target}])
            again = _bank_plan(b).get(nth)
            if again is None or again[2] or len(again[1]) != len(rows):
                raise fl.FeatureError('verify_failed')
            rows = again[1]
        n1 = money.item_counts(b).get(nth)
        s = fl.Save(b)
        s.set_text(money.SEC_INV, money._remove_rows(s.text(money.SEC_INV), nth, rows))
        out = s.build()
        after = next((x for x in money.scan(out)['items'] if x['kind'] == 'bank' and x['inv'] == nth), None)
        n2 = money.item_counts(out).get(nth)
        if after is None or after.get('extraRows') or after['value'] != target or n2 != n1 - len(rows) or n2 >= n0:
            raise fl.FeatureError('verify_failed')
        log.append({'what': 'items', 'step': FEATURE, 'character': who, 'from': n0, 'to': n2,
                    'rows': len(rows), 'bankFrom': it['value'], 'bankTo': target, 'experimental': True,
                    'label': 'Unused bank rows taken out (%s): %s inventory slots freed' % (guns.NAME[who], format(n0 - n2, ','))})
        b = out
    return b, log
