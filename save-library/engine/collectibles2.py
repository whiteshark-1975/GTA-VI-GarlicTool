# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Collectibles of the 100% checklist, second pass: the two keyed tables of section e4fcc5fa (Save Garage feature module).

Same interface as collectibles.py (read(b) -> dict, apply(b, choice) -> (bytes, log)); research_notes/
checklist-collectibles2.md has the evidence in full and the PS5 test plan.

THE TABLES (section e4fcc5fa, CodeSaveBlock; unchanged from collectibles.py)
  UniqueCollectibles   0xbc515b02: keys 0x2c99b768 / timestampsSec 0xa7cc5745 (int64) / stateFlags 0xcab27d5f (char)
  InfiniteCollectibles 0xa474d047: the same three columns + foundCounts 0x69e24cfe + turnedInCounts 0x9607f9af
  722 and 887 entries in every save copy, same keys in the same order; unfound = all zero; found = stateFlags 5; a
  Kenton treasure returned to him = stateFlags 7 (see KENTON). turnedInCounts is 0 in the owner's saves; the 100%
  save (VIC) has 1 on 39 cards, all among its 55 genuinely found, with lifetimemoneyearned.soldsportscards $7,090
  and numcollected.sportcardsetscompleted 3 (1.56.0: 3207163f cracked; the three sets VIC completed in play, see CARDS
  BACK, not the cards turned in). Read and reported, never written.

WHICH KEY IS WHICH (names are joaat of lower-case strings; '#' = members of a numbered family whose prefix is not
cracked, grouped by inverting joaat over the numeric suffix)
  Unique (722 keys: 430 named, bddb04f2 + 3 probable magazines, 146 in the scan family, 41 Kenton treasures,
          15 Wyman shells, 86 unidentified)
    basketballhoop0..99 ..................... 100  hoops (hoops.py)
    pinkflamingoslocation001a..107a (+18) ... 125  COCAINE FLAMINGOS
    streetartaholtrashloc001..112 ........... 112  Ahol Street Art (no checklist line)
    collectiblemagazine<topic> x8 ............. 8  MAGAZINES (cars conspiracy fishing fitness guns prepper superrich
                                                   wealth) + bddb04f2 (unnamed, the A1 find) + 3 probable (f0fad292,
                                                   84c90081, 8bfd8fef: the other foreign-bucket keys; not written)
    collectiblelibrarybook001..007 ............ 7  BOOK SWAPS (the guide's 7, part of MAGAZINES, BOOKS & COMICS 30/34)
    watchblancgiroux001..012, watchcrowex001..013, watchnovak001..009
                                               34  LUXURY WATCHES (DISCOVERED STYLES); the 4 found styles are all
                                                   watches: crowex013 + blancgiroux005 (A1), crowex009 (A5),
                                                   blancgiroux003 (A5as)
    uniquelooktattoo001..017 ................. 17  MAGAZINE TATTOOS          (DISCOVERED STYLES)
    uniquelookmakeup001..008 + uniquelookhairstylefemale001..007
                                               15  LUCIA'S MAGAZINE STYLES   (DISCOVERED STYLES)
    uniquelookhairstylemale001..007 ........... 7  JASON'S MAGAZINE STYLES   (DISCOVERED STYLES; the guide counts 13,
                                                   so 6 Jason styles are still unidentified)
    wyman{kitcar,mamba,riata,transgressor,deviant}vehicle
                                                5  Wyman's cars (Ultimate Edition; no checklist line)
    # 73eb3813 + %03d 001..146 .............. 146  holds the UNDERWATER DISCOVERY #046 (found at A0, 2 min before the
                                                   Ocio doubloons); the rest is not split (see REASONS)
    KENTON_ALL (41 named keys) ............... 41  five wrecks and two dive sites. See kentondata for the
                                                   internal names. State 7 is returned, state 5 is found.
    WYMAN_SHELLS_ALL (15 unnamed keys) ....... 15  the shells of Wyman's Classic Car Collection (1.55.0, WYMAN'S SHELLS)
    86 others (in small one-digit families and un-numbered) ... not identified (the 5 playlist posters,
                                                   6 Jason styles and ~15 magazines, books and comics are among them
                                                   or in the scan family)
  Infinite (887 entries, 886 keys)
    480 keys without numeric suffix ......... 480  COLLECTIBLE CARDS
    golddoubloonlocation001..099 ............. 99  Gold Doubloons pickups (none found in these saves)
    # f69a5e42 + %d 0..3 ...................... 4  N.S. del Ocio doubloon pickups (3 found x foundCount 3 = 9 / 10)
    # d693c97f + %03d 001..303 .............. 303  METEORITES (bb37d528 = #269 is listed twice; see PICKUPS)

WHAT apply() WRITES
  magazines  (proven)  8 named + bddb04f2: (0, 0) -> (1, 5), the game's two examples (A0, A1).
  bookswaps  (EXPERIMENTAL, choice['experimental'] has 'bookswaps') collectiblelibrarybook001..007: (1, 5), the
             magazine shape; no book swap was ever read in these saves.
             Both raise totalprogressmade.booksandmagazines to pct32(line + newly found, 30). No counter exists.
  cards      (proven, needs choice['card_items'] == 'skip' or 'give', see CARD ITEMS)  as in collectibles.py: (save time, 5, 1);
             numcollected.collectiblecards and .collectibles += n; soldsportscards = 100 when all 480 are found.
             turnedInCounts stays 0: the cards are found, not turned in. The line's row is named soldsportscards and
             VIC turned in 39 cards for $7,090, so the game may count card sets turned in rather than cards found;
             VIC's line is 100% after a bulk edit, so it cannot tell.
             PS5 (GitHub #121, BrokenGPU, 1.49.0): after this edit the cards showed in the Collections menu but still
             lay on the map; picking one up (a duplicate) made the game call its set complete, yet Don't Touch My Deck
             stayed at 0 of 3 after three sets, and no card or card set was in the inventory to pawn. So the edit
             fills the checklist line only: no card items, no sets, no trophy progress, and the map pickups stay.
             The trophy is not offered (trophydata 'cards'), and "three sets minus one card" can't be built: which
             card key is which item is known for 3 cards (see collectibles.md), which card is in which of the 18 sets
             for none (VIC's 39 turned-in cards are 3 sets, but which cards go together is not in the save).
             1.52.0 (#121, sauronshotdogs, a pickup between two PS5 saves): picking up a card the edit had marked
             wrote (pickup time, 5, 2, 0), both counters + 1 and one pocket row of the card item (dacfae14 ->
             aed8c9f4) under the picker's character row; no set, trophy or map record. Item ids stay pinned for 4 of
             480 cards, so no card items are given (dev_notes/cards_121.md). 1.55.0: all 480 are mapped (CARD ITEMS).
  watches    (proven, needs choice['watch_items'] == 'skip')  (save time, 5), the shape of all four game examples; the 8
             watches of the gang hideouts only once the hideout's watch slot is taken (HIDEOUT WATCHES);
             numcollected.collectibles += n (A4 -> A5 12 -> 13, A5 -> A5as 13 -> 16 with two cards);
             totalprogressmade.styles = pct32(line + n, 70) (A4 -> A5 2.857143 -> 4.285715, A5 -> A5as -> 5.714286).
             The game also puts a watch garment in the finder's wardrobe (A5as: Jason, garment_s01_watchblancgiroux_
             mr1_001_001, catalog byte 0 -> 15; A5: Lucia, garment_s01_watchcrowex_fr1_002_001). The garment depends
             on the watch and on the character and is known for 2 of the 34 x 2 cases, so no garment is added.
  magazinestyles (EXPERIMENTAL, choice['experimental'] has 'magazinestyles')  the 39 uniquelook keys: (save time, 5)
             and the same two stats rows as watches, then the store unlocks of MAGAZINE STYLES below (1.57.0): every
             group whose magazines are then all found gets its hairstyles or make-up looks unlocked in the unlock
             lists. The magazine tattoos are not unlocked (which tattoos a magazine gives isn't known): logged as
             tattoo_unlocks_not_written.
  flamingos  (EXPERIMENTAL) as in collectibles.py: (save time, 5), no stats row.
  extras     (EXPERIMENTAL) Ahol street art (save time, 5); gold doubloons and meteorites as the game writes a pickup
             (save time, 5, 1), with numcollected.collectibles and the Ahol map category of PICKUPS below.
  then checklist.refresh_overall(). Entries already found are kept; an entry in any other state is kept and logged.
  Column lengths never change; apart from what extras names, no other section is touched.

PICKUPS (gold doubloons, meteorites, Ahol; a player's saves, PS5, 3 Dec 2026)
  * Proven, one gold doubloon (#16) and one meteorite (#293) picked up between two game-written saves: each entry
    went from (0, 0, 0, 0) to (real time, 5, 1, 0); numcollected.collectibles went up by 1 for each (627 -> 629);
    the stats row 0x09544ec5 (story000, no qualifier) went up by 1 for the doubloon (3 -> 4) and has no meteorite
    counterpart. Each piece went into the character's pocket (main list, slot 0xdfb35a06) as doubloon 0xfceaca6e or
    meteorite 0x11fc3a9d: the first piece made a new row (Guid, ParentGuidIndex, SlotId, EquippedFlags, an Items
    entry and AwardIds), further pieces only raise its quantity (Lucia: 3 doubloons and 4 meteorites in one row
    each). Both sell at Kenton and pawn shops (fenced.doubloons / fenced.meteorites count the sales).
  * 0x09544ec5 may be DOUBLOONS_COLLECTED (the PR's reading; not written, see below): in that player's saves it
    equals the gold doubloons found (3, then 4). A game-written save of another player with no gold doubloon and
    three N.S. del Ocio pickups has 3, so it may count doubloon pickups of both kinds.
  * The 303 family is the meteorites: the one meteorite picked up was #293 of it, and nothing else in the save
    moved with it.
  * What extras writes: every gold doubloon and meteorite entry still all zero -> (save time, 5, 1, 0) (the second
    listing of bb37d528 stays empty, as in the 100% saves); numcollected.collectibles += pieces. fenced.* and
    Kenton's payments are never written. Ahol pieces are (save time, 5) with no counter: no Ahol scan was seen
    between two saves.
  * Left out on merge of pull request #96: (1) 0x09544ec5 += gold doubloons. It doesn't follow the gold doubloons in
    the owner's saves: 1 in game-written saves with no gold doubloon (and 3 N.S. del Ocio doubloons), 0 in another
    with 4 N.S. del Ocio doubloons, and 7 in the VIC save with all 99; one pickup moving it 3 -> 4 doesn't say what
    it counts. (2) Raising the pocket stacks (the PR's 'pickup_items'): the game was seen adding one piece to a
    stack of 3 or 4, but no game-written stack near the 50 to 150 a full edit makes, and no limit for these items is
    known. Both wait for a game-written save (the PR's PS5 test of 150 + 150 has none read back yet).
    So the pieces this marks found are not in the pockets, as before.
  * Map (discovery.py): with all 112 Ahol pieces found, the category streetartahol (0x570bff9c, 112 bits) is
    completed the way the game ends a category, also when no piece is new. In the player's save with all 112 found
    in this table the category still had only the bit of the one piece really scanned, so the map likely follows
    the category, as for the hoops. The completed category stayed through two PS5 saves; whether the markers then
    went was not checked yet.
  * Not confirmed: a save with all 99 gold doubloons and 303 meteorites written this way (stacks 50 + 49 and
    150 + 150) loaded on the PS5, but no game-written save after it has been read yet, so this stays experimental.

CARD ITEMS (1.55.0, GitHub #121)
  The key: joaat('collectiblecards' + team + player + colour), cracked from the 13 card layouts of the game's prop
  container (container_excon_and_collectibles.zmt pairs a CollectibleId with a card prop), and joined to the item through
  the item database (story000 catalog_sp.zmt: the 480 items with card front and back texts, whose prop model is the
  prespawned prop of levdes_collectible_cards). All 480 CARDS map one to one; the four pairs game-written pickups show
  (dacfae14 -> aed8c9f4 Duke King (Silver), e33a6d7a -> dc2dcd96, 351ae1d5 -> 6eab07b0, 31934269 -> 78830409) agree.
  carddata.py (tools/gen_carddata.py) holds key, item, team, player and label; nothing of the private research table
  beyond that is shipped.
  Holding a card means having its item: in the game-written saves here every card at stateFlags 5 has its item in a
  pocket (SARC0001: 40 of 41, the one without it Ichiro Yamada (Silver); SARC0002 5 of 5; SARC0005 3 of 3; a player's
  12 of 12), a card at 7 with foundCounts 2 and turnedInCounts 1 holds one, and sold cards (7, 1, 1) none. The
  bulk-edited saves have 479 or 480 found and 3 to 5 items: the #121 state (cards still on the map, no trophy progress).
  'give' (choice['card_items'], with choice['card_character'] 'lucia' or 'jason'): after the table and stats are
  written, every card at stateFlags 5 whose item no inventory holds (a lenient scan of every list: items.held_items)
  gets one pocket row under that character, the shape the #121 pickup wrote (items.add_pocket_rows: slotid_pocket,
  quantity 1, not equipped, Items (row << 4) | 1, a GUID of the console), read back after. Sold cards (7) and cards held
  are skipped, so applying it again changes nothing. The same runs alone as the repair choice['repair'] 'card_items'
  (no table entry changes). Refused: items_layout, inventory_damaged (the character's inventory breaks guns._view's
  rules), item_limit (past money.item_cap), verify_failed. A full give is about 475 rows, 27 to 32 kB.
  Not tested on a PS5: whether the map clears and whether the set counts on load or only on a pickup.

CARD SETS (1.55.0, experimental 'cardsets'; choice['cards'] = 'sets_but_one', needs card_items 'give')
  The 18 teams are the 18 sets (TwistIt names them CollectibleCards<Team>Set): 12 players each, Delights 18, each player
  in one to six colours. SARC0001's 152 cards complete no team (at most 10 of 12 players), so a set is taken to be every
  player of a team. The pick marks every card found and gives its item, except all cards of one player per team: one
  whose entries are all zero (never found, sold or touched), the one with fewest cards first. That player is left for a
  real pickup, which then completes the set, in case Don't Touch My Deck only counts at a pickup. In five teams (amhero,
  eduni, joh, n1n, ratface) every player has three or more colours, so three cards stay. A team where every player has a
  card touched is left as it is (no player left). Logged as card_sets_left_open with the cards left on the map.

CARDS BACK (1.56.0, GitHub #121, experimental 'cardsback'; choice['repair'] 'cards_back' with choice['card_sets'])
  Players whose cards an older bulk edit marked all found can't earn Don't Touch My Deck: every pickup "completes" a
  set that is complete already, and the trophy stays at 0 of 3 (#121, BrokenGPU and sauronshotdogs on a PS5, also after
  1.55.0's Give the missing cards). The evidence (111 distinct saves on the development machine, read only):
    * The counter. numcollected.3207163f = joaat('sportcardsetscompleted') (cracked for 1.56.0) is 3 in VIC and 0 in
      every other save. VIC is the one save with sets completed in play: BY Wrestling (12 players), Delights (18) and
      Hooker (12, all 24 colours) have every player found with the player's own timestamps, from before the sweep that
      marked the other 425 cards; the other 15 sets have at most one player of their own. numcollected.allsets equals
      collectiblesetscompleted (Kenton) + sportcardsetscompleted in every save not edited on that row (VIC 6 + 3 = 9,
      SARC0001 8 + 0). So the game counts a set when it completes it, and Don't Touch My Deck (three sets) most likely
      follows this counter.
    * A pickup on a swept save doesn't count. saves/SARC0000 (479 found by a sweep, then played): The Educated Woman
      (Blue) picked up again, (pickup time, 5, 2, 0), numcollected.collectiblecards 480 -> 481, and
      sportcardsetscompleted stayed 0, although the game said the Am Hero set was complete (#121). The game counts a
      set only when the pickup completes a set that was incomplete before it.
    * Nothing else records a set: the 18 set names (CollectibleCards<Team>Set, the TwistIt list) are in no section of
      any save, no Discovery category follows the cards, and the 480 card keys appear in no other section.
    * Unfound is (0, 0, 0, 0): every card the game never saw picked up, in every game-written save (SARC0001: 328 of
      them), and no game-written save holds the item of a card at (0, 0, 0, 0). Held cards are always one qty-1
      main-list pocket row (262 rows, 0 exceptions). A sold card is (7, 1, 1) without its item (120); one sold card
      picked up again is (7, 2, 1) with its item, so sold cards come back to the map and are picked up as new.
    * Which cards complete a set isn't settled: VIC's three sets have every colour of every player, and SARC0001's
      152 cards (at most 10 of 12 players in a set) complete none. Putting all colours of one player back makes the set
      incomplete whether the game wants every player or every card.
  So the repair puts one player of each chosen set back where the game keeps a card it never saw picked up: every entry
  of that player that a bulk edit marked goes back to (0, 0, 0, 0) (all four columns), and its card item, when a
  pocket holds it (1.55.0's Give the missing cards, or a duplicate pickup), comes out (items.drop_pocket_rows). Then the
  set is incomplete again, the card should be back on the map, and the player's own pickup is the one that completes
  the set. Per set (_back_plan, from _card_kind: 'zero', 'bulk' = (t, 5, 1, 0) with a SWEEP_MIN stamp, 'again' =
  (t, 5, 2+, 0), 'own' = anything else):
    ready    the player with no card of their own (no 'own' entry) and the fewest entries to reset, whose held items
             are all removable pocket rows; in 13 sets that is one card, in the five where every player has three or
             more colours (Am Hero, Eduni, JOH, N1N, Ratface) all of that player's colours go back, and the player
             picks each of them up
    open     a player has no card found at all: the set is incomplete already, nothing to do (so applying it again
             changes nothing)
    counted  every player has a card of their own: completed in play, which the game counted, so it is never reopened
             (and sportcardsetscompleted / allsets never need lowering)
    stuck    every candidate holds a card in a row of another shape (refused if asked for: card_set_not_offered)
  Counters: numcollected.collectiblecards and numcollected.collectibles, the two a pickup raises, go down by the
  foundCounts reset, never below what the cards still found and not bulk-marked add up to (SARC0009's tool raised
  neither: 4 for 479 found, kept). The card sets percentage (totalprogressmade.soldsportscards) is left as it is: no
  game-written save has a set completed without an edit, so how the game writes it is unknown. Refused with
  'cards' in the same edit (bad_request), unknown set (unknown_card_set), an unreadable inventory (items_layout).
  On the 26 swept saves here: 18 sets ready (VIC: 15, its three own sets counted), 25 to 28 entries reset, the
  second run changes nothing; on the 85 others nothing is offered.
  Not tested on a PS5: whether the card is back on the map, whether the pickup then completes the set and moves
  sportcardsetscompleted and the trophy, and whether the game rewrites the card sets percentage (it may write it from
  its own count). A set completed by a real pickup after 1.55.0's card-sets pick is 'ready' (its other players are
  bulk-marked); reopening it could make the game count it twice, which only raises the counters.

WYMAN'S SHELLS (1.55.0, GitHub #166)
  WYMAN_SHELLS_ALL: the 15 keys the game's GameShape container americasstory000/collectibles/excon.zmt (layer
  excon_projectcars) switches its 23 shell nodes on by. All 15 are unnamed Unique keys (they were among the 112), none
  is in the 146 family. The three Transgressor keys are among them; the Mamba GT shells of saves/SARC0001's thread are
  d2637ee8 and 50c8c888 (its other two candidates, 4e590c48 and 19b975a3, are not in the container). Which key is which
  of the other cars is not settled. They are never in 'unidentified' or 'everything' (86 unnamed keys are left there).
  Undo (experimental 'wymanshells', choice['repair'] 'wyman_shells'): each of the 15 found with a timestamp shared by
  SWEEP_MIN or more entries goes back to (0, 0); shells scanned in play keep their own time and stay. No counter moves
  (the sweep raised none). Not tested: whether the script counts the shells again once they are unmarked, or keeps the
  car complete somewhere else (dev_notes/wyman_chain.md).

MAGAZINE STYLES (1.57.0; Discord, kzrentv, PS5, Save Garage 1.56.0: "discovered styles at 70/70, but the magazine
styles don't show up in the salon, and scanning them again does nothing"; magstyleunlocks.py has the evidence)
  A real scan writes the entry AND the style's item in the unlock lists (0 -> 15); the game doesn't work the unlock out
  from the entry (every bulk-edited save with all 39 found still has the items locked). 1.56.0 wrote the entry only, so
  the styles count as discovered, the salon doesn't sell them, and a scan can't give them any more.
  The items are known per group, not per magazine: Jason's 7 hairstyles (hairstylemale), Lucia's 7 (hairstylefemale)
  and her 8 make-up looks (makeup); the tattoos aren't (magstyleunlocks GROUPS_NOT_WRITTEN). So a group's items are
  unlocked once all its magazines are found.
  Unlock (experimental 'magstyleunlock', choice['repair'] 'magazine_styles_unlock'): the "Apply again" for a save
  1.56.0 left half done; the magazinestyles pick does the same after marking. Only unlock-list states change.
  Put back (experimental 'magstylesback', choice['repair'] 'magazine_styles_back', choice['magstyle_groups'] 'all' or
  a list of MAGSTYLE_GROUPS names, default ['tattoo']): each magazine of those groups found with a timestamp shared by
  SWEEP_MIN or more entries goes back to (0, 0), and numcollected.collectibles and totalprogressmade.styles go down by
  as many (the two rows the pick raised, as the hideout watch repair does). Magazines scanned in play keep their own
  time and stay; unlocked items stay unlocked. Then the player scans them again with WAiNK, and the game writes the
  unlock itself: the way to the tattoos. Refused with 'magazinestyles' or 'magazine_styles_unlock' in the same edit
  (bad_request: opposite edits), and for an unknown group (bad_request).
  Not tested on a PS5: whether the salon and barbers then sell the styles, and whether a magazine put back is on the
  map and scannable again.

HIDEOUT WATCHES (1.55.0, issues #116 and #138, 'gang watches camp not counting')
  Eight hideouts hold one of the 34 luxury watches (HIDEOUT_WATCHES; 115 game-written saves, none breaks the pairing:
  the key is found exactly when the hideout's watch slot, gangs.py 0e3a164e under a watch label, is taken). Once the key
  is marked, picking the watch up there never registers, and the hideout never counts as cleared. So 'watches' leaves a
  hideout's watch out until its slot is taken (logged hideout_watches_left_out), and the repair (experimental
  'hideoutwatches', choice['repair'] 'hideout_watches') puts a hideout watch key found with a shared (SWEEP_MIN)
  timestamp back to (0, 0) when its slot isn't taken, and lowers numcollected.collectibles and totalprogressmade.styles
  by as many, the two rows the watches pick raised. The #116 save is stuck on Casa Guardia, Saber Shipping Facility and
  Watson Bay Safehouse: all three keys carry the edit's stamp. Not tested: that the watch then spawns again and the
  hideout clears. The other way out is gangs.py's clear (KEY MARKED): it takes the slot and leaves the key found; in a
  save edit it runs first, so this repair then leaves that hideout's key alone.

READ
  read() reports every category (entries, found, line value and percentage row, state, reason), the other groups
  (hoops, Ahol, Wyman, gold doubloons, the 303 family) and two readouts for the PS5 tests: other.scanFamily146.
  foundNumbers (which members of the scan family are found) and tables.unidentifiedFoundKeys (found entries
  outside every identified group).

REFUSED (error code -> why; REASONS has the full text)
  underwater split_unknown   the 33 discoveries share one numbered family of 146 keys with other scan targets; only
                             #046 is pinned and nothing in the save tells the others apart.
  waink      split_unknown   no WAiNK key is identified; probably in the same 146-key family.
  playlists  keys_unknown    the 5 posters (4 for The Sniper of La Perle, 1 for The Vault Radio) are not identified.
  kenton     not_offered     read only (see KENTON): a set is found, returned to Kenton and paid for, and only part
                             of that is in this section.

KENTON (historical 1.55.0 notes below; kentondata now names 41 collectible keys, not inventory IDs)
  The item database names the 36 treasures (Golden Glove 09d9f1b2, Ivory Saint eda94909, ...) with their props
  (prop_am_excon_<thing>_01a). joaat over 20 million names built like the card keys (collectible / collectibleexcon /
  treasure / kenton / the six set names / ... + the prop and label words, with and without suffixes) hit none of the 30
  keys, and they form no numbered family. In the game files the 30 keys appear only in the scenario region
  spr_sea_tr_05 (a 64-entry collectible list beside gold doubloons and meteorites, no prop) and in the story000 master
  script's sorted hash table, neither of which links a key to an item. So no treasure item is given.
  counter     numcollected.collectiblesetscompleted/story000 (dc34099e = joaat('collectiblesetscompleted')): 6 in
              both genuine completions (VIC, and the owner's newest playthrough in its three late saves), 0 in every
              other save. The line is totalprogressmade.soldkentontreasures = pct32(min(n, 5), 5) in all 25 of the
              owner's saves and VIC; the mega save has 100 with a counter of 0 (the percentage was edited).
  items       the 30 KENTON_TREASURES at stateFlags 7 once returned (owner), the 4 N.S. del Ocio doubloon pickups
              (foundCounts 3 + 3 + 3 + 1 = 10 of 10); Kenton's payments lifetimemoneyearned.soldkentontreasures
              ($7,100 owner, $7,700 VIC). The 1,000 test edit (fenced.doubloons = 1000) kept the line at 0.0 after the
              game's re-save, so the sale counter alone does not complete a set.

THE SCAN FAMILY AND THE MISSIONS (1.52.0; Discord, aliamin2006, Save Garage 1.50.0, PS5)
  After the Completion tab's WAiNK pick (scantargets: all 146 keys -> (save time, 5)) on a save where Wyman's Classic
  Car Collection had paid out the '67 Transgressor and waited on the '70 Riata's parts, the Riata wrecks were gone from
  Key Lento, Southwind and Shoeless Keys, WAiNK offered no scan, and the chain never moved again: Wyman's shells are
  scan targets, the sweep marked them scanned, and the chain only moves on the game's own scan. So the family holds
  mission-gated scans as well as the underwater discoveries and WAiNK locations, and nothing in a save says which
  numbers they are (dev_notes/wyman_chain.md: no save here is from inside the chain, and the chain stage, BuckMe
  request and scrapyard delivery are not located).
  So the sweep is held back (code mission_scans; read() reports scanGate) until a save shows both:
    * the story at 100 % (totalprogressmade.story): no story mission is left to wait for a scan;
    * all five WYMAN entries found (stateFlags 5 or 7): the five cars of the Collections page's Wyman entry
      (prog_collect_exp_wyman_stat1..5 are the car names), so the chain is over.
  No game-written save here has a Wyman car collected (only bulk-edited 100% saves have the five entries found), so
  for a played save this stays shut until a save shows how the game marks a car collected. The 'everything' pick
  leaves the family out and logs scantargets_left_out; naming scantargets, waink or underwater raises mission_scans.
  No repair is offered yet: which family numbers are Wyman's shells, and where the chain keeps its stage, are unknown.
  1.53.0, the reporter's own saves (dev_notes/wyman_chain.md): his stuck save shows one sweep (one timestamp on 386
  unique and 460 infinite entries), and it was not the WAiNK pick alone: it also marked the flamingos and 100 of the
  112 unnamed keys (the flamingos and playlists pick, or Pick everything with experiments). The Wyman shells are
  most likely among those 112, not in the 146 family:
    * WYMAN_SHELLS['transgressor'] (459290fb, 53c7ad65, b02ce62e, all unnamed keys) are found, within half an hour of
      each other, in exactly the two game-written saves whose Wyman text thread has Transgressor shells found (his: three,
      'YES!!', 'one more', 'Last one!'), and in none of 30 game-written saves that don't;
    * after the sweep his thread gained 'That's a wrap on the '70 Riata' and 'Looks like we can finally get started on
      this Kit Car', with location texts he never sent (Shoeless Keys), so the script took the swept keys for shells.
  So the unnamed keys (category unidentified; aliases playlists and flamingoplaylists) have the same gate. His save
  also shows the game marks a collected Wyman car (1, 5): wymantransgressorvehicle was (1, 5) with the Transgressor
  paid for and collected, and Save Garage never writes those keys, so the gate's second condition is what the game
  writes. Still no repair: the chain had moved on (the Riata 'wrapped') on the swept keys, and where the script keeps
  that stage is not located, so putting the keys back to (0, 0) alone would not give a state any game-written save
  holds.
  1.54.0 (GitHub #166, the Mamba GT step; dev_notes/wyman_chain.md): the owner's own save, swept and then played,
  shows how it happens. At the next real scan (one Riata) the script counted the Riata and Kit Car shells from this
  table, found them all marked and declared both cars complete, with no first-shell text. The Mamba GT shell keys are
  not pinned (4 candidates in the one save inside that step), and where the script remembers a car as complete is not
  located, so there is still no repair. 1.55.0: the 15 shell keys are pinned from the game files and always left out,
  and an experimental undo is offered (WYMAN'S SHELLS).
  1.56.0 (GitHub #240, Paoaoaoaoao): the two conditions are split per category (GATE_NEEDS, scan_gate). Wyman's
  Classic Car Collection is Ultimate Edition content, so a Standard Edition save can never collect the five cars and
  was wrongly held out of WAiNK and underwater forever. But every mission scan ever identified is a Wyman shell, and
  1.55.0 pinned all 15 shells to the unnamed keys (never the 146 family) and always leaves them out of a write. So the
  146 family ('scantargets': underwater + WAiNK) now waits for the story alone: once no story mission is left, nothing
  waits on those scans. The unnamed keys ('unidentified', aliases playlists and flamingoplaylists) keep both the story
  and the five Wyman cars, because the shells live among them and nothing shows the rest of that group is free of
  mission scans. The Wyman-cars requirement on the 146 family had been an over-broad proxy from when the shells' home
  was unknown; naming scantargets/waink/underwater on a story-complete save is now allowed, and 'everything' sweeps it.

RISK: medium for the proven writes (watch items are not added; without card_items 'give' marked cards still spawn on
the map, and picked up then they count as duplicates: Don't Touch My Deck stayed at 0 of 3 on a PS5, #121; the card
items themselves are not PS5-tested), high for the experimental ones. Keep the backup.
"""
import collections

import featurelib as fl
import carddata
import kentondata
import checklist
import discovery
import gangs

FEATURE = 'collectibles'
SEC = 0xe4fcc5fa
SPAWN, SCRIPT_BLOCK = 0xec2a7ce9, '$0x24d043f2'           # ScriptInitialSpawn, ScriptSaveBlock
SPAWN_PATH = (SCRIPT_BLOCK, '$0xec2a7ce9', '$0x45a134ec', '$0xdee94c27', '$0xebeb1c7f')   # real save time (Unix s)
K_U, K_I = fl.key('UniqueCollectibles'), fl.key('InfiniteCollectibles')
K_KEYS, K_TIME, K_FLAGS, K_COUNT, K_TURNED = (fl.key('keys'), fl.key('timestampsSec'), fl.key('stateFlags'),
                                              fl.key('foundCounts'), fl.key('turnedInCounts'))      # 9607f9af
COLS = {'U': (K_KEYS, K_TIME, K_FLAGS), 'I': (K_KEYS, K_TIME, K_FLAGS, K_COUNT, K_TURNED)}
N_ENTRIES = {'U': 722, 'I': 887}
DONE = 5
RETURNED = 7                                               # a Kenton treasure returned to him (owner's playthrough)
TP = 'totalprogressmade'
NC = 'numcollected'
M32 = 0xffffffff


# ---------------------------------------------------------------------------------------------- joaat state helpers
def _step(h, c):
    h = (h + c) & M32
    h = (h + (h << 10)) & M32
    return h ^ (h >> 6)


def _fin(h):
    h = (h + (h << 3)) & M32
    h ^= h >> 11
    return (h + (h << 15)) & M32


def _from_state(state, suffix):
    """joaat of P + suffix given the internal joaat state of P (no finalisation)."""
    h = state
    for c in suffix.encode():
        h = _step(h, c)
    return _fin(h)


def _family(state, fmt, numbers):
    return [_from_state(state, fmt % n) for n in numbers]


# ---------------------------------------------------------------------------------------------- key sets
HOOPS = [fl.joaat('basketballhoop%d' % n) for n in range(100)]
AHOL = [fl.joaat('streetartaholtrashloc%03d' % n) for n in range(1, 113)]
FLAMINGO_SUFFIXES = (
    '001a 001b 001c 001d 002a 003a 004a 004b 004c 005a 006a 006b 007a 008a 009a 010a 011a 012a 013a 014a 015a 016a '
    '017a 018a 019a 020a 020b 021a 021b 022a 022b 022c 022d 023a 024a 025a 026a 026b 027a 027b 028a 028b 029a 030a '
    '031a 032a 033a 034a 035a 036a 037a 038a 039a 039b 040a 041a 041b 042a 043a 044a 045a 046a 047a 048a 049a 050a '
    '050b 051a 052a 052b 053a 054a 055a 056a 057a 058a 059a 060a 061a 062a 063a 064a 065a 066a 067a 068a 069a 070a '
    '071a 072a 073a 074a 075a 076a 077a 078a 079a 080a 081a 082a 083a 084a 085a 086a 087a 088a 089a 090a 091a 092a '
    '093a 094a 095a 096a 097a 098a 099a 100a 101a 102a 103a 104a 105a 106a 107a').split()
FLAMINGOS = {s: fl.joaat('pinkflamingoslocation' + s) for s in FLAMINGO_SUFFIXES}
# The game's document table lists exactly 11 '<Title> - Issue N' magazines; all 11 keys are collectiblemagazine<topic>
# (the last three cracked in round 16 against the three probable keys, 0 decoy hits: Manly Gaze, Pêche, ¡BOMBAZO!).
MAGAZINE_TOPICS = ('cars', 'conspiracy', 'fishing', 'fitness', 'guns', 'prepper', 'superrich', 'wealth',
                   'maleporno', 'femaleporno', 'spanishgossip')
MAGAZINES = {t: fl.joaat('collectiblemagazine' + t) for t in MAGAZINE_TOPICS}
MAGAZINE_UNNAMED = {'bddb04f2': 0xbddb04f2}               # the A1 find that moved the line 1 -> 2: a book or comic
MAGAZINE_PROBABLE = ()                                    # all three earlier 'probable' keys are named magazines now
BOOKSWAPS = {'%03d' % n: fl.joaat('collectiblelibrarybook%03d' % n) for n in range(1, 8)}
WATCH_BRANDS = (('blancgiroux', 12), ('crowex', 13), ('novak', 9))
WATCHES = {'%s%03d' % (b, n): fl.joaat('watch%s%03d' % (b, n)) for b, k in WATCH_BRANDS for n in range(1, k + 1)}
MAGSTYLE_GROUPS = (('tattoo', 17, 'Magazine Tattoos'), ('makeup', 8, "Lucia's Magazine Styles"),
                   ('hairstylefemale', 7, "Lucia's Magazine Styles"), ('hairstylemale', 7, "Jason's Magazine Styles"))
MAGSTYLES = {'%s%03d' % (g, n): fl.joaat('uniquelook%s%03d' % (g, n)) for g, k, _ in MAGSTYLE_GROUPS for n in range(1, k + 1)}
WYMAN = {c: fl.joaat('wyman%svehicle' % c) for c in ('kitcar', 'mamba', 'riata', 'transgressor', 'deviant')}
# shells of Wyman's cars among the unnamed unique keys, as far as game-written saves show them (THE SCAN FAMILY AND THE
# MISSIONS, 1.53.0): read only, never written
WYMAN_SHELLS = {'transgressor': (0x459290fb, 0x53c7ad65, 0xb02ce62e), 'mamba': (0xd2637ee8, 0x50c8c888)}
# 1.55.0 (GitHub #166, WYMAN'S SHELLS below): all 15 shell keys, from the game's GameShape container
# americasstory000/collectibles/excon.zmt (layer excon_projectcars): its per-node selectors switch a node on by these
# CollectibleIds. Never in 'unidentified' or 'everything'; reset only by the experimental sweep undo (wyman_shells).
WYMAN_SHELLS_ALL = (0x19bdda73, 0x572e80f9, 0x0860b7b9, 0x6c6cab75, 0xe821aa64, 0x459290fb, 0xf6181328, 0xd2637ee8,
                    0xa0159a4d, 0x50c8c888, 0x33c441b0, 0xcefaf090, 0x53c7ad65, 0xb02ce62e, 0xabd9fea9)
# a timestamp shared by this many entries of the two tables is a bulk edit's (SWEPT): no game-written save here has more
# than 3 entries on one real time, and the 1 the game writes for hoops, magazines and some unnamed keys was never on a
# shell or a luxury watch in a game-written save
SWEEP_MIN = 20
# 1.55.0 (issues #116 and #138, HIDEOUT WATCHES below): the gang hideouts whose loot includes one of the 34 luxury
# watches -> that watch's key (115 game-written saves: the key is found exactly when the hideout's watch slot is taken)
HIDEOUT_WATCHES = (('compoundkoltbowlingalley', 'crowex013'), ('compoundlapolillanegrafishwarehouse', 'crowex009'),
                   ('compoundcriminalweaponsexport', 'crowex011'), ('compoundguardiabrothersdistributioncenter', 'blancgiroux011'),
                   ('compoundguardiabrothersstagingpoint', 'crowex005'), ('compoundpttyabandonedcommunitycenter', 'novak006'),
                   ('compoundpttyhouselockup', 'blancgiroux010'), ('compoundlapolillanegrasafehouse', 'blancgiroux012'))
SCAN146 = _family(0x73eb3813, '%03d', range(1, 147))      # underwater discoveries + other scan targets (not split)
UNDERWATER_KNOWN = (0xe1551980,)                           # #046, found at A0 two minutes before the Ocio doubloons
DOUBLOONS_OCIO = _family(0xf69a5e42, '%d', range(0, 4))
GOLD_DOUBLOONS = [fl.joaat('golddoubloonlocation%03d' % n) for n in range(1, 100)]
INF303 = _family(0xd693c97f, '%03d', range(1, 304))
METEORITES = INF303                                        # the 303 family are the meteorites (see PICKUPS)
AHOL_MAP = 0x570bff9c                                      # the Discovery category streetartahol (discovery.py)
# Read all seven sites. Preserve the legacy 30-key experimental write scope below.
KENTON_ALL = tuple(int(key, 16) for group in kentondata.TREASURES.values() for key in group)
KENTON_TREASURES = (0x82c98b2b, 0x6582624d, 0xee45df9f, 0xd6057100, 0xdf7ca845, 0x97b48f8b, 0x691fe532, 0xc138c2c1,
                    0x68e510ef, 0xad2576d1, 0xab4a4eeb, 0xa2f04a0d, 0x28b6d5cb, 0x52b83662, 0xcb19ec97, 0x74265e93,
                    0x5e98f6be, 0x2b67b3f1, 0x52ca3266, 0x653a219b, 0x521b7e54, 0x0f8ac5dd, 0x6c8870a3, 0x2b02365a,
                    0x4254a188, 0xa539f30a, 0x2708959b, 0x2e399177, 0x6dab17f2, 0xeed658e3)
KENTON_SETS = ('numcollected', 'collectiblesetscompleted')  # dc34099e, story000: the KENTON SETS COMPLETED counter
# 1010 murals, SCAN146 #99-103. Their own set: a reset of these five does not wait on the rest of the scan family.
MURALS_1010 = (0x59818da8, 0x9c16f4d0, 0x8ac4522b, 0xc18ebfbf, 0xae5f1960)
DOUBLOONS_COLLECTED = 0x09544ec5                           # contact count a gold-doubloon pickup moved 3 -> 4
CARD_SETS_DONE = ('numcollected', 'sportcardsetscompleted')  # 3207163f, cracked 1.56.0: card sets completed (CARDS BACK)
CARD_SETS_TURNED_IN = CARD_SETS_DONE                         # its 1.55.0 name (read as 'setsTurnedIn')
ALL_SETS = ('numcollected', 'allsets')                       # Kenton's sets + the card sets in every game-written save
CARDS = [int(x, 16) for x in ''.join((
    '00f01fa2 02d39699 0343c784 048d7be0 049e23a3 050c218c 06c445b2 077e70f7 08c8f7c2 08fb3d65 092176f0 0a211716 ',
    '0ae56874 0b5e4e80 0c8425d7 0d803ab7 0da43565 0db76332 0de8779b 0ec8cc84 0f292365 0f489d54 1012f014 10154655 ',
    '106d0e1a 109d60e4 10f2c7c7 133604f0 137b77d0 13947c0a 1400ef20 1448d99e 14bd4f01 14ce6f2d 1510a096 153b7d71 ',
    '154ab3df 15b41cd5 15dd4bcb 165485f2 16d5af68 176224ac 189e765a 18c5df20 1901834a 192e1dd8 19d57817 1a078da5 ',
    '1b8aba5c 1be6ce57 1d4206b7 1d782bea 1db04e77 1ef84be7 1f241309 1f9efe8f 20440a6a 20736295 21224c7f 220e9418 ',
    '22364108 232a8d5d 23be296f 24d59d1c 24de9824 263f5855 2643e352 2703387e 2a1f8754 2a4de7b5 2a7ad729 2b088cfb ',
    '2b282f5d 2bf4af29 2d2fae79 2df1f57b 2e054e23 2e092ba0 2e58cad9 2e5df19d 2e76183b 2ea8a406 2ea8be21 2f888f16 ',
    '2f98ba8e 2fa55a7c 2fdd616b 2feda9f6 2ff95c91 2ffc0d8f 303b5db5 30545cfb 305ea4a2 30996ab4 30c0b846 31934269 ',
    '3271ab33 32e13752 32f3cd36 331a3317 33e24a63 340f43ae 341ce88d 34ddead6 351ae1d5 352aec78 36e3667a 36e8d5b3 ',
    '376eba26 3828bd3a 386388c3 386b274a 398583c2 39e106d7 39fb6a26 3b6d2154 3cb89cae 3dacd128 3df219a7 3f354d82 ',
    '3ff90023 3ffcccce 4050b116 407d7114 40dcd84c 41af7863 41d0bdf5 42343ab7 42eddfca 431072a0 435704f8 43b480e2 ',
    '43f750a4 4405a8d8 4459b221 445f338f 44dae8b3 453d6953 455a340e 45c614ed 46288c46 4657c20f 46a57460 46c45c76 ',
    '470093f0 4850c2f2 48941959 48f7bcd2 4ac7f0df 4af76a4f 4bccff6b 4c36ff68 4cb81f91 4ce552cf 4d01e51d 4d3f38a3 ',
    '4de89038 4e613e05 4ee46f64 4f1062af 4f602f8c 500f931f 50679dce 508153b4 50cdf5cf 50f1e1ad 5140ad28 514a3436 ',
    '514c6370 51f0c6dd 5300b78e 5419be28 55600f1e 56932e79 571f0c03 579de0e2 57bfd80f 57d4bf08 58309dfa 587acc34 ',
    '59c57d17 5b41c467 5bb7ec56 5bc358b9 5be3221a 5bfc8b0a 5c5ff1a6 5c8e41ce 5d52749e 5db33c04 5e5bc632 5eab2610 ',
    '5ecd5d10 5f09452e 5fa2c633 5fc2e954 603cd250 6107c6d0 61928faa 6203180e 620d0c57 627feb34 62a4557c 62afce89 ',
    '62c191a7 64ef2d07 6594783f 6659d2bf 66f11953 673ef516 6789b250 67dc8559 6940ca38 69818e68 6a66b4b9 6a80ceaf ',
    '6b661eaf 6b6f10f7 6b9ec648 6ba59690 6c608f07 6c6e29d4 6d5f84e8 6e1772d4 6f06a3da 6f1cd701 6fc07d27 7020e158 ',
    '708daff3 70aea6d9 71eaf1c2 721099cd 72ee9d8f 7324880e 7329b6ad 7341ab52 73d11232 74314490 7578d8bb 75e96e06 ',
    '763592f8 776dea32 77e5e66a 77f0b5cc 7818f724 78922e61 799ee75e 79a860b4 79c3abc4 7a2ad505 7bff2e99 7c92a41b ',
    '7d4b1705 7e7c2259 7f0a9519 7fb140e2 800d7c8a 814bde98 81c6da2c 8233cd45 828862ba 82e1fe79 830f3ee3 83c356b6 ',
    '841cceb8 855fa773 85ea4553 86b8fb8b 87046b41 87b4e7f1 88b7b6d9 89826a64 8997d8ce 8a0d4170 8a56e7a3 8b433016 ',
    '8c307541 8c87e1d5 8cffb5bf 8d7539a8 8dfec2d8 8e68a5d2 905b2dc8 90e341ef 912ad862 91de8e2a 9243f182 93b99652 ',
    '94169672 9780fc9d 97a50bc8 97c73a3b 9878a8d4 995a0d10 9a0d66b5 9a2458bb 9ac312b5 9b7e440b 9bbd9a9c 9c302718 ',
    '9c327f87 9d541504 9d8a7381 9da2089c 9e5de013 9e8c5f38 9ecc9b92 9f0d8320 9fea54ae a059e3de a12d802f a1397659 ',
    'a18a53f9 a267245f a31a4dd7 a36d8c59 a37bf492 a6eea6bc a7eefdc2 a8870043 a88eb28c a8f8a6b2 a90e42dc a9660de6 ',
    'a9f8ab84 aab63b7d aaf44d24 abdc90aa ac419293 ac7088f0 ad78c423 adcf3fc2 af16bad8 af4edfa8 afa41321 afa50449 ',
    'afc55da3 afd5868d b02cc92c b071fa32 b0eaa998 b1a147ee b20e375c b3760039 b3d1bde1 b4a5d204 b51c2cef b5484e80 ',
    'b59983a5 b60960ed b6e7969f b70f8a81 b7e92849 b95194d0 b994ccef ba057c5c badd9b00 baf7745a bb862ca0 bc824dfc ',
    'bd3486bd bdb9f6d0 bf3ea6e9 bfb94f95 bfd206fb bfdb61e1 c0172b83 c0216890 c12ca6ff c15610e6 c15aa621 c1b9a927 ',
    'c2116bb5 c30be253 c3f6e7a3 c4c45597 c4dde9b0 c573f8fd c6181e1e c6d35567 c6d47706 c6f36a5e c7e45d2f c8d653ae ',
    'c8ea9878 c9053093 c9564945 c95e17b4 c9d2ce29 ca34b660 ca690080 cbbb99ae cca8c342 cce23291 cd135d16 ce29e394 ',
    'ce5e68e1 cf7537e3 cfdb45fa d042a161 d0a624a5 d1c83399 d274f429 d2a4f27f d3a2f817 d41f1c72 d477ad69 d4fbc37a ',
    'd54d51bd d5b89747 d5badc22 d9558bac d98cf3c8 da4ef492 da632e8f dacfae14 db26cc1d dc287a59 dd120c4f dd3d61eb ',
    'dd6228aa ddb0cb10 ddb90a80 df3c54c5 dfdfbb20 e02065d5 e08f15a2 e1b971f4 e1d7e82f e1e95d20 e23e1294 e24d3dec ',
    'e2e8ad2e e31bef60 e33a6d7a e3f4df6e e49629b7 e5ee1416 e7937d92 e7e860ff e8031239 ea22b147 ea68dcf2 eabd9406 ',
    'ebd4f621 ec773775 ed13c814 eea3bcf7 eeb227a7 ef22a845 ef358d87 ef711b98 ef91f4b2 f0531458 f0a0ce00 f0c56036 ',
    'f10cc09c f114c845 f1d4484b f2cc2369 f4b78cdd f4d87bb4 f50a7b2f f55317af f6895f6b f694607c f69a5487 f86da63b ',
    'f8860e6b f9675d91 f96fde74 f9facab0 fa9daf56 fabee403 fb848249 fd33c453 fd41e095 ff358ccb ff938ecf fff7d795 ',
)).split()]   # the 480 InfiniteCollectibles keys with no numeric suffix
# 1.55.0 (GitHub #121, CARD ITEMS below): each card's item, team (its set), player and label (carddata.py, generated by
# tools/gen_carddata.py from the game's item database)
CARD_ITEM = {k: i for k, i, _, _, _ in carddata.CARDS}
CARD_TEAM = {k: t for k, _, t, _, _ in carddata.CARDS}
CARD_PLAYER = {k: p for k, _, _, p, _ in carddata.CARDS}
CARD_LABEL = {k: lb for k, _, _, _, lb in carddata.CARDS}
CARD_TEAMS = tuple(dict.fromkeys(t for _, _, t, _, _ in carddata.CARDS))
CARD_CHARACTERS = ('lucia', 'jason')

# category -> (checklist line key or None, state, refusal code or None)
CATEGORIES = (
    ('magazines', 'magazines', 'proven', None),
    ('bookswaps', 'magazines', 'experimental', 'unproven_format'),
    ('cards', 'cardsets', 'proven', None),
    ('watches', 'styles', 'proven', None),
    ('magazinestyles', 'styles', 'experimental', 'unproven_format'),
    ('flamingos', None, 'experimental', 'unproven_format'),
    ('scantargets', 'waink', 'experimental', 'unproven_format'),       # the 146-key family: underwater + WAiNK, not split
    ('unidentified', None, 'experimental', 'unproven_format'),         # the 86 unnamed unique keys (the 5 posters among them)
    ('kenton', 'kenton', 'experimental', 'unproven_format'),
    ('extras', None, 'experimental', 'unproven_format'),               # Ahol street art, gold doubloons, meteorites
    ('underwater', 'underwater', 'alias', None),
    ('waink', 'waink', 'alias', None),
    ('playlists', None, 'alias', None),
)
BY_CAT = {c[0]: c for c in CATEGORIES}
WRITABLE = ('magazines', 'cards', 'watches')               # what 'all' means
EXPERIMENTAL = ('bookswaps', 'magazinestyles', 'flamingos', 'scantargets', 'unidentified', 'kenton', 'extras')
# a name that stands for others: 'styles' = both style sets; the scan family is one write for both of its lines;
# 'flamingoplaylists' = both 100% lines that share the two unnamed percentage rows; 'everything' = every writable and
# experimental category (never the five Ultimate Edition Wyman cars, and not the hoops: hoops.py has those)
ALIASES = {'styles': ('watches', 'magazinestyles'), 'underwater': ('scantargets',), 'waink': ('scantargets',),
           'playlists': ('unidentified',), 'flamingoplaylists': ('flamingos', 'unidentified'),
           'everything': WRITABLE + EXPERIMENTAL}
REASONS = {
    'bookswaps': 'The 7 keys are cracked (collectiblelibrarybook001-007), but no book swap was ever read in these saves: '
                 'the (1, 5) shape is taken from the magazines. Experimental opt-in only.',
    'magazinestyles': 'The 39 keys are cracked (uniquelook<tattoo|makeup|hairstylefemale|hairstylemale>001-0NN), but no '
                      'magazine style was ever scanned in these saves: the (time, 5) shape is taken from the watches, and '
                      'whether the store unlock the game promises is kept anywhere else is unknown. Experimental opt-in only.',
    'flamingos': 'The 125 keys are cracked, but no flamingo was ever destroyed in these saves: the timestamp convention '
                 '(1 or real time) and the percentage row (66d7b9dd or 69ed6abb) are unknown. Experimental opt-in only.',
    'scantargets': 'The 146 keys of the numbered family (prefix state 73eb3813) hold the 33 underwater discoveries and the '
                   'WAiNK locations; nothing in a save says which numbers are which, so every one of them is marked found '
                   '(the 100% saves have all 146) and both lines are set to 100. In two 100% saves all 146 were written '
                   'by a bulk edit and the game kept them; no 146-key scan was ever played in the saves here. The game '
                   'records each scan on the map as it is played, and that per-location state is probably 0xa452f0bf '
                   '(discovery.py, unconfirmed), which is left alone (not guessed): so a swept save keeps the completion '
                   'count but individual targets (e.g. Peewees billboards, Vice Beach utility markings) can still show '
                   'unscanned on the in-game map and cannot be rescanned once that activity is over (GitHub #242). This '
                   'family waits only for the story to be complete (GitHub #240; the five Wyman cars gate the unnamed '
                   'keys, not this family, since the shells it watches are among the unnamed keys). Experimental.',
    'unidentified': 'The remaining unique keys without group names (the 5 playlist posters, 6 of Jason\'s styles and some magazines, '
                    'books and comics are among them). Every one is found in both 100% saves. The 15 shells of Wyman\'s '
                    'Classic Car Collection are never marked (WYMAN\'S SHELLS). Experimental.',
    'kenton': 'Experimental write scope only. The original 30 of 41 treasures and the four '
              'N.S. del Ocio doubloon pickups (3 + 3 + 3 + 1 = 10), numcollected.collectiblesetscompleted = 6 and the line '
              'at 100. Kenton\'s payment (lifetimemoneyearned.soldkentontreasures) is not written: no money is made up. '
              'The sets show as completed; whether the game also wants them handed over is not known. Experimental.',
    'extras': 'Collectibles with no checklist line: the 112 Ahol street-art spots, the 99 gold doubloon pickups and the 303 '
              'meteorites (the second listing of bb37d528 stays empty, as in the 100% saves), written as the game '
              'writes a pickup, with numcollected.collectibles and the Ahol map category (see PICKUPS); they are not '
              'put in the pockets. The five Ultimate Edition Wyman cars and the hoops (hoops.py) are left alone. '
              'Experimental.',
}
LINE_SETS = {'magazines': ('magazines', 'bookswaps'), 'styles': ('watches', 'magazinestyles')}
LINE_LABELS = {'magazines': 'Magazines, books & comics, part of 100% completion',
               'styles': 'Discovered styles, part of 100% completion'}


# ---------------------------------------------------------------------------------------------- table access
def _tables(t):
    """{'U'|'I': {'cols': {column key: (object start, [tokens])}, 'pos': {key: [positions]}}}; checks the layout."""
    root, _ = fl.walk(t, fl.CODE, fl.key(SEC))
    mem = {k: vs for k, vs, ve in fl.members(t, root)}
    out = {}
    for name, tk in (('U', K_U), ('I', K_I)):
        if tk not in mem:
            raise fl.FeatureError('layout_changed')
        cols = {}
        for k, cs, ce in fl.members(t, mem[tk]):
            if k in COLS[name]:
                cols[k] = (cs, fl.typed_values(t, cs)[1])
        if set(cols) != set(COLS[name]) or {len(v[1]) for v in cols.values()} != {N_ENTRIES[name]}:
            raise fl.FeatureError('layout_changed')
        pos = {}
        for i, x in enumerate(cols[K_KEYS][1]):
            pos.setdefault(int(x) & M32, []).append(i)
        out[name] = {'cols': cols, 'pos': pos}
    return out


def _entry(tabs, name, i):
    """(timestamp, flags[, foundCount, turnedInCount]) of entry i."""
    return tuple(int(tabs[name]['cols'][c][1][i]) for c in COLS[name][1:])


def _found(tabs, name, keys):
    """(found, other, missing) over keys: found = stateFlags 5, other = any other non-zero state."""
    f = o = m = 0
    for k in keys:
        ps = tabs[name]['pos'].get(k & M32)
        if not ps:
            m += 1
            continue
        e = _entry(tabs, name, ps[0])
        if e[1] in (DONE, RETURNED):         # 7 = returned to Kenton; a bulk-marked 100% save also has every entry at 7
            f += 1
        elif any(e):
            o += 1
    return f, o, m


def _save_time(s):
    t = s.text(SPAWN)
    a, e = fl.walk(t, *SPAWN_PATH)
    return int(t[a:e])


def _line(st, key):
    ln = checklist.BY_KEY[key]
    pct = st.value(TP, ln['qual'])
    return {'label': ln['label'], 'percent': pct, 'value': None if pct is None else int(round(pct * ln['of'] / 100.0)),
            'of': ln['of'], 'percentRow': 'totalprogressmade.%s' % (ln['qual'] if isinstance(ln['qual'], str) else fl.hexid(ln['qual']))}


GATED = ('scantargets', 'unidentified')     # the categories scan_gate holds back
# What each gated category waits for before a sweep is allowed (GitHub #240, Paoaoaoaoao, 1.56.0). The only mission
# scans ever identified are the 15 Wyman shells, and the game files pin every one of them to the unnamed unique keys
# (WYMAN'S SHELLS), never to the 146 scan family; the shells are also always left out of a write. So the 146 family
# (underwater discoveries + WAiNK locations) is held by the story alone: once no story mission is left, nothing waits
# on those scans. Requiring the five Wyman cars there was an over-broad proxy from when the shells' home was unknown,
# and it can never be met on a Standard Edition save (Wyman's Classic Car Collection is Ultimate Edition content), so
# it wrongly blocked WAiNK and underwater for Standard Edition players. The unnamed keys ('unidentified') keep both
# conditions: the shells live among them, and nothing shows the rest of that group is free of mission scans.
GATE_NEEDS = {'scantargets': ('story',), 'unidentified': ('story', 'wyman')}


def scan_gate(tabs, st, category='scantargets'):
    """Whether a gated category may be swept (THE SCAN FAMILY AND THE MISSIONS): {'open', 'waitingFor' (subset of the
    category's GATE_NEEDS, within ['story', 'wyman']), 'storyPercent', 'wymanCars': {car: collected}, 'category'}.
    The 146 scan family ('scantargets': underwater + WAiNK) waits for the story alone; the unnamed keys
    ('unidentified') also wait for the five Wyman cars (GitHub #240)."""
    cars = {}
    for c, k in WYMAN.items():
        ps = tabs['U']['pos'].get(k & M32)
        cars[c] = bool(ps) and _entry(tabs, 'U', ps[0])[1] in (DONE, RETURNED)
    story = st.value(TP, 'story')
    needs = GATE_NEEDS[category]
    waiting = (['story'] if 'story' in needs and not (story is not None and story >= 99.999) else []) \
        + (['wyman'] if 'wyman' in needs and not all(cars.values()) else [])
    return {'open': not waiting, 'waitingFor': waiting, 'storyPercent': story, 'wymanCars': cars, 'category': category}


def _stamps(tabs):
    """How many entries of the two tables carry each non-zero timestamp (SWEEP_MIN)."""
    n = collections.Counter()
    for name in ('U', 'I'):
        for v in tabs[name]['cols'][K_TIME][1]:
            if int(v):
                n[int(v)] += 1
    return n


def _swept(tabs, name, k, stamps):
    """True when key k's entry is found (5 or 7) with a timestamp a bulk edit shared (SWEEP_MIN)."""
    ps = tabs[name]['pos'].get(k & M32)
    if not ps:
        return False
    e = _entry(tabs, name, ps[0])
    return e[1] in (DONE, RETURNED) and stamps.get(e[0], 0) >= SWEEP_MIN


def _shells(tabs, stamps):
    """The 15 Wyman shell keys: [{'key', 'car' (the pinned ones), 'entry', 'found', 'swept'}]."""
    car = {k: c for c, ks in WYMAN_SHELLS.items() for k in ks}
    out = []
    for k in WYMAN_SHELLS_ALL:
        ps = tabs['U']['pos'].get(k & M32)
        e = _entry(tabs, 'U', ps[0]) if ps else None
        out.append({'key': fl.hexid(k), 'car': car.get(k), 'entry': list(e) if e else None,
                    'found': bool(e) and e[1] in (DONE, RETURNED), 'swept': _swept(tabs, 'U', k, stamps)})
    return out


def _hideout_watch_taken(st, owner):
    """True when the hideout's watch slot is taken (gangs.py: 0e3a164e under a slot whose 6112a557 label is a watch)."""
    o = fl.joaat(owner)
    for q in gangs.SLOTS:
        item = st.value(gangs.B_SLOT_ITEM, q, o)
        if item and gangs.ITEM_LABELS.get(item & M32) in gangs.WATCH_LABELS and st.value(gangs.B_SLOT_TAKEN, q, o):
            return True
    return False


def _hideout_watches(tabs, st, stamps):
    """The 8 hideout watches: [{'owner', 'name' (the map's), 'watch', 'key', 'taken', 'found', 'swept'}]."""
    out = []
    for owner, w in HIDEOUT_WATCHES:
        k = WATCHES[w]
        ps = tabs['U']['pos'].get(k & M32)
        e = _entry(tabs, 'U', ps[0]) if ps else (0, 0)
        out.append({'owner': owner, 'name': gangs.MAP_NAMES[owner][1], 'watch': w, 'key': fl.hexid(k),
                    'taken': _hideout_watch_taken(st, owner), 'found': e[1] in (DONE, RETURNED),
                    'swept': _swept(tabs, 'U', k, stamps)})
    return out


def _held_out_watches(tabs, st):
    """Watch names the watches pick leaves out: a hideout's watch whose slot the hideout hasn't had taken."""
    return {h['watch'] for h in _hideout_watches(tabs, st, {}) if not h['taken']}


def _magstyle_keys(group):
    return [v for n, v in MAGSTYLES.items() if n[:-3] == group]


def _magstyle_complete(tabs, edits=None):
    """{group: every magazine of it found (5 or 7)}, counting the edits queued (MAGAZINE STYLES)."""
    return {g: _all_found(tabs, edits or {}, 'U', _magstyle_keys(g)) for g, _, _ in MAGSTYLE_GROUPS}


def _magstyle_swept(tabs, stamps):
    """{group: [names of its magazines found with a bulk edit's shared timestamp]}."""
    return {g: [n for n, v in MAGSTYLES.items() if n[:-3] == g and _swept(tabs, 'U', v, stamps)] for g, _, _ in MAGSTYLE_GROUPS}


def _magstyle_read(s, tabs, stamps):
    """The store unlocks and the put-back offer of MAGAZINE STYLES, for read()."""
    import magstyleunlocks as MU
    complete = _magstyle_complete(tabs)
    swept = _magstyle_swept(tabs, stamps)
    try:
        groups = MU.status(s, complete)
        problem = None
    except fl.FeatureError as e:
        groups, problem = {}, str(e)
    unlockable = [g for g, x in groups.items() if x['complete'] and x['locked']]
    return {'groups': groups, 'problem': problem, 'notWritten': list(MU.GROUPS_NOT_WRITTEN),
            'unlockable': unlockable, 'toUnlock': sum(len(groups[g]['locked']) for g in unlockable),
            'swept': {g: v for g, v in swept.items() if v}, 'sweptCount': sum(len(v) for v in swept.values()),
            'experimental': True}


def _card_flags(tabs, edits=None):
    """{card key: stateFlags} of each card's entry, counting the edits queued."""
    q = (edits or {}).get(('I', K_FLAGS), {})
    out = {}
    for k in CARDS:
        i = tabs['I']['pos'][k][0]
        out[k] = int(q[i]) if i in q else _entry(tabs, 'I', i)[1]
    return out


def _sets_plan(tabs):
    """'Every card but one player per team' (CARD SETS): per team the player left on the map, one with no card of theirs
    found, sold or touched (all-zero entries), the one with fewest cards first, then the first in CARDS order.
    -> [{'team', 'name', 'player', 'leftOut': [keys], 'mark': [keys]} | {'team', 'name', 'player': None}]."""
    plan = []
    for team in CARD_TEAMS:
        players = collections.OrderedDict()
        for k in CARDS:
            if CARD_TEAM[k] == team:
                players.setdefault(CARD_PLAYER[k], []).append(k)
        free = [p for p, ks in players.items()
                if all(not any(_entry(tabs, 'I', i)) for k in ks for i in tabs['I']['pos'][k][:1])]
        if not free:
            plan.append({'team': team, 'name': carddata.TEAM_NAMES[team], 'player': None, 'leftOut': [], 'mark': []})
            continue
        p = min(free, key=lambda x: len(players[x]))
        plan.append({'team': team, 'name': carddata.TEAM_NAMES[team], 'player': p, 'leftOut': players[p],
                     'mark': [k for q, ks in players.items() if q != p for k in ks]})
    return plan


def _card_kind(e, stamps):
    """What a card's entry says about it (CARDS BACK): 'zero' (never found, all four columns 0, as the game writes every
    card not picked up), 'bulk' ((t, 5, 1, 0) with a timestamp SWEEP_MIN or more entries share: a bulk edit marked it),
    'again' ((t, 5, 2 or more, 0): picked up again after a bulk edit marked it, the #121 duplicate pickup) or 'own'
    (anything else: picked up in play, sold or turned in)."""
    if not any(e):
        return 'zero'
    if e[1] == DONE and e[3] == 0 and e[2] == 1 and stamps.get(e[0], 0) >= SWEEP_MIN:
        return 'bulk'
    if e[1] == DONE and e[3] == 0 and e[2] >= 2:
        return 'again'
    return 'own'


def _back_plan(tabs, stamps, rows):
    """CARDS BACK: per team, the player whose cards would go back on the map. rows: items.pocket_rows of the card items
    ({item: [(who, ok)]}). -> [{'team', 'name', 'status', 'player', 'keys', 'pockets'}], status:
      open     a player of the set has no card found at all, so the set is incomplete already ('player' is that one,
               the fewest cards first): nothing to put back
      counted  every player of the set has a card found in play (own): the set was completed by real pickups, which is
               when the game counts it (numcollected.sportcardsetscompleted), so it is never reopened
      ready    'player' is one with no card found in play and at least one marked by a bulk edit (bulk or again), whose
               held card items are all pocket rows the edit can take out; 'keys' are the entries that go back to zero
               (bulk and again; the player's never-found colours are zero already), the fewest first
      stuck    every player without a card found in play holds a card item in a row of another shape"""
    out = []
    for team in CARD_TEAMS:
        players = collections.OrderedDict()
        for k in CARDS:
            if CARD_TEAM[k] == team:
                players.setdefault(CARD_PLAYER[k], []).append(k)
        kind = {k: _card_kind(_entry(tabs, 'I', tabs['I']['pos'][k][0]), stamps) for ks in players.values() for k in ks}
        d = {'team': team, 'name': carddata.TEAM_NAMES[team], 'status': None, 'player': None, 'keys': [], 'pockets': {}}
        zero = [p for p, ks in players.items() if all(kind[k] == 'zero' for k in ks)]
        if zero:
            p = min(zero, key=lambda x: len(players[x]))
            d.update(status='open', player=p, keys=list(players[p]))
            out.append(d)
            continue
        if all(any(kind[k] == 'own' for k in ks) for ks in players.values()):
            d['status'] = 'counted'
            out.append(d)
            continue
        cands = []
        for p, ks in players.items():
            if any(kind[k] == 'own' for k in ks):
                continue
            back = [k for k in ks if kind[k] in ('bulk', 'again')]
            held = [x for k in back for x in rows.get(CARD_ITEM[k], [])]
            if back and all(ok for _, ok in held):
                cands.append((len(back), len(ks), p, back, held))
        if not cands:
            d['status'] = 'stuck'
            out.append(d)
            continue
        n, _, p, back, held = min(cands, key=lambda c: c[:2])         # min() keeps the first in CARDS order on a tie
        pockets = collections.Counter(who for who, _ in held)
        d.update(status='ready', player=p, keys=back, pockets=dict(pockets))
        out.append(d)
    return out


def _back_rows(b):
    """items.pocket_rows of the 480 card items, or None when the inventory can't be read at all."""
    import items
    import money
    try:
        return items.pocket_rows(b, CARD_ITEM.values())
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return None


def _card_items(b, tabs):
    """{'held', 'missing', 'sold'} of the card items, or None when the inventory can't be read: held = cards
    found (5) whose item some inventory holds, missing = found without it (the #121 case), sold = cards at 7."""
    import items
    import money
    try:
        held = items.held_items(b, CARD_ITEM.values())
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, AttributeError):
        return None
    flags = _card_flags(tabs)
    found = [k for k in CARDS if flags[k] == DONE]
    miss = [k for k in found if CARD_ITEM[k] not in held]
    return {'held': len(found) - len(miss), 'missing': len(miss), 'sold': sum(1 for k in CARDS if flags[k] == RETURNED)}


def _unnamed_pct(st):
    return {'66d7b9dd': st.value(TP, 0x66d7b9dd), '69ed6abb': st.value(TP, 0x69ed6abb)}


def _ahol_map(s):
    """'complete' | 'not_started' | [bits set, bits] of the Ahol map category (discovery.py), or None when the save has
    no Discovery section."""
    if not any(e[0] == discovery.SEC for e in s.ents):
        return None
    names, recs = discovery._state(s.text(discovery.SEC))
    if AHOL_MAP in names:
        return 'complete'
    return [recs[AHOL_MAP]['found'], recs[AHOL_MAP]['bits']] if AHOL_MAP in recs else 'not_started'


# ---------------------------------------------------------------------------------------------- read
def _unnamed_unique(tabs):
    """The unique keys no group names (86 in the reference save; the 15 Wyman shells are named since 1.55.0)."""
    known = _known_sets()[0]
    return [k for k in tabs['U']['pos'] if k not in known]


def _flamingo_items(tabs):
    """Read raw records for each flamingo; unknown or ambiguous records are not all-zero entries."""
    items = []
    for suffix, k in FLAMINGOS.items():
        records = []
        for i in tabs['U']['pos'].get(k & M32, []):
            timestamp, flags = _entry(tabs, 'U', i)
            records.append({'index': i, 'timestamp': timestamp, 'flags': flags})
        if not records:
            state = 'missing'
        elif len(records) > 1:
            state = 'duplicate'
        elif records[0]['flags'] in (DONE, RETURNED):
            state = 'recorded_found'
        elif records[0]['timestamp'] == 0 and records[0]['flags'] == 0:
            state = 'zero'
        else:
            state = 'unknown'
        items.append({'suffix': suffix, 'name': 'pinkflamingoslocation' + suffix, 'hash': fl.hexid(k),
                      'state': state, 'records': records})
    return items


def _universe(cat, tabs=None):
    """{label: key} of the keys a category writes (the single-table ones; kenton and extras: see _jobs)."""
    if cat == 'scantargets':
        return {'%03d' % n: k for n, k in enumerate(SCAN146, 1)}
    if cat == 'unidentified':
        if tabs is None:
            raise fl.FeatureError('layout_changed')
        return {fl.hexid(k): k for k in _unnamed_unique(tabs)}
    if cat == 'magazines':
        return dict(MAGAZINES, **MAGAZINE_UNNAMED)
    if cat == 'bookswaps':
        return dict(BOOKSWAPS)
    if cat == 'cards':
        return {fl.hexid(k): k for k in CARDS}
    if cat == 'watches':
        return dict(WATCHES)
    if cat == 'magazinestyles':
        return dict(MAGSTYLES)
    if cat == 'flamingos':
        return dict(FLAMINGOS)
    raise fl.FeatureError('unknown_category')


def _known_sets():
    u = (set(HOOPS) | set(AHOL) | set(FLAMINGOS.values()) | set(MAGAZINES.values()) | set(MAGAZINE_UNNAMED.values()) |
         set(MAGAZINE_PROBABLE) | set(BOOKSWAPS.values()) | set(WATCHES.values()) | set(MAGSTYLES.values()) |
         set(WYMAN.values()) | set(SCAN146) | set(KENTON_ALL) | set(WYMAN_SHELLS_ALL))
    i = set(CARDS) | set(DOUBLOONS_OCIO) | set(GOLD_DOUBLOONS) | set(INF303)
    return u, i


def read(b):
    s = fl.Save(b)
    tabs = _tables(s.text(SEC))
    st = fl.Stats(s.text(fl.STATS))
    U, I = 'U', 'I'
    cats = []

    def cat(key, label, entries, found, line, extra=None):
        state = BY_CAT[key][2]
        d = {'key': key, 'label': label, 'entries': entries, 'found': found[0], 'otherState': found[1], 'missing': found[2],
             'line': line, 'state': state, 'reason': REASONS.get(key) if state != 'proven' else None}
        d.update(extra or {})
        cats.append(d)

    mags = list(MAGAZINES.values()) + list(MAGAZINE_UNNAMED.values())
    fm = _found(tabs, U, mags)
    fb = _found(tabs, U, BOOKSWAPS.values())
    cat('magazines', 'MAGAZINES, BOOKS & COMICS FOUND', len(mags), fm, _line(st, 'magazines'),
        {'named': {n: fl.hexid(k) for n, k in MAGAZINES.items()}, 'unnamed': sorted(MAGAZINE_UNNAMED),
         'probable': [fl.hexid(k) for k in MAGAZINE_PROBABLE], 'probableFound': _found(tabs, U, MAGAZINE_PROBABLE)[0],
         'gameTotal': 34, 'needed': 30, 'identified': len(mags) + len(BOOKSWAPS)})
    cat('bookswaps', 'MAGAZINES, BOOKS & COMICS FOUND (book swaps)', len(BOOKSWAPS), fb, _line(st, 'magazines'),
        {'names': 'collectiblelibrarybook001..007', 'gameTotal': 7})
    stamps = _stamps(tabs)
    cf = _found(tabs, I, CARDS)
    card_e = [_entry(tabs, I, tabs[I]['pos'][k][0]) for k in CARDS if k in tabs[I]['pos']]
    card_items = _card_items(b, tabs)
    plan = _sets_plan(tabs)
    back_rows = _back_rows(b)
    back = None if back_rows is None else _back_plan(tabs, stamps, back_rows)
    back_read = None if back is None else {
        'teams': [{'team': x['team'], 'name': x['name'], 'status': x['status'], 'player': x['player'],
                   'cards': [CARD_LABEL[k] for k in x['keys']], 'keys': [fl.hexid(k) for k in x['keys']],
                   'pockets': x['pockets']} for x in back],
        'ready': [x['team'] for x in back if x['status'] == 'ready'],
        'open': [x['team'] for x in back if x['status'] == 'open'],
        'counted': [x['team'] for x in back if x['status'] == 'counted']}
    try:
        import guns
        active = guns._active_character(b)
    except Exception:                                  # noqa: BLE001  a save without a player section: no default
        active = None
    cat('cards', 'COLLECTIBLE CARD SETS FOUND', len(CARDS), cf, _line(st, 'cardsets'),
        {'foundCountSum': sum(e[2] for e in card_e), 'counter': st.value(NC, 'collectiblecards'),
         'counterMatches': st.value(NC, 'collectiblecards') == cf[0], 'sets': 18, 'needed': 15,
         'turnedIn': sum(1 for e in card_e if e[3]), 'turnedInSum': sum(e[3] for e in card_e),
         'setsTurnedIn': st.value(*CARD_SETS_TURNED_IN),
         'soldDollars': st.value('lifetimemoneyearned', 'soldsportscards'),
         'needs': "choice['card_items'] = 'skip' or 'give' (with card_character: one pocket row per card found)",
         'items': card_items, 'activeCharacter': active,
         'setsButOne': {'teams': [{'team': p['team'], 'name': p['name'], 'player': p['player'],
                                   'leftOut': [CARD_LABEL[k] for k in p['leftOut']],
                                   'toMark': sum(1 for k in p['mark'] if not any(_entry(tabs, I, tabs[I]['pos'][k][0])))}
                                  for p in plan],
                        'open': sum(1 for p in plan if p['player']),
                        'toMark': sum(1 for p in plan for k in p['mark'] if not any(_entry(tabs, I, tabs[I]['pos'][k][0])))},
         'setsCompleted': st.value(*CARD_SETS_DONE), 'allSets': st.value(*ALL_SETS),
         'setsBack': back_read})
    fw = _found(tabs, U, WATCHES.values())
    hideouts = _hideout_watches(tabs, st, stamps)
    cat('watches', 'DISCOVERED STYLES (luxury watches)', len(WATCHES), fw, _line(st, 'styles'),
        {'brands': {br: _found(tabs, U, [v for n, v in WATCHES.items() if n[:-3] == br])[0] for br, _ in WATCH_BRANDS},
         'gameTotal': 34, 'needs': "choice['watch_items'] = 'skip' (watch garments are not added to the wardrobe)",
         'hideouts': hideouts, 'hideoutHeld': sum(1 for h in hideouts if not h['taken'] and not h['found'])})
    fs = _found(tabs, U, MAGSTYLES.values())
    mag_store = _magstyle_read(s, tabs, stamps)
    cat('magazinestyles', 'DISCOVERED STYLES (magazine styles)', len(MAGSTYLES), fs, _line(st, 'styles'),
        {'groups': {g: _found(tabs, U, [v for n, v in MAGSTYLES.items() if n[:-3] == g])[0] for g, _, _ in MAGSTYLE_GROUPS},
         'gameTotal': 45, 'unidentified': 6, 'stylesLineNeeded': 70, 'stylesIdentified': len(WATCHES) + len(MAGSTYLES),
         'storeUnlocks': mag_store})
    cat('flamingos', 'COCAINE FLAMINGOS DESTROYED', len(FLAMINGOS), _found(tabs, U, FLAMINGOS.values()),
        {'label': 'COCAINE FLAMINGOS DESTROYED', 'of': 100, 'percentRowCandidates': _unnamed_pct(st)},
        {'names': 'pinkflamingoslocation<NNN><a-d>', 'needed': 100, 'items': _flamingo_items(tabs)})
    gate_scan = scan_gate(tabs, st, 'scantargets')
    held_scan = {'scanGate': gate_scan, 'blocked': None if gate_scan['open'] else 'mission_scans'}
    cat('scantargets', 'UNDERWATER DISCOVERIES + WAiNK LOCATIONS (the 146-key family)', len(SCAN146), _found(tabs, U, SCAN146), _line(st, 'waink'),
        dict(held_scan, underwaterLine=_line(st, 'underwater'), needs='both lines are set to 100 when all 146 are found'))
    unk_keys = [k for k in tabs[U]['pos'] if k not in _known_sets()[0]]
    gate_unid = scan_gate(tabs, st, 'unidentified')
    held_unid = {'scanGate': gate_unid, 'blocked': None if gate_unid['open'] else 'mission_scans'}
    cat('unidentified', f'UNIDENTIFIED COLLECTIBLES ({len(unk_keys)} unnamed unique keys, the playlist posters among them)', len(unk_keys),
        _found(tabs, U, unk_keys), {'label': 'UNIQUE PLAYLISTS COMPLETED', 'of': 2, 'percentRowCandidates': _unnamed_pct(st)},
        dict(held_unid, wymanShells={c: _found(tabs, U, ks)[0] for c, ks in WYMAN_SHELLS.items()},
             wymanShellsLeftOut=len(WYMAN_SHELLS_ALL)))
    ex_u, ex_i = list(AHOL), list(GOLD_DOUBLOONS) + list(INF303)
    fx_u, fx_i = _found(tabs, U, ex_u), _found(tabs, I, ex_i)
    cat('extras', 'EXTRA COLLECTIBLES (Ahol street art, gold doubloons, meteorites)', len(ex_u) + len(set(ex_i)),
        (fx_u[0] + fx_i[0], fx_u[1] + fx_i[1], fx_u[2] + fx_i[2]), None,
        {'ahol': fx_u[0], 'goldDoubloons': _found(tabs, I, GOLD_DOUBLOONS)[0],
         'meteorites': _found(tabs, I, list(dict.fromkeys(METEORITES)))[0], 'aholMap': _ahol_map(s)})
    cat('underwater', 'UNDERWATER DISCOVERIES FOUND', 33, _found(tabs, U, UNDERWATER_KNOWN), _line(st, 'underwater'),
        dict(held_scan, identified=len(UNDERWATER_KNOWN), family146Found=_found(tabs, U, SCAN146)[0]))
    cat('waink', 'WAiNK LOCATIONS SCANNED', 108, (0, 0, 0), _line(st, 'waink'), dict(held_scan, identified=0, needed=100))
    cat('playlists', 'UNIQUE PLAYLISTS COMPLETED', 5, (0, 0, 0),
        {'label': 'UNIQUE PLAYLISTS COMPLETED', 'of': 2, 'percentRowCandidates': _unnamed_pct(st)},
        dict(held_unid, identified=0, posters={'The Sniper of La Perle': 4, 'The Vault Radio': 1}))
    dbl = [_entry(tabs, I, tabs[I]['pos'][k][0]) for k in DOUBLOONS_OCIO]
    tre = [_entry(tabs, U, tabs[U]['pos'][k][0]) for k in KENTON_ALL if k in tabs[U]['pos']]
    kl, sets = _line(st, 'kenton'), st.value(*KENTON_SETS)
    t_found = sum(1 for e in tre if e[1] in (DONE, RETURNED)) + sum(1 for e in dbl if e[1] == DONE)
    t_other = sum(1 for e in tre if e[1] not in (0, DONE, RETURNED)) + sum(1 for e in dbl if e[1] not in (0, DONE))
    cat('kenton', 'KENTON SETS COMPLETED', len(KENTON_ALL) + len(DOUBLOONS_OCIO),
        (t_found, t_other, len(KENTON_ALL) - len(tre)), kl,
        {'counter': sets, 'counterRow': 'numcollected.collectiblesetscompleted',
         'counterMatches': None if sets is None or kl['percent'] is None
         else abs(fl.pct32(sets, kl['of']) - kl['percent']) <= 2e-6,
         'treasures': {'entries': len(KENTON_ALL), 'found': sum(1 for e in tre if e[1] in (DONE, RETURNED)),
                       'returned': sum(1 for e in tre if e[1] == RETURNED)},
         'doubloonPickupsOcio': {'entries': 4, 'found': sum(1 for e in dbl if e[1] == DONE),
                                 'doubloons': sum(e[2] for e in dbl), 'of': 10},
         'soldDollars': st.value('lifetimemoneyearned', 'soldkentontreasures'), 'sets': len(kentondata.TREASURES), 'needed': 5})
    gd = [_entry(tabs, I, tabs[I]['pos'][k][0]) for k in GOLD_DOUBLOONS]
    other = {
        'hoops': {'entries': 100, 'found': _found(tabs, U, HOOPS)[0], 'module': 'hoops'},
        'aholStreetArt': {'entries': 112, 'found': _found(tabs, U, AHOL)[0], 'checklistLine': None},
        'wymanCars': {'entries': 5, 'found': _found(tabs, U, WYMAN.values())[0], 'checklistLine': None},
        'scanFamily146': {'entries': 146, 'found': _found(tabs, U, SCAN146)[0],
                          'foundNumbers': [n for n, k in enumerate(SCAN146, 1) if _entry(tabs, U, tabs[U]['pos'][k][0])[1] == DONE]},
        'goldDoubloons': {'entries': 99, 'found': sum(1 for e in gd if e[1] == DONE), 'doubloons': sum(e[2] for e in gd),
                          'foundNumbers': [n for n, e in enumerate(gd, 1) if e[1] == DONE]},   # golddoubloonlocation%03d (the Teleport map)
        'infinite303': {'entries': 303, 'found': _found(tabs, I, INF303)[0], 'listedTwice': 'bb37d528',
                        'what': 'meteorites'},
        'wymanShells': {'entries': len(WYMAN_SHELLS_ALL), 'shells': _shells(tabs, stamps)},
    }
    shells = other['wymanShells']['shells']
    other['wymanShells'].update(found=sum(1 for x in shells if x['found']), swept=sum(1 for x in shells if x['swept']))
    repairs = {'cardItems': None if card_items is None else {'missing': card_items['missing'], 'held': card_items['held']},
               'cardsBack': None if back_read is None else {'ready': back_read['ready'], 'experimental': True},
               'wymanShells': {'swept': [x['key'] for x in shells if x['swept']], 'experimental': True},
               'hideoutWatches': {'stuck': [{'owner': h['owner'], 'name': h['name'], 'watch': h['watch']}
                                            for h in hideouts if h['swept'] and not h['taken']], 'experimental': True},
               'magazineStyles': {'unlockable': mag_store['unlockable'], 'toUnlock': mag_store['toUnlock'],
                                  'swept': mag_store['swept'], 'problem': mag_store['problem'], 'experimental': True}}
    known_u, known_i = _known_sets()
    unk_u = [k for k in tabs[U]['pos'] if k not in known_u]
    unk_i = [k for k in tabs[I]['pos'] if k not in known_i]
    found_unk_keys = [fl.hexid(k) for k in unk_u if _entry(tabs, U, tabs[U]['pos'][k][0]) != (0, 0)] + \
        [fl.hexid(k) for k in unk_i if any(_entry(tabs, I, tabs[I]['pos'][k][0]))]
    found_unk = len(found_unk_keys)
    styles_found = fw[0] + fs[0]
    return {'feature': FEATURE, 'saveTime': _save_time(s), 'categories': cats, 'other': other, 'repairs': repairs,
            'lines': {'magazines': {'identifiedFound': fm[0] + fb[0], 'line': _line(st, 'magazines')},
                      'styles': {'identifiedFound': styles_found, 'line': _line(st, 'styles')}},
            'tables': {'unique': N_ENTRIES['U'], 'infinite': N_ENTRIES['I'], 'infiniteKeys': len(tabs[I]['pos']),
                       'unidentifiedUnique': len(unk_u), 'unidentifiedInfinite': len(unk_i), 'unidentifiedFound': found_unk,
                       'unidentifiedFoundKeys': found_unk_keys,
                       'turnedIn': sum(1 for i in range(N_ENTRIES['I']) if _entry(tabs, I, i)[3])},
            'possible': [c['key'] for c in cats if c['state'] == 'proven' and c['found'] < c['entries']],
            'risk': 'medium',
            'notes': ['Proven: magazines (9 of 34), cards (480), luxury watches (34; garments not added). Experimental: '
                      'book swaps (7), magazine styles (39), flamingos (125). Refused: underwater, WAiNK, playlists, Kenton.',
                      'Kenton tracks 41 treasures across seven sites, with Ocio doubloons and the raw set counter reported separately.',
                      'Cards a player turned in (turnedIn) are reported; the card-set percentage may follow sets '
                      'turned in rather than cards found, which no save settles.',
                      'DISCOVERED STYLES reaches 70 / 70 only with the watches and the experimental magazine styles (73 keys).',
                      'Extras (experimental) write gold doubloons and meteorites the way the game writes a pickup '
                      '(with numcollected.collectibles, not in the pockets) and complete the Ahol map category.',
                      'Marking pickups found may stop them spawning in the world; keep the backup.']}


# ---------------------------------------------------------------------------------------------- apply
def _select(sel, universe, code):
    """'all' or a list of names/hex ids -> [(label, key)] in a fixed order."""
    if sel == 'all':
        return list(universe.items())
    if isinstance(sel, str) or not isinstance(sel, (list, tuple)):
        raise fl.FeatureError('bad_request')
    by_hex = {fl.hexid(k): (n, k) for n, k in universe.items()}
    out = []
    for x in sel:
        x = str(x).lower()
        if x in universe:
            out.append((x, universe[x]))
        elif x.replace('0x', '') in by_hex:
            out.append(by_hex[x.replace('0x', '')])
        else:
            raise fl.FeatureError(code)
    return list(dict.fromkeys(out))


def _mark(tabs, name, keys, new, edits, log, what):
    """Entries of keys that are still all-zero get the column values in new ({column: int}); returns how many."""
    n = 0
    for label, k in keys:
        ps = tabs[name]['pos'].get(k & M32)
        if not ps:
            raise fl.FeatureError('layout_changed')
        for i in ps[:1]:                                    # a key the game lists twice (bb37d528): only the first entry
            cur = _entry(tabs, name, i)
            if cur[1] in (DONE, RETURNED):
                continue
            if any(cur):
                log.append({'what': 'entry_kept', 'category': what, 'key': fl.hexid(k), 'value': list(cur)})
                continue
            if i in edits.get((name, K_FLAGS), {}):
                continue
            for col, v in new.items():
                edits.setdefault((name, col), {})[i] = b'%d' % v
            n += 1
    return n


def _newly(tabs, edits, name, keys):
    """How many of keys this edit marks (their first entry is among the queued edits)."""
    queued = edits.get((name, K_FLAGS), {})
    return sum(1 for k in dict.fromkeys(keys) if (tabs[name]['pos'].get(k & M32) or [None])[0] in queued)


def _write(t, tabs, edits):
    spans = []
    for (name, col), changes in edits.items():
        span, cur = fl.typed_values(t, tabs[name]['cols'][col][0])
        if span is None or len(cur) != N_ENTRIES[name]:
            raise fl.FeatureError('verify_failed')
        toks = list(cur)
        for i, tok in changes.items():
            toks[i] = tok
        spans.append((span, toks))
    for (a, e), toks in sorted(spans, key=lambda x: -x[0][0]):      # later spans first keep earlier offsets valid
        t = t[:a] + b','.join(toks) + t[e:]
    return t


def _categories(choice):
    cats = choice.get('categories', 'all')
    if cats == 'all':
        cats = list(WRITABLE)
    if isinstance(cats, str) or not isinstance(cats, (list, tuple)):
        raise fl.FeatureError('bad_request')
    out = []
    for c in cats:
        out.extend(ALIASES.get(c, (c,)))
    return list(dict.fromkeys(out))


NO_SELECT = ('kenton', 'extras')                          # categories with a fixed set of keys (no selection)
SEL_CODES = {'magazines': 'unknown_magazine', 'bookswaps': 'unknown_bookswap', 'cards': 'unknown_card',
             'watches': 'unknown_watch', 'magazinestyles': 'unknown_style', 'flamingos': 'unknown_flamingo',
             'scantargets': 'unknown_scan', 'unidentified': 'unknown_collectible', 'kenton': 'unknown_kenton',
             'extras': 'unknown_extra'}
SHAPES = {'magazines': ('U', 'one'), 'bookswaps': ('U', 'one'), 'cards': ('I', 'card'), 'watches': ('U', 'now'),
          'magazinestyles': ('U', 'now'), 'flamingos': ('U', 'now'), 'scantargets': ('U', 'now'), 'unidentified': ('U', 'now')}
OCIO_COUNTS = (3, 3, 3, 1)         # foundCounts of the four N.S. del Ocio pickups in both 100% saves (10 doubloons)
EXTRA_INFINITE = list(dict.fromkeys(GOLD_DOUBLOONS + INF303))     # the 303 family lists one key twice


def _jobs(c, sel, tabs, now):
    """[(table, [(label, key)], new column values)] for one category."""
    if c == 'kenton':
        treasures = [('%02d' % n, k) for n, k in enumerate(KENTON_TREASURES, 1)]
        return [('U', treasures, {K_TIME: now, K_FLAGS: RETURNED})] + [
            ('I', [(fl.hexid(k), k)], {K_TIME: now, K_FLAGS: DONE, K_COUNT: n}) for k, n in zip(DOUBLOONS_OCIO, OCIO_COUNTS)]
    if c == 'extras':
        return [('U', [(fl.hexid(k), k) for k in AHOL], {K_TIME: now, K_FLAGS: DONE}),
                ('I', [(fl.hexid(k), k) for k in EXTRA_INFINITE], {K_TIME: now, K_FLAGS: DONE, K_COUNT: 1})]
    table, shape = SHAPES[c]
    if shape == 'one':
        new = {K_TIME: 1, K_FLAGS: DONE}
    elif shape == 'now':
        new = {K_TIME: now, K_FLAGS: DONE}
    else:
        new = {K_TIME: now, K_FLAGS: DONE, K_COUNT: 1}
    return [(table, sel, new)]


def _all_found(tabs, edits, name, keys):
    """True when every key's first entry is found (flags 5 or 7), counting the edits queued."""
    for k in keys:
        ps = tabs[name]['pos'].get(k & M32)
        if not ps:
            return False
        i = ps[0]
        flag = edits.get((name, K_FLAGS), {}).get(i)
        flag = int(flag) if flag is not None else _entry(tabs, name, i)[1]
        if flag not in (DONE, RETURNED):
            return False
    return True


REPAIRS = ('card_items', 'wyman_shells', 'hideout_watches', 'cards_back', 'magazine_styles_unlock',
           'magazine_styles_back', 'murals_1010')
REPAIR_EXP = {'wyman_shells': 'wymanshells', 'hideout_watches': 'hideoutwatches',     # repairs only offered as experiments
              'cards_back': 'cardsback', 'magazine_styles_unlock': 'magstyleunlock', 'magazine_styles_back': 'magstylesback'}
MAGSTYLE_BACK_DEFAULT = ['tattoo']                # the group whose store unlock only the game's own scan writes


def _reset(tabs, name, i, edits):
    """Queue entry i back to all zero (the sweep undo and the hideout watch repair)."""
    for col in COLS[name][1:]:
        edits.setdefault((name, col), {})[i] = b'0'


def _held_by(b, who, ids):
    """Item ids among ids that who holds in their own pocket. Another character holding the item does not count."""
    import items
    rows = items.pocket_rows(b, ids)
    return {item for item, holders in rows.items() if any(w == who and ok for w, ok in holders)}


def _give_cards(b, tabs, edits, who):
    """The card items of every card found (stateFlags 5, counting this edit) that this character's pocket does not
    hold yet, one pocket row each under who. Lucia holding the card does not skip Jason. -> (new bytes, log).
    Sold cards (7) are skipped."""
    flags = _card_flags(tabs, edits)
    found = [k for k in CARDS if flags[k] == DONE]
    held = _held_by(b, who, [CARD_ITEM[k] for k in found])
    give = [k for k in found if CARD_ITEM[k] not in held]
    if not give:
        return b, []
    import items
    out, n = items.add_pocket_rows(b, who, [CARD_ITEM[k] for k in give])
    after = _held_by(out, who, [CARD_ITEM[k] for k in found])
    if n != len(give) or any(CARD_ITEM[k] not in after for k in found) or after - held != {CARD_ITEM[k] for k in give}:
        raise fl.FeatureError('verify_failed')
    return out, [{'what': 'card_items', 'label': 'Collectible card items given (%s)' % who.capitalize(), 'from': len(found) - len(give),
                  'to': len(found), 'character': who, 'items': n, 'cards': [fl.hexid(k) for k in give]}]


def apply(b, choice=None):
    """choice: {'categories': 'all' | [category, ...],   'all' = magazines + cards + watches; 'styles' = watches +
                                                          magazinestyles; [] for the repairs alone
               'card_items': 'skip' | 'give',           required for cards: 'give' also puts the card items in a pocket
               'card_character': 'lucia' | 'jason',     whose pocket ('give' and the card_items repair)
               'cards': 'all' | [name | hex, ...] | 'sets_but_one'   the last: CARD SETS (experimental 'cardsets', 'give')
               'watch_items': 'skip',                   required for watches (no watch garments are added)
               'repair': ['card_items' | 'wyman_shells' | 'hideout_watches' | 'cards_back' | 'magazine_styles_unlock'
                          | 'magazine_styles_back', ...]   (all but card_items experimental: 'wymanshells',
                                                          'hideoutwatches', 'cardsback', 'magstyleunlock', 'magstylesback')
               'card_sets': 'all' | [team, ...],        with 'cards_back': the sets whose player goes back (CARDS BACK)
               'magstyle_groups': 'all' | [group, ...], with 'magazine_styles_back' (MAGAZINE STYLES; default tattoo)
               'experimental': ['bookswaps', 'magazinestyles', 'flamingos', ...],   required for those
               '<category>': 'all' | [name | hex, ...]} -> (new bytes, log).
    Refused categories raise their code (see REASONS)."""
    choice = choice or {}
    cats = _categories(choice)
    raw = choice.get('categories', 'all')
    exp = set(choice.get('experimental') or ())
    for name in list(exp) + [x for x in (raw if isinstance(raw, (list, tuple)) else ()) if x == 'everything']:
        exp |= set(ALIASES.get(name, ()))              # opting in to an alias (or asking for everything) opts in to its members
    for c in cats:
        if c not in BY_CAT:
            raise fl.FeatureError('unknown_category')
        if BY_CAT[c][2] == 'refused':
            raise fl.FeatureError(BY_CAT[c][3])
        if BY_CAT[c][2] == 'experimental' and c not in exp:
            raise fl.FeatureError('unproven_format')
    repairs = choice.get('repair') or []
    if isinstance(repairs, str) or not isinstance(repairs, (list, tuple)) or any(r not in REPAIRS for r in repairs):
        raise fl.FeatureError('bad_request')
    for r in repairs:
        if r in REPAIR_EXP and REPAIR_EXP[r] not in exp:
            raise fl.FeatureError('unproven_format')
    card_items = choice.get('card_items')
    if 'cards' in cats and card_items not in ('skip', 'give'):
        raise fl.FeatureError('card_items_unknown')
    if 'watches' in cats and choice.get('watch_items') != 'skip':
        raise fl.FeatureError('watch_items_unknown')
    give = ('cards' in cats and card_items == 'give') or 'card_items' in repairs
    who = choice.get('card_character')
    if give and who not in CARD_CHARACTERS:
        raise fl.FeatureError('bad_request')
    sets_pick = 'cards' in cats and choice.get('cards') == 'sets_but_one'
    if sets_pick and ('cardsets' not in exp or card_items != 'give'):
        raise fl.FeatureError('unproven_format' if 'cardsets' not in exp else 'bad_request')
    back_sets = None
    if 'cards_back' in repairs:
        if 'cards' in cats:                       # marking cards found and putting them back are opposite edits
            raise fl.FeatureError('bad_request')
        back_sets = choice.get('card_sets')
        if back_sets != 'all':
            if isinstance(back_sets, str) or not isinstance(back_sets, (list, tuple)) or not back_sets:
                raise fl.FeatureError('bad_request')
            if any(x not in CARD_TEAMS for x in back_sets):
                raise fl.FeatureError('unknown_card_set')
            back_sets = list(dict.fromkeys(back_sets))
    mag_back = None
    if 'magazine_styles_back' in repairs:         # MAGAZINE STYLES: marking or unlocking them and putting them back are opposite edits
        if 'magazinestyles' in cats or 'magazine_styles_unlock' in repairs:
            raise fl.FeatureError('bad_request')
        mag_back = choice.get('magstyle_groups', MAGSTYLE_BACK_DEFAULT)
        names = [g for g, _, _ in MAGSTYLE_GROUPS]
        if mag_back == 'all':
            mag_back = names
        if isinstance(mag_back, str) or not isinstance(mag_back, (list, tuple)) or not mag_back:
            raise fl.FeatureError('bad_request')
        if any(g not in names for g in mag_back):
            raise fl.FeatureError('bad_request')
        mag_back = [g for g in names if g in mag_back]

    s = fl.Save(b)
    t = s.text(SEC)
    tabs = _tables(t)
    now = _save_time(s)
    st = fl.Stats(s.text(fl.STATS))
    stamps = _stamps(tabs)
    gate_log = []
    names = [x for x in (raw if isinstance(raw, (list, tuple)) else ()) if x != 'everything']
    for held_cat in GATED:
        if held_cat not in cats:
            continue
        gate = scan_gate(tabs, st, held_cat)
        if gate['open']:
            continue
        if any(held_cat in ALIASES.get(x, (x,)) for x in names):
            raise fl.FeatureError('mission_scans')
        cats.remove(held_cat)                     # 'everything': left out (THE SCAN FAMILY AND THE MISSIONS)
        gate_log.append({'what': held_cat + '_left_out', 'code': 'mission_scans', 'waitingFor': gate['waitingFor']})
    sels, plan = {}, None
    for c in cats:
        if c in NO_SELECT:
            sels[c] = None
        elif c == 'cards' and sets_pick:
            plan = _sets_plan(tabs)
            sels[c] = [(fl.hexid(k), k) for p in plan for k in p['mark']]
        else:
            sels[c] = _select(choice.get(c, 'all'), _universe(c, tabs), SEL_CODES[c])
    if 'watches' in sels:                         # HIDEOUT WATCHES: a hideout's watch only once its slot is taken
        held_out = _held_out_watches(tabs, st)
        left = [n for n, _ in sels['watches'] if n in held_out]
        sels['watches'] = [x for x in sels['watches'] if x[0] not in held_out]
        if left:
            gate_log.append({'what': 'hideout_watches_left_out', 'watches': sorted(left)})
    edits, log, marked = {}, list(gate_log), {}
    for c in cats:
        marked[c] = 0
        for table, keys, new in _jobs(c, sels[c], tabs, now):
            marked[c] += _mark(tabs, table, keys, new, edits, log, c)
        # turnedInCounts is never written: only untouched (all-zero) entries are marked, so it stays the 0 it was
        item = {'what': c, 'marked': marked[c]}
        if BY_CAT[c][2] == 'experimental':
            item['experimental'] = True
        if c not in NO_SELECT:
            table, shape = SHAPES[c]
            item['entry'] = [1 if shape == 'one' else now, DONE] + ([1, 0] if table == 'I' else [])
        log.append(item)
    if plan is not None:
        log.append({'what': 'card_sets_left_open', 'experimental': True,
                    'teams': [{'team': p['team'], 'name': p['name'], 'player': p['player'],
                               'leftOut': [CARD_LABEL[k] for k in p['leftOut']]} for p in plan]})

    # the repairs: entries back to (0, 0)
    unmarked = {'styles': 0, 'collectibles': 0}
    if 'murals_1010' in repairs:
        reset = []
        for k in MURALS_1010:
            ps = tabs['U']['pos'].get(k & M32)
            if not ps:
                continue
            _reset(tabs, 'U', ps[0], edits)
            reset.append(k)
        log.append({'what': 'murals_1010_reset', 'reset': [fl.hexid(k) for k in reset], 'of': len(MURALS_1010)})
    if 'wyman_shells' in repairs:
        reset = [k for k in WYMAN_SHELLS_ALL if _swept(tabs, 'U', k, stamps)]
        for k in reset:
            _reset(tabs, 'U', tabs['U']['pos'][k][0], edits)
        log.append({'what': 'wyman_shells_reset', 'experimental': True, 'reset': [fl.hexid(k) for k in reset],
                    'kept': [fl.hexid(k) for k in WYMAN_SHELLS_ALL if k not in reset and _found(tabs, 'U', [k])[0]]})
    if 'hideout_watches' in repairs:
        fixed = [h for h in _hideout_watches(tabs, st, stamps) if h['swept'] and not h['taken']]
        for h in fixed:
            _reset(tabs, 'U', tabs['U']['pos'][WATCHES[h['watch']]][0], edits)
        unmarked['styles'] = unmarked['collectibles'] = len(fixed)
        log.append({'what': 'hideout_watches_reset', 'experimental': True,
                    'hideouts': [{'owner': h['owner'], 'name': h['name'], 'watch': h['watch']} for h in fixed]})
    if mag_back is not None:                      # MAGAZINE STYLES: bulk-marked magazines back to not scanned
        swept = _magstyle_swept(tabs, stamps)
        back = [n for g in mag_back for n in swept[g]]
        for n in back:
            _reset(tabs, 'U', tabs['U']['pos'][MAGSTYLES[n]][0], edits)
        unmarked['styles'] += len(back)
        unmarked['collectibles'] += len(back)
        log.append({'what': 'magazine_styles_back', 'experimental': True, 'groups': mag_back, 'reset': back,
                    'kept': [n for g in mag_back for n in sorted(MAGSTYLES) if n[:-3] == g and n not in back
                             and _found(tabs, 'U', [MAGSTYLES[n]])[0]]})

    back_log, back_items, back_cards = None, [], 0
    if back_sets is not None:                     # CARDS BACK: one player per set back to never found
        rows = _back_rows(b)
        if rows is None:
            raise fl.FeatureError('items_layout')
        bplan = {x['team']: x for x in _back_plan(tabs, stamps, rows)}
        want = [x for x in CARD_TEAMS if bplan[x]['status'] == 'ready'] if back_sets == 'all' else back_sets
        for team in want:
            if bplan[team]['status'] in ('counted', 'stuck'):
                raise fl.FeatureError('card_set_not_offered', '%s: %s' % (bplan[team]['name'], bplan[team]['status']))
        done = [bplan[x] for x in want if bplan[x]['status'] == 'ready']       # 'open': incomplete already, nothing to do
        reset = [k for x in done for k in x['keys']]
        if reset:
            gone = sum(_entry(tabs, 'I', tabs['I']['pos'][k][0])[2] for k in reset)
            for k in reset:
                _reset(tabs, 'I', tabs['I']['pos'][k][0], edits)
            # the counters a pickup raises, lowered by the foundCounts that go, never below what the cards still found
            # and not bulk-marked add up to (a tool that marked cards without raising them: SARC0009 has 4 for 479)
            kept = sum(e[2] for k in CARDS for e in [_entry(tabs, 'I', tabs['I']['pos'][k][0])]
                       if k not in reset and _card_kind(e, stamps) != 'bulk')
            cur = st.value(NC, 'collectiblecards')
            if cur is None or st.value(NC, 'collectibles') is None:
                raise fl.FeatureError('layout_changed')
            new = min(cur, max(kept, cur - gone))
            back_cards = cur - new
            if back_cards:
                st.set(NC, 'collectiblecards', new, 'numcollected.collectiblecards')
                st.set(NC, 'collectibles', max(0, st.value(NC, 'collectibles') - back_cards), 'numcollected.collectibles')
            back_items = [CARD_ITEM[k] for k in reset if CARD_ITEM[k] in rows]
            back_log = {'what': 'card_sets_back', 'experimental': True, 'label': 'Collectible cards put back on the map',
                        'from': len(reset), 'to': 0, 'reset': len(reset),
                        'sets': [{'team': x['team'], 'name': x['name'], 'player': x['player'],
                                  'cards': [CARD_LABEL[k] for k in x['keys']], 'pockets': x['pockets']} for x in done],
                        'counterLowered': back_cards, 'setsCompleted': st.value(*CARD_SETS_DONE),
                        'cardSetPercent': st.value(TP, 'soldsportscards')}
            log.append(back_log)

    # stats: the two lines that have no counter follow the number of entries newly found (or reset)
    for line, members in LINE_SETS.items():
        n = sum(marked.get(c, 0) for c in members) - unmarked.get(line, 0)
        if n:
            ln = _line(st, line)
            if ln['percent'] is None:
                raise fl.FeatureError('layout_changed')
            st.set(TP, checklist.BY_KEY[line]['qual'], fl.pct32(max(0, ln['value'] + n), ln['of']), LINE_LABELS[line])
    # extras: the pickups as the game counts them on numcollected.collectibles (PICKUPS); Ahol has no counter
    picked = {}
    if 'extras' in cats:
        picked = {'doubloons': _newly(tabs, edits, 'I', GOLD_DOUBLOONS), 'meteorites': _newly(tabs, edits, 'I', METEORITES)}
        next(x for x in log if x.get('what') == 'extras').update(ahol=_newly(tabs, edits, 'U', AHOL), **picked)
    n_coll = marked.get('cards', 0) + marked.get('watches', 0) + marked.get('magazinestyles', 0) + sum(picked.values()) \
        - unmarked['collectibles']
    if n_coll:
        cur = st.value(NC, 'collectibles')
        if cur is None:
            raise fl.FeatureError('layout_changed')
        st.set(NC, 'collectibles', max(0, cur + n_coll), 'numcollected.collectibles')
    if marked.get('cards'):
        cur = st.value(NC, 'collectiblecards')
        if cur is None:
            raise fl.FeatureError('layout_changed')
        st.set(NC, 'collectiblecards', cur + marked['cards'], 'numcollected.collectiblecards')
        left = [k for k in CARDS for i in tabs['I']['pos'][k]
                if _entry(tabs, 'I', i)[1] not in (DONE, RETURNED) and i not in edits.get(('I', K_FLAGS), {})]
        if not left:
            st.set(TP, 'soldsportscards', fl.pct32(15, 15), 'Collectible card sets, part of 100% completion')
        else:
            log.append({'what': 'card_set_percent_unchanged', 'cardsStillUnfound': len(left)})
        if not give:
            log.append({'what': 'card_items_not_added', 'cards': marked['cards']})
    if 'cards' in cats and not marked.get('cards') and _all_found(tabs, edits, 'I', CARDS):
        st.set(TP, 'soldsportscards', fl.pct32(15, 15), 'Collectible card sets, part of 100% completion')     # all found already
    if marked.get('watches'):
        log.append({'what': 'watch_items_not_added', 'watches': marked['watches']})
    unlock_groups = []
    if 'magazinestyles' in cats or 'magazine_styles_unlock' in repairs:     # MAGAZINE STYLES: the store unlocks
        import magstyleunlocks
        done = _magstyle_complete(tabs, edits)
        unlock_groups = [g for g in magstyleunlocks.GROUP_ITEMS if done[g]]
        waiting = [g for g in magstyleunlocks.GROUP_ITEMS if not done[g]]
        if waiting and 'magazinestyles' in cats:
            log.append({'what': 'magazine_styles_unlock_waiting', 'experimental': True, 'groups': waiting})
        if 'magazinestyles' in cats and any(n[:-3] == 'tattoo' for n, _ in sels['magazinestyles']):
            log.append({'what': 'tattoo_unlocks_not_written', 'experimental': True})
    if marked.get('flamingos') is not None:
        log.append({'what': 'flamingo_percent_not_written', 'note': 'percentage rows 66d7b9dd/69ed6abb not identified'})

    # the experimental sweeps: lines with no counter follow the state of the tables, as in the 100% saves
    def put(base, qual, v, label):
        if not st.set(base, qual, v, label):
            raise fl.FeatureError('layout_changed')
    if 'scantargets' in cats and _all_found(tabs, edits, 'U', SCAN146):
        for line in ('waink', 'underwater'):
            put(TP, checklist.BY_KEY[line]['qual'], 100.0, 'WAiNK and underwater, part of 100% completion')
    unnamed = _unnamed_unique(tabs)
    if 'magazines' in cats or 'bookswaps' in cats:
        log.append({'what': 'bottles_not_written',
                    'note': 'nummessagesinabottlefound has no known keys, so a magazine write does not move it'})
    if 'unidentified' in cats and _all_found(tabs, edits, 'U', unnamed):
        # The unnamed pool mixes leftover magazines and leftover styles. A magazine request does not move the
        # styles line, and a styles request does not move the magazine line.
        if ('magazines' in cats or 'bookswaps' in cats) and _all_found(
                tabs, edits, 'U', list(MAGAZINES.values()) + list(MAGAZINE_UNNAMED.values()) + list(BOOKSWAPS.values())):
            put(TP, 'booksandmagazines', 100.0, LINE_LABELS['magazines'])
        if ('watches' in cats or 'magazinestyles' in cats) and _all_found(
                tabs, edits, 'U', list(WATCHES.values()) + list(MAGSTYLES.values())):
            put(TP, 'styles', 100.0, LINE_LABELS['styles'])
        if 'magazinestyles' not in cats and 'watches' not in cats:
            log.append({'what': 'styles_not_written',
                        'note': 'unnamed unique keys can include style keys; the styles line moves only when styles are requested'})
    if ('flamingos' in cats or 'unidentified' in cats) and _all_found(tabs, edits, 'U', list(FLAMINGOS.values())) \
            and _all_found(tabs, edits, 'U', unnamed):
        for row in (0x66d7b9dd, 0x69ed6abb):           # which is the flamingos and which the playlists is not known: both are 100
            put(TP, row, 100.0, 'Cocaine flamingos / unique playlists, part of 100% completion')
        log[:] = [x for x in log if x.get('what') != 'flamingo_percent_not_written']
    if 'kenton' in cats and _all_found(tabs, edits, 'U', KENTON_TREASURES) and _all_found(tabs, edits, 'I', DOUBLOONS_OCIO):
        if (st.value(*KENTON_SETS) or 0) < 6:
            put(KENTON_SETS[0], KENTON_SETS[1], 6, 'Kenton sets completed')
        put(TP, 'soldkentontreasures', 100.0, 'Kenton sets, part of 100% completion')
        log.append({'what': 'kenton_payment_not_written', 'note': 'lifetimemoneyearned.soldkentontreasures stays as it is'})
        log.append({'what': 'kenton_loot_not_written',
                    'note': 'The 30 returned flags are not the 8 treasures. Each treasure has its own loot, and those item ids are not pinned, so none is added'})
    contact = choice.get('contact_stats') or {}
    if 'extras' in cats and 'doubloons' in contact:
        n = contact['doubloons']
        if isinstance(n, bool) or not isinstance(n, int):
            raise fl.FeatureError('bad_request')
        if not st.set(DOUBLOONS_COLLECTED, 0, n, 'Doubloons collected'):
            log.append({'what': 'doubloons_counter_missing', 'note': '0x09544ec5 is not a row in this save'})
        else:
            log.append({'what': 'doubloons_collected', 'to': n})

    if edits:
        s.set_text(SEC, _write(t, tabs, edits))
    if checklist.refresh_overall(st) is None:
        raise fl.FeatureError('layout_changed')
    txt, slog = st.apply()
    if edits or slog:
        s.set_text(fl.STATS, txt)
        out, log = s.build(), log + slog
    else:
        out, log = b, []
    # the Ahol map category follows the table after the edit, also when no piece was new
    if 'extras' in cats and _all_found(tabs, edits, 'U', AHOL) \
            and discovery.writable_collectible(discovery.collectible_state(out, AHOL_MAP), AHOL_MAP):
        out, mlog = discovery.complete_collectible(out, [AHOL_MAP])
        log += mlog
    if unlock_groups:                            # MAGAZINE STYLES: on the save as written above (tables and stats)
        import magstyleunlocks
        try:
            out, ulog = magstyleunlocks.unlock(out, unlock_groups)
        except fl.FeatureError as e:
            # the pick alone keeps its entries when the lists can't take the unlock (as weaponunlocks.after_edit);
            # the repair, which writes nothing else, is refused
            if 'magazine_styles_unlock' in repairs or str(e) != 'unlock_layout':
                raise
            ulog = [{'what': 'magazine_styles_unlock_skipped', 'experimental': True, 'code': str(e),
                     'groups': unlock_groups}] if out != b else []       # nothing else written: nothing to say
        log += ulog
    if back_items:                               # CARDS BACK: the cards' pocket rows out, then none may be left
        import items
        out, gone_rows = items.drop_pocket_rows(out, back_items)
        if items.held_items(out, back_items):
            raise fl.FeatureError('verify_failed')
        back_log['itemsTakenOut'] = {w: len(v) for w, v in gone_rows.items()}
    if give:                                     # CARD ITEMS: last, on the save as written above
        out, glog = _give_cards(out, tabs, edits, who)
        log += glog
    return out, log
