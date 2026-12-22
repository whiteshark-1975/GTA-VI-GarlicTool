# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Activity lines of the 100% checklist (Save Garage feature module): races, race challenges, shooting ranges, video
games, pool, mini golf, drone time trials and Bret's target decks. Hoops are in hoops.py, vehicles in
vehicles_compendium.py.

All rows are stats rows (section 0635cbd9). Owner story000 unless another owner is named. Names in <> are hashes not
cracked. 'pct' = featurelib.pct32(count, total) = the cached percentage totalprogressmade.<q>/story000, which the game
recomputes from the counter when it saves (A6b_mod -> A6c_as) and which the overall figure is built from
(checklist.overall_of). Every apply() ends with checklist.refresh_overall().

LINE BY LINE (value at 67.5% -> what the module writes)

VIDEO GAMES PLAYED 2/4 (videogames; verified)
  item rows   started.<game>/<game> (bool) for arcadegamesurvivor, arcadegametenebrae, arcadegamebangforyourbuck,
              arcadegametimejackersrewind; started/arcadegameany (bool) = any started.
  counter     <40af8eca>/arcadegameany (u8) = number of started games (2 in all 11 playthrough-A saves, 0 in B).
  percent     totalprogressmade.arcadegameany = pct(n, 4) (50.0 = 2/4).
  evidence    the counter equals the true started.<game> flags in every save; the aggregate owner arcadegameany
              mirrors the games (totalplayingtimems.arcadegameany = sum of the games' times, 605177 = 318860 + 286317
              at A0, 2027723 = 1741406 + 286317 at A5; A4 -> A5 completed.survivor -> <57e18f3a>.arcadegameany 0 -> 1
              is the games-completed count, not this line). The GAMES page showed 2 of 4 games, the two started.
  unlocks     'full' also raises unlock_arcade_<game>_unlocked (bang_for_your_buck 016d229f, survivor 2e3041c2,
              tenebrae cc1652c7, time_jackers_rewind ee48ebc0) to state | 2: THE UNLOCK LISTS. A player's save had
              exactly the two games its menu showed locked at 0.
  not touched completed.* and <57e18f3a> (games finished), the menu pages' entries, play times, high scores,
              ScriptArcadeGames (8f773abc).

UNIQUE RACES WON 1/30 (races; group sizes from guides; the page writes 'full', TESTED ON A PS5 on 4 Dec 2026)
  item rows   raceswon.<race>, racesplayed.<race> (u32) for 41 race qualifiers (racescompleted/raceslost/cashwon per
              race exist but the game left them 0 even for the race it scored).
  records     'full' also writes the game's own results of the races whose ContentIds are known (THE GAME'S RACE
              RECORDS): every PLACES unlock of the ten Hit 'n' Run VC ContentIds, the three Mud Club ones, the eight
              Animal Crackers ones and the four Gellhorn Raceway ones (the last fourteen since 1.51.0), with the VC
              best-finish ints. A pool the game hasn't created yet is skipped (the log's 'skipped'). The counter
              is raised to the won race rows (a recount, never lowered), so a counter an earlier 'counter' pick set to
              30 isn't added to when the rows are written later.
  groups      vcgroup (HIT 'N' RUN VC), thrillbillymudclubgroup, gellhornracewaygroup, hamletboonespeedwaygroup,
              ambrosiagroup, lcgroup: uniqueraceswon, uniqueracesplayed, raceswon, racesplayed, racescompleted,
              raceslost, cashwon, firstplacereached, uniqueracescompleted.
  counter     uniqueraceswon/story000 (u32; 'UNIQUE RACES WON', the screen showed 1 / 30).
  percent     totalprogressmade.uniqueraceswon = pct(n, 30) (3.333333 = 1/30).
  evidence    A0 -> A1, the only race data: c85c8052 played 5, won 1; ba1e9b50 and ff7f818a played 1 each. vcgroup:
              played 6, won 1, lost 5, completed 2, firstplacereached 1, cashwon 4900, uniqueplayed 2, uniquewon 1;
              mud club: played 1, completed 1, lost 1, uniqueplayed 1. So group played/won = the sums of the per-race
              rows (6 + 1 = 5 + 1 + 1), the story counter = the won race rows = vcgroup uniqueraceswon. The RACING page
              showed 'HIT 'N' RUN VC: UNIQUE RACES WON 1 / 9'.
  limits      Which group each race belongs to is not in the save: only c85c8052 is known to be VC (ba1e9b50/ff7f818a
              are VC and Mud Club in some order). So only 'all' is offered; group counters then go to the group
              sizes, which need no mapping. Sizes: VC 9 (stats screen); the other five from public guides (Mud Club 8,
              Gellhorn 11, Boone Speedway 2, Ambrosia 2, Animal Crackers 8 = lcgroup by elimination), 40 in all
              against 41 race rows, so one row is outside the guides' groups: the story counter becomes 41 (the won
              rows, the rule the one example shows) while the groups sum to 40. cashwon, raceslost and
              uniqueracescompleted are left alone (no prize table; uniqueracescompleted/story000 = 4 does not follow
              any other row).

HIT 'N' RUN VC (vc; separate from the checklist line)
  writes      Stats for the nine VC races, the VC group and the corresponding increase in the story race counter.
              Best finishes go in ContentPools (pool 84f50707) and ScriptContentPersistent. On one PS5 save,
              writing the stats and both records unlocked Front & Rear Underglow and it stayed unlocked after
              reloading. The game must already have created the VC pool.
  limits      Seven ContentIds and seven int keys could be attributed to VC from one player's save. Since 1.49.0 the
              three older ContentIds (VC_SEEN) are written too: the pool they are in is named streetracingvicecity, and
              in all three playthroughs they follow the VC races (THE GAME'S RACE RECORDS). One int (0x19875667) is
              still left alone: in the owner's save it holds 'second', which the VC race ba1e9b50 and the Mud Club race
              ff7f818a both reached in the same session, so it can't be told which race it is.

THE GAME'S RACE RECORDS (ContentPools ba7a26ca, 1.49.0)
  layout      CodeSaveBlock / ContentPools / contentPoolStates (86ed7191): one object per pool, {$key: the pool,
              9147ec30: the pool's own unlocks, contentUnlocks (ee18971a): [{ContentId (7ba4461c, u64), unlock
              (98bab591, {$data: hash})}]}. The game appends a pair the first time a content reaches that result; the
              pairs of one ContentId need not be next to each other (the owner's A1 has them mixed).
  pools       names cracked here (joaat): streetracingvicecity 84f50707 (Hit 'n' Run VC), offroadracing 9ec1083f
              (Thrillbilly Mud Club, below), ambrosiaracing 5817eb3f, hamletracing 1db1d389, droneracing 49400941;
              baa70621 not cracked. Twelve more pools in VIC, one per shooting range, hold its 3 or 4 tiers (6 x 4 +
              6 x 3 = 42). A pool appears when the game opens its series (A0 at 19% has the VC pool, empty; the Mud
              Club pool comes with its first race, with its own unlock 1c57c805; the VC pool's is 03c08e80).
  unlocks     races: finished 5bf7f75e, third afe8c284, second 7437b693, first 6d65fff1, cumulative (a win holds all
              four, a second place finished/third/second); ranges: finished, passed_bronze 9d6d8fb4, passed_silver
              c9640383, passed_gold 8e75a817; also dnf d56f86b2 and failed ff6220a6 (all joaat, cracked here).
  evidence    three playthroughs, each with a race or two (the owner's A1, VIC, a player's 45% save SARC0005):
              c85c8052 (VC) won once (A1, VIC) -> 566092368577751366 and 5011198388505251623 both hold all four;
              placed second (SARC0005: raceswon 0, cashwon 1500) -> both hold finished/third/second. So one race writes
              two ContentIds (likely the race and its Hit 'n' Run event: the game lists the VC races under 4 events).
              ba1e9b50 (VC, lost) -> 6317117338289436623 (finished/third/second). ff7f818a, the one race VIC and
              SARC0005 played with the Mud Club group -> 2039622518256011525 in offroadracing (finished; A1:
              finished/third/second). The ContentIds are the same in every save (fixed content ids, not derived from a
              name: joaat halves and FNV-1/1a 64 of the known names tested, none match) and appear in no other section.
              VC_CONTENT (7) come from a player's save (pull request, Dec 2026) and were PS5-tested with the VC pick
              (Front & Rear Underglow unlocked and kept).
  ints        ScriptContentPersistent (c5c89169) 0924889d {key, value}: some best finishes as the unlock hash
              (VC_BEST, and 0x19875667 = second in A1, left alone).
  drones      the droneracing pool stays empty in VIC although it has one route flown for real, but a player's save with
              all 42 routes flown holds finished and passed_bronze for 42 ContentIds there (DRONE TIME TRIALS below).
  1.51.0      a player's game-written save (saves/SARC0001, 5 Dec 2026: 23 races won, every drone route flown) gave
              the rest known now. Its VC pool holds exactly the ten VC ids; offroadracing three ids, two of them won (the
              Mud Club group: won 2); pool baa70621 eight ids, all won (lcgroup, Animal Crackers: won 8); pool bfaffcf7
              (own unlock dc98b349) four ids, all won (Gellhorn Raceway: won 4). A save that 1.49.0 or 1.50.0 completed
              lacks the fourteen new ones, so Apply again is offered on it and writes them (f.e.l.i.x: the line read
              Done with nothing to apply). Neither name is cracked. A pool the save hasn't got is skipped as before.
  not known   the ContentIds of the other VC races (the pool should end up with more than the ten known: 4 events
              and 9 races), of the other Mud Club races and of the other series; no save has them. A save before and
              after one won race of a series gives its ids.

PS5 TEST (1.49.0; done on 4 Dec 2026 on the End of the Road save, which took 'experimental' off races and drones)
  saves       the owner's End of the Road (HGMatNZ: races and drones already Done by an older 'full', no records; the
              page offers Apply again on both) and a mid-story save with neither done (playthrough A, 67.5%: Complete).
  check       1 the save loads. 2 Progress > Activities > Racing > Hit 'n' Run VC: the events and races read won, and
              how many (the records hold ten ContentIds; a count below the game's own total names the ones still
              missing); Thrillbilly Mud Club shows one more race won. 3 the map: Hit 'n' Run and Mud Club race blips
              marked done. 4 Stats: HIT 'N' RUN VC UNIQUE RACES WON 9 / 9; 100% list UNIQUE RACES WON and DRONE TIME
              TRIALS full. 5 Front & Rear Underglow at a mod shop. 6 Top Fun Drones: every venue 3 / 3, routes B and
              C open, what Personal Best shows with no time. 7 trophies Earn Cash, Not Kudos and Top Fun: on load, or
              else after winning one race and flying one route. 8 save in the game and send that save back, to see
              what the game keeps, reorders or adds to ContentPools.
  result      (owner, 4 Dec 2026, Apply again on the End of the Road save) the per-race records and the drone rows
              made both trophies pop, Earn Cash, Not Kudos and Top Fun; the lines are 'tested' since. The races whose
              ContentIds aren't known get their stats rows only, as before.
  research    a save just before and just after one race won (each series) and one drone route flown under par gives
              the ContentIds still unknown.

THE MEDAL SCALE (highestmedal, u8; shooting ranges and race challenges share it)
  0 none, 1 passed (completed without a medal), 2 bronze, 3 silver, 4 gold. A course or challenge holds the best
  medal won; the medal counters count cumulatively, so a course at 4 counts once each in bronze, silver and gold, and
  its total medals are highestmedal - 1 (3 for gold).
  evidence    the 100% save (VIC, a genuine playthrough on this line): all 42 shooting-range courses highestmedal 4,
              with real best and recent scores, accuracy, hits, shots, bullseyes and times completed;
              shootingrange{bronze,silver,gold}medals 42 each and totalmedals 126 = 42 x 3 (Griffin 54 = 18 x 3,
              Rodgers 72 = 24 x 3, matching the Rodgers page's 'MEDALS 0 / 72'). Every other highestmedal row holds
              0 or 1, in VIC and in all of the owner's saves; VIC's 125 at 1 are the missions passed and its one flown
              drone route (highestmedal.-/air_drone). So gold is 4, not 3: Save Garage 1.36 and
              earlier wrote 3 (silver) while counting gold. read() counts those rows as silver, and 'full' raises them
              to 4 and the counters to their recount without counting them twice.

RACE CHALLENGE GOLD MEDALS 0/10 (racechallenges; gold encoding inferred from the shared scale)
  item rows   highestmedal.<challenge> (u8) for 13 challenges: besttime (int64) on 10 of them, bestscore (u32) and
              highestjump (float) on 3 (hamletbackyardbmx, <5d16f293>, mudclubairtime). Cracked here:
              gellhornracewaydragstrip, hamletbackyardbmx, mountkalagadownhillmtb, mudclubdragstrip.
  counter     numgoldmedals.racechallenges (int32). percent totalprogressmade.racechallenges = pct(min(n, 10), 10).
  evidence    never played in a game-written save (VIC's 13 rows at 3 with every time and score 0 are tool-written:
              exactly what 1.36's 'full' wrote). Text: 'Race Challenge Gold Medals', 'Earn gold in every racing
              challenge except those at the Mud Club' (six Mud Club challenges, seven elsewhere. The checklist's 10
              is 'any 10 of 13', so the counter counts all 13), medals Bronze/Silver/Gold. Gold = 4 is the shooting
              ranges' scale; the line stays 'inferred'.
  writes      highestmedal = 4 (GOLD) where lower; the counter is raised to the number of challenges at gold (never
              lowered, so a 1.36 save's 13 at silver become 13 at gold, counted once). Times and scores are left at 0.

SHOOTING RANGE GOLD MEDALS 0/42 (shootingranges; verified against VIC's genuine completion)
  courses     griffin<3point|hook|loop>range x beginner/intermediate/advanced, griffin<compound|maze|villa>range x
              intermediate/advanced/master, rodgers<alien|copsandrobbers|hunting|market|saloon|undead>range x all
              four tiers = 18 + 24 = 42 (owner = range, qualifier = tier). Each: highestmedal (u8), bestscore,
              recentscore, accuracy, hits, bullseyes, shots, timescompleted, timescancelled, unlocked (bool).
  counters    shootingrange{bronze,silver,gold,total}medals per range (12), per venue griffin/rodgers (no qualifier
              and per tier) and story000; unlocked per range/venue; challengesunlocked and uniquechallengescompleted
              per range/venue; shootingrangecoursesunlocked per venue ('RANGES UNLOCKED 0 / 6') and story000;
              shootingrangelocationsunlocked and shootingrangechallengesunlocked (story000).
  checklist   shootingrangegoldmedals/story000; percent totalprogressmade.shootingrangegoldmedals = pct(n, 42).
  evidence    see THE MEDAL SCALE. In VIC every medal counter (92 rows) equals the recount below, and every unlock row
              the writer sets holds the writer's value: all courses, ranges and venues unlocked, challengesunlocked
              and uniquechallengescompleted 3 / 4 per range and 18 / 24 per venue, shootingrangecoursesunlocked 6 per
              venue and 12, shootingrangelocationsunlocked 2, shootingrangechallengesunlocked 42; timescompleted 1 to 8.
  writes      every course highestmedal = 4 and unlocked; timescompleted >= 1; every medal counter raised to its
              recount (bronze/silver/gold = courses at >= 2/3/4, total = sum of highestmedal - 1), never lowered;
              unlock counters raised to their full values (courses, ranges, venues). Scores, accuracy, hits, shots,
              bullseyes and times are left at 0 (VIC has real ones: not written).
  records     (1.51.0, SHOOTING RANGE RECORDS below) 'full' on the whole line also writes each course's own medals in
              ContentPools.

SHOOTING RANGE RECORDS (ContentPools ba7a26ca, 1.51.0; from pull request #128 by NexusRisen, tested on a PS5 by him)
  layout      one pool per range (RANGE_CONTENT: 12 pools, names not cracked), one ContentId per course, 6 pools of 4
              and 6 of 3 = 42 (Griffin's ranges have 3 tiers, Rodgers' 4). A course at gold holds finished,
              passed_bronze, passed_silver and passed_gold (RANGE_PLACES, cumulative like the race places). Which pool
              and ContentId is which range and course is not known.
  evidence    the 42 ids are the same in the three game-written 100% saves here (VIC, saves/SARC0001, furry-rescued's
              SARC0001), each with all four unlocks on every course; NexusRisen's pull request brought the same 42 from
              his own 100% save. The pairs are in no fixed order (the game's set order). Earlier saves hold only the
              pools of the ranges opened (U178: 3 pools, all empty; a 45% save: 6, three of them partly filled), so a
              pool appears with its range, before any course is played. The game keeps dnf (d56f86b2) and failed
              (ff6220a6) pairs next to the medals in all three 100% saves (VIC: 4 of them), so they are not removed.
              Issue #117: medals read gold on the Progress page but not on the map, and a player reports that the
              all-gold rewards (the gold and silver weapon finishes) follow the map (sk666, 5 Dec 2026); until 1.51.0
              'full' wrote highestmedal and the counters only.
  writes      the missing RANGE_PLACES pairs of every known course, appended at the end of its pool's list, as the races'
              records; a pool the game hasn't created is skipped (the log's 'skipped': open that range in the game
              first). Only with the whole line: a course-by-course pick (choice['courses']) writes the stats only,
              since the course of each ContentId isn't known. Nothing removed, nothing else in ContentPools moves.
  tested      NexusRisen (PS5, Dec 2026) wrote the 42 with his pull request and the game kept them. Map icons tested on a
              PS5 by sauronshotdogs (1.51.0's Apply again, issue #117, 6 Dec 2026): "gun range shows gold on map as well
              as on the range". In the same test the reward gun did NOT unlock at first ("but the gun isn't unlocked"):
              one range (Cops and Robbers, Rodgers) had no pool in his save, so it was skipped. Once he completed that
              range in the game, the gun came ("I completed the cops and robbers, and it unlocked the gun", #117, 6 Dec
              2026), so the golds Save Garage wrote count towards it. The silver and gold finishes then unlocked in the game once he
              started and failed a challenge at each range ("If the wraps aren't unlocked, you just need to go and fail a
              challenge at each range", #117, 6 Dec 2026): the game hands them out itself, nothing written for them.
              .88888 (PS5, Discord, 6 Dec 2026) confirms the map icons: after Save Garage's golds every course shows a
              gold medal on the map (3-Point Range: Beginner, Intermediate and Advanced), while the gun shop still had
              the Griffin exclusive Pocketblast DSG locked ("Get gold in all Griffin ranges"). So the page says: the
              range rewards (the exclusive guns and the silver and gold finishes) unlock in the game once a challenge
              is started at each range, even a failed one; a range never opened gets no medals until it is opened once
              and the line applied again.
  refused     from the same pull request: removing dnf/failed pairs (the 100% saves keep them), creating a range's pool
              the game hasn't made, and rewriting the whole ContentPools text.
  open (1.52.0, #117; read only, nothing written for these yet)
              * Apply again: 'full' on a done line writes the pairs of every pool the game has made since (reapply.py),
                so a save played on after an earlier edit gets the courses of the ranges opened meanwhile; a range never
                opened still has no pool, and nothing can be written for it until it is opened in the game.
              * Map icons: in the two independent game-written gold saves (VIC, saves/SARC0001) all 12 pools hold every
                course's pairs, while Save Garage's gold saves hold 0 to 3 pools without pairs; no other range-keyed
                difference was found (Discovery, ScriptContentPersistent). Settled: with the pairs written (1.51.0's
                Apply again) the map shows gold on a PS5 (sauronshotdogs, #117, 6 Dec 2026; .88888, Discord, 6 Dec
                2026: gold medal icons on every course).
              * Weapon finishes (the all-silver and all-gold rewards): the unlock lists (weaponunlocks.py) of VIC and
                SARC0001 (85% overall, all 42 golds) hold 18 ids at 15 that no other save scanned (60+) lists at all:
                Stainless Steel (Polished) 1b24390f 40a4e837 49bec8f8 bf23b9b4 (the "silver"), Gold Plating (Polished)
                10ada8f2 7cb117e3 afbd4838 c2198643, Bronze Plating (Polished) 1396d48f 98bae716 b776ec38 e6d657ac, the
                camos 51b9222f 9d42c684 a05055a1 a3e0dec4 b4e1bd58 and the Hillinger M306 TMR kit 14212680 (names from
                the game's item database), plus the Griffin Range Adept tattoos 0b405a7c 1d4dfe97 and f80a9e94 going 0
                to 15. The game inserts new ids in the middle of a list and which list an id goes in isn't known, so
                adding them is not done. Settled on a PS5 (sauronshotdogs, #117, 6 Dec 2026): with the pairs written,
                the game hands them out itself once a challenge at each range is started and failed.
  rewards (1.57.0, rangerewards.py; Discord "Firing Range", sviviid: "They show on the map as all gold but I don't have
              any of the rewards") This line still writes no reward: a player who doesn't start a challenge at each
              range afterwards has gold everywhere and none of them. What the game writes for them is now known: twelve
              awards of the award catalogue (the exclusive guns, the three finishes, five wraps, two tattoo pairs), each
              its award id in the playing character's AwardIds and its unlock ids at 15 in the unlock lists, which sit
              in a block and place fixed by the id's low 16 bits (the "middle of a list" above). The 18 ids are those
              unlocks. rangerewards.py writes them, as an experiment of its own, once all 42 courses read gold.

POOL OPPONENTS DEFEATED 0/5 (pool; per-venue flag meaning inferred)
  rows        <68ea5b9f>.pool<venue> (bool) and gameswon.pool<venue> (int32) at 7 venues (delights, kowaachobee,
              rustyanchor, skeetersbar, thethirstywolf, zoticos, <02ee1e5a>); tablecompleted (fcc85334 =
              joaat('tablecompleted')) at 17 tables (+poolflemingkey, poolfleamarket cracked here; the menu's 'tables
              played x / 17', never written: see EXTRAS); gameswon/gameslost/gamesstarted/
              gameswithpartner.pool, <4a9631c8>.pool, <fc9aa40d>.pool.
  counter     opponentsdefeated.pool (int32; text 'Pool Opponents Defeated'); percent totalprogressmade.pool.
  evidence    never played (gamesstarted.pool = 1 since A0, nothing won or lost). Seven venues carry an opponent
              flag and a games-won row; five are needed (the same 'more items than needed' pattern as 18/15
              meditation spots, 100/90 hoops, 80/70 challenges).
  writes      <68ea5b9f> = true at all 7 venues; gameswon.<venue> += 1, gameswon.pool and gamesstarted.pool += the
              same, opponentsdefeated.pool += the same (7, shown capped 5 / 5).

MINI GOLF LOCATIONS PLAYED 0/2 (minigolf; meaning of coursecompleted inferred)
  rows        owners frontieradventuregolf and kinggatoradventuregolf (the two 'Adventure Golf' mini golf courses;
              dinogolf, leaflinksgolf, mounthailesgolf are golf challenges, not written: see EXTRAS):
              coursecompleted (bool),
              gamescompleted.holes18/holes09 (holes09 = feaaaa45, cracked here), gameswon, gameslost,
              gameswithinpar, gameswithpartner, per-hole bestscore and holesinone; story000 gamescompleted and
              gamesstarted .holes18/.holes09 and <02076db6>.holes18/.holes09.
  counter     golfcoursescompleted (int32; text 'Mini Golf Locations Played'); percent
              totalprogressmade.golfcoursescompleted = pct(n, 2).
  writes      coursecompleted = true; for each newly completed course one 18-hole game: gamescompleted.holes18
              (course and story000) and gamesstarted.holes18 (story000) += 1; golfcoursescompleted += 1. Scores and
              the course rewards (Frontier and King Gator outfits) are not given.

DRONE TIME TRIALS COMPLETED 0/42 (drones; the page writes 'full', TESTED ON A PS5 on 4 Dec 2026)
  rows        14 venue owners (ambrosia, balsero, buckskinswamp, capri, daltonisland, downtown, draperisland,
              hamlet, millport, moreausawmill, portgellhorn, vicebeach, waningsands, watsonbay): found (bool),
              routescompleted (u8), besttime; per route a/b/c: completionstate (u8), besttime (int64), attempts.
  counters    droneracesfound (u8; text 'Top Fun Drones ~1~ / 14'), droneracesroutescompleted (int32; 'Drone Time
              Trials Completed'); percent totalprogressmade.droneracesroutescompleted = pct(n, 42).
  evidence    VIC holds one route flown for real (its counter of 42 is a counter edit: droneracesfound 1, one
              completionstate set): watsonbay found true, routescompleted 1, besttime 106934 (ms, the venue's and the
              route's); routea completionstate 1, besttime 106934, attempts 4; the other 41 routes and 13 venues all 0.
              The menu shows each route's Par Time and Personal Best (PROG_ACTIVITIES_DRONE_*). A player's save with
              all 42 routes flown by hand (saves/SARC0001, 1.51.0) holds completionstate 3 on every route, real best
              times, attempts 2 to 4, and in ContentPools' droneracing pool (49400941) finished and passed_bronze
              (9d6d8fb4) for 42 ContentIds. So 1 is a route flown and 3 one flown under par: VIC's route has 1, and
              its pool has no pair for it.
  1.51.0      1.49.0 and 1.50.0 wrote completionstate 1 and no records. hotcrispy (PS5, 5 Dec 2026): the Top Fun trophy
              came, but the Top Fun Drones venue list kept every route as not done on the map. 'full' now writes 3
              (bit 2 added to a route at 1) and the 84 pairs at the end of the droneracing pool, as that save holds
              them, and Apply again offers it on a save an older version completed. Tested on a PS5 by sauronshotdogs
              (1.51.0's Apply again, issue #117, 6 Dec 2026): "Drones are now completed, as it gives me drone at my
              residence" (the reward the game gives once every route is done). The
              Discovery section was compared too: no flag or name follows the routes there (one FlagState entry,
              daltonislanddronevenue_route_a, holds the same 0x80200 in that save and in VIC), so it is not written.
  writes      found = true; completionstate 3 where lower (bits added); attempts >= 1; routescompleted per venue and the two
              story counters raised to the recount of found venues and completed routes (never lowered, so a counter
              an earlier 'counter' pick filled is not added to); the routes' pool pairs (above). Best times are left at
              0 (no par times are known, and Save Garage doesn't make up times). The venue fees as paid:
              unlock_story000_drone_racing_payment_<venue>_paid -> state | 2 for the 14 venues (THE UNLOCK LISTS).
  limits      the next route opens only after the one before was flown under its par time (a player's test with
              invented best times kept route B locked), and the trophy (Top Fun, 'Win a drone race at each Top Fun
              venue') is the game's to award: whether it checks these rows on load or at the next race isn't known.
              The venues' map entries are not written: a PS5 load turned Discovery FlagState 0xC0 back to 0x80 and
              dropped the Discovered names, though all 14 venues stayed on the map; the venues run on found.<venue>.

BRET'S TARGET DECKS 0/15 (bret; counter only)
  rows        <a49f352b> with no qualifier (story-wide, the Total: what the progress menu shows, so the line's
              counter) and <a49f352b>.cs_bret_vogel (per contact: the CONTACTS page 'TARGET DECKS COMPLETED 0 / 15');
              percent totalprogressmade.<a49f352b>; also huntinganimalssold / huntingcashcollected per species and
              .cs_bret_vogel (all 0).
  progress    the progress menu reads the Total, not the per-contact row (GitHub issue #251, reporter-confirmed on a
              PS5): a save at 4/15 that 1.56.0 wrote showed 15/15 here and still 4/15 in the game, since the Total
              (no longer equal to the per-contact row once decks are turned in) was left alone; one more deck in the
              game made it 5/15. Setting only the Total 5 -> 15 then showed 15/15 in the game. read() counts the
              Total ('done', 'counter'), with the per-contact row as 'contact'.
  deck state  not located: nothing in any save was ever sold to Bret (all hunting-sale rows are 0) and no section
              holds a deck index or per-deck progress; joaat('bret_vogel') appears only in ScriptSocialMedia. The
              deck contents (15 decks x 3 animals) are only in the game text. A save before and after one completed
              deck would show where the game keeps it.
  writes      both counters raised to 15, each never lowered, whatever the other holds (before 1.57.0 the Total
              only where it equalled the per-contact row: #251); percent pct(Total, 15) = 100. A save the older
              write left with the Total below 15 and the percent at 100 reads done in the checklist: Apply again
              (reapply.py) offers the line there and writes the Total.

THE UNLOCK LISTS (CodeSaveBlocks 6df5d2cf / 7f587594, read with weaponunlocks._lists: one state per id, bit flags)
  0 locked, 2 unlocked or paid (the bit a cheat is unlocked by, challenges.py), 14 / 15 got. 32 activity entries,
  names joaat-checked; all 32 are in the lists of every save checked (24, an early game-written one with all at 0):
    unlock_arcade_<game>_unlocked (4)                       videogames
    unlock_racing_<series> (5: boone_speedway, gellhorn_raceyway (the game's spelling), illegal_offroad_racing,
      illegal_street_racing, thrillbilly)                   races
    unlock_race_challenge_<name> (9)                        racechallenges
    unlock_story000_drone_racing_payment_<venue>_paid (14)  drones
  evidence    a game-written save at story 97 % holds 29 of the 32 at 2, both arcade games it never started included;
              its three at 0 (illegal_offroad_racing, thrillbilly, tmc_mx_time_trials) are 2 in a player's save.
              Paying a drone venue's fee in the game turned its entry 0 -> 2 (vice_beach 42cf9475, before and after;
              the other 31 unchanged). An edit that set 10 of these 0 -> 2 (and the five under 'left out') was loaded
              and saved on a PS5 (German) and the game kept them all; afterwards the player's menu photos showed Time
              Jackers Rewind's open challenges (likely the lock; not confirmed on its own).
  left out    entries the story may set, so that an edit ahead of the story can't keep a task from starting:
              - every unlock_flow_story000_<name> entry (streetart_1010, streetart_ahol, meditation, hunting,
                wyman_cars, kenton_treasure_charter, story_complete, ...): the story and its social posts set them.
                streetart_1010 set 0 -> 2 ahead of the story (the value the save at story 97 % holds) likely kept the
                1010 murals' task (Southside Storage keypad) from starting in that player's game.
              - unlock_racing_ambrosia, unlock_racing_others, unlock_race_challenge_hamlet_bmx_stunt_run and
                unlock_race_challenge_waning_sands_challenge: 0 in every game-written save of the player before an
                edit set them, 2 only in the save at story 97 %, so possibly set by the story as well.
  writes      'full' on a line raises that line's entries, the extra 'unlocks' all 32: state | 2 where bit 2 is clear;
              only those state tokens change, checked as weaponunlocks.apply checks its edit. An entry in neither list
              is left out and logged as unlisted (the game decides where an id goes).
  checked     on merge of pull request #97 (Flailes), against the owner's saves: all 32 entries are in the lists of
              every save, only ever at 0 or 2; the game raised the race series from 1 to 4 of 5 and the race
              challenges from 1 to 7 of 9 at once between two early saves; the arcade entries of the two games played are 2 and the two never played 0 in every
              game-written save; a save Save Garage marked at 'full' had Bang For Your Buck and Time Jackers Rewind
              started with their entries still 0 (the locked menu this fixes); the VIC 100% save has all 32 at 2 and
              unlock_racing_others at 0.

EXTRAS (choice['extras']: off unless named)
  unlocks         all 32 entries of THE UNLOCK LISTS, whatever lines are picked ('verified': the values game-written
                  saves hold).
  Left out on merge of pull request #97, for want of a game-written example (the research is kept here):
  gamecompletion  per video game, the entries its menu page ticks off (Street Trash III challengecompleted.* and
                  core / obsidian cards 66 / 6; Tenebrae Lux endseen, notebook pages, puzzles, shadow creatures and
                  its two achievements <09198816> / <b47f2eae>; Bang For Your Buck stagecompleted and three rows per
                  stage, stagescompleted 3; Time Jackers Rewind completewithin20minutes and its challenges <27b68360> /
                  <8b6a3776> / <abaacd47>), then completed.<game>. The owner's own game-completed Street Trash III has
                  1 of those 6 challenge rows, 14 core cards and 1 obsidian card, so the game doesn't write the full
                  set on completion, and the VIC save's completed Bang For Your Buck has stagescompleted 11, not 3.
                  Bang For Your Buck's 362e5b2f / d7a1767d / 0ecb9857 are the plain names completed / started /
                  stagescompleted.
  pooltables      tablecompleted.<table> at the 17 tables; all 17 were false in a save with 6 tables played.
  golfchallenges  coursecompleted and <81ec0283> for dinogolf, leaflinksgolf and mounthailesgolf.
  eris            challengescompleted.basketball (bool): the basketball page's Eris challenge.
  gamestats       invented play times, kills, shots and earnings. Save Garage doesn't make up stats.
  never written   map entries of activities (Discovery FlagState 0xC0 and a Discovered name for golf, races, trials,
                  stunt routes, pool tables and drone venues): a PS5 load reset them to 0x80 and dropped the names.
                  1.51.0, pull request #128 (NexusRisen): 63 activity blips (13 ranges, 13 race trials, 7 race hubs,
                  8 meditations, 17 pool tables, 5 golf courses) set to 0x80 with 0x40 cleared, appended where missing.
                  Not taken: 0x80 is no 'done' mark. In every game-written save checked (41 saves, 9 players) every
                  one of these blips the save has is 0x80 from the first saves on (playthrough B's first saves, with
                  no range, trial or table played), 0x40 is the map's 'new' badge (VIC, at 100%, keeps it on its 8
                  meditations, 2 trials, 5 tables), and the race hubs acrdr_hub_mud 534de859 and acrdr_hub_mx f13dbbb8
                  are missing or at 0x40 alone until the game opens them (missing in VIC). NexusRisen's PS5 reload
                  pruned the FlagState entries written for unplayed ScriptFlow-gated content, so an appended hub would
                  go too. What a done race or stunt icon reads is the stats and ContentPools records above.

LEVELS AND RISK
  choice['level'][line] = 'full' (the default) writes the rows above; 'counter' writes only the line counter and
  its percentage (the mechanism the PS5 test of 25 Nov showed on screen and kept). 'full' on an inferred or
  experimental line, and any level on bret, needs choice['unverified_ok'] = True, otherwise FeatureError('unverified').
  'tested' (races, drones; 1.49.0): the page picks 'full' for them (and Apply again offers it on a save whose
  counter an earlier 'counter' pick filled), because 'full' writes what game-written saves hold for a won race and a
  flown route; experimental until the PS5 test of 4 Dec 2026 (PS5 TEST above) showed the game reads them, so 'full'
  on them needs no unverified_ok now. 'verified' lines
  (video games, shooting ranges) write values seen in game-written saves. On a PS5 (27 and 30 Nov 2026) every line
  showed on the 100% screen as written; gold on each shooting-range course hasn't been checked there.
  MIRRORS: incomplete challenge trackers whose score points at a changed row and equals its old value follow it
  (the rule of challenges.py and activities.py); none exist in the playthrough-A saves for these rows.
  Trophies, unlock rewards (tattoos, outfits, cheats) and cash prizes are granted by the game's own events and are
  not given.

RISK: low for videogames; medium for the rest (counters are what the screen reads; shooting ranges' rows are what a
genuine completion holds, without its scores, and their map medals are tested on a PS5 by sauronshotdogs and .88888;
the other per-item encodings are inferred).
"""
import json

import challenges
import checklist
import featurelib as fl
import money

FEATURE = 'activities2'
ST = 'story000'
TP = 'totalprogressmade'
MEDALS = ('none', 'passed', 'bronze', 'silver', 'gold')   # highestmedal 0..4 (THE MEDAL SCALE in the docstring)
BRONZE, SILVER, GOLD = 2, 3, 4


def H(x):
    return fl.h(x)


# ---------------------------------------------------------------------------------------------- tables
ARCADE = (('arcadegamesurvivor', 'Street Trash III Dezombifier (survivor)'), ('arcadegametenebrae', 'Tenebrae Lux'),
          ('arcadegamebangforyourbuck', 'Bang for Your Buck'), ('arcadegametimejackersrewind', 'Time Jackers Rewind'))
ARCADE_ANY = 'arcadegameany'
B_GAMES_PLAYED = 0x40af8eca

RACES = (0x063f3aef, 0x138ed13e, 0x1545ad16, 0x1759b54c, 0x1cd960c4, 0x2c40df1a, 0x2df90ee6, 0x35dfe3cc, 0x3998e6ec,
         0x39ef7a77, 0x3a97b294, 0x3bc1fa0e, 0x3cb1207f, 0x40500734, 0x45ed32eb, 0x4849131c, 0x520f3da1, 0x62fc6d09,
         0x7a88f79b, 0x8a528867, 0x933828f9, 0x959544ac, 0x968b33a9, 0xa9710164, 0xaad55c3d, 0xb9dffa52, 0xba1e9b50,
         0xbc6ebba5, 0xbf54853b, 0xc84cb7ac, 0xc85c8052, 0xcd8a21a6, 0xd88ca927, 0xdc4de70d, 0xe2b74c00, 0xe9bf7da0,
         0xecd5c9f9, 0xf2f6f630, 0xf600aec8, 0xfc237a04, 0xff7f818a)
KNOWN_RACE_GROUP = {0xc85c8052: 'vcgroup',             # A0 -> A1 (won once, 5 of vcgroup's 6 plays)
                    0xba1e9b50: 'vcgroup',             # VC_RACES
                    0xff7f818a: 'thrillbillymudclubgroup'}   # the one race VIC and a player's save played with the Mud Club group
RACE_GROUPS = (('vcgroup', "Hit 'n' Run VC", 9, 'stats screen'), ('thrillbillymudclubgroup', 'Thrillbilly Mud Club', 8, 'guides'),
               ('gellhornracewaygroup', 'Gellhorn Raceway', 11, 'guides'), ('hamletboonespeedwaygroup', 'Boone Speedway', 2, 'guides'),
               ('ambrosiagroup', 'Ambrosia Raceway', 2, 'guides'), ('lcgroup', 'Animal Crackers (by elimination)', 8, 'guides'))
VC_RACES = (0x3cb1207f, 0xba1e9b50, 0xc85c8052, 0x62fc6d09, 0xc84cb7ac, 0x45ed32eb, 0xd88ca927, 0x1cd960c4, 0x35dfe3cc)
POOLS, SCRIPT_PERSISTENT = 0xba7a26ca, 0xc5c89169
# ContentPools keys: contentPoolStates, contentUnlocks, ContentId and the unlock of a pair (THE GAME'S RACE RECORDS)
K_POOL_STATES, K_CONTENT_UNLOCKS, K_CONTENT_ID, K_UNLOCK = 0x86ed7191, 0xee18971a, 0x7ba4461c, 0x98bab591
FINISHED, FIRST, SECOND, THIRD = 0x5bf7f75e, 0x6d65fff1, 0x7437b693, 0xafe8c284     # joaat finished / first / second / third
PLACES = (FINISHED, FIRST, SECOND, THIRD)       # a won race holds all four; appended in this order (the PS5-tested VC write)
VC_POOL_ID, OFFROAD_POOL_ID, DRONE_POOL_ID = 0x84f50707, 0x9ec1083f, 0x49400941
POOL_NAME = {VC_POOL_ID: 'streetracingvicecity', OFFROAD_POOL_ID: 'offroadracing', 0x5817eb3f: 'ambrosiaracing',
             0x1db1d389: 'hamletracing', DRONE_POOL_ID: 'droneracing'}
VC_CONTENT = (6334385001094751131, 521774534752102351, 3380810845478347079, 373054022393986083, 3450806930772571095,
              2413104552787650522, 5902656830207047447)
VC_SEEN = (566092368577751366, 5011198388505251623, 6317117338289436623)   # in the VC pool of all three playthroughs
VC_BEST = (0x7a5097fc, 0x46c130e2, 0xa798728b, 0x6ad2f905, 0x6fcc02f7, 0xb4c441aa, 0x13977f4f)
# 1.51.0, from a player's game-written save with 23 races won and all 42 drone routes flown (saves/SARC0001, 5 Dec 2026;
# THE GAME'S RACE RECORDS): two more Mud Club ContentIds (its group won 2), the Animal Crackers pool (baa70621, all 8 won:
# lcgroup won 8), the Gellhorn Raceway pool (bfaffcf7, own unlock dc98b349, 4 won: its group won 4) and every drone route
MUD_CONTENT = (2039622518256011525, 15059952780815541214, 17599838790851741887)
LC_POOL_ID, GELLHORN_POOL_ID = 0xbaa70621, 0xbfaffcf7
POOL_NAME.update({LC_POOL_ID: '0xbaa70621', GELLHORN_POOL_ID: '0xbfaffcf7'})       # names not cracked
LC_CONTENT = (1094681648421568734, 4803756959253002185, 6334154882373750684, 8723286411736757189, 12844785222174220682,
              14923257305148517583, 16619870802636057607, 17826950485965497026)
GELLHORN_CONTENT = (7660754032274180637, 9957873496586276405, 17261886506930777255, 18147016645745410066)
DRONE_CONTENT = (1163508459210147995, 1716754331425774035, 2422034266142862033, 2502203678297271664, 2987341891635613877,
                 3245623245424073210, 3277325402823977906, 3595074788698139672, 4009222630886985300, 4580398722567370551,
                 4737840142326228820, 5617325072772617240, 6122829808795586478, 6658194552187445583, 7316080123798719659,
                 7649157942506458373, 7706702708421295624, 7736622654800261119, 7845405586914559530, 8895265507416000122,
                 9931926537469542900, 10083380418110073978, 10263767394970594092, 10345034225041862317, 10431818572169476472,
                 11886166755551617415, 12594597915876782517, 13012666592099674708, 13946561086815070901, 14537737927332708980,
                 14538752662784227524, 14565366614580968110, 15479714731465648072, 15819034633334701199, 16096841646190469877,
                 16356955947128518407, 16414351112416071311, 16924352811930129004, 17046565026509348994, 17568704474716786733,
                 17804061271434865126, 17844829280311175416)
PASSED_BRONZE = 0x9d6d8fb4                      # joaat passed_bronze: a drone route flown under its par time
DRONE_PLACES = (FINISHED, PASSED_BRONZE)        # what each of the 42 routes holds in that save
# the race pools whose ContentIds are known: (pool, name, label, ContentIds); the line's 'full' write wins all of them
RACE_CONTENT = ((VC_POOL_ID, POOL_NAME[VC_POOL_ID], "Hit 'n' Run VC", VC_CONTENT + VC_SEEN),
                (OFFROAD_POOL_ID, POOL_NAME[OFFROAD_POOL_ID], 'Thrillbilly Mud Club', MUD_CONTENT),
                (LC_POOL_ID, POOL_NAME[LC_POOL_ID], 'Animal Crackers', LC_CONTENT),
                (GELLHORN_POOL_ID, POOL_NAME[GELLHORN_POOL_ID], 'Gellhorn Raceway', GELLHORN_CONTENT))
RACE_POOL = {x[0]: x for x in RACE_CONTENT}
# the drone routes' pool (the drones line's 'full' write): finished and passed_bronze for each route
DRONE_RECORDS = (DRONE_POOL_ID, POOL_NAME[DRONE_POOL_ID], 'Top Fun Drones', DRONE_CONTENT)
POOL_PLACES = {DRONE_POOL_ID: DRONE_PLACES}
# the shooting ranges' pools (1.51.0, the shooting ranges line's 'full' write; SHOOTING RANGE RECORDS in the docstring):
# one pool per range, one ContentId per course (6 ranges of 4, 6 of 3 = 42), each course at gold holding finished and
# the three cumulative medals. The ids are the same in three game-written 100% saves (VIC, saves/SARC0001 and
# furry-rescued's SARC0001); pull request #128 (NexusRisen, PS5-tested) brought the same 42. Pool names not cracked
PASSED_SILVER, PASSED_GOLD = 0xc9640383, 0x8e75a817   # joaat passed_silver / passed_gold
RANGE_PLACES = (FINISHED, PASSED_BRONZE, PASSED_SILVER, PASSED_GOLD)
RANGE_CONTENT = {
    0x04568609: (1266998497607000677, 6342875203752408810, 7112492926169769459, 17755525892020059654),
    0x221f58b9: (2908334972579631325, 4286371680943094641, 16522880508720091561),
    0x29599ac6: (6850977082086619714, 9192273206800276847, 13058373672855897417, 18234754049824416322),
    0x497a0275: (383217073626607894, 4093830732807198962, 9592705838641115843, 12518284252023920304),
    0x63acff42: (10557320226159751714, 16150325733209210039, 16602979514217345571, 16888870782849082784),
    0x757835cd: (1269590257762147020, 2399550262736985747, 10345690698236803592),
    0x7dd2739b: (3955991114221052024, 10223261383821064265, 14598885440337317649),
    0xb3583c6e: (3909298865207905063, 9245209368774687383, 10900087899059952685, 12599801405407404151),
    0xb4f50292: (1541248851683874159, 4988272920934956961, 5947786715749315982),
    0xd18158f7: (8229224806223751813, 10443663353677035379, 12798492895183194883),
    0xe4621753: (12372877472561642149, 12717927685298038575, 15480239481353023918),
    0xeafc3832: (2885215567372060597, 3255546525470252280, 8243069277582074320, 11545445617655797326),
}
POOL_NAME.update({p: '0x%08x' % p for p in RANGE_CONTENT})
POOL_PLACES.update({p: RANGE_PLACES for p in RANGE_CONTENT})
RANGE_RECORDS = tuple((p, POOL_NAME[p], 'Shooting range', c) for p, c in sorted(RANGE_CONTENT.items()))


def _places(pool):
    """The unlocks a done content of the pool holds: PLACES for a race (a win), DRONE_PLACES for a drone route,
    RANGE_PLACES for a shooting-range course at gold."""
    return POOL_PLACES.get(pool, PLACES)

# Modified in the save library. Preserve existing record IDs and positional edit order.
RACE_CHALLENGES = (
    (0x5f1c728d, 'Thrillbilly Mud Club - Oval Trial'),
    (0x751cc590, 'Boone Speedway - Speedway Trial'),
    (0x83bc934e, 'Ambrosia Raceway - Raceway Trial'),
    (0x9caae678, 'Thrillbilly Mud Club - Dirt Track Trial'),
    ('gellhornracewayambienttimetrial', 'Gellhorn Raceway - Raceway Trial'),
    ('gellhornracewaydragstrip', 'Gellhorn Raceway - Dragway Trial'),
    ('mountkalagadownhillmtb', 'Mount Kalaga - Cycling Trial'),
    ('hamletbackyardbmx', 'Hamlet - BMX Stunt Run'),
    (0x5d16f293, 'Waning Sands - Motocross Stunt Run'),
    ('mudclubairtime', 'Thrillbilly Mud Club - Air Time Stunt Run'),
    ('mudclubhillclimb', 'Thrillbilly Mud Club - Hill Climb Trial'),
    ('mudclubswamprun', 'Thrillbilly Mud Club - Swamp Run Trial'),
    ('mudclubdragstrip', 'Thrillbilly Mud Club - Drag Trial'),
)

# A race challenge's medal as the map shows it (1.51.0, Discord: the Gellhorn Raceway trial read gold in Stats but silver
# on the map after Raise to gold; GitHub #117). Besides stats highestmedal, the game keeps three ints a challenge in
# ScriptContentPersistent (c5c89169) list 0924889d once it has been played: an unknown hash, the best time or score
# (can differ from Stats, see chapter 17), then the medal, one below highestmedal (gold 4 -> 3). Every pair in
# the game-written saves here reads so: saves/SARC0001 has six golds at 3 and f1ce4060 at silver, 3 in the stats and 2
# here; saves/SARC0000 (2) and the mega save have the Gellhorn drag strip at silver, 3 and 2. Raise to gold wrote only
# highestmedal, so the map kept the old medal. {challenge (a hash or its name): the medal int's key}; the key is
# the one after the best time's key, which matched stats besttime / bestscore in those saves. The others' keys are
# unknown (no save has played them). The int is only raised where the game has made it, never added.
# On a PS5 (sauronshotdogs, 1.51.0's Apply again, issue #117, 6 Dec 2026) the map still showed the Motocross Stunt Run,
# the BMX Stunt Run and the Cycling Trial as not done or at bronze or silver: probably among the challenges whose medal
# int key isn't known, so nothing is raised for them. Not working for those yet.
# The Gellhorn Raceway time trial (f1ce4060 is joaat 'gellhornracewayambienttimetrial'): its best time int is 3740a1c1
# and its medal int 7cb93563. dewrano (Discord, 6 Dec 2026) set both by hand on a PS5 save: on loading, the game said
# "Map updated" and the race showed the new time and medal in both Stats and the map, so this is the mechanism the map
# reads (tested on a PS5 for this challenge).
RACE_MEDAL_INT = {0x5f1c728d: 0xe833ba3a, 0x9caae678: 0xe12a0d32, 'gellhornracewayambienttimetrial': 0x7cb93563,
                  'gellhornracewaydragstrip': 0xc346c9d9, 'mudclubairtime': 0xc36ba446, 'mudclubhillclimb': 0xb0084465,
                  'mudclubswamprun': 0x1374efb3, 'mudclubdragstrip': 0x6b2c8da5}
MEDAL_INT_GOLD = 3

RANGE_TIERS = ('beginner', 'intermediate', 'advanced', 'master')
RANGES = (('griffin', '3point', ('beginner', 'intermediate', 'advanced')), ('griffin', 'hook', ('beginner', 'intermediate', 'advanced')),
          ('griffin', 'loop', ('beginner', 'intermediate', 'advanced')), ('griffin', 'compound', ('intermediate', 'advanced', 'master')),
          ('griffin', 'maze', ('intermediate', 'advanced', 'master')), ('griffin', 'villa', ('intermediate', 'advanced', 'master')),
          ('rodgers', 'alien', RANGE_TIERS), ('rodgers', 'copsandrobbers', RANGE_TIERS), ('rodgers', 'hunting', RANGE_TIERS),
          ('rodgers', 'market', RANGE_TIERS), ('rodgers', 'saloon', RANGE_TIERS), ('rodgers', 'undead', RANGE_TIERS))
VENUES = (('griffin', 'Griffin Shooting Range'), ('rodgers', 'Rodgers Ranch & Shooting Range'))
# each range's name in the game text (textlabels.py); the undead range's is the text's Zombie Range, the one Rodgers name left
RANGE_LABELS = {'3point': '3-Point Range', 'hook': 'Hook Range', 'loop': 'Loop Range', 'compound': 'Compound Range', 'maze': 'Maze Range',
                'villa': 'Villa Range', 'alien': 'Alien Range', 'copsandrobbers': 'Cops & Robbers Range', 'hunting': 'Hunting Range',
                'market': 'Market Range', 'saloon': 'Saloon Range', 'undead': 'Zombie Range'}
MEDAL_BASES = (('shootingrangebronzemedals', BRONZE), ('shootingrangesilvermedals', SILVER), ('shootingrangegoldmedals', GOLD))
TOTAL_MEDALS = 'shootingrangetotalmedals'

POOL_VENUES = ('pooldelights', 'poolkowaachobee', 'poolrustyanchor', 'poolskeetersbar', 'poolthethirstywolf', 'poolzoticos', 0x02ee1e5a)
# The 16 pool tables whose names are known. The menu's 17th has no name, so it is not written.
POOL_TABLES = ('poolbillionairepenthouse', 'pooldaltonisland', 'pooldelights', 'poolfleamarket', 'poolflemingkey',
               'poolgrandmajestic', 'poolislatropical', 'pooljacobstavernbar', 'poolkowaachobee', 'poolrustyanchor',
               'poolsandsoftime', 'poolskeetersbar', 'poolthethirstywolf', 'pooltikitouchdownbar', 'poolwhiteclam',
               'poolzoticos')
GOLF_CHALLENGES = ('dinogolf', 'leaflinksgolf', 'mounthailesgolf')
B_POOL_FLAG = 0x68ea5b9f

MINIGOLF = (('frontieradventuregolf', 'Frontier Adventure Golf'), ('kinggatoradventuregolf', 'King Gator Adventure Golf'))
HOLES18 = 'holes18'

DRONE_VENUES = ('ambrosia', 'balsero', 'buckskinswamp', 'capri', 'daltonisland', 'downtown', 'draperisland', 'hamlet',
                'millport', 'moreausawmill', 'portgellhorn', 'vicebeach', 'waningsands', 'watsonbay')
DRONE_ROUTES = ('routea', 'routeb', 'routec')
DRONE_DONE = 3                       # completionstate of a route flown under par (all 42 in a game-written save, 1.51.0)
DRONE_FLOWN = 1                      # the bit of a route flown (VIC's Watson Bay route A, flown 4 times, holds 1 alone)

B_DECKS = 0xa49f352b
BRET = 'cs_bret_vogel'

# THE UNLOCK LISTS: (entry name, the line whose 'full' write raises it); names joaat-checked against the lists
UNLOCKED = 2                                              # the state bit of an unlocked or paid entry
ARCADE_UNLOCKS = ('bang_for_your_buck', 'survivor', 'tenebrae', 'time_jackers_rewind')
RACE_SERIES = ('boone_speedway', 'gellhorn_raceyway', 'illegal_offroad_racing', 'illegal_street_racing',
               'thrillbilly')                             # 'raceyway' as the game spells it; not ambrosia / others
RACE_CHALLENGE_UNLOCKS = ('gir_drag_strip', 'gir_time_trial', 'kalaga_cycling_trial', 'tmc_air_time', 'tmc_drag_strip',
                          'tmc_hillclimb_trial', 'tmc_mx_time_trials', 'tmc_oval_trials',
                          'tmc_swamp_run')                # not hamlet_bmx_stunt_run / waning_sands_challenge
DRONE_FEES = ('ambrosia', 'balsero', 'buckskin_swamp', 'capri', 'dalton_island', 'downtown', 'draper_island', 'hamlet',
              'millport', 'moreau', 'port_gellhorn', 'vice_beach', 'waning_sands', 'watson_bay')
UNLOCKS = tuple([('unlock_arcade_%s_unlocked' % x, 'videogames') for x in ARCADE_UNLOCKS]
                + [('unlock_racing_%s' % x, 'races') for x in RACE_SERIES]
                + [('unlock_race_challenge_%s' % x, 'racechallenges') for x in RACE_CHALLENGE_UNLOCKS]
                + [('unlock_story000_drone_racing_payment_%s_paid' % x, 'drones') for x in DRONE_FEES])
UNLOCK_NAME = {fl.h(n): n for n, _ in UNLOCKS}

# EXTRAS: key, label, line pulled in at 'full', confidence (only 'unlocks' is written; see EXTRAS in the docstring)
EXTRAS = (
    ('unlocks', 'Activity menus unlocked', None, 'verified'),
)
EXTRA = {x[0]: x for x in EXTRAS}

# key, checklist label, counter (base, qual, owner), percent qualifier, total for 100%, confidence
LINES = (
    ('videogames', 'VIDEO GAMES PLAYED', (B_GAMES_PLAYED, 0, ARCADE_ANY), ARCADE_ANY, 4, 'verified'),
    ('races', 'UNIQUE RACES WON', ('uniqueraceswon', 0, ST), 'uniqueraceswon', 30, 'tested'),
    ('racechallenges', 'RACE CHALLENGE GOLD MEDALS', ('numgoldmedals', 'racechallenges', ST), 'racechallenges', 10, 'inferred'),
    ('shootingranges', 'SHOOTING RANGE GOLD MEDALS', ('shootingrangegoldmedals', 0, ST), 'shootingrangegoldmedals', 42, 'verified'),
    ('pool', 'POOL OPPONENTS DEFEATED', ('opponentsdefeated', 'pool', ST), 'pool', 5, 'inferred'),
    ('minigolf', 'MINI GOLF LOCATIONS PLAYED', ('golfcoursescompleted', 0, ST), 'golfcoursescompleted', 2, 'inferred'),
    ('drones', 'DRONE TIME TRIALS COMPLETED', ('droneracesroutescompleted', 0, ST), 'droneracesroutescompleted', 42, 'tested'),
    ('bret', "BRET'S TARGET DECKS", (B_DECKS, 0, ST), B_DECKS, 15, 'counter_only'),    # the Total (#251)
)
LINE = {x[0]: x for x in LINES}
LEVELS = ('full', 'counter')
# 'tested': the page writes 'full' (the game's own per-item records), tested on a PS5 (4 Dec 2026: both trophies came).
# 'experimental' (none now) would be a line the page writes 'full' on before a PS5 test; like 'inferred', 'full' on it
# needs unverified_ok
FULL_NEEDS_OK = ('inferred', 'experimental')


def _name(x):
    return x if isinstance(x, str) else fl.hexid(x)


# ---------------------------------------------------------------------------------------------- edit helpers
class Edit:
    """Queues stat changes on a featurelib.Stats and remembers (row key -> (old, new)) for the tracker mirrors."""

    def __init__(self, st):
        self.st = st
        self.moved = {}

    def get(self, base, qual=0, owner=ST):
        v = self.st.value(base, qual, owner)
        if v is None:
            raise fl.FeatureError('layout_changed')
        return v

    def put(self, base, qual, owner, new, label):
        old = self.get(base, qual, owner)
        if old == new and type(old) is type(new):
            return False
        self.st.set(base, qual, new, label, owner)
        key = (H(base), H(qual) if qual else 0, H(owner))
        first = self.moved.get(key, (old, None))[0]
        self.moved[key] = (first, self.st.value(base, qual, owner))
        return True

    def add(self, base, qual, owner, n, label):
        if n:
            self.put(base, qual, owner, self.get(base, qual, owner) + n, label)


def _percent(ed, key, count):
    _, label, _, q, total, _ = LINE[key]
    ed.put(TP, q, ST, fl.pct32(count, total), label.capitalize() + ', part of 100% completion')


def _counter(ed, key, n_new, label=None):
    """Raise the line counter by n_new and set its percentage; returns the new counter."""
    _, lab, (b, q, o), _, _, _ = LINE[key]
    ed.add(b, q, o, n_new, label or lab.capitalize())
    new = ed.get(b, q, o)
    _percent(ed, key, new)
    return new


# ---------------------------------------------------------------------------------------------- per-line readers
def _read_videogames(st):
    games = [{'id': g, 'label': lab, 'started': bool(st.value('started', 0, g)), 'completed': bool(st.value('completed', 0, g))}
             for g, lab in ARCADE]
    n = sum(1 for g in games if g['started'])
    return {'items': games, 'done': n, 'itemsTotal': len(games), 'consistent': n == st.value(B_GAMES_PLAYED, 0, ARCADE_ANY)}


def _read_races(st):
    races = [{'id': fl.hexid(r), 'group': KNOWN_RACE_GROUP.get(r), 'won': st.value('raceswon', r), 'played': st.value('racesplayed', r)}
             for r in RACES]
    groups = [{'id': g, 'label': lab, 'size': n, 'sizeSource': src,
               'uniqueWon': st.value('uniqueraceswon', g), 'uniquePlayed': st.value('uniqueracesplayed', g),
               'won': st.value('raceswon', g), 'played': st.value('racesplayed', g), 'completed': st.value('racescompleted', g),
               'lost': st.value('raceslost', g), 'cash': st.value('cashwon', g)} for g, lab, n, src in RACE_GROUPS]
    won = sum(1 for r in races if r['won'])
    gap = {'uniqueWon': won - sum(g['uniqueWon'] or 0 for g in groups),
           'won': sum(r['won'] or 0 for r in races) - sum(g['won'] or 0 for g in groups),
           'played': sum(r['played'] or 0 for r in races) - sum(g['played'] or 0 for g in groups)}
    return {'items': races, 'groups': groups, 'done': won, 'itemsTotal': len(races),
            'consistent': won == st.value('uniqueraceswon'),
            'groupGap': gap,                 # race rows minus group sums: 0 in every game save, 1 after 'all' (41 rows, 40 in the guides' groups)
            'groupsConsistent': not any(gap.values())}


def _medal_name(m):
    return MEDALS[m] if isinstance(m, int) and not isinstance(m, bool) and 0 <= m < len(MEDALS) else None


def _medal_summary(medals):
    """{'medals': {name: count}, 'belowGold': n} over a list of highestmedal values (None = no row)."""
    names = {}
    for m in medals:
        k = _medal_name(m or 0) or 'other'
        names[k] = names.get(k, 0) + 1
    return {'medals': names, 'belowGold': sum(1 for m in medals if (m or 0) < GOLD)}


def _read_racechallenges(st):
    items = [{'id': _name(c), 'label': lab, 'medal': st.value('highestmedal', c), 'medalName': _medal_name(st.value('highestmedal', c) or 0),
              'gold': (st.value('highestmedal', c) or 0) >= GOLD} for c, lab in RACE_CHALLENGES]
    n = sum(1 for x in items if x['gold'])
    return dict(_medal_summary([x['medal'] for x in items]), items=items, done=n, itemsTotal=len(items),
                consistent=n == st.value('numgoldmedals', 'racechallenges'))


def _courses():
    for venue, rng, tiers in RANGES:
        for tier in tiers:
            yield venue, '%s%srange' % (venue, rng), tier


def _medals_won(m):
    """Medals a course at highestmedal m counts in the total: bronze, silver and gold are cumulative (m - 1, at most 3)."""
    return max(0, min(m, GOLD) - 1)


def _medal_counts(medals):
    """{(base, qual, owner): count} recount of every medal counter from {(range_owner, tier): highestmedal}:
    bronze / silver / gold = courses at >= 2 / 3 / 4, total = sum of highestmedal - 1 (VIC: 92 of 92 rows)."""
    out = {}

    def bump(k, v):
        out[k] = out.get(k, 0) + v
    for venue, rng, tier in _courses():
        m = medals[(rng, tier)]
        for base, need in MEDAL_BASES:
            hit = 1 if m >= need else 0
            for k in ((base, 0, rng), (base, tier, venue), (base, 0, venue), (base, 0, ST)):
                bump(k, hit)
        for k in ((TOTAL_MEDALS, 0, rng), (TOTAL_MEDALS, tier, venue), (TOTAL_MEDALS, 0, venue), (TOTAL_MEDALS, 0, ST)):
            bump(k, _medals_won(m))
    return out


def course_id(rng, tier):
    """A shooting-range course as choice['courses'] names it: '<range>/<tier>', e.g. 'rodgersalienrange/master'."""
    return '%s/%s' % (rng, tier)


def _read_shootingranges(st):
    courses = [{'id': course_id(r, t), 'venue': v, 'range': r, 'rangeLabel': RANGE_LABELS.get(r[len(v):-len('range')]), 'tier': t,
                'medal': st.value('highestmedal', t, r),
                'medalName': _medal_name(st.value('highestmedal', t, r) or 0), 'unlocked': st.value('unlocked', t, r),
                'bestScore': st.value('bestscore', t, r)} for v, r, t in _courses()]
    medals = {(c['range'], c['tier']): c['medal'] or 0 for c in courses}
    rec = _medal_counts(medals)
    mism = sorted('%s.%s/%s' % k for k, v in rec.items() if st.value(*k) != v)
    gold = sum(1 for c in courses if (c['medal'] or 0) >= GOLD)
    return dict(_medal_summary([c['medal'] for c in courses]), items=courses, done=gold, itemsTotal=len(courses),
                consistent=not mism, counterMismatches=mism[:20],
                venues=[{'id': v, 'label': lab, 'medals': st.value(TOTAL_MEDALS, 0, v), 'rangesUnlocked': st.value('shootingrangecoursesunlocked', 0, v)}
                        for v, lab in VENUES])


def _read_pool(st):
    items = [{'id': _name(v), 'flag': st.value(B_POOL_FLAG, v), 'gamesWon': st.value('gameswon', v)} for v in POOL_VENUES]
    n = sum(1 for x in items if x['flag'])
    return {'items': items, 'done': n, 'itemsTotal': len(items), 'consistent': n == st.value('opponentsdefeated', 'pool'),
            'gamesStarted': st.value('gamesstarted', 'pool'), 'gamesWon': st.value('gameswon', 'pool')}


def _read_minigolf(st):
    items = [{'id': o, 'label': lab, 'completed': st.value('coursecompleted', 0, o), 'games18': st.value('gamescompleted', HOLES18, o),
              'games9': st.value('gamescompleted', 'holes09', o)} for o, lab in MINIGOLF]
    n = sum(1 for x in items if x['completed'])
    return {'items': items, 'done': n, 'itemsTotal': len(items), 'consistent': n == st.value('golfcoursescompleted')}


def _read_drones(st):
    venues = []
    for v in DRONE_VENUES:
        routes = [{'route': r, 'state': st.value('completionstate', r, v), 'attempts': st.value('attempts', r, v)} for r in DRONE_ROUTES]
        venues.append({'id': v, 'found': st.value('found', 0, v), 'routesCompleted': st.value('routescompleted', 0, v), 'routes': routes,
                       'consistent': st.value('routescompleted', 0, v) == sum(1 for r in routes if r['state'])})
    done = sum(1 for x in venues for r in x['routes'] if r['state'])
    found = sum(1 for x in venues if x['found'])
    return {'items': venues, 'done': done, 'itemsTotal': len(venues) * len(DRONE_ROUTES), 'found': found,
            'consistent': done == st.value('droneracesroutescompleted') and found == st.value('droneracesfound')
            and all(x['consistent'] for x in venues)}


def _read_bret(st):
    # 'done' is the Total, what the game's progress menu shows (#251); 'contact' is Bret's contact page
    return {'items': [], 'done': st.value(B_DECKS), 'itemsTotal': 15, 'storyWide': st.value(B_DECKS),
            'contact': st.value(B_DECKS, BRET), 'consistent': st.value(B_DECKS, BRET) == st.value(B_DECKS),
            'speciesSold': st.value('uniquehuntinganimalssold'), 'animalsSold': st.value('huntinganimalssold', BRET)}


READERS = {'videogames': _read_videogames, 'races': _read_races, 'racechallenges': _read_racechallenges,
           'shootingranges': _read_shootingranges, 'pool': _read_pool, 'minigolf': _read_minigolf, 'drones': _read_drones,
           'bret': _read_bret}


def _unlock_states(s):
    """({unlock id: state} for the UNLOCKS the save's unlock lists hold, None), or ({}, refusal code) when the lists
    aren't as weaponunlocks._lists expects them."""
    import weaponunlocks                                  # here, not at the top: it imports guns, which imports savedit
    try:
        found, _ = weaponunlocks._lists(s)
    except fl.FeatureError as e:
        return {}, str(e)
    return {u: found[u][2] for u in UNLOCK_NAME if u in found}, None


def _read_unlocks(states, line=None):
    """The UNLOCKS of one line (all of them for line None): unlocked of listed, the names still locked and unlisted."""
    ids = [fl.h(n) for n, ln in UNLOCKS if line is None or ln == line]
    listed = [u for u in ids if u in states]
    locked = [UNLOCK_NAME[u] for u in listed if not states[u] & UNLOCKED]
    return {'done': len(listed) - len(locked), 'of': len(listed), 'locked': locked,
            'unlisted': [UNLOCK_NAME[u] for u in ids if u not in states]}


def _read_extras(states, problem):
    return [dict(_read_unlocks(states), key=key, label=label, line=line, confidence=conf, problem=problem)
            for key, label, line, conf in EXTRAS]


def read(b):
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    states, problem = _unlock_states(s)
    lines = []
    for key, label, (cb, cq, co), q, total, conf in LINES:
        cnt = st.value(cb, cq, co)
        pct = st.value(TP, q)
        r = READERS[key](st)
        if key == 'races':
            r['records'] = _read_records(s)          # the game's own results per race pool (THE GAME'S RACE RECORDS)
        if key == 'drones':
            r['records'] = _read_records(s, (DRONE_RECORDS,))     # the routes' own results (DRONE TIME TRIALS)
        if key == 'shootingranges':
            r['records'] = _read_records(s, RANGE_RECORDS)        # the courses' own medals (SHOOTING RANGE RECORDS)
        if any(ln == key for _, ln in UNLOCKS):
            r['unlocks'] = _read_unlocks(states, key)
        lines.append(dict(r, key=key, label=label, counter=cnt, of=total, shown=None if cnt is None else min(cnt, total),
                          percent=pct, percentConsistent=None if cnt is None or pct is None else abs(fl.pct32(cnt, total) - pct) <= 2e-6,
                          confidence=conf, levels=['counter'] if key == 'bret' else list(LEVELS),
                          done_line=bool(pct is not None and pct >= 100.0)))
    return {'feature': FEATURE, 'lines': lines, 'vc': _read_vc(s, st), 'overall': st.value(*checklist.OVERALL),
            'possible': [x['key'] for x in lines if not x['done_line']], 'risk': 'medium',
            'notes': ['Video games: the started flags and the games-played counter (verified in every save).',
                      'Shooting ranges: highestmedal 0 none, 1 passed, 2 bronze, 3 silver, 4 gold, and the medal and unlock '
                      "counters, as a genuinely completed save holds them; 'full' writes gold, the unlocks and the counters, "
                      'not the scores. Courses at 3 (what 1.36 wrote as gold) read as silver and can be raised to gold.',
                      'Race challenges, pool and mini golf were never played in these saves: the counters are what '
                      "the 100% screen reads; 'full' also writes the per-item rows with inferred values (gold = 4 as on "
                      "the shooting ranges) and needs unverified_ok.",
                      "Races and drones (tested on a PS5, 4 Dec 2026: both trophies came): 'full' writes each race won "
                      "and each drone route flown the way game-written saves hold them, with the game's own race results "
                      "(ContentPools) for the races whose ids are known; best times are not written.",
                      "Bret's target decks: only the counters; the deck progress is not in any save. The progress "
                      "menu reads the Total (counter), Bret's contact page the per-contact row (contact): #251.",
                      "Unlocks: the activity entries of the unlock lists (2 = unlocked or paid, as the game writes "
                      "them); 'full' on a line raises that line's entries, the extra 'unlocks' all of them. Entries "
                      "the story may set are left alone: the flow entries (unlock_flow_story000_*), the Ambrosia and "
                      "'others' race series and the Hamlet BMX and Waning Sands race challenges.",
                      "Extras: 'unlocks' raises all 32 of those entries, whatever lines are picked."],
            'extras': _read_extras(states, problem)}


# ---------------------------------------------------------------------------------------------- per-line writers
def _apply_videogames(ed, level):
    new = 0
    for g, lab in ARCADE:
        if not ed.get('started', 0, g):
            new += 1
            if level == 'full':
                ed.put('started', 0, g, True, 'Video game started: ' + lab)
    if level == 'full' and new:
        ed.put('started', 0, ARCADE_ANY, True, 'Video games: any started')
    if level == 'counter':
        _, _, (b, q, o), _, total, _ = LINE['videogames']
        new = max(0, total - ed.get(b, q, o))
    return _counter(ed, 'videogames', new), new


def _apply_races(ed, level):
    if level == 'counter':
        new = max(0, LINE['races'][4] - ed.get('uniqueraceswon'))
        return _counter(ed, 'races', new), new
    new_rows = 0
    for r in RACES:
        if not ed.get('raceswon', r):
            new_rows += 1
            ed.put('raceswon', r, ST, 1, 'Race %s won' % fl.hexid(r))
            ed.add('racesplayed', r, ST, 1, 'Race %s played' % fl.hexid(r))
    for g, lab, size, _ in RACE_GROUPS:
        k = size - ed.get('uniqueraceswon', g)
        if k <= 0:
            continue
        ed.put('uniqueraceswon', g, ST, size, lab + ': unique races won')
        if ed.get('uniqueracesplayed', g) < size:
            ed.put('uniqueracesplayed', g, ST, size, lab + ': unique races entered')
        for base, what in (('raceswon', 'races won'), ('racesplayed', 'races entered'), ('racescompleted', 'races completed'),
                           ('firstplacereached', 'first places')):
            ed.add(base, g, ST, k, '%s: %s' % (lab, what))
    return _recount(ed, 'races', sum(1 for r in RACES if ed.get('raceswon', r))), new_rows


def _recount(ed, key, n):
    """Raise the line counter to n, the items the save now holds done (the game's rule: the counter is a recount), never
    lowering it, and set its percentage; returns the counter. A counter an earlier 'counter' pick filled is not counted
    twice when the items are written later (Apply again)."""
    _, lab, (b, q, o), _, _, _ = LINE[key]
    _raise_to(ed, b, q, o, n, lab.capitalize())
    cnt = ed.get(b, q, o)
    _percent(ed, key, cnt)
    return cnt


def _apply_vc(ed):
    """Wins the nine VC races and updates the VC group and the story counter."""
    new = 0
    for r in VC_RACES:
        if not ed.get('raceswon', r):
            new += 1
            ed.put('raceswon', r, ST, 1, 'Race %s won' % fl.hexid(r))
            ed.add('racesplayed', r, ST, 1, 'Race %s played' % fl.hexid(r))
    lab = "Hit 'n' Run VC"
    total = len(VC_RACES)
    group_new = max(0, total - ed.get('uniqueraceswon', 'vcgroup'))
    _raise_to(ed, 'uniqueracesplayed', 'vcgroup', ST, total, lab + ': unique races entered')
    for base, what in (('uniqueraceswon', 'unique races won'), ('raceswon', 'races won'), ('racesplayed', 'races entered'),
                       ('racescompleted', 'races completed'), ('firstplacereached', 'first places')):
        ed.add(base, 'vcgroup', ST, group_new, '%s: %s' % (lab, what))
    if new:
        _counter(ed, 'races', new)    # adds the new wins, as the PS5 experiment of the VC pick had it (30 -> 37)
    return new


def _append(t, arr, items):
    """t with the JSON items added at the end of the array that starts at arr."""
    rows = fl.elements(t, arr)
    end = rows[-1][1] if rows else arr + 1
    return t[:end] + (b',' if rows else b'') + b','.join(items) + t[end:]


def _pool_states(t):
    """{pool hash: start of its contentPoolStates object} of a ContentPools text; layout_changed when the list isn't there."""
    states = fl.walk(t, fl.CODE, fl.key(POOLS), fl.key(K_POOL_STATES))[0]
    out = {}
    for a, _ in fl.elements(t, states):
        out[int(json.loads(t[slice(*fl.member(t, a, '$key'))]), 16)] = a
    return out


def _pool_pairs(t, a):
    """The (ContentId, unlock) pairs of the pool object at a, in file order, and the start of its array."""
    arr = fl.member(t, a, fl.key(K_CONTENT_UNLOCKS))[0]
    pairs = []
    for x, _ in fl.elements(t, arr):
        content = int(t[slice(*fl.member(t, x, fl.key(K_CONTENT_ID)))])
        unlock = json.loads(t[slice(*fl.member(t, x, fl.key(K_UNLOCK)))])['$data']
        pairs.append((content, int(unlock, 16)))
    return pairs, arr


def _pair_json(c, u):
    return b'{"$0x7ba4461c":%d,"$0x98bab591":{"$data":"0x%08x"}}' % (c, u)


def _race_content(t, pools, strict):
    """ContentPools text with every PLACES unlock of the pools' known ContentIds that the save lacks appended at the end
    of that pool's list, as the game appends a result. pools: RACE_CONTENT rows. -> (text, {pool: [pairs added]},
    [pools not in the save]). A pool the game hasn't created (or without its list) is skipped, or layout_changed when
    it is in strict (the pools that must be there: the VC pick's)."""
    have = _pool_states(t)
    added, missing = {}, []
    for pool, _, _, contents in pools:
        try:
            pairs, arr = _pool_pairs(t, have[pool])
        except (KeyError, fl.FeatureError):
            if pool in strict:
                raise fl.FeatureError('layout_changed')
            missing.append(pool)
            continue
        held = set(pairs)
        new = [(c, u) for c in contents for u in _places(pool) if (c, u) not in held]
        if new:
            t = _append(t, arr, [_pair_json(c, u) for c, u in new])
            added[pool] = new
            have = _pool_states(t)
    return t, added, missing


def _vc_best(t):
    """ScriptContentPersistent text with the VC races' best-finish ints raised to first, and the missing ones added."""
    arr = fl.walk(t, fl.key(0x24d043f2), fl.key(SCRIPT_PERSISTENT), fl.key(0x45a134ec), fl.key(0x0924889d))[0]
    found, lower = set(), []
    for x, _ in fl.elements(t, arr):
        key = int(json.loads(t[slice(*fl.member(t, x, fl.key(0x6098a50e)))])['$data'], 16)
        if key in VC_BEST:
            found.add(key)
            vs, ve = fl.member(t, x, fl.key(0xf4e53011))
            if int(t[vs:ve]) & fl.M32 in (FINISHED, SECOND, THIRD):
                lower.append((vs, ve))
    new = [b'{"$0x6098a50e":{"$data":"0x%08x"},"$0xf4e53011":%d}' % (k, FIRST) for k in VC_BEST if k not in found]
    if new:
        t = _append(t, arr, new)
    for vs, ve in reversed(lower):
        t = t[:vs] + b'%d' % FIRST + t[ve:]
    return t


def _medal_ints(t):
    """ScriptContentPersistent text with every known race challenge medal int (RACE_MEDAL_INT) below gold raised to
    gold, the rest as it was; -> (text, how many). Ints the game hasn't made are left out."""
    arr = fl.walk(t, fl.key(0x24d043f2), fl.key(SCRIPT_PERSISTENT), fl.key(0x45a134ec), fl.key(0x0924889d))[0]
    keys, lower = set(RACE_MEDAL_INT.values()), []
    for x, _ in fl.elements(t, arr):
        key = int(json.loads(t[slice(*fl.member(t, x, fl.key(0x6098a50e)))])['$data'], 16)
        if key in keys:
            vs, ve = fl.member(t, x, fl.key(0xf4e53011))
            if 0 <= int(t[vs:ve]) < MEDAL_INT_GOLD:
                lower.append((vs, ve))
    for vs, ve in reversed(lower):
        t = t[:vs] + b'%d' % MEDAL_INT_GOLD + t[ve:]
    return t, len(lower)


def _expect_pools(t, added):
    """The parsed ContentPools section the edit must give: the old one with the added pairs at the end of each pool's
    list (worked out on the parsed JSON, apart from the text edit, for the check after writing)."""
    doc = json.loads(t)
    for state in doc[fl.CODE][fl.key(POOLS)][fl.key(K_POOL_STATES)]:
        for c, u in added.get(int(state['$key'], 16), ()):
            state[fl.key(K_CONTENT_UNLOCKS)].append({fl.key(K_CONTENT_ID): c, fl.key(K_UNLOCK): {'$data': '0x%08x' % u}})
    return doc


def _expect_best(t):
    doc = json.loads(t)
    rows = doc['$0x24d043f2'][fl.key(SCRIPT_PERSISTENT)]['$0x45a134ec']['$0x0924889d']
    seen = set()
    for r in rows:
        k = int(r['$0x6098a50e']['$data'], 16)
        if k in VC_BEST:
            seen.add(k)
            if r['$0xf4e53011'] & fl.M32 in (FINISHED, SECOND, THIRD):
                r['$0xf4e53011'] = FIRST
    rows += [{'$0x6098a50e': {'$data': '0x%08x' % k}, '$0xf4e53011': FIRST} for k in VC_BEST if k not in seen]
    return doc


def _race_records(s, pools, strict):
    """The race records to write (THE GAME'S RACE RECORDS): ({section: new text}, {section: parsed section expected},
    {'added': {pool name: pairs}, 'ints': n, 'skipped': [pool names]}). pools: RACE_CONTENT rows; the VC pool also
    brings its best-finish ints. strict: the pools that must be there (the VC pick's), whose missing pool or ints list
    is layout_changed; anything else the save doesn't have is skipped."""
    changed, expect = {}, {}
    try:
        t = s.text(POOLS)
        new, added, missing = _race_content(t, pools, strict)
    except (money.SaveError, KeyError, TypeError, ValueError) as e:
        if strict:
            raise fl.FeatureError('layout_changed') from e
        return {}, {}, {'added': {}, 'ints': 0, 'skipped': [POOL_NAME[p[0]] for p in pools]}   # ContentPools unread
    if new != t:
        changed[POOLS], expect[POOLS] = new, _expect_pools(t, added)
    ints = 0
    if any(p[0] == VC_POOL_ID for p in pools) and VC_POOL_ID not in missing:
        try:
            t = s.text(SCRIPT_PERSISTENT)
            new = _vc_best(t)
        except (money.SaveError, KeyError, TypeError, ValueError) as e:
            if VC_POOL_ID in strict:
                raise fl.FeatureError('layout_changed') from e
            t = new = None                                  # no ints list in this save: the pairs are still written
        if new != t:
            changed[SCRIPT_PERSISTENT], expect[SCRIPT_PERSISTENT] = new, _expect_best(t)
            rows = (lambda d: d['$0x24d043f2'][fl.key(SCRIPT_PERSISTENT)]['$0x45a134ec']['$0x0924889d'])
            old = rows(json.loads(t))
            ints = sum(1 for i, r in enumerate(rows(expect[SCRIPT_PERSISTENT])) if i >= len(old) or r != old[i])
    return changed, expect, {'added': {POOL_NAME[p]: len(v) for p, v in added.items()}, 'ints': ints,
                             'skipped': [POOL_NAME[p] for p in missing]}


def _verify_records(out, expect, pools):
    """After writing: each section the records changed parses to exactly what was expected, and every known pair of
    the pools present is in the save. FeatureError('verify_failed') otherwise."""
    s = fl.Save(out)
    for sec, doc in expect.items():
        if json.loads(s.text(sec)) != doc:
            raise fl.FeatureError('verify_failed')
    t = s.text(POOLS)
    have = _pool_states(t)
    for pool, _, _, contents in pools:
        if pool in have:
            pairs = set(_pool_pairs(t, have[pool])[0])
            if any((c, u) not in pairs for c in contents for u in _places(pool)):
                raise fl.FeatureError('verify_failed')


def _vc_records(s):
    """The sections with VC best finishes to write (the VC pick). The pool must already exist."""
    return _race_records(s, (RACE_POOL[VC_POOL_ID],), {VC_POOL_ID})[0]


def _read_records(s, rows=RACE_CONTENT):
    """Per race pool (rows: RACE_CONTENT, or the drone routes' pool): whether the game has created it, its known
    ContentIds and how many of them read done (all of the pool's _places); None when ContentPools can't be read."""
    try:
        t = s.text(POOLS)
        have = _pool_states(t)
        out = []
        for pool, name, label, contents in rows:
            pairs = set(_pool_pairs(t, have[pool])[0]) if pool in have else set()
            out.append({'pool': name, 'label': label, 'present': pool in have, 'known': len(contents),
                        'won': sum(1 for c in contents if all((c, u) in pairs for u in _places(pool))),
                        'contents': len({c for c, _ in pairs})})
        return out
    except (money.SaveError, KeyError, TypeError, ValueError):
        return None


def _read_vc(s, st):
    """The VC race count and whether the known records can be completed."""
    won = sum(1 for r in VC_RACES if st.value('raceswon', r))
    total = len(VC_RACES)
    try:
        records = _vc_records(s)
    except money.SaveError:
        records = None
    group_ready = all((st.value(base, 'vcgroup') or 0) >= total for base in ('uniqueraceswon', 'uniqueracesplayed'))
    return {'label': "Hit 'n' Run VC", 'reward': 'Front & Rear Underglow', 'counter': won, 'of': total,
            'available': records is not None, 'done_line': records == {} and won == total and group_ready}


def _raise_to(ed, base, qual, owner, target, label):
    """Raise a counter to target, never lowering it; returns how much it moved."""
    cur = ed.get(base, qual, owner)
    if target > cur:
        ed.put(base, qual, owner, target, label)
        return target - cur
    return 0


def _apply_racechallenges(ed, level):
    if level == 'counter':
        new = max(0, LINE['racechallenges'][4] - ed.get('numgoldmedals', 'racechallenges'))
        return _counter(ed, 'racechallenges', new), new
    new = 0
    for c, lab in RACE_CHALLENGES:
        if ed.get('highestmedal', c) < GOLD:
            new += 1
            ed.put('highestmedal', c, ST, GOLD, 'Race challenge %s: gold medal' % (lab or _name(c)))
    if not new:
        return ed.get('numgoldmedals', 'racechallenges'), 0
    # the counter is the number of challenges at gold: raised to that recount, so rows an older version left at 3
    # (silver) while counting them gold are not counted twice
    _, lab, (b, q, o), _, _, _ = LINE['racechallenges']
    _raise_to(ed, b, q, o, len(RACE_CHALLENGES), lab.capitalize())
    cnt = ed.get(b, q, o)
    _percent(ed, 'racechallenges', cnt)
    return cnt, new


def _apply_shootingranges(ed, level, only=None):
    """only: the course ids to write (choice['courses']), or None for all 42. Every other course keeps its values; the
    medal and unlock counters are recounted from all the courses and never lowered."""
    if level == 'counter':
        new = max(0, LINE['shootingranges'][4] - ed.get('shootingrangegoldmedals'))
        return _counter(ed, 'shootingranges', new), new
    before = {(r, t): ed.get('highestmedal', t, r) for _, r, t in _courses()}
    after = dict(before)
    for venue, rng, tier in _courses():
        if only is not None and course_id(rng, tier) not in only:
            continue
        after[(rng, tier)] = max(before[(rng, tier)], GOLD)
        if before[(rng, tier)] < GOLD:
            ed.put('highestmedal', tier, rng, GOLD, '%s %s: gold medal' % (rng, tier))
        if not ed.get('unlocked', tier, rng):
            ed.put('unlocked', tier, rng, True, '%s %s: unlocked' % (rng, tier))
        if ed.get('timescompleted', tier, rng) < 1:
            ed.put('timescompleted', tier, rng, 1, '%s %s: times completed' % (rng, tier))
    # every medal counter is raised to its recount and never lowered: a game-written save holds the recount already
    # (so this adds what changed), and one an older version wrote with gold = 3 is not counted twice
    r0, r1 = _medal_counts(before), _medal_counts(after)
    gold_new = r1[('shootingrangegoldmedals', 0, ST)] - r0[('shootingrangegoldmedals', 0, ST)]
    for k in sorted(r1, key=str):
        if k == ('shootingrangegoldmedals', 0, ST):
            continue
        _raise_to(ed, k[0], k[1], k[2], r1[k], '%s %s' % (k[0], k[2] if not k[1] else '%s/%s' % (k[1], k[2])))
    # unlocks, recounted from the courses (unlocked, completed once) and never lowered: a range or venue with an unlocked
    # course is unlocked, challengesunlocked counts its unlocked courses and uniquechallengescompleted its completed ones,
    # a venue's shootingrangecoursesunlocked its unlocked ranges (as a genuine completion holds them all: 3 or 4 a range,
    # 18 and 24 a venue, 6 ranges each, 2 venues, 12 ranges and 42 courses in all)
    unl, done = {}, {}
    for venue, rng, tier in _courses():
        u, c = bool(ed.get('unlocked', tier, rng)), ed.get('timescompleted', tier, rng) >= 1
        for owner in (rng, venue):
            unl[owner] = unl.get(owner, 0) + u
            done[owner] = done.get(owner, 0) + c
    for owner in unl:
        if unl[owner] and not ed.get('unlocked', 0, owner):
            ed.put('unlocked', 0, owner, True, owner + ': unlocked')
        _raise_to(ed, 'challengesunlocked', 0, owner, unl[owner], '%s: challengesunlocked' % owner)
        _raise_to(ed, 'uniquechallengescompleted', 0, owner, done[owner], '%s: uniquechallengescompleted' % owner)
    ranges = {venue: sum(1 for v, r, _ in RANGES if v == venue and ed.get('unlocked', 0, '%s%srange' % (v, r))) for venue, _ in VENUES}
    for venue, n in ranges.items():
        _raise_to(ed, 'shootingrangecoursesunlocked', 0, venue, n, venue + ': ranges unlocked')
    for base, n in (('shootingrangelocationsunlocked', sum(1 for v, _ in VENUES if ed.get('unlocked', 0, v))),
                    ('shootingrangecoursesunlocked', sum(ranges.values())),
                    ('shootingrangechallengesunlocked', sum(unl[v] for v, _ in VENUES))):
        _raise_to(ed, base, 0, ST, n, 'Shooting ranges: ' + base)
    _, lab, (b, q, o), _, _, _ = LINE['shootingranges']
    _raise_to(ed, b, q, o, r1[(b, q, o)], lab.capitalize())
    cnt = ed.get(b, q, o)
    _percent(ed, 'shootingranges', cnt)
    return cnt, gold_new


def _apply_pool(ed, level):
    if level == 'counter':
        new = max(0, LINE['pool'][4] - ed.get('opponentsdefeated', 'pool'))
        return _counter(ed, 'pool', new), new
    new = 0
    for v in POOL_VENUES:
        if not ed.get(B_POOL_FLAG, v):
            new += 1
            ed.put(B_POOL_FLAG, v, ST, True, 'Pool opponent defeated: %s' % _name(v))
            ed.add('gameswon', v, ST, 1, 'Pool games won: %s' % _name(v))
    for table in POOL_TABLES:
        if ed.st.row('tablecompleted', table) is not None:
            ed.put('tablecompleted', table, ST, True, 'Pool table completed: %s' % table)
    ed.add('gameswon', 'pool', ST, new, 'Pool games won')
    ed.add('gamesstarted', 'pool', ST, new, 'Pool games started')
    return _counter(ed, 'pool', new), new


def _apply_minigolf(ed, level):
    if level == 'counter':
        new = max(0, LINE['minigolf'][4] - ed.get('golfcoursescompleted'))
        return _counter(ed, 'minigolf', new), new
    new = 0
    for o, lab in MINIGOLF:
        if not ed.get('coursecompleted', 0, o):
            new += 1
            ed.put('coursecompleted', 0, o, True, lab + ': course completed')
            ed.add('gamescompleted', HOLES18, o, 1, lab + ': 18-hole games completed')
    for o in GOLF_CHALLENGES:
        if ed.st.row('coursecompleted', 0, o) is not None:
            ed.put('coursecompleted', 0, o, True, o + ': course completed')
    ed.add('gamescompleted', HOLES18, ST, new, 'Mini golf: 18-hole games completed')
    ed.add('gamesstarted', HOLES18, ST, new, 'Mini golf: 18-hole games started')
    return _counter(ed, 'minigolf', new), new


def _apply_drones(ed, level):
    if level == 'counter':
        new = max(0, LINE['drones'][4] - ed.get('droneracesroutescompleted'))
        return _counter(ed, 'drones', new), new
    new_routes = 0
    for v in DRONE_VENUES:
        if not ed.get('found', 0, v):
            ed.put('found', 0, v, True, 'Top Fun Drones %s: unlocked' % v)
        for r in DRONE_ROUTES:
            cur = ed.get('completionstate', r, v)
            if not cur:
                new_routes += 1
            if cur | DRONE_DONE != cur:
                # 3, as a save with all 42 routes flown under par holds them (1.49.0 and 1.50.0 wrote 1, which the menu
                # and the map read as not done: hotcrispy's PS5, 5 Dec 2026). A route the game left at 1 (flown, VIC)
                # gets the bit too: 'full' marks every route done
                ed.put('completionstate', r, v, cur | DRONE_DONE, 'Drone time trial %s %s: completed' % (v, r))
            if ed.get('attempts', r, v) < 1:
                ed.put('attempts', r, v, 1, 'Drone time trial %s %s: attempts' % (v, r))
        # the venue's count of its completed routes (VIC: 1 for its one route), raised to the recount, never lowered
        _raise_to(ed, 'routescompleted', 0, v, sum(1 for r in DRONE_ROUTES if ed.get('completionstate', r, v)),
                  'Top Fun Drones %s: routes completed' % v)
    _raise_to(ed, 'droneracesfound', 0, ST, sum(1 for v in DRONE_VENUES if ed.get('found', 0, v)), 'Top Fun Drones unlocked')
    done = sum(1 for v in DRONE_VENUES for r in DRONE_ROUTES if ed.get('completionstate', r, v))
    return _recount(ed, 'drones', done), new_routes


def _apply_bret(ed, level):
    """Both counters raised to 15, never lowered, each whatever the other holds: the progress menu reads the Total
    (#251), the contact page the per-contact row. -> (the Total, the most either counter moved)."""
    total = LINE['bret'][4]
    contact = _raise_to(ed, B_DECKS, BRET, ST, total, "Bret's target decks completed (his contact page)")
    story = _raise_to(ed, B_DECKS, 0, ST, total, "Target decks completed (the progress menu)")
    cnt = ed.get(B_DECKS)
    _percent(ed, 'bret', cnt)
    return cnt, max(contact, story)


COURSE_IDS = {course_id(r, t) for _, r, t in _courses()}
WRITERS = {'videogames': _apply_videogames, 'races': _apply_races, 'racechallenges': _apply_racechallenges,
           'shootingranges': _apply_shootingranges, 'pool': _apply_pool, 'minigolf': _apply_minigolf, 'drones': _apply_drones,
           'bret': _apply_bret}


# ---------------------------------------------------------------------------------------------- extras
def _raise_unlocks(b, ids):
    """(new bytes, log): each of ids (unlock ids) the lists hold gets state | UNLOCKED where that bit is clear, as the
    game marks an activity it unlocks or a fee paid (THE UNLOCK LISTS). Only those state tokens change; checked as
    weaponunlocks.apply checks its edit (challenges._verify, then read back). Raises FeatureError('unlock_layout')."""
    import weaponunlocks
    s = fl.Save(b)
    found, lists = weaponunlocks._lists(s)
    todo = {u: found[u] for u in ids if u in found and not found[u][2] & UNLOCKED}
    if not todo:
        return b, []
    per = {}
    for u, (n, pos, old) in todo.items():
        per.setdefault(n, []).append((pos, old))
    expect = {}
    for n, edits in per.items():
        txt = s.secs[n]
        span, toks = lists[n]
        if span is None:
            raise fl.FeatureError('verify_failed')
        toks = list(toks)
        doc = json.loads(txt)
        data = doc[fl.CODE][fl.key(s.ents[n][0])][weaponunlocks.K_STATES]['$data']
        for pos, old in edits:
            if toks[pos] != b'%d' % old or data[pos] != old:
                raise fl.FeatureError('verify_failed')
            toks[pos], data[pos] = b'%d' % (old | UNLOCKED), old | UNLOCKED
        s.secs[n] = txt[:span[0]] + b','.join(toks) + txt[span[1]:]
        expect[n] = doc
    out = s.build()
    challenges._verify(b, out, expect)
    found2, _ = weaponunlocks._lists(fl.Save(out))
    if any(found2[u][2] != old | UNLOCKED for u, (_, _, old) in todo.items()):
        raise fl.FeatureError('verify_failed')
    return out, [{'what': 'unlocks', 'label': 'Activity menus unlocked', 'from': '', 'to': len(todo),
                  'ids': {fl.hexid(u): UNLOCK_NAME[u] for u in todo},
                  'states': {fl.hexid(u): [old, old | UNLOCKED] for u, (_, _, old) in todo.items()},
                  'unlisted': [UNLOCK_NAME[u] for u in ids if u not in found]}]


# ---------------------------------------------------------------------------------------------- mirrors
def mirror_trackers(t, moved):
    """Incomplete challenge trackers whose score points at a moved stat row and equals its old value get the new value.
    moved: {(base, qual, owner) hashes: (old, new)}. Returns (new text, log)."""
    edits, log = [], []
    for r in challenges._records(t):
        if r['done']:
            continue
        for a, z, key in challenges._scores(t, *r['param']):
            if key not in moved:
                continue
            old, new = moved[key]
            tok = t[a:z].lstrip(b'-')
            if isinstance(old, (bool, float)) or not tok.isdigit():
                continue                         # bool sub-conditions ('true', e.g. SPORTS 9f75f7b8 per county) and floats
            if t[a:z] != b'%d' % old:
                log.append({'what': 'tracker_kept', 'challenge': fl.hexid(r['id']), 'score': t[a:z].decode(), 'counter': old})
                continue
            edits.append((a, z, b'%d' % new))
            log.append({'what': 'tracker_score', 'challenge': fl.hexid(r['id']), 'set': fl.hexid(r['set']), 'from': old, 'to': new})
    for a, z, tok in sorted(edits, key=lambda x: -x[0]):
        t = t[:a] + tok + t[z:]
    return t, log


def finish(s, st, moved, log, keep=False):
    """Recompute the overall figure, mirror trackers, write both sections; -> (bytes, log). keep: other sections of s
    were changed (the race records), so it is built even when the stats and trackers stay as they were."""
    checklist.refresh_overall(st)
    t = s.text(challenges.SEC)
    t2, tlog = mirror_trackers(t, moved)
    if t2 != t:
        s.set_text(challenges.SEC, t2)
    txt, slog = st.apply()
    if not slog and t2 == t and not keep:
        return s.orig, log + tlog
    if slog:
        s.set_text(fl.STATS, txt)
    return s.build(), log + tlog + slog


# ---------------------------------------------------------------------------------------------- apply
# Child numbers written by the same apply that sets the parent flag. Four numbers, in this order.
# A call that does not want those stats sends [0, 0, 0, 0]. Omitted 'stats' leaves the children as they are.
RACE_CHILD = ('raceslost', 'racesplayed', 'racescompleted', 'cashwon')
RANGE_CHILD = ('bestscore', 'recentscore', 'accuracy', 'bullseyes')
CHALLENGE_CHILD = ('besttime', 'bestscore', 'timescompleted', 'timescancelled')
POOL_CHILD = ('gameswon', 'gameslost', 'gamesstarted', 'gameswithpartner')
GOLF_CHILD = ('gamescompleted', 'gameswon', 'gameswithinpar', 'holesinone')
DRONE_CHILD = ('besttime', 'attempts')


def _quad(raw):
    """Four numbers. A bool is not a number."""
    if not isinstance(raw, (list, tuple)) or len(raw) != 4 or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in raw):
        raise fl.FeatureError('bad_request')
    return list(raw)


def _stat_spec(raw, names):
    """None, {'*': [4 numbers]}, or {id: [4 numbers]} from a list, a field dict, or a per-id dict."""
    if raw is None:
        return None
    if isinstance(raw, (list, tuple)):
        return {'*': _quad(raw)}
    if not isinstance(raw, dict) or not raw:
        raise fl.FeatureError('bad_request')
    if any(k in names for k in raw):
        return {'*': [raw.get(n, 0) for n in names]}
    out = {}
    for k, v in raw.items():
        if not isinstance(k, str):
            raise fl.FeatureError('bad_request')
        out[k.lower().removeprefix('0x')] = _quad(v)
    return out


def _spec_for(spec, key):
    if not spec:
        return None
    if '*' in spec:
        return spec['*']
    return spec.get(str(key).lower().removeprefix('0x'))


def _put_child(ed, base, qual, owner, new, label):
    """Write one child on a row the save already has. A missing row is left missing."""
    if ed.st.row(base, qual, owner) is None:
        return False
    return ed.put(base, qual, owner, new, label)


def _write_child_stats(ed, stats):
    """The children of a race, a shooting course, or a race challenge. Returns how many rows changed."""
    if not isinstance(stats, dict):
        raise fl.FeatureError('bad_request')
    unknown = set(stats) - {'races', 'shootingranges', 'racechallenges', 'pool', 'minigolf', 'drones'}
    if unknown:
        raise fl.FeatureError('bad_request')
    n = 0
    races = _stat_spec(stats.get('races'), RACE_CHILD)
    if races:
        for r in RACES:
            quad = _spec_for(races, fl.hexid(r))
            if not quad:
                continue
            for base, val in zip(RACE_CHILD, quad):
                if _put_child(ed, base, r, ST, val, 'Race %s %s' % (fl.hexid(r), base)):
                    n += 1
        if '*' in races:
            lost, played, completed, cash = races['*']
            for g, lab, size, _ in RACE_GROUPS:
                for base, val in zip(RACE_CHILD, (lost * size, played * size, completed * size, cash * size)):
                    if _put_child(ed, base, g, ST, val, '%s: %s' % (lab, base)):
                        n += 1
    ranges = _stat_spec(stats.get('shootingranges'), RANGE_CHILD)
    if ranges:
        for _, rng, tier in _courses():
            quad = _spec_for(ranges, course_id(rng, tier))
            if not quad:
                continue
            for base, val in zip(RANGE_CHILD, quad):
                if _put_child(ed, base, tier, rng, val, '%s %s: %s' % (rng, tier, base)):
                    n += 1
    challenges = _stat_spec(stats.get('racechallenges'), CHALLENGE_CHILD)
    if challenges:
        for c, lab in RACE_CHALLENGES:
            quad = _spec_for(challenges, c if isinstance(c, str) else fl.hexid(c))
            if not quad:
                continue
            for base, val in zip(CHALLENGE_CHILD, quad):
                if _put_child(ed, base, c, ST, val, 'Race challenge %s: %s' % (lab or _name(c), base)):
                    n += 1
    pool = _stat_spec(stats.get('pool'), POOL_CHILD)
    if pool:
        targets = [('pool', pool['*'])] if '*' in pool else [
            (v, _spec_for(pool, v if isinstance(v, str) else fl.hexid(v))) for v in POOL_VENUES]
        for v, quad in targets:
            if not quad:
                continue
            for base, val in zip(POOL_CHILD, quad):
                if _put_child(ed, base, v, ST, val, 'Pool %s: %s' % (_name(v), base)):
                    n += 1
    golf = _stat_spec(stats.get('minigolf'), GOLF_CHILD)
    if golf:
        for o, lab in MINIGOLF:
            quad = _spec_for(golf, o)
            if not quad:
                continue
            for base, val in zip(GOLF_CHILD, quad):
                if _put_child(ed, base, HOLES18 if base == 'gamescompleted' else 0, o, val, '%s: %s' % (lab, base)):
                    n += 1
    drones = stats.get('drones')
    if drones is not None:
        spec = _stat_spec(drones, DRONE_CHILD + ('unused1', 'unused2'))
        for v in DRONE_VENUES:
            pair = _spec_for(spec, v)
            if not pair:
                continue
            best, attempts = pair[0], pair[1]
            if _put_child(ed, 'besttime', 0, v, best, 'Drone %s best time' % v):
                n += 1
            for r in DRONE_ROUTES:
                if _put_child(ed, 'besttime', r, v, best, 'Drone %s %s best time' % (v, r)):
                    n += 1
                if _put_child(ed, 'attempts', r, v, attempts, 'Drone %s %s attempts' % (v, r)):
                    n += 1
    return n


def apply(b, choice=None):
    """choice: {'lines': 'all' | [line keys], 'level': 'full' | 'counter' | {line: level}, 'unverified_ok': False,
    'courses': [course ids] (optional), 'extras': [extra keys] (optional),
    'stats': {line: [4 numbers] or {id: [4 numbers]}}} -> (new bytes, log).
    'stats' is written by this same apply, on rows the save already has. Races are
    [raceslost, racesplayed, racescompleted, cashwon]. Shooting courses are
    [bestscore, recentscore, accuracy, bullseyes]. Race challenges are
    [besttime, bestscore, timescompleted, timescancelled]. Pool is
    [gameswon, gameslost, gamesstarted, gameswithpartner]. Mini golf is
    [gamescompleted, gameswon, gameswithinpar, holesinone]. Drones use the first two of
    [besttime, attempts, 0, 0]: besttime is the personal best in milliseconds, and completionstate 3 is under par.
    No par time is invented. [0, 0, 0, 0] writes zeros.
    Omitting 'stats' leaves those children as they are. A ContentPools object the save does not already have is not
    created. 'full' on an inferred
    line, and bret at any level, need unverified_ok. 'courses' limits the shooting ranges' full write to those courses
    ('<range>/<tier>', as read() names them; GitHub issue #37): each gets gold, its unlock and one completion, every
    other course keeps its values, and the medal and unlock counters are recounted from all 42, never lowered. The
    separate 'vc' pick takes 'full' and requires unverified_ok and the game's VC pool. 'full' on a line also raises that
    line's entries in the unlock lists. 'extras' (EXTRAS in the docstring) is a list, today only 'unlocks' (all 32
    entries); an unknown extra is bad_request. With 'extras' and no 'lines', no line is written."""
    choice = choice or {}
    extras = choice.get('extras', [])
    if not isinstance(extras, list) or any(not isinstance(x, str) or x not in EXTRA for x in extras):
        raise fl.FeatureError('bad_request')
    extras = list(dict.fromkeys(extras))
    want = choice.get('lines', [] if extras else 'all')
    keys = [x[0] for x in LINES] if want == 'all' else want
    if isinstance(keys, (str, bytes)) or not hasattr(keys, '__iter__'):
        raise fl.FeatureError('bad_request')
    keys = list(dict.fromkeys(keys))
    if any(k not in LINE and k != 'vc' for k in keys):
        raise fl.FeatureError('unknown_line')
    lv = choice.get('level', 'full')
    levels = {k: (lv.get(k, 'full') if isinstance(lv, dict) else lv) for k in keys}
    if any(v not in LEVELS for v in levels.values()) or levels.get('vc', 'full') != 'full':
        raise fl.FeatureError('bad_request')
    vc = 'vc' in levels
    if vc:
        keys.remove('vc')    # apply VC first so its wins count toward a simultaneous races counter pick
    levels['bret'] = 'counter' if 'bret' in levels else None
    only = choice.get('courses')
    if only is not None:
        if not isinstance(only, list) or not all(isinstance(c, str) for c in only) or not set(only) <= COURSE_IDS \
                or 'shootingranges' not in keys or levels['shootingranges'] != 'full':
            raise fl.FeatureError('bad_request')
        only = set(only)
    unverified = bool(choice.get('unverified_ok'))
    blocked = [k for k in keys if (LINE[k][5] in FULL_NEEDS_OK and levels[k] == 'full') or LINE[k][5] == 'counter_only']
    if (blocked or vc) and not unverified:
        raise fl.FeatureError('unverified')
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    ed = Edit(st)
    log = []
    # the game's own race records (THE GAME'S RACE RECORDS): the VC pick's pool, every known pool with the races line
    pools = list(RACE_CONTENT) if levels.get('races') == 'full' else [RACE_POOL[VC_POOL_ID]] if vc else []
    if levels.get('drones') == 'full':
        pools.append(DRONE_RECORDS)                 # every route's own result, as a save with all 42 flown holds them
    # every course's own medals (SHOOTING RANGE RECORDS), when the whole line is written: which pool and ContentId is
    # which course isn't known, so a course-by-course pick writes the stats only
    ranges = levels.get('shootingranges') == 'full' and (only is None or only >= COURSE_IDS)
    if ranges:
        pools += list(RANGE_RECORDS)
    records, expect, rinfo = _race_records(s, pools, {VC_POOL_ID} if vc else set()) if pools else ({}, {}, None)
    if vc:
        new = _apply_vc(ed)
        if ed.moved:
            log.append({'what': 'line', 'line': 'vc', 'level': 'full', 'added': new, 'counter': len(VC_RACES),
                        'of': len(VC_RACES), 'confidence': 'experimental'})
    for sec, text in records.items():
        s.set_text(sec, text)
    if records:
        log.append(dict(rinfo, what='race_records', confidence='tested' if levels.get('races') == 'full' else 'experimental'))
        if POOL_NAME[DRONE_POOL_ID] in rinfo['added']:
            log[-1]['drones'] = 'tested by sauronshotdogs'   # the routes' records (1.51.0): PS5-tested, issue #117
        if any(POOL_NAME[p] in rinfo['added'] for p in RANGE_CONTENT):
            log[-1]['ranges'] = 'tested by NexusRisen'      # the courses' medals (1.51.0, pull request #128); the map's
                                                            # gold, the reward gun and the finishes tested by
                                                            # sauronshotdogs (#117)
    medals = 0
    if levels.get('racechallenges') == 'full' and SCRIPT_PERSISTENT not in records:   # the map's medal (RACE_MEDAL_INT)
        try:
            t = s.text(SCRIPT_PERSISTENT)
            new_t, medals = _medal_ints(t)
        except (money.SaveError, KeyError, TypeError, ValueError, fl.FeatureError):
            medals = 0                                      # no ints list in this save: the stats are still written
        if medals:
            s.set_text(SCRIPT_PERSISTENT, new_t)
            log.append({'what': 'race_medals', 'ints': medals, 'confidence': 'experimental'})
    elif levels.get('racechallenges') == 'full':
        new_t, medals = _medal_ints(records[SCRIPT_PERSISTENT])
        if medals:
            records[SCRIPT_PERSISTENT] = new_t
            s.set_text(SCRIPT_PERSISTENT, new_t)
            expect[SCRIPT_PERSISTENT] = json.loads(new_t)
            log.append({'what': 'race_medals', 'ints': medals, 'confidence': 'experimental'})
    for k in keys:
        value, new = _apply_shootingranges(ed, levels[k], only) if k == 'shootingranges' else WRITERS[k](ed, levels[k])
        if new:
            log.append({'what': 'line', 'line': k, 'level': levels[k], 'added': new, 'counter': value, 'of': LINE[k][4],
                        'confidence': LINE[k][5]})
    if choice.get('stats') is not None:
        written = _write_child_stats(ed, choice['stats'])
        if written:
            log.append({'what': 'child_stats', 'rows': written})
    out = b
    if log or ed.moved:
        out, log = finish(s, st, ed.moved, log, keep=bool(records) or bool(medals))
    if records:
        _verify_records(out, expect, pools)
    ids = [fl.h(n) for n, line in UNLOCKS if 'unlocks' in extras or (line in keys and levels.get(line) == 'full')]
    if ids:
        try:
            out, ulog = _raise_unlocks(out, ids)
        except fl.FeatureError as e:
            if str(e) != 'unlock_layout' or 'unlocks' in extras:
                raise
            ulog = []                   # a line's own write stands; read() reports the lists' problem
        log += ulog
    return (out, log) if log else (b, [])
