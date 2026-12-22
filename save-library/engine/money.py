# Save Garage - Copyright (C) 2026 CoreyLyu76 (gta6-save-editor) and NotHGM - GNU GPL v3; NotHGM's parts also carry
# the additional terms in NOTICE. See LICENSE.
"""Read and edit money in decrypted GTA VI JSAV saves.

How money is stored (each part checked on a real PS5, November 2026):

  Inventories[n] (n = 0 / 1, the two protagonists) have a main list of six parallel arrays:
    Guids / ParentGuidIndices / ItemIds / SlotIds / Quantities / EquippedFlags
  ParentGuidIndices index into ParentGuids; ParentGuids[index] is the parent item's Guid.
  Every row must also be registered in the Items array as (row << 4) | 1; the game ignores unregistered rows.

  Money is the item currency_cash and its quantity is the amount. It sits in a money box, and boxes hang under an account:

    bank_checking - money box - currency_cash      checking
    bank_savings  - money box - currency_cash      Family Savings; the game adds a box for each savings goal
    wallet        - money box - currency_cash      cash (slot slotid_currency_cash_20000)

  The game's limit is the total capacity of the boxes: an amount above it is cut back when the save loads.
  Item and slot ids are joaat hashes of their names.

  Checking (BuckMe) has boxes of its own, which the game adds as the story raises the limit, one per tier:
  0x26457c8e (15,000: STANDARD, $15,000), 0x33894998 (85,000: SILVER, $100,000), 0x00fc0216 (400,000: GOLD, $500,000)
  and 0xdb44180c (1,500,000: BLACK, $2,000,000, the game's own top limit). The game fills them in that order
  when money comes in and empties them in that order when money goes out, and spends only each box's first money row.
  Only money in these boxes counts as BuckMe funds:
  the balance the game spends from (and writes to stat 262) leaves out any other box under checking, while the BuckMe
  app still shows it. So checking stays within the capacity of its own boxes. The 85,000 box can also take extra 85,000
  stacks (money rows under it), which BuckMe shows in the balance, but they may not be spendable (see STACK_BOX), so
  they are only written when a change asks for them. The large 400,000 / 500,000 / 1,000,000
  boxes belong to Family Savings, and earlier versions that put them under checking made money that shows but cannot
  be spent (GitHub issue #3). Editing the bank now empties such boxes and puts the money in checking's own boxes.

  Three mirrors must change too or the numbers disagree: the stats block (moneyownednowbank 262 checking,
  moneyownednow 274 cash plus checking, moneyownednowsavings 275 Family Savings and moneyownednowpocket 265 cash, each
  a row per protagonist), the last checking-ledger entry and the last savings-ledger entry. Checking is one account
  shared by both protagonists: its ledger is one running balance, so the mirror is the last entry of either of them.
  A protagonist's stats rows are found by their owner, never by their value: Lucia and Jason can hold the same amount.
"""
import contextlib, contextvars, json, struct, uuid


def joaat(name):
    h = 0
    for c in name.encode():
        h = (h + c) & 0xffffffff; h = (h + (h << 10)) & 0xffffffff; h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff; h ^= h >> 11
    return (h + (h << 15)) & 0xffffffff


MONEY_CAT = joaat('currency_cash')                      # 2084597891
BANKS_SLOT = joaat('slotid_banks')                      # slot bank accounts (checking, savings, pending, frozen) sit in
BOX_SLOT = joaat('slotid_currency_cash_container')      # slot a money box takes under an account
CASH_SLOT = joaat('slotid_currency_cash_20000')         # 4163145158
PENDING_ACCOUNT = 0x72151ac3                            # BuckMe pending account under slotid_banks (holds currency_cash directly)
PENDING_SLOT = joaat('slotid_currency')                 # 0xce548cf5: slot used by currency_cash under PENDING_ACCOUNT
PENDING_MAX_ENTRIES = 100                               # cap on queued ledger entries (same size the checking ledger keeps)
# A pending change with 'stacks': True (experimental, 1.52.0) goes past chunkSize x PENDING_MAX_ENTRIES up to BANK_CEILING:
# _pending_chunks then writes chunks larger than half the BuckMe limit, still at most PENDING_MAX_ENTRIES of them.
CASH_MAX = 20000
PROPERTY_STORAGE = joaat('property_storage')            # holds the safehouse bed-stash cash boxes (10 x $20,000)
# The box under property_storage seen holding stashed cash in game-written PS5 saves; filled first when starting empty.
STASH_PREFERRED_BOX = 0xf03af3b9
# The three large boxes (box item, money slot, capacity): Family Savings' third to fifth boxes, one numbered family with
# its first two. Under checking they show in the BuckMe app but the game does not spend from them (issue #3).
BIG_BOXES = ((0xa61b8949, joaat('slotid_currency_cash_400000'), 400000),
             (0x6ab81283, joaat('slotid_currency_cash_500000'), 500000),
             (0x88e64edf, joaat('slotid_currency_cash_1000000'), 1000000))
# Checking's own boxes in the game's fill order (box item, money slot, capacity), one added per BuckMe tier. The slot
# names are unknown, the ids come from game-written saves. 15,000 is exact (the box sits full at 15,000). 85,000 is the
# capacity known so far (a PS5 kept it). The last two are the game's own limits: its texts raise the limit to $500,000
# at GOLD and $2,000,000 at BLACK, so 15,000 + 85,000 + 400,000 + 1,500,000. A save with the fourth box full (the
# mega save shared by slaysohard on Discord, and the "100%" save, both re-saved by the game) has its money in slot
# 0x33aff5cf, and the game's own spendable figure (stat 262) counts the third box's 400,000 and exactly 1,500,000 of
# the fourth: the first row of each box (plus the 0x72151ac3 money, not an own box). A box that already holds more
# in its first row counts as that much. Only the 85,000 box takes stacks (STACK_BOX): rows after the first under the
# other own boxes are never spent (those two saves have 665 and 666 under the fourth, which BuckMe shows as a
# "$1,000,000,000 limit"), so any bank edit empties them, and none is ever added.
CHECKING_BOXES = ((0x26457c8e, 0x006854cf, 15000),
                  (0x33894998, 0x81cc2559, 85000),
                  (0x00fc0216, 0x9e5f7b71, 400000),
                  (0xdb44180c, 0x33aff5cf, 1500000))
TIERS = ('standard', 'silver', 'gold', 'black')         # the highest own box the save has: BuckMe's tier (read only)
# Checking's 85,000 box takes any number of stacks: every money row under it holds up to 85,000 and the game counts them
# all, in the balance and in the limit. GarlicSaves' GTA VI editor fills a bank this way (reported tested in game), but
# no game-written save seen so far has a second row under the box, and Save Garage's stacks were never tested on a PS5:
# a player on 1.30.0 with about $2,000,000 in the bank couldn't make a phone payment with them (GitHub issue #8). So they
# may not be spendable: scan's 'max' is the own boxes, and patch only goes past them, up to 'maxStacks', for a change
# that asks with 'stacks': True. Every new row needs an Items entry; the extra stacks keep the inventory under 4,095
# (ITEM_LIMIT, once taken for the Items array's size), with ITEM_RESERVE entries left free for items the game adds later. BANK_CEILING keeps the signed 32-bit
# ledger and stats far from overflowing. Rows emptied by a lower balance stay in place (at 0) and are filled again first.
STACK_BOX, STACK_SLOT, STACK_MAX = 0x33894998, 0x81cc2559, 85000
# At most STACK_CAP extra stacks count toward the limit. A player who filled the bank to $273,630,000 (its own $100,000
# and 3,218 stacks) found the game nearly froze whenever it paid, buying or customising a weapon, until the bank went
# back to its own boxes (GitHub issue #21); a PS5 with 12 stacks ($1,000,000) ran normally. Stacks past the cap that a
# save already has (versions up to 1.32.0 made them) don't count, so any edit of such a bank brings it under the cap,
# and the rows it no longer needs are emptied.
STACK_CAP = 100
ITEM_LIMIT, ITEM_RESERVE = 4095, 300
# What the item budget rests on (pull request #89, xrb936): the game itself wrote 4,850 for Lucia (a PS5 manual save and
# Autosave after in-game weapon purchases, in a playthrough edited before; the game read and wrote them again), and a
# save the editor filled to 5,328 with the missing weapon equipment loaded and played on that player's PS5. Before
# 1.45.0 the budget was 4,422, the most then seen in a game-written save. A second player's PS5 agrees (pull request
# #103, Flailes, superseded by #89): a save filled to 5,198 Items entries for Lucia and 4,927 for Jason with every
# catalogue garment was loaded, played and written by the game twice, keeping every garment (5,198 / 4,929, then
# 5,198 / 4,931). Past ITEM_LIMIT an inventory is over the usual size, not damaged; the Wardrobe's "Unlock all clothing"
# still stops at ITEM_LIMIT, and the extra bank stacks keep to ITEM_LIMIT less ITEM_RESERVE.
# ITEM_SEEN: the most the game itself is known to have written for one character: 5,492 for Lucia in a fresh PS5 save
# nobody had edited (Discord, heraizen, 7 Dec 2026). 1.55.0 refused every edit of that save that touched her inventory
# (5,492 + 0 > 5,328, even for a bank amount): a save is never refused for the items it already has.
# ITEM_MAX: the most shown to load on a PS5. A save the game wrote is one it loads, so it is ITEM_SEEN now.
# ITEM_HEADROOM: how far past ITEM_MAX an edit may fill an inventory (item_cap). Past ITEM_MAX, or past what the
# character has when that is more, is past anything a PS5 is known to have loaded, so the page marks it Experimental and
# the edit's log says so (savedit.item_note). 300 is what the editor always kept free for the game's own items, and less
# than the 478-entry step past the game's own count (4,850 to 5,328) that loaded on a PS5 in #89. The cap is fixed, not
# 300 past whatever a save has, so edits made one after another without the game loading the save in between can't
# keep raising it; a save past it (the game's own, or another editor's) keeps what it has and every edit that adds
# nothing, and adds go through again once there is room. Nothing so far points at a hard limit in the game: Items
# entries are (row << 4) | 1, and 5,492 is already past the 4,095 a 16-bit entry would hold; the GUIDs are checked on
# their own (guid_overflow).
ITEM_SEEN = 5492
ITEM_MAX = ITEM_SEEN
ITEM_HEADROOM = 300


# 1.57.1 (sviviid, Discord): Lucia at 5,891, over the cap, removed her unused garments and added a car for Jason in the
# same edit, and the edit was refused: the Garage's check ran before the removal, against her 5,891, so the save never
# went through and the count never went down. Now savedit.apply takes the removals out first, and an edit may leave an
# inventory with as many Items entries as it had when the edit began (EDIT_START, set by savedit.apply for the whole
# edit) when that is more than the cap: removing 100 garments makes room for 100 rows of a car in the same edit, while
# an edit that only adds still can't take a save past the cap or past what it had.
_EDIT_START = contextvars.ContextVar('sg_item_edit_start', default=None)


@contextlib.contextmanager
def edit_start(counts):
    """For the edit inside the block: {'lucia' | 'jason': Items entries when the edit began} (item_cap's floor)."""
    tok = _EDIT_START.set(dict(counts or {}))
    try:
        yield
    finally:
        _EDIT_START.reset(tok)


def _start(who):
    d = _EDIT_START.get()
    return (d or {}).get(who, 0) if who else 0


def item_cap(n, most=None, headroom=None, who=None):
    """The most Items entries an edit may leave a character's inventory with when it has n now: ITEM_MAX plus
    ITEM_HEADROOM, or n when that is more, so a save is never refused for what it has already, or what `who` had when the
    edit began (edit_start) when that is more still (most and headroom: a module's own copies, which the tests lower)."""
    most = ITEM_MAX if most is None else most
    return max(most + (ITEM_HEADROOM if headroom is None else headroom), n, _start(who))


def item_over(n, add, most=None, headroom=None, who=None):
    """True when adding `add` Items entries to an inventory of n passes item_cap. Adding none never does."""
    return add > 0 and n + add > item_cap(n, most, headroom, who)


def item_detail(who, n, add, most=None, headroom=None):
    """item_limit's detail, for the page (app.js problemOf) and a report: 'lucia: 5492 in use, 400 to add, at most 5792'."""
    return '%s: %d in use, %d to add, at most %d' % (who, n, add, item_cap(n, most, headroom, who))


def _who(nth):
    return ('lucia', 'jason')[nth] if nth in (0, 1) else None


def _item_limit(nth, n, add):
    """SaveError('item_limit') with item_detail's detail, for the inventory nth (0 Lucia, 1 Jason)."""
    e = SaveError('item_limit')
    e.detail = item_detail(_who(nth) or 'inventory %d' % nth, n, add)
    return e


def item_counts(b):
    """{nth: Items entries} of each character inventory of save bytes b; {} when the inventory section can't be read."""
    try:
        ents, secs, _, _, _ = _load(b)
        invs = json.loads(secs[_sec(ents, SEC_INV)])['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41']
        return {i: len(_data(inv.get(K_ITEMS))) for i, inv in enumerate(invs) if isinstance(inv, dict)}
    except Exception:                                   # a part that can't read the save refuses it on its own
        return {}
BANK_CEILING = 999999999
# Family Savings' boxes. Under checking (where only earlier versions of this editor put them) the game does not spend from them.
SAVINGS_BOXES = {0xcfefdcf1, 0xb84a2da6} | {box for box, _, _ in BIG_BOXES}
ACCOUNTS = {
    'bank': (joaat('bank_checking'), CHECKING_BOXES),
    'savings': (joaat('bank_savings'), ((0xcfefdcf1, joaat('slotid_currency_cash_5000'), 5000),
                                        (0xb84a2da6, joaat('slotid_currency_cash_95000'), 95000)) + BIG_BOXES),
}
# The money stats in the stats' int64 group, one row per protagonist (owner 1 Lucia, 2 Jason: inventories 0 and 1):
# each name and the base index it has in every save seen. 274 is 262 plus that protagonist's cash (265) in the game's
# own saves (research_scratch/megasave/notes/money-outfits-body.md). A save's base-name table says where each name is
# (money_bases); the index here is the fallback for a save whose table doesn't name it.
STAT_CASH, STAT_CHECKING, STAT_CASH_PLUS_CHECKING, STAT_SAVINGS = 265, 262, 274, 275
STAT_STASH = 266
MONEY_STATS = {'cash': ('moneyownednowpocket', STAT_CASH), 'checking': ('moneyownednowbank', STAT_CHECKING),
               'combined': ('moneyownednow', STAT_CASH_PLUS_CHECKING), 'savings': ('moneyownednowsavings', STAT_SAVINGS)}
STASH_STAT = ('moneyownednowstash', STAT_STASH)
K_STAT_NAMES = '$0x50983a95'                            # the stats' base-name table (joaat hashes)
SEC_INV, SEC_STAT, SEC_LEDGER = 0xd3f59a5e, 0x0635cbd9, 0x6296c122
K_MAIN, K_GUID, K_PARENT, K_ITEM, K_SLOT, K_QTY, K_FLAG = '$0xfc8f2620', '$0xb4bfeab1', '$0xc5730137', '$0xbe8e255c', '$0x12ae4287', '$0xe3fead7a', '$0x63b44f39'
K_ITEMS, K_PARENTS = '$0xabb1e011', '$0xd558e4da'
K_SUBLISTS = ('$0x6ebbccb1', '$0xc500ddf4', '$0x9098d12e', '$0x1085013f')
LEDGER_PENDING, LEDGER_CHECKING, LEDGER_SAVINGS = '$0x92a8e532', '$0x1e1e8a08', '$0xf4a14422'
K_ENTRY, K_OWNER, K_DELTA, K_BALANCE = '$0x9d8e7980', '$0x6d0bd92f', '$0xa662d8be', '$0x818f6f6d'
K_PENDING_UUID = '$0x1d8ea5ae'
PENDING_ZERO_ENTRY = (
    b'{"$0x9d8e7980":0,"$0x6d0bd92f":0,"$0xf0e40798":{"$data":"0x00000000"},"$0x37f7ebed":{"$data":"0x00000000"},'
    b'"$0xd876c338":{"$data":"0x00000000"},"$0xcfcdc72c":0,"$0x706a1287":0,"$0xa662d8be":0,"$0x818f6f6d":0,'
    b'"$0x1d8ea5ae":{"$data":"00000000-0000-0000-0000-000000000000"}}'
)


class SaveError(Exception):
    pass


def _load(b):
    if b[:4] != b'JSAV':
        raise SaveError('not_jsav')
    n = sum(struct.unpack_from('<II', b, 8))
    ents = [list(struct.unpack_from('<IIIII', b, 16 + 20 * i)) for i in range(n)]
    secs = [b[e[3]:e[3] + e[4]] for e in ents]
    gaps = [b[ents[i][3] + ents[i][4]:ents[i + 1][3]] for i in range(n - 1)]
    end = ents[-1][3] + ents[-1][4]
    return ents, secs, gaps, b[:ents[0][3]], b[end:end + 4]


def jsav_padding(body_end):
    """The zero bytes the game writes after the JSON, which ends at body_end: a NUL, then 1 to 16 more up to the next
    16-byte boundary, 2 to 17 in all. All 22 game-written saves checked (PS5, every alignment they have) end this way:
    16 zero bytes when the JSON ends on a 16-byte boundary, where earlier versions wrote none and a slot was reported
    unreadable (HelloMoon-1, pull request #42), and 17 when it ends one byte before one."""
    return bytes(2 + (-(body_end + 2)) % 16)


def repad(b):
    """b ending where its JSON does, with jsav_padding after it in place of the zero bytes it had there (for a file on
    its own: the minimum length _rebuild keeps belongs to the file an edit started from)."""
    ents, _, _, _, tail = _load(b)
    end = ents[-1][3] + ents[-1][4] + len(tail)
    return b[:end] + jsav_padding(end)


# Sections _rebuild has seen parse ({hash(text): [texts]}), so a section an edit left as it was isn't parsed again by
# every module that rebuilds the file (1.53.0, speed: a big edit rebuilt the whole save a dozen times, a second of
# json.loads). A text counts only when it is byte for byte one that parsed; at most PARSED_MAX bytes are kept.
_PARSED, _PARSED_BYTES = {}, [0]
PARSED_MAX = 64 << 20


def _parses(s):
    """json.loads(s) as a check (ValueError when s isn't JSON), skipped for a text already seen to parse."""
    if not isinstance(s, bytes):
        json.loads(s)
        return
    k = hash(s)
    seen = _PARSED.get(k)
    if seen is not None and s in seen:
        return
    json.loads(s)
    if _PARSED_BYTES[0] + len(s) > PARSED_MAX:
        _PARSED.clear()
        _PARSED_BYTES[0] = 0
    _PARSED.setdefault(k, []).append(s)
    _PARSED_BYTES[0] += len(s)


def _rebuild(head, ents, secs, gaps, tail, min_len):
    out = bytearray(head)
    for i, s in enumerate(secs):
        _parses(s)
        ents[i][3], ents[i][4] = len(out), len(s); out += s
        if i < len(secs) - 1:
            out += gaps[i]
    out += tail
    for i, e in enumerate(ents):
        struct.pack_into('<IIIII', out, 16 + 20 * i, *e)
    out += jsav_padding(len(out))
    if len(out) < min_len:
        out += b'\0' * (min_len - len(out))
    return bytes(out)


def _sec(ents, h):
    for i, e in enumerate(ents):
        if e[0] == h:
            return i
    raise SaveError('layout_changed')


# ---- edit bytes in place instead of re-serialising JSON: the game is format-sensitive, so the original text stays as it was ----

def _main(txt, nth):
    """Start of the nth inventory's main list."""
    p = txt.index(b'"$0x789bdd41":')
    for _ in range(nth + 1):
        p = txt.index(b'"%s":' % K_MAIN.encode(), p + 1)
    return p


def _array_end(txt, nth, key):
    """Position of the closing bracket of the first `key` array in the nth inventory, from the main list on."""
    return txt.index(b']', txt.index(b'"%s":' % key.encode(), _main(txt, nth)))


def _append(txt, nth, key, value):
    e = _array_end(txt, nth, key)
    return txt[:e] + b',' + value + txt[e:]


def _set(txt, span, idx, old, new):
    it = txt[span[0]:span[1]].split(b',')
    if it[idx] != str(old).encode():
        raise SaveError('verify_failed')
    it[idx] = str(new).encode()
    return txt[:span[0]] + b','.join(it) + txt[span[1]:]


def _qty_span(txt, nth):
    e = _array_end(txt, nth, K_QTY)
    return txt.rindex(b'[', 0, e) + 1, e


def _stat_span(txt):
    p = txt.index(b'"$0x97232209":'); p = txt.index(b'"$0x450ce2f0":', p)
    s = txt.index(b'[', p) + 1
    return s, txt.index(b']', s)


def _ledger_set(txt, list_key, entry_id, delta, balance, new_delta, new_balance):
    s = txt.index(b'"%s":[' % list_key.encode()); e = txt.index(b']', s)
    k = txt.rfind(b'"%s":%d,' % (K_ENTRY.encode(), entry_id), s, e)
    old = b'"%s":%d,"%s":%d}' % (K_DELTA.encode(), delta, K_BALANCE.encode(), balance)
    k = txt.find(old, k, e) if k >= 0 else -1
    if k < 0:
        raise SaveError('ledger_not_found')
    return txt[:k] + b'"%s":%d,"%s":%d}' % (K_DELTA.encode(), new_delta, K_BALANCE.encode(), new_balance) + txt[k + len(old):]


def _pending_entry_bytes(entry_id, owner_id, delta, uid):
    return (
        b'{"$0x9d8e7980":%d,"$0x6d0bd92f":%d,"$0xf0e40798":{"$data":"0x00000000"},'
        b'"$0x37f7ebed":{"$data":"0x00000000"},"$0xd876c338":{"$data":"0x00000000"},'
        b'"$0xcfcdc72c":0,"$0x706a1287":0,"$0xa662d8be":%d,"$0x818f6f6d":-1,'
        b'"$0x1d8ea5ae":{"$data":"%s"}}'
    ) % (entry_id, owner_id, delta, uid.encode('ascii'))


def _pending_chunks(amount, chunk_size, max_entries=PENDING_MAX_ENTRIES):
    """Split amount into positive chunks of at most chunk_size (at most max_entries chunks)."""
    if amount <= 0:
        return []
    step = max(1, chunk_size, -(-amount // max_entries))
    n = -(-amount // step)
    return [step] * (n - 1) + [amount - step * (n - 1)]


def _is_pending_active(entry):
    return isinstance(entry, dict) and entry.get(K_DELTA, 0) > 0 and entry.get(K_BALANCE) == -1


def _is_pending_placeholder(entry):
    return (isinstance(entry, dict) and entry.get(K_ENTRY, 0) == 0
            and entry.get(K_DELTA, 0) == 0 and entry.get(K_BALANCE, 0) == 0)


def _ledger_set_pending(txt, target, chunk_size, pend_info):
    """Replace the ScriptBankLedger pending queue ($0x92a8e532) in place so its chunks sum to target.
    When target is 0, preserves any completed non-active entries verbatim (or writes the game's single all-zero
    placeholder when none remain). When raising above an active queue whose active entries sum to old, keeps the whole
    existing queue verbatim and appends new chunks when the combined entry count stays within PENDING_MAX_ENTRIES;
    otherwise rebuilds active chunks of at most chunk_size while keeping as many completed non-active entries as fit."""
    import featurelib as fl                     # imported here: featurelib imports this module
    try:
        arr_s, arr_e = fl.walk(txt, '$0x24d043f2', fl.key(SEC_LEDGER), '$0x45a134ec', LEDGER_PENDING)
        raw_els = [txt[a:z] for a, z in fl.elements(txt, arr_s)]
    except fl.FeatureError:
        raise SaveError('ledger_not_found')
    inner_s, e = arr_s + 1, arr_e - 1
    non_active = []
    for raw in raw_els:
        ent = json.loads(raw)
        if not _is_pending_active(ent) and not _is_pending_placeholder(ent):
            non_active.append(raw)
    if target == 0:
        body = b','.join(non_active[-PENDING_MAX_ENTRIES:]) if non_active else PENDING_ZERO_ENTRY
        return txt[:inner_s] + body + txt[e:], 0
    existing = pend_info.get('active') or []
    existing_sum = sum(x[K_DELTA] for x in existing)
    next_id = pend_info.get('max_entry', 0) + 1
    owner_id = pend_info.get('owner', 0xc0000002)
    keep_raw = None
    rem = target
    if existing and target > existing_sum and existing_sum == pend_info.get('old', -1):
        extra = _pending_chunks(target - existing_sum, chunk_size, PENDING_MAX_ENTRIES)
        if len(raw_els) + len(extra) <= PENDING_MAX_ENTRIES and all(c <= chunk_size for c in extra):
            keep_raw = txt[inner_s:e]           # the whole existing queue verbatim: completed/placeholder entries too
            chunks = extra
            rem = 0
    if rem:
        chunks = _pending_chunks(target, chunk_size, PENDING_MAX_ENTRIES)
        keep_hist = non_active[-(PENDING_MAX_ENTRIES - len(chunks)):] if len(chunks) < PENDING_MAX_ENTRIES else []
        if keep_hist:
            keep_raw = b','.join(keep_hist)
    added = []
    for k, amt in enumerate(chunks):
        eid = next_id + k
        uid = str(uuid.uuid5(uuid.NAMESPACE_OID, 'save-garage:pending:%d:%d:%d' % (eid, amt, k)))
        added.append(_pending_entry_bytes(eid, owner_id, amt, uid))
    body = (keep_raw + b',' + b','.join(added)) if (keep_raw and added) else (keep_raw or b','.join(added))
    count = (len(existing) if not rem else 0) + len(added)
    return txt[:inner_s] + body + txt[e:], count


# ---- read ----

def _data(x):
    return (x.get('$data') or []) if isinstance(x, dict) else (x or [])


def money_bases(names):
    """{'cash', 'checking', 'combined', 'savings'} -> the base index of that money stat (MONEY_STATS) in a save whose
    base-name table is names: where the table has its name, else its usual index when the table doesn't reach that far
    (a save without the table, as the tests build), else None: the table names another stat there, so the save has
    no such stat and nothing is kept in step with it."""
    names = [h & 0xffffffff if isinstance(h, int) else None for h in names or ()]
    at = {}
    for i, h in enumerate(names):
        at.setdefault(h, i)
    return {k: at.get(joaat(name), usual if usual >= len(names) else None) for k, (name, usual) in MONEY_STATS.items()}


def stash_base(names):
    """Base index of moneyownednowstash in a save whose base-name table is names (same lookup rule as money_bases)."""
    names = [h & 0xffffffff if isinstance(h, int) else None for h in names or ()]
    at = {}
    for i, h in enumerate(names):
        at.setdefault(h, i)
    name, usual = STASH_STAT
    return at.get(joaat(name), usual if usual >= len(names) else None)


def _inventory(sec_txt, nth):
    inv = json.loads(sec_txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41'][nth]
    f = inv.get(K_MAIN) or {}
    v = {'guid': _data(f.get(K_GUID)), 'parent': _data(f.get(K_PARENT)), 'item': _data(f.get(K_ITEM)), 'slot': _data(f.get(K_SLOT)),
         'qty': _data(f.get(K_QTY)), 'parents': _data(inv.get(K_PARENTS))}
    v['items_n'] = len(_data(inv.get(K_ITEMS)))
    v['used'] = set(v['guid']) | set(v['parents'])
    for k in K_SUBLISTS:
        v['used'] |= set(_data((inv.get(k) or {}).get(K_GUID)))
    return v


def _children(v, row):
    """Rows of the items under row `row`."""
    g = v['guid'][row]
    if g not in v['parents']:
        return []
    p = v['parents'].index(g)
    return [r for r in range(len(v['guid'])) if v['parent'][r] == p and r != row]


def _account(v, kind):
    """Money boxes under an account: [{box, box_row, money_row or None, rows, qty, first, cap or None, foreign}], or None
    without the account. rows: every money row of the box (the 85,000 box can have many stacks), money_row the first;
    qty: their total; first: the first row's amount. foreign: a Family Savings box under checking (the game does not
    spend from it)."""
    root_item, table = ACCOUNTS[kind]
    if root_item not in v['item']:
        return None
    caps = {box: cap for box, _, cap in table}
    out = []
    for r in _children(v, v['item'].index(root_item)):
        if v['slot'][r] != BOX_SLOT:
            continue
        rows = [c for c in _children(v, r) if v['item'][c] == MONEY_CAT]
        m = rows[0] if rows else None
        out.append({'box': v['item'][r], 'box_row': r, 'money_row': m, 'rows': rows, 'qty': sum(v['qty'][c] for c in rows),
                    'first': v['qty'][m] if m is not None else 0, 'cap': caps.get(v['item'][r]),
                    'foreign': kind == 'bank' and v['item'][r] in SAVINGS_BOXES})
    return out


def _stash(v):
    """Safehouse bed-stash money boxes under property_storage: [{box, box_row, money_row or None, rows, qty, first,
    cap}], or None when property_storage has no cash boxes. Game-written saves hold ten $20,000 boxes here (each taking
    currency_cash at slotid_currency_cash_20000)."""
    if PROPERTY_STORAGE not in v['item']:
        return None
    out = []
    for r in _children(v, v['item'].index(PROPERTY_STORAGE)):
        if v['slot'][r] != BOX_SLOT:
            continue
        rows = [c for c in _children(v, r) if v['item'][c] == MONEY_CAT]
        m = rows[0] if rows else None
        first = v['qty'][m] if m is not None else 0
        out.append({'box': v['item'][r], 'box_row': r, 'money_row': m, 'rows': rows, 'qty': sum(v['qty'][c] for c in rows),
                    'first': first, 'cap': max(CASH_MAX, first)})
    return out or None


def _pending(v):
    """BuckMe pending account (0x72151ac3 under slotid_banks): holds currency_cash directly at slotid_currency without
    capacity boxes, paired with the pending queue ($0x92a8e532) in ScriptBankLedger. Returns None when absent."""
    root = next((r for r, (it, sl) in enumerate(zip(v['item'], v['slot']))
                 if it == PENDING_ACCOUNT and sl == BANKS_SLOT), None)
    if root is None:
        return None
    rows = [c for c in _children(v, root) if v['item'][c] == MONEY_CAT]
    m = rows[0] if rows else None
    return {'root_row': root, 'rows': rows, 'money_row': m, 'qty': sum(v['qty'][c] for c in rows)}


def _checking_caps(boxes):
    """{box: capacity} for checking's own boxes that the save has: the known capacity, or what the box already holds if more."""
    caps = {}
    for box, _, cap in CHECKING_BOXES:
        held = [x['first'] for x in boxes if x['box'] == box]
        if held:
            caps[box] = max([cap] + held)
    return caps


def _own_limit(boxes):
    """Checking within its own boxes, what shops spend from: their first rows and any other box as it is, no extra stacks."""
    return sum(_checking_caps(boxes).values()) + sum(x['qty'] for x in boxes if x['cap'] is None and not x['foreign'])


def _stack_count(boxes):
    """How many extra stacks checking's 85,000 box has: its rows after the first."""
    stack = next((x for x in boxes if x['box'] == STACK_BOX), None)
    return len(stack['rows'][1:]) if stack else 0


def _box_limit(boxes):
    """Checking without new stacks: its own boxes and the stacks it already has."""
    return _own_limit(boxes) + STACK_MAX * _stack_count(boxes)


def _new_stacks(boxes, items_n):
    """How many new 85,000 stacks fit: Items entries left above the reserve, less the rows the own boxes still need.
    None when the save has no 85,000 box (the game adds it later in the story; Save Garage never adds one)."""
    if not any(x['box'] == STACK_BOX for x in boxes):
        return None
    need = sum(1 for box in _checking_caps(boxes) for x in boxes if x['box'] == box and x['money_row'] is None)
    return max(0, ITEM_LIMIT - ITEM_RESERVE - items_n - need)


def _limit(kind, boxes, items_n=0):
    """The most an account can hold. Checking with stacks (scan's 'maxStacks'): the capacity of the own boxes the save has
    (it gets no new boxes) and of the stacks it has, plus 85,000 for every stack that still fits under its 85,000 box,
    with at most STACK_CAP stacks in all and at most BANK_CEILING. Savings: every box it can have, since missing ones are
    added."""
    if kind == 'bank':
        have = _stack_count(boxes)
        lim = _own_limit(boxes) + STACK_MAX * min(have, STACK_CAP)
        n = _new_stacks(boxes, items_n)
        if n:
            n = min(n, max(0, STACK_CAP - have))
            lim = max(min(lim + STACK_MAX * n, BANK_CEILING), lim)
        return lim
    return sum(cap for _, _, cap in ACCOUNTS[kind][1]) + sum(x['qty'] for x in boxes if x['cap'] is None)


def scan(b):
    ents, secs, _, _, _ = _load(b)
    inv_txt = secs[_sec(ents, SEC_INV)]
    n_inv = len(json.loads(inv_txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41'])
    items = []
    pend_qty = {}
    for n in range(n_inv):
        v = _inventory(inv_txt, n)
        if not v['qty']:
            continue
        seen = set()
        for kind in ('bank', 'savings'):
            boxes = _account(v, kind)
            rows = [x['money_row'] for x in boxes or [] if x['money_row'] is not None]
            empty_bank = kind == 'bank' and not rows and bool(boxes) and _own_limit(boxes) > 0
            if not rows and not empty_bank:
                continue
            seen |= {r for x in boxes for r in x['rows']}
            if empty_bank:
                first_own = next(x for x in boxes if x['cap'] is not None)
                slot_by_box = {box: sl for box, sl, _ in CHECKING_BOXES}
                idx, typ = first_own['box_row'], slot_by_box[first_own['box']]
            else:
                idx, typ = rows[0], v['slot'][rows[0]]
            item = {'inv': n, 'idx': idx, 'type': typ, 'kind': kind, 'value': sum(x['qty'] for x in boxes),
                    'max': _own_limit(boxes) if kind == 'bank' else _limit(kind, boxes, v['items_n'])}
            if empty_bank:
                item['empty'] = True
                item['experimental'] = True
            if kind == 'bank':      # value is what the BuckMe app shows; spendable is all but stuck, the Family Savings boxes
                item['maxStacks'] = _limit(kind, boxes, v['items_n'])     # with extra 85,000 stacks, for a change that asks
                item['spendable'] = sum(x['qty'] for x in boxes if not x['foreign'])
                item['stuck'] = item['value'] - item['spendable']
                item['boxMax'] = _box_limit(boxes)        # above this, the balance goes into new 85,000 stacks
                item['stacks'] = sum(len(x['rows'][1:]) for x in boxes if x['box'] == STACK_BOX)
                item['stackCap'] = STACK_CAP              # the most extra stacks maxStacks counts
                have = [i for i, (box, _, _) in enumerate(CHECKING_BOXES) if any(x['box'] == box for x in boxes)]
                item['tier'] = TIERS[max(have)] if have else None     # BuckMe's tier: the highest own box
                item['extraRows'] = sum(len(x['rows'][1:]) for x in boxes  # rows after the first under the other own boxes:
                                        if x['cap'] is not None and x['box'] != STACK_BOX)   # not spent, emptied by an edit
                foreign = [x for x in boxes if x['foreign']]  # Family Savings boxes an old version put under the bank
                caps = {box: cap for box, _, cap in ACCOUNTS['savings'][1]}
                item['foreignBoxes'] = len(foreign)
                item['extraLimit'] = sum(caps.get(x['box'], 0) for x in foreign)   # what they add to BuckMe's limit
            items.append(item)
        bank_it = next((x for x in items if x['inv'] == n and x['kind'] == 'bank'), None)
        pend = _pending(v)
        if pend is not None:
            seen |= set(pend['rows'])           # account for the pending currency row so it is never an 'other' row
            pend_qty[n] = pend['qty']
        if pend is not None and bank_it is not None:
            chunk = max(1, bank_it['max'] // 2)
            cap = min(BANK_CEILING, chunk * PENDING_MAX_ENTRIES)
            items.append({'inv': n, 'idx': pend['money_row'] if pend['money_row'] is not None else pend['root_row'],
                          'type': v['slot'][pend['money_row']] if pend['money_row'] is not None else PENDING_SLOT,
                          'kind': 'pending', 'value': pend['qty'], 'max': cap,
                          'chunkSize': chunk, 'maxEntries': PENDING_MAX_ENTRIES, 'entries': 0,
                          # 1.52.0, experimental and not tested on a PS5: a change with 'stacks': True may queue up to
                          # BANK_CEILING, in larger chunks (still at most PENDING_MAX_ENTRIES of them, so each is past
                          # half the BuckMe limit; the game may refuse those). adam3735 couldn't queue more than 8.6
                          # million at the default cap.
                          'maxStacks': max(cap, BANK_CEILING),
                          'empty': pend['money_row'] is None, 'experimental': True,
                          # tested on a PS5 by NexusRisen (2 Dec 2026, 1.43): the queued money showed as pending in
                          # BuckMe and the game paid it into the account ("you get paid legit by an unknown employer")
                          'tested': True})
        sboxes = _stash(v)
        if sboxes:
            seen |= {r for x in sboxes for r in x['rows']}
            srows = [x['money_row'] for x in sboxes if x['money_row'] is not None]
            items.append({'inv': n, 'idx': srows[0] if srows else sboxes[0]['box_row'],
                          'type': v['slot'][srows[0]] if srows else CASH_SLOT, 'kind': 'stash',
                          'value': sum(x['qty'] for x in sboxes), 'max': sum(x['cap'] for x in sboxes),
                          'boxes': len(sboxes), 'empty': not srows, 'experimental': True})
        for k, q in enumerate(v['qty']):
            if v['item'][k] == MONEY_CAT and k not in seen:
                cash = v['slot'][k] == CASH_SLOT
                items.append(dict({'inv': n, 'idx': k, 'type': v['slot'][k], 'kind': 'cash' if cash else 'other', 'value': q}, **({'max': CASH_MAX} if cash else {})))
    items.sort(key=lambda x: (x['inv'], x['idx']))
    root = json.loads(secs[_sec(ents, SEC_STAT)])['$0x7a47cb05']['$0x0635cbd9']
    st = root['$0x97232209']
    stats, ids, chars = st['$0x450ce2f0']['$data'], st['$0x92f37a48']['$data'], st['$0x46be9d78']['$data']
    stat_names = _data(root.get(K_STAT_NAMES))
    bases = money_bases(stat_names)
    cash = [next((v for v, sid, o in zip(stats, ids, chars) if sid == bases['cash'] and o == owner), None) for owner in (1, 2)]
    info = {'items': items, 'stats': stats, 'statIds': ids, 'statChars': chars, 'statBases': bases,
            'statStashBase': stash_base(stat_names),
            'statCash': cash,                               # Lucia's and Jason's cash stat (None where the save has none)
            'ledger': None, 'savings': None, 'ledgers': {}, 'ledger_last': None, 'pending_ledger': None,
            'pending_qty': pend_qty}
    book = None
    try:
        book = json.loads(secs[_sec(ents, SEC_LEDGER)])['$0x24d043f2']['$0x6296c122']['$0x45a134ec']
    except Exception:
        pass
    if isinstance(book, dict):
        try:
            for l in book.get(LEDGER_CHECKING) or ():       # both protagonists' checking entries are mixed; take the last one of each
                info['ledgers'][l[K_OWNER] - 0xc0000002] = {'entry': l[K_ENTRY], 'amount': l[K_DELTA], 'balance': l[K_BALANCE]}
            info['ledger'] = info['ledgers'].get(0)
            both = [l for l in (book.get(LEDGER_CHECKING) or ()) if l[K_OWNER] in (0xc0000002, 0xc0000003)]
            if both:                                        # one running balance for the shared account: the newest entry of either
                l = max(both, key=lambda l: l[K_ENTRY])
                info['ledger_last'] = {'entry': l[K_ENTRY], 'amount': l[K_DELTA], 'balance': l[K_BALANCE], 'owner': l[K_OWNER]}
        except Exception:
            pass
        try:
            sav_list = book.get(LEDGER_SAVINGS) or ()
            if sav_list:
                l = sav_list[-1]
                info['savings'] = {'entry': l[K_ENTRY], 'amount': l[K_DELTA], 'balance': l[K_BALANCE]}
        except Exception:
            pass
        if isinstance(book.get(LEDGER_PENDING), list):
            raw_pend = book[LEDGER_PENDING]
            active = [l for l in raw_pend if _is_pending_active(l)]
            max_eid = max((l.get(K_ENTRY, 0) for k in (LEDGER_PENDING, LEDGER_CHECKING, LEDGER_SAVINGS)
                           for l in (book.get(k) or ()) if isinstance(l, dict)), default=0)
            owner = (info['ledger_last'] or {}).get('owner', 0xc0000002)
            info['pending_ledger'] = {'active': active, 'total': len(raw_pend), 'max_entry': max_eid, 'owner': owner}
            for x in items:
                if x['kind'] == 'pending':
                    x['entries'] = len(active)
    if info['pending_ledger'] is None:                      # without $0x92a8e532 in ScriptBankLedger, pending cannot clear
        items[:] = [x for x in items if x['kind'] != 'pending']
    return info


def same_item(item, change):
    return item.get('src', 'inv') == change.get('src', 'inv') and item['inv'] == change['inv'] and item['idx'] == change['idx']


# ---- edit ----

def _fresh_guid(v):
    g = max(v['guid']) + 1
    while g in v['used']:
        g += 1
    if g >= 2 ** 63:
        raise SaveError('out_of_range')
    v['used'].add(g)
    return g


def _add_row(txt, nth, v, parent_idx, item, slot, qty, equipped=False):
    """Add a row to the main list and register it in Items; returns (new text, row, Guid). Money rows are not
    equipped; a gun's kit and parts are (guns.py)."""
    g = _fresh_guid(v); row = len(v['guid'])
    for key, val in ((K_GUID, g), (K_PARENT, parent_idx), (K_ITEM, item), (K_SLOT, slot), (K_QTY, qty)):
        txt = _append(txt, nth, key, b'%d' % val)
    txt = _append(txt, nth, K_FLAG, b'true' if equipped else b'false')
    txt = _append(txt, nth, K_ITEMS, b'%d' % ((row << 4) | 1))
    return txt, row, g


def _parent_index(txt, nth, guid):
    """Index of a Guid in ParentGuids, appended when missing."""
    v = _inventory(txt, nth)
    if guid in v['parents']:
        return txt, v['parents'].index(guid)
    return _append(txt, nth, K_PARENTS, b'%d' % guid), len(v['parents'])


class RowBatch:
    """Rows added to the nth inventory of a section text exactly as _parent_index and _add_row add them one at a time
    (the same Guids, indexes, values and order, so the same bytes), but with the inventory read once and kept up to date
    here (.v, what _inventory would read now), and the appends written in one pass by flush(). 1.53.0 (speed): adding a
    gun's kit and parts read the whole inventory section twice a row, 2,500 reads (half a minute) for "Everything".
    .txt is the text as of the last flush; edit the text in between only after flush(), and give the result back to .txt."""

    def __init__(self, txt, nth):
        self.txt, self.nth = txt, nth
        self.v = _inventory(txt, nth)
        self._calls = []                        # (key, value) in the order they were asked for

    def parent_index(self, guid):
        """_parent_index: the index of a Guid in ParentGuids, appended when missing."""
        parents = self.v['parents']
        if guid in parents:
            return parents.index(guid)
        self._calls.append((K_PARENTS, b'%d' % guid))
        parents.append(guid)
        self.v['used'].add(guid)
        return len(parents) - 1

    def add_row(self, parent_idx, item, slot, qty, equipped=False):
        """_add_row: a row in the main list, registered in Items; returns (row, Guid)."""
        v = self.v
        g = _fresh_guid(v)
        row = len(v['guid'])
        for key, val in ((K_GUID, g), (K_PARENT, parent_idx), (K_ITEM, item), (K_SLOT, slot), (K_QTY, qty)):
            self._calls.append((key, b'%d' % val))
        self._calls.append((K_FLAG, b'true' if equipped else b'false'))
        self._calls.append((K_ITEMS, b'%d' % ((row << 4) | 1)))
        for k, val in (('guid', g), ('parent', parent_idx), ('item', item), ('slot', slot), ('qty', qty)):
            v[k].append(val)
        v['items_n'] += 1
        return row, g

    def flush(self):
        """The text with every append asked for so far; the same bytes as making them one after the other with _append.
        Each one goes before its list's closing bracket, so the brackets of the others don't move relative to their keys,
        and all of a list's values go in at once, in order. Two lists found ending at one bracket (never in a save the
        game wrote) are done one at a time, as before."""
        if not self._calls:
            return self.txt
        txt, nth, calls = self.txt, self.nth, self._calls
        vals = {}
        for k, val in calls:
            vals.setdefault(k, []).append(val)
        ends = {k: _array_end(txt, nth, k) for k in vals}
        if len(set(ends.values())) != len(ends):
            for k, val in calls:
                txt = _append(txt, nth, k, val)
        else:
            parts, last = [], len(txt)
            for k in sorted(ends, key=ends.get, reverse=True):
                e = ends[k]
                parts += [txt[e:last], b',' + b','.join(vals[k])]
                last = e
            parts.append(txt[:last])
            txt = b''.join(reversed(parts))
        self.txt, self._calls = txt, []
        return txt


def _set_account(txt, nth, kind, target):
    """Set an account total to target: fill existing boxes first, then add boxes from smallest to largest.
    Checking is filled only in its own boxes, in the game's order, and gets no new boxes. Boxes under it that are not its
    own (left by earlier versions) are emptied, since the game does not spend from them."""
    root_item, table = ACCOUNTS[kind]
    boxes = _account(_inventory(txt, nth), kind)
    left = target - sum(x['qty'] for x in boxes if x['cap'] is None and not x['foreign'])
    if left < 0:
        raise SaveError('out_of_range')
    v = _inventory(txt, nth)
    zero = {r: (v['qty'][r], 0) for x in boxes if x['foreign'] for r in x['rows'] if v['qty'][r]}
    own = _checking_caps(boxes) if kind == 'bank' else None
    need, rem = 0, left
    for box, _, cap in table:
        if own is not None:
            if box not in own:
                continue
            cap = own[box]
        amount = min(cap, rem); rem -= amount
        cur = next((x for x in boxes if x['box'] == box), None)
        if amount and (cur is None or cur['money_row'] is None):
            need += 1 if cur else 2
    if item_over(v['items_n'], need, who=_who(nth)):
        raise _item_limit(nth, v['items_n'], need)
    if own is not None:         # only a box's first row is spent: extra rows under an own box (not the 85,000 box's stacks) are emptied
        zero.update({r: (v['qty'][r], 0) for x in boxes if x['box'] in own and x['box'] != STACK_BOX
                     for r in x['rows'][1:] if v['qty'][r]})
    if zero:
        txt = _set_many(txt, _qty_span(txt, nth), zero)
    for box, slot, cap in table:
        if own is not None:
            if box not in own:
                continue                # the game adds checking's boxes as the story raises the limit; one it has not added may not count
            cap = own[box]
        amount = min(cap, left); left -= amount
        v = _inventory(txt, nth)
        cur = next((x for x in _account(v, kind) if x['box'] == box), None)
        if cur and cur['money_row'] is not None:
            if cur['first'] != amount:
                txt = _set(txt, _qty_span(txt, nth), cur['money_row'], cur['first'], amount)
            continue
        if not amount:
            continue
        if cur:
            box_guid = v['guid'][cur['box_row']]
        else:
            txt, root_idx = _parent_index(txt, nth, v['guid'][v['item'].index(root_item)])
            txt, _, box_guid = _add_row(txt, nth, _inventory(txt, nth), root_idx, box, BOX_SLOT, 1)
        txt, box_idx = _parent_index(txt, nth, box_guid)
        txt, _, _ = _add_row(txt, nth, _inventory(txt, nth), box_idx, MONEY_CAT, slot, amount)
    if kind == 'bank':
        txt, left = _fill_stacks(txt, nth, left)
    if left:
        raise SaveError('out_of_range')
    return txt


def _set_stash(txt, nth, target):
    """Set the safehouse bed stash total under property_storage to target: update existing money rows first, then fill
    the remaining existing boxes (starting with the box seen used in game-written PS5 saves) up to $20,000 each. Never
    adds new boxes under property_storage."""
    v = _inventory(txt, nth)
    boxes = _stash(v)
    if not boxes:
        raise SaveError('layout_changed')
    if target > sum(x['cap'] for x in boxes):
        raise SaveError('out_of_range')
    ordered = ([x for x in boxes if x['money_row'] is not None]
               + [x for x in boxes if x['money_row'] is None and x['box'] == STASH_PREFERRED_BOX]
               + [x for x in boxes if x['money_row'] is None and x['box'] != STASH_PREFERRED_BOX])
    need, rem = 0, target
    for x in ordered:
        amount = min(x['cap'], rem); rem -= amount
        if amount and x['money_row'] is None:
            need += 1
    if item_over(v['items_n'], need, who=_who(nth)):
        raise _item_limit(nth, v['items_n'], need)
    zero = {r: (v['qty'][r], 0) for x in boxes for r in x['rows'][1:] if v['qty'][r]}
    if zero:
        txt = _set_many(txt, _qty_span(txt, nth), zero)
    left = target
    for x in ordered:
        amount = min(x['cap'], left); left -= amount
        v = _inventory(txt, nth)
        cur = next((b for b in _stash(v) or () if b['box_row'] == x['box_row']), None)
        if not cur:
            raise SaveError('layout_changed')
        if cur['money_row'] is not None:
            if cur['first'] != amount:
                txt = _set(txt, _qty_span(txt, nth), cur['money_row'], cur['first'], amount)
            continue
        if not amount:
            continue
        txt, box_idx = _parent_index(txt, nth, v['guid'][cur['box_row']])
        txt, _, _ = _add_row(txt, nth, _inventory(txt, nth), box_idx, MONEY_CAT, CASH_SLOT, amount)
    if left:
        raise SaveError('out_of_range')
    return txt


def _set_pending(txt, nth, target):
    """Set the BuckMe pending account (0x72151ac3) to target in a single currency_cash row at slotid_currency.
    Updates the existing row in place, or appends one row under 0x72151ac3 when starting empty."""
    v = _inventory(txt, nth)
    pend = _pending(v)
    if pend is None:
        raise SaveError('layout_changed')
    zero = {r: (v['qty'][r], 0) for r in pend['rows'][1:] if v['qty'][r]}
    if zero:
        txt = _set_many(txt, _qty_span(txt, nth), zero)
    if pend['money_row'] is not None:
        cur = v['qty'][pend['money_row']]
        if cur != target:
            txt = _set(txt, _qty_span(txt, nth), pend['money_row'], cur, target)
        return txt
    if not target:
        return txt
    if item_over(v['items_n'], 1, who=_who(nth)):
        raise _item_limit(nth, v['items_n'], 1)
    txt, root_idx = _parent_index(txt, nth, v['guid'][pend['root_row']])
    txt, _, _ = _add_row(txt, nth, _inventory(txt, nth), root_idx, MONEY_CAT, PENDING_SLOT, target)
    return txt


def _set_many(txt, span, changes):
    """Several values of one comma list at once: changes {idx: (old, new)}, each old value checked."""
    it = txt[span[0]:span[1]].split(b',')
    for idx, (old, new) in changes.items():
        if it[idx] != str(old).encode():
            raise SaveError('verify_failed')
        it[idx] = str(new).encode()
    return txt[:span[0]] + b','.join(it) + txt[span[1]:]


def _add_rows(txt, nth, v, parent_idx, item, slot, amounts):
    """Add one main-list row per amount, all under the same parent and each registered in Items."""
    row0, guids, g = len(v['guid']), [], max(v['used']) + 1
    for _ in amounts:
        while g in v['used']:
            g += 1
        if g >= 2 ** 63:
            raise SaveError('out_of_range')
        v['used'].add(g); guids.append(g)
    n = len(amounts)
    for key, vals in ((K_GUID, [b'%d' % x for x in guids]), (K_PARENT, [b'%d' % parent_idx] * n), (K_ITEM, [b'%d' % item] * n),
                      (K_SLOT, [b'%d' % slot] * n), (K_QTY, [b'%d' % q for q in amounts]), (K_FLAG, [b'false'] * n),
                      (K_ITEMS, [b'%d' % (((row0 + k) << 4) | 1) for k in range(n)])):
        txt = _append(txt, nth, key, b','.join(vals))
    return txt


def _remove_rows(txt, nth, rows):
    """Take main-list rows out of the nth inventory the way the game keeps the list: the six parallel arrays lose the
    rows, Items loses their entries and renumbers the main-list entries after them ((row << 4) | 1; the sublists' entries,
    with other low bits, stay as they are), and ParentGuids loses the entries no remaining row points to any more, with
    every ParentGuidIndices value (main list and sublists) renumbered. In every game-written save each ParentGuids entry
    is used by some row and Items lists each row once (dev_scratch/check_row_removal.py), so the result keeps both.
    Refused (layout_changed) when a row outside `rows` still hangs under a removed one, or the arrays don't line up."""
    import featurelib as fl                     # imported here: featurelib imports this module
    rows = set(rows)
    if not rows:
        return txt
    s, _ = fl.walk(txt, '$0x7a47cb05', '$0xd3f59a5e', '$0x789bdd41')
    inv_s, _ = fl.elements(txt, s)[nth]
    inv = {k: (vs, ve) for k, vs, ve in fl.members(txt, inv_s)}

    def span(vs, ve):
        """(start, end) of an array's comma list inside a plain list or a typed {"$data": [...]} object, or None."""
        if txt[vs:vs + 1] == b'[':
            return vs + 1, ve - 1
        m = {k: (a, z) for k, a, z in fl.members(txt, vs)}
        return (m['$data'][0] + 1, m['$data'][1] - 1) if '$data' in m else None

    def toks(sp):
        return [] if sp is None or sp[0] == sp[1] else txt[sp[0]:sp[1]].split(b',')

    main = {k: span(vs, ve) for k, vs, ve in fl.members(txt, inv[K_MAIN][0])}
    keys = (K_GUID, K_PARENT, K_ITEM, K_SLOT, K_QTY, K_FLAG)
    if set(main) != set(keys) or any(main[k] is None for k in keys):
        raise SaveError('layout_changed')
    cols = {k: toks(main[k]) for k in keys}
    n = len(cols[K_GUID])
    if any(len(c) != n for c in cols.values()) or not rows <= set(range(n)):
        raise SaveError('layout_changed')
    subs = []                                   # (span, tokens) of each sublist's ParentGuidIndices
    for k in K_SUBLISTS:
        if k in inv and txt[inv[k][0]:inv[k][0] + 1] == b'{':
            m = {kk: (a, z) for kk, a, z in fl.members(txt, inv[k][0])}
            if K_PARENT in m:
                sp = span(*m[K_PARENT])
                subs.append((sp, toks(sp)))
    items_sp, parents_sp = span(*inv[K_ITEMS]), span(*inv[K_PARENTS])
    items, parents = toks(items_sp), toks(parents_sp)
    gone = {int(cols[K_GUID][r]) for r in rows}
    gone_idx = {i for i, g in enumerate(parents) if int(g) in gone}
    keep = [r for r in range(n) if r not in rows]
    kept_refs = {int(cols[K_PARENT][r]) for r in keep} | {int(x) for _, t in subs for x in t}
    if kept_refs & gone_idx or any(not 0 <= i < len(parents) for i in kept_refs):
        raise SaveError('layout_changed')         # something else still hangs under a removed row
    before = kept_refs | {int(cols[K_PARENT][r]) for r in rows}
    drop = gone_idx | (before - kept_refs)
    new_idx, k = {}, 0
    for i in range(len(parents)):
        if i not in drop:
            new_idx[i] = k; k += 1
    shift = sorted(rows)

    def new_row(r):
        lo, hi = 0, len(shift)
        while lo < hi:
            mid = (lo + hi) // 2
            if shift[mid] < r: lo = mid + 1
            else: hi = mid
        return r - lo

    new_items, seen = [], []
    for x in items:
        v = int(x)
        if v & 0xf == 1:
            if v >> 4 in rows:
                continue
            nr = new_row(v >> 4)
            seen.append(nr)
            new_items.append(b'%d' % ((nr << 4) | 1))
        else:
            new_items.append(x)
    if sorted(seen) != list(range(len(keep))):
        raise SaveError('layout_changed')         # Items didn't list each main row exactly once
    edits = []
    for key in keys:
        vals = [cols[key][r] for r in keep]
        if key == K_PARENT:
            vals = [b'%d' % new_idx[int(x)] for x in vals]
        edits.append((main[key], b','.join(vals)))
    for sp, t in subs:
        if sp is not None:
            edits.append((sp, b','.join(b'%d' % new_idx[int(x)] for x in t)))
    edits.append((items_sp, b','.join(new_items)))
    edits.append((parents_sp, b','.join(parents[i] for i in range(len(parents)) if i not in drop)))
    for (a, z), new in sorted(edits, key=lambda e: -e[0][0]):     # from the end, so earlier spans stay valid
        txt = txt[:a] + new + txt[z:]
    json.loads(txt)
    return txt


def _remove_foreign(txt, nth):
    """Take the Family Savings boxes that versions before 1.24 put under checking out of the bank account, with their
    money rows (GitHub issue #19). The game counts every box under an account in its limit, an empty one too, so they
    left BuckMe's limit up to $1,900,000 too high. Only empty boxes go: setting the bank first moves any money out of
    them. Returns (text, the boxes taken out)."""
    v = _inventory(txt, nth)
    boxes = [x for x in (_account(v, 'bank') or []) if x['foreign']]
    if not boxes:
        return txt, []
    if any(v['qty'][r] for x in boxes for r in x['rows']):
        raise SaveError('verify_failed')
    for x in boxes:
        if set(_children(v, x['box_row'])) - set(x['rows']):
            raise SaveError('layout_changed')     # only its money rows may hang under a box
    rows = [x['box_row'] for x in boxes] + [r for x in boxes for r in x['rows']]
    return _remove_rows(txt, nth, rows), boxes


def _fill_stacks(txt, nth, left):
    """Put what is left into checking's extra 85,000 stacks: the rows under the 85,000 box after its first, in order
    (emptied when nothing is left), then new rows under the box. Returns (text, what still did not fit)."""
    v = _inventory(txt, nth)
    stack = next((x for x in _account(v, 'bank') or [] if x['box'] == STACK_BOX), None)
    if stack is None:
        return txt, left
    changes = {}
    for r in stack['rows'][1:]:
        amount = min(STACK_MAX, left); left -= amount
        if v['qty'][r] != amount:
            changes[r] = (v['qty'][r], amount)
    if changes:
        txt = _set_many(txt, _qty_span(txt, nth), changes)
    n = -(-left // STACK_MAX)
    if n <= 0:
        return txt, left
    if _inventory(txt, nth)['items_n'] + n > ITEM_LIMIT - ITEM_RESERVE:
        return txt, left
    txt, box_idx = _parent_index(txt, nth, v['guid'][stack['box_row']])
    amounts = [STACK_MAX] * (n - 1) + [left - STACK_MAX * (n - 1)]
    return _add_rows(txt, nth, _inventory(txt, nth), box_idx, MONEY_CAT, STACK_SLOT, amounts), 0


def patch(b, changes):
    """changes: [{inv, idx, value (old), newValue, stacks (optional, true or false), repair (optional, true or false)}]
    -> (new file bytes, log). Values above the limit are written as the limit: 'max', or for the bank with 'stacks': True,
    'maxStacks', its extra 85,000 stacks included. A lower bank balance is always allowed, and empties the extra stacks
    it no longer needs. 'repair': True (bank only) also takes the Family Savings boxes an old version put under the bank
    out of it (_remove_foreign), so BuckMe's limit is the game's again; with the same total it changes nothing else.
    The stats mirrors are a protagonist's own rows (owner inv + 1) of the money stats, as money_bases finds them; a stat
    two changes keep in step (274, by a cash and a bank change) is taken from what the first one left."""
    ents, secs, gaps, head, tail = _load(b)
    info = scan(b); log = []
    i_inv, i_stat = _sec(ents, SEC_INV), _sec(ents, SEC_STAT)
    ids, chars, vals, bases = info['statIds'], info['statChars'], list(info['stats']), info['statBases']

    def stat(si, new):                  # vals: the stats as this patch has left them so far
        secs[i_stat] = _set(secs[i_stat], _stat_span(secs[i_stat]), si, vals[si], new)
        vals[si] = new

    def own_rows(base, inv):
        """The rows of one money stat for the protagonist of inventory inv (stats owners 1 / 2 are inventories 0 / 1)."""
        return [si for si, (sid, o) in enumerate(zip(ids, chars)) if base is not None and sid == base and o == inv + 1]

    def account(ch):
        it = next((x for x in info['items'] if same_item(x, ch)), None)
        return it is not None and (it['kind'] in ACCOUNTS or it['kind'] in ('stash', 'pending'))

    # Current checking and pending balances per inventory: the game includes pending in moneyownednowbank (262)
    # and moneyownednow (274), and counts checking's own boxes (spendable), not stuck Family Savings boxes.
    bank_now = {x['inv']: (x['value'], x.get('spendable', x['value']), x.get('max', x['value']))
                for x in info['items'] if x['kind'] == 'bank'}
    pend_now = dict(info.get('pending_qty') or {})

    # A cash (or other) change names its row by index, as the save was read. An account change finds its boxes itself
    # and can take rows out (the bank's repair: _remove_foreign), which moves the rows after them, so it goes last.
    for ch in sorted(changes, key=account):
        it = next((x for x in info['items'] if same_item(x, ch)), None)
        if not it or it['value'] != ch['value']:
            raise SaveError('stale_item')
        stacks, repair = ch.get('stacks', False), ch.get('repair', False)
        if not isinstance(stacks, bool) or not isinstance(repair, bool) or (repair and it['kind'] != 'bank'):
            raise SaveError('bad_request')
        nv = int(round(ch['newValue']))
        if not 0 <= nv <= 2147483647:
            raise SaveError('out_of_range')
        lim = it.get('max', nv)
        if stacks:                  # the bank's extra stacks, or BuckMe pending's larger chunks (other kinds have no maxStacks)
            lim = it.get('maxStacks', lim)
        nv = min(nv, lim); old = it['value']
        if nv == old and not it.get('stuck'):      # same total, but money the game cannot spend still has to be moved
            if repair:
                secs[i_inv], gone = _remove_foreign(secs[i_inv], it['inv'])
                if gone:
                    log.append({'what': 'inventory', 'kind': 'bank_repair', 'from': it.get('extraLimit', 0), 'to': 0,
                                'label': 'BuckMe limit fixed', 'boxes': len(gone)})
            continue
        if it['kind'] in ACCOUNTS:
            secs[i_inv] = _set_account(secs[i_inv], it['inv'], it['kind'], nv)
            if repair:
                secs[i_inv], gone = _remove_foreign(secs[i_inv], it['inv'])
                if gone:
                    log.append({'what': 'inventory', 'kind': 'bank_repair', 'from': it.get('extraLimit', 0), 'to': 0,
                                'label': 'BuckMe limit fixed', 'boxes': len(gone)})
        elif it['kind'] == 'stash':
            secs[i_inv] = _set_stash(secs[i_inv], it['inv'], nv)
        elif it['kind'] == 'pending':
            if info['pending_ledger'] is None:
                raise SaveError('ledger_not_found')
            secs[i_inv] = _set_pending(secs[i_inv], it['inv'], nv)
        else:
            secs[i_inv] = _set(secs[i_inv], _qty_span(secs[i_inv], it['inv']), it['idx'], old, nv)
        log.append({'what': 'inventory', 'kind': it['kind'], 'from': old, 'to': nv})
        if it['kind'] == 'bank':
            spend = it.get('spendable', old)    # the game writes stat 262 from checking's own boxes (plus pending): after an earlier edit it is this, not old
            p_cur = pend_now.get(it['inv'], 0)
            bank_basis = None
            for si in own_rows(bases['checking'], it['inv']):
                if vals[si] == spend + p_cur:
                    basis = spend
                elif vals[si] == old + p_cur:
                    basis = old
                elif vals[si] == spend:
                    basis = spend
                elif vals[si] == old:
                    basis = old
                else:
                    continue
                bank_basis = basis
                stat(si, vals[si] - basis + nv); log.append({'what': 'stat_bank'})
            for si in own_rows(bases['combined'], it['inv']):
                if vals[si] >= spend:
                    if bank_basis is not None:
                        basis = bank_basis
                    else:
                        basis = old if vals[si] >= old + p_cur else spend
                    if vals[si] >= basis:
                        stat(si, vals[si] - basis + nv); log.append({'what': 'stat_bank'})
            bank_now[it['inv']] = (nv, nv, it.get('max', nv))
            led = info['ledger_last']
            if led:     # the newest ledger entry's balance must equal checking (the account is shared); also fixes mismatches left by older inventory-only edits
                i_led = _sec(ents, SEC_LEDGER)
                secs[i_led] = _ledger_set(secs[i_led], LEDGER_CHECKING, led['entry'], led['amount'], led['balance'], led['amount'] + nv - led['balance'], nv)
                log.append({'what': 'ledger'})
            else:
                log.append({'what': 'ledger_skipped'})
        elif it['kind'] == 'pending':
            b_old, b_spend, b_max = bank_now.get(it['inv'], (0, 0, 0))
            expected = {b_old + old, b_spend + old, b_max + old}
            moved = False
            for si in own_rows(bases['checking'], it['inv']):
                if vals[si] in expected and vals[si] >= old:
                    stat(si, vals[si] - old + nv); moved = True; log.append({'what': 'stat_pending'})
            if moved:
                for si in own_rows(bases['combined'], it['inv']):
                    if vals[si] >= old:
                        stat(si, vals[si] - old + nv); log.append({'what': 'stat_pending'})
            pend_now[it['inv']] = nv
            i_led = _sec(ents, SEC_LEDGER)
            pinfo = dict(info['pending_ledger'], old=old)
            secs[i_led], n_ent = _ledger_set_pending(secs[i_led], nv, it.get('chunkSize', 1), pinfo)
            log.append({'what': 'pending_ledger', 'entries': n_ent})
        elif it['kind'] == 'savings':
            for si, sid in enumerate(ids):
                if sid == bases['savings'] and vals[si] == old:
                    stat(si, nv); log.append({'what': 'stat_savings'})
            sav = info['savings']
            if sav:
                i_led = _sec(ents, SEC_LEDGER)
                secs[i_led] = _ledger_set(secs[i_led], LEDGER_SAVINGS, sav['entry'], sav['amount'], sav['balance'], sav['amount'] + nv - sav['balance'], nv)
                log.append({'what': 'savings_ledger'})
        elif it['kind'] == 'stash':
            sbase = info.get('statStashBase')
            for inv_i in (0, 1):
                moved = False
                for si in own_rows(sbase, inv_i):
                    if vals[si] == old:
                        stat(si, nv); moved = True; log.append({'what': 'stat_stash'})
                if moved:   # moneyownednow (274) includes stash alongside checking and pocket cash
                    for si in own_rows(bases['combined'], inv_i):
                        if vals[si] >= old:
                            stat(si, vals[si] - old + nv); log.append({'what': 'stat_stash'})
        elif it['kind'] == 'cash':      # this protagonist's cash stat, never the other's (they can hold the same amount)
            moved = False
            for si in own_rows(bases['cash'], it['inv']):
                if vals[si] == old:
                    stat(si, nv); moved = True; log.append({'what': 'stat_cash'})
            if moved:       # 274 is 262 plus this cash, so it moves by as much: where 274 = 262 + 265 held, it still does
                for si in own_rows(bases['combined'], it['inv']):
                    if vals[si] >= old:
                        stat(si, vals[si] - old + nv); log.append({'what': 'stat_cash'})
    return _rebuild(head, ents, secs, gaps, tail, len(b)), log
