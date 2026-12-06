# Code Conquest bot: plan and status

Last updated: 2026-12-06

Prelims: Dec 4–10 2026 (1v1, Elo-paired). Finals: Jan 4 2027 (free-for-all, probably 4 players).

Status: ✅ done · 🔨 in progress · ⏳ next · 💤 later · ❌ dropped

---

## Current state

- **Bot** ([mybot/](mybot/)):
  - **Economy** ([economy.py](mybot/economy.py), [strategy.py](mybot/strategy.py)): ore fields ranked per rover; Miner → Carrier relay with Carriers sized on measured output; dynamic Carrier-to-Carrier forward relay (`carrier_chain`) and Standard-to-Carrier loot hand-off; DRILL/CARGO when they pay back; endgame retreat (`END_MARGIN = 6`, `END_PER_LOADED = 3`) + vault-ring clearing.
  - **Portals & exploration** ([world.py](mybot/core/world.py), [pathing.py](mybot/core/pathing.py), [orders.py](mybot/core/orders.py), [scout.py](mybot/scout.py)): idle Standards (`w.turn >= 80`) discover unknown portals on our half (`allow_unknown_portal=True`) with `portal_cooldown` (5t on blocked exit) and directional `portal_ban_until` (15t after 1 quick warp death, 120t/permanent after 2–3 recent warp deaths, keeping the return edge open).
  - **Combat & loot** ([combat.py](mybot/combat.py), [escort.py](mybot/escort.py), [ring.py](mybot/ring.py)): group hunting with focus fire; outnumbered non-engaging Standards step back (`should_flee`) and rally toward home avoiding dead-ends (`rally_field`); Carriers take finishing blows and idle `free_attacks`; immediate loot pickup on vacated kill cells and visible coin piles (`LOOT_GRAB_RADIUS = 4`); Standards stay in fights (`LOADED_FIGHT_RADIUS = 8`, `STANDARD_LOOT_FRAC = 0.80`) and idle Standards mine central ore from turn 95 (`center_ore_field`) while a `min(3, n // 6)` outer picket (`station_field`) screens our busiest Miner field from turn 120.
  - **Upgrades & spending** ([strategy.py](mybot/strategy.py)): `AGG_MATCH_WEAPONS` capped by Standard count (`1` until `6+`, `2` until `10+`) so level-2/3 enemy upgrades don't freeze spawns; early `WEAPON 1` at `n["STANDARD"] >= 4` from turn 105 (`EARLY_ARMOR1_TURN = 105`) after `ARMOR 1`.
  - **Movement**: planned together, cargo handoff, bucket brigade through jams, hand-in at the vault.
  - **Off by default**: Scout opener and `EXPLORE_SCOUT_ON_UNKNOWN` ([scout.py](mybot/scout.py), re-tested and slower: 51–9 vs 54–6), offence ([offense.py](mybot/offense.py)).
- **Strategy now: aggressive mode + Round-4 fixes** (see "Round 4 prelims"): **54–6 (90.0%)** on the Round-3 clone suite (`bots` `7–3`, `spiders_r3` `10–0`, `fuckall` `10–0`, `ganga` `10–0`, `sayash` `9–1`, `randombot_r3` `8–2`), **10–0 (100%)** vs `clone_bots2` (`+4,927` avg bank lead), **39–9 (81.3%)** on the new Round-4 clone suite, **221–13 (94.4%)** on Round-2 clones, **40–0** vs Python (`8,307 vs 69`) and C++ (`6,371 vs 59`), **29–27 (`+384` avg bank)** vs `bb4fcda` across all 28 prelim maps, **29–27 (`+180` avg bank)** vs `cadefcd` (`7–3` on R3 maps), and **5–3** vs `bb4fcda` on Round-4 seeds (`668135115–668135118`).
- **Earlier results (defensive version, no Scout):**

| Test | Record | Avg lead |
|---|---|---|
| vs Raider, all 20 public maps × 2 seats (40 games) | **29–11** | **+1,551** |
| vs Python, 20 unknown maps × 2 seats (40 games) | 40–0 | 11,083 |

- **Last full 200-game run** (morning of 2026-12-05, older version with the Scout):

| Opponent | Record | Avg lead | Mined | v1 (Dec 4 morning) |
|---|---|---|---|---|
| Raider (5 raiders from turn 40) | **26–14** | +673 | 12,768 | 21–19, +132 |
| Light raider (3 from turn 60) | **25–15** | +664 | 13,935 | 18–22, −201 |
| Heavy raider (8 from turn 30) | 24–16 | +932 | 11,156 | 32–8, +2,034 |
| Python starter | **40–0** | +11,375 | 18,560 | 40–0, +7,856 |
| C++ starter | **40–0** | +10,301 | 17,626 | 40–0, +7,536 |
| **All 200 games** | | **4,789** | | 3,472 |

- **Slowest turn:** 31 ms when a game runs alone (limit 250 ms). Up to 224 ms when 14 games share the CPU during benchmarks; per-section timing is logged for any turn over 100 ms.
- The starter bots are weak opponents. Real teams will fight and plan better, so these numbers overstate our strength.
- **Upload:** `dist/mybot.zip` rebuilt 2026-12-06 (18 files, 375 KB unzipped, 98 KB zipped) with all Round-4 replay fixes: upload it and press **Make active**.
  - Upload statuses on the site: queued → compiling → ready (or failed). The leaderboard is updated by hand after each round.

---

## Prelim games (Dec 4–5) and opponent clones

**Our prelim record: 13–10**, played by the old version still active on the site (Dec 4, 5:59 pm). Replays in [Aatakavala/](Aatakavala/).

- **Tournament maps** are not the public 20: all 32×32, 45% rock, 7 ore clusters, seeds 1–10, one config. [tools/prelim_maps.py](tools/prelim_maps.py) rebuilds them from the replays; our engine generates **identical** maps (9/9 verified; seed 9 added unverified). Play them with `python3 tools/bench.py --prelim`.
- **Opponents, from their replays:**

| Opponent | Our record | How they play |
|---|---|---|
| victor_best_boy | 0–3 (lost by 8–11k) | Relay economy: ~14 Miners + 20–23 Carriers, Carrier-to-Carrier chains (~20k ore passed), DRILL/CARGO 3 by ~165; a few Standards from ~130 hunt our Miners on our half |
| Spiders | 0–2 (**wiped out** at turn ~210) | Walking Miners until ~100, then ~16 Standards in 40 turns, WEAPON/ARMOR 3, attack wave on our half from ~143 |
| Mechanicode | 0–2 (lost by 150–400) | Miners only (up to 23), walking, no fighting; CARGO 1–3 first (by turn 110), then SENSOR, DRILL |
| AlgoRiots | 1–3 (mostly close) | ~26 Miners, 3 Carriers, a Scout, 6–12 Standards; DRILL/CARGO then WEAPON/ARMOR; late raids on our Miners (~237) |
| DevDynasty, Theta_Sigma | 4–0 | Early harassers: WEAPON first, Standards hit our Miners from ~92–105 |
| BlackOps, Mystery_Molecules, Zenith_Spartans, ExplorerX | 7–0 | Mixed, smaller economies |

- **Clones** ([tools/bots/clones/clone.py](tools/bots/clones/clone.py), folders `tools/bots/clone_<name>`): victor, spiders, mechanicode, algoriots, devdynasty. Built on our frozen Dec 5 bot ([tools/bots/base_dec5](tools/bots/base_dec5)) with each team's purchases, upgrade order (with turns), army size over time and attack timing from the replays. Checked against the replays on p04: unit mix and upgrades match; victor and mechanicode mine ~25–30% less than the real teams (so slightly easier).
- **Baseline, current bot (Dec 5, no Scout) vs the clones, all 10 prelim maps × both seats (100 games):**

| Clone | Record | Avg lead |
|---|---|---|
| spiders | **1–19** | −4,231 |
| victor | **6–14** | −2,976 |
| devdynasty | **5–15** | −1,622 |
| algoriots | 10–10 | −98 |
| mechanicode | 19–1 | +6,332 |
| **Total** | **41–59** | |

  These clones are much harder for us than the starter bots or our raider: real teams' armies (WEAPON/ARMOR, mass Standards) and economies beat us. Run with `bash tools/clone_suite.sh <label> <botdir>`.
- **Why we lost the fights:** we never bought WEAPON. Their Standards hit twice as hard (WEAPON 2–3 vs our 0), so we lost fights even with more Standards (vs victor: 13 vs 7 Standards at turn 200, still 21 losses for 12 kills; vs Spiders 50 losses for 8 kills).
- **All-in aggression wins this field:** the Spiders clone beat every other clone (victor 17–3, mechanicode 18–2, algoriots 18–2, devdynasty 17–3) and our defensive bot 19–1.
- **Aggressive mode (now on, `AGGRESSIVE = True`):** our relay economy, an army on a schedule (2 → 8 → 14 → 18 → 21 Standards from turns 80–175), WEAPON/ARMOR alternating to 3 from turn 115, attack anywhere from turn 140 (march on the enemy base area when nothing is in sight). Bodyguards and ring off (the army defends).

| vs clone (10 prelim maps × 2 seats) | Defensive (before) | Aggressive + bodyguards/ring | **Aggressive, plain (current)** |
|---|---|---|---|
| victor | 6–14 | 17–3 | **18–2** (+5,626) |
| spiders | 1–19 | 10–10 | **13–7** (+1,551) |
| devdynasty | 5–15 | 17–3 | **17–3** (+4,869) |
| algoriots | 10–10 | 18–2 | **19–1** (+6,394) |
| mechanicode | 19–1 | 20–0 | **20–0** (+6,384) |
| **Total** | **41–59** | 82–18 | **87–13** |

  Also on the prelim maps: vs Python 20–0, vs raider 15–5. `dist/mybot.zip` rebuilt with it.

**4-player (finals) plan** — switched on automatically when a game has more than 2 players (`FFA_MODE`); 1v1 stays aggressive. Tested with [tools/ffa.py](tools/ffa.py): our bot in every seat of 5 prelim maps (4-player layout, 32×32), two clone line-ups (spiders/victor/algoriots and devdynasty/mechanicode/spiders), 40 games each:

| 4-player plan | 1st places | Avg place | 4th places | Avg margin to best opponent |
|---|---|---|---|---|
| Defensive (bodyguards + ring) | 3 / 40 | 2.75 | 8 | −6,196 |
| Aggressive mode | 23 / 40 | 1.85 | 5 | −1,276 |
| **Hybrid (current): economy + bodyguards + ring, WEAPON/ARMOR matched to the strongest opponent once their Standards come near, strike on the LEADER (richest opponent) from turn 220** | **29 / 40** | **1.43** | **0** | **+1,250** |

  Caveat: the clones are mostly aggressive; the finals' map size and lobby are unknown.
- **Farming-lobby check** (your hypothesis: peaceful lobbies might reward pure farming). New farming bots: `clone_farmer` (relay economy, DRILL/CARGO 3, no Standards, never attacks) and `clone_turtle` (same + 4–6 defending Standards with WEAPON/ARMOR 2). Line-ups farmer/turtle/mechanicode and farmer/base_dec5/turtle, 40 games per plan:

| 4-player plan | vs farmers: 1st places (avg place) | vs aggressive clones | Combined firsts |
|---|---|---|---|
| Aggressive | 26 / 40 (1.40) | 23 / 40 | 49 / 80 |
| **Hybrid (current)** | 28 / 40 (1.30) | **29 / 40** | **57 / 80** |
| Farm + defend only (no late strike) | 29 / 40 (1.28) | n/a | n/a |

  Farming lobbies don't punish aggression much, and pure farming is only marginally ahead (within noise). **Hybrid kept**: best vs fighters, level vs farmers, never last in 80 games. 1v1 aggressive vs farmers on the prelim maps: farmer 20–0, turtle 19–1.

### Round 2 prelims (seeds 4811990xx)

**Our record 7–24**, played by the defensive version uploaded before aggressive mode. 13 new maps, all rebuilt identically (map list now 23 maps: `p01`–`p10` round 1, `r056`–`r075` round 2). Opponents got stronger:

| Opponent | Our record | Style now | Replica |
|---|---|---|---|
| victor_best_boy | 0–3 | Weapons first (WEAPON/ARMOR from ~90, 3 by ~200), attacks our half from ~117, raided our vault (up to 331) | `clone_victor_r2` (incl. end-of-game vault raid) |
| Code_X1 (new) | 0–3 | Balanced from turn 1 (Standard/Miner/Carrier in turn), ARMOR first, all levels 3 | `clone_codex1` |
| Zenith_Spartans | 1–3 | Carrier chains (70–96k ore passed), DRILL/CARGO 3, attacks from ~189 | `clone_zenith` |
| Random_Bot (new) | 0–2 | SENSOR at 21, WEAPON/ARMOR 2 by 77, attacks from ~108 | `clone_randombot` |
| aegis (new) | 1–3 | Scout first, slow economy, Standard-heavy late, fights at home | `clone_aegis` |
| DevDynasty | 1–3 | WEAPON first (3 by ~156), wiped us once | `clone_devdynasty_r2` |
| AlgoRiots | 2–5 | ~24 Miners, Scout, 7–12 Standards, fights at home | `clone_algoriots_r2` |
| Spiders | 2–1 | More defensive than round 1 | `clone_spiders_r2` |
| Mystery_Molecules | 0–1 | Slow economy, late army with WEAPON/ARMOR 3 | `clone_mystery` |

Replica fixes while checking them against the replays: save for an upgrade only when it's 15+ turns overdue and the clone has 6+ Miners; buy upgrades only once the economy for that stage exists; alternate army and economy purchases (the real teams interleave). Unit mixes at turn 100 now match closely; replicas mine somewhat less than the real teams.

**Final bot (aggressive 1v1) vs the round-2 replicas, 13 maps × 2 seats (`bash tools/clone_suite_r2.sh <label> <botdir>`):**

| Replica | Record | Avg lead |
|---|---|---|
| zenith | 26–0 | +5,841 |
| mystery | 25–1 | +6,568 |
| aegis | 23–3 | +5,568 |
| devdynasty_r2 | 21–5 | +4,460 |
| randombot | 20–6 | +2,856 |
| algoriots_r2 | 20–6 | +3,483 |
| victor_r2 | 19–7 | +2,486 |
| spiders_r2 | 19–7 | +3,287 |
| codex1 | 18–8 | +1,532 |
| **Total** | **191–43 (82%)** | |

No eliminations, crashes or timeouts. Closest matchups: Code_X1, victor, Spiders (all weapons-first armies).

**What we were lacking (43 losses vs 191 wins):** in lost games the opponent had WEAPON 1 at turn ~116 and we only at ~153 (WEAPON 2: 151 vs 173), so we lost fights with more Standards (15 vs 10 at turn 150; 23 kills vs 37 losses); our mining then collapsed (8.8k vs 13.4k in wins). Also: fixed-turn attacks regardless of strength, and 2.3–2.9 mine hits per game on these maps.

**Fixes tested (six toughest replicas, 156 games each):**

| Version | Record |
|---|---|
| Before | 117–39 |
| **A: match their WEAPON/ARMOR as soon as they buy (once we have 4 Miners), before more Standards — kept** | **135–21** |
| B: A + attack only when ready (levels matched, army ≥ seen; from 190 anyway) — off | 127–29 |
| C: B + SENSOR at turn 55 — off | 125–31 |

With A: vs all nine round-2 replicas **209–25 (89%)** (was 191–43); vs the round-1 clones on all 23 maps 210–20 (91%). `dist/mybot.zip` rebuilt.

**Movement check and idle jobs.** Jams measured over 234 games: loaded rovers stuck 10+ turns 0.31 per game (6 rover-turns of ~9,000), none near the vault; but empty workers idle 113 rover-turns per game, Standards waiting 28–38 turns at rally points, and two full Standards trapped 46 turns in a dead end behind enemy Miners they never attacked (loaded Standards didn't fight). Added:
- **Idle jobs** (`USE_IDLE_JOBS`): a rover that did nothing for 3 turns without a reason (next to an enemy, engaging, Carrier beside a loaded Miner, Miner waiting for its Carrier, guarding) gets a job: Standards take loot home or search the enemy's likely mining spots; Miners go to the nearest ore; Carriers take cargo home or go to the most loaded Miner. Waiting at a rally point only counts briefly.
- **Loaded Standards fight** enemies within 4 tiles.

| vs nine round-2 replicas (234 games) | Before | With idle jobs |
|---|---|---|
| Record | 209–25 | **214–20** |
| Empty workers idle 10+ turns | 113 rover-turns/game | 21 |
| Loaded rovers stuck 10+ turns | 6 rover-turns/game | 4 |

### Round 3 prelims (seeds 6383056xx)

**Our record 8–24.** Correction: 30 of the 32 games were played by the **weapon-matching version** (our WEAPON level follows theirs within a few turns), i.e. essentially the current bot (the submitted zip is the 16:31 build with idle jobs). Replays in `Aatakavala/round3/` (two files, aegis and Theta_Sigma on seed 638305688, hold the identical game). 5 new maps rebuilt identically (28 in total).

- **Our economy was thin:** 7.4k mined per game vs their 10.7k; 4–7 Miners all game vs their 10–18.
- **Opponents adapted to aggression:** Random_Bot, sayash, FuckallMoney and Spiders now fight mostly on their own half, so our march trades evenly (35 kills, 30 losses per game).
- **"bots"** (new, 4–0 vs us, wiped us twice): Standard at turn 1, small economy, 28 Standards with WEAPON/ARMOR 3 by ~160, attacks our half from ~111.
- **Ganga_Canal_Trading** (new) never attacked (37 Carriers) and still won 5,408–4,810.

Replicas: `bots`, `randombot_r3`, `sayash`, `fuckall`, `spiders_r3`, `ganga` (turn-100 unit mixes match the real teams). Run with `bash tools/clone_suite_r3.sh <label> <botdir>`.

| vs round-3 replicas (5 maps × 2 seats) | Current bot | Bigger economy (8 Miners, army to 18) | No march (defend only) |
|---|---|---|---|
| bots | 3–7 | 2–8 | 3–7 |
| randombot_r3 | 9–1 | 9–1 | 6–4 |
| sayash | 8–2 | 8–2 | 8–2 |
| fuckall | 10–0 | 8–2 | 8–2 |
| spiders_r3 | 6–4 | 4–6 | 5–5 |
| ganga | 10–0 | 9–1 | 8–2 |
| **Total** | **46–14** | 40–20 | 38–22 |

- **Why our score didn't rise in round 3 — the replicas are too weak.** The current bot beats the round-3 replicas 46–14 but lost 8–24 to the real teams:

| Per game | Real round 3 | Replicas (after giving them real attack turns and a march) |
|---|---|---|
| Their first Standard on our half | turn **127** | turn 178 (first version: 234) |
| Our Miners/Carriers killed | **5.8** | 1.6 |
| Ore mined, us vs them | **7.4k vs 10.7k** | 10.4k vs 8.1k |
| Our Standards vs theirs at turn 100 | **2 vs 4.3** | 2 vs 3.7 |
| Our Miners at turn 150 | 5.2 | 6.3 |

  Real teams raid our workers early (every round-3 team came onto our half; median turns 82–150, some as early as 39–68), mine ~25% more than their replicas, and fight better. We have only 2 Standards at turn 100 because weapon matching saves money for upgrades before buying Standards.
  **Consequence:** decisions tested only against replicas may be biased towards aggression (e.g. bodyguards/ring off, "defend only" worse), because the replicas barely raided our economy. Neither "more economy, smaller army" nor "defend only" helped against the replicas — but those tests have the same bias.
- **Remaining weakness: "bots"-style early heavy armies.** vs the bots replica it's an even war (44 kills vs 45 losses per game, WEAPON 1 at 128 vs their 126), decided by economy: they mine 10.3k vs our 8.7k, we win 3 of 10.

### After round 3: tests and replica fixes (2026-12-05 evening)

| Tested | vs round-2 replicas | vs round-3 replicas | Kept? |
|---|---|---|---|
| Current (weapon matching + idle jobs) | 214–20 | 45–15 | ✅ (this is the submitted 16:31 zip) |
| + cargo rescue (a doomed loaded rover hands its cargo to a neighbour a turn early, since attacks resolve before transfers) | 201–33 | 44–16 | ❌ saves only 30–75 ore/game; Standards skipping their attack lose more fights (`USE_CARGO_RESCUE = False`) |
| + bodyguards back on in 1v1 | n/a | 32–28 | ❌ our workers got killed more (3.5 vs 2.2/game): guards split the army |
| Shield army only (compact army parked between the enemy and our main field, never attacks) | not split | not split | ❌ 64–152 overall (216 games) |
| Shield army + raids when quiet for 25 turns (shield from turn 100) | 6 toughest: 108–48 | 42–18 | ❌ 150–66 overall vs current 175–41 on the same 216 games; mined 10.0k vs 10.1k, our workers killed 2.6 vs 2.2/game |

| Cap mode, holding the front (bots-style: army up to 28 within the 40-rover cap, workers capped at 14, attack only at 1.5x their seen army, idle Standards hold and mine in front of our busiest field) | 6 toughest: 117–39 | 45–15 | ❌ 162–54 overall vs 175–41 |
| Cap mode, no front (idle Standards still raid) | 124–32 | 37–23 | ❌ 161–55 |
| Cap mode + 2 front Carriers (take the army's ore home) | 109–47 | 38–22 | ❌ 147–69: the two Carriers are missed by the Miners' relay (mined 9.2k vs 9.6k) |
| Cap mode + cargo rescue | 117–39 | 40–20 | ❌ 157–59 |

| Mining army (Standards from turn 30: 8 by 90, 14 by 115; they mine on our half near our Miners when there's nothing to fight, hand ore to adjacent Carriers, no lone raids) | 104–52 | 33–27 | ❌ 137–79; mined ~2k less per game: early Standards replace Miners and Carriers, and their own mining (half a Miner's rate, no Carriers) doesn't make it up. vs bots2: 2–8 (current 4–6) |
| Shorter Carrier wait (a full Miner waits 2 turns instead of 6, then walks home) | 132–24 | 39–21 | ➖ 171–45 vs 175–41: about even (round 2 slightly better, round 3 worse, bots 1–9); left off. vs bots2: 4–6 (same as current) |

**bots2 replica** (`tools/bots/clone_bots2`): bots with only half its Standards raiding (the rest stay home, as the real bots did). Current bot vs it: 4–6 (vs 5–5 against the old bots replica); still easier than the real bots (its Standards mine ~1.4k per game vs 2–6k for the real ones).

**Cap mode (`CAP_MODE = False`, `FRONT_CARRIERS = 0`):** copying bots' "fill the rover cap, then bank" didn't help: the current bot already has 32–34 rovers by turn 200 and banks from there; cap mode only adds ~3 Standards, paid for with fewer workers, so it mines 500–700 less per game. In the real games bots mined 12–15k to our 2–7k; against the replicas we mine ~10k ourselves, so what really separates us from bots in real games (our economy collapsing under their pressure) is something the replicas don't reproduce.

**Shield army (`SHIELD_MODE = False`):** a tight army guarding our main field did not protect the workers better (2.6 killed/game vs 2.2) and did not raise mining; it gave up the kills and bounties that the attacking army earns. A first version kept the starting Standards off mining from turn 1 (64–152 / 70–145); starting at turn 100 fixed that but it is still behind.

**Replica fixes:** in the attack phase every replica Standard raids (loaded or not, previously most stayed out) and goes for our workers (last seen, else ore around our vault); replicas engage at half our strength (our group code made them wait at rally points). They now cross into our half from their real turns (e.g. FuckallMoney's by ~105).

**Still unsolved: the replicas are much weaker than the real teams** (we beat them 45–15; the real teams beat us 8–24). In the real games most of our worker losses come **after turn 150** (0.7 before, 5.8 in total), while our army is away attacking, and the real teams mine ~45% more than we do. Copying purchase/upgrade/attack schedules doesn't capture their fight and economy quality. Real-replay analysis (like the turn-178 duel against bots: a loaded Standard stayed out of a 1-on-1, fixed in the 16:31 build) has been the more reliable way to find real flaws.

### Real games vs bots, turn by turn (2026-12-05 night)

Four real round-3 games (we lost all four: 472–7046, 0–1548 wiped out, 0–6421 wiped out, 107–7722).

| Per game | Us | bots |
|---|---|---|
| Workers (Miners + Carriers) lost | 17, 11, 15, 19 | 2, 0, 1, 0 |
| Ore mined by Miners | 6.1k, 1.6k, 4.6k, 6.0k | 8.4k, 3.4k, 6.8k, 9.0k |
| Ore mined by Standards | 0.7k, 0.4k, 0.6k, 0.7k | 4.9k, 2.2k, 5.9k, 6.1k |
| Standards at turn 100 / 125 | 2 / 3–9 | 5–11 / 9–15 |
| Miner turns spent full, waiting for a Carrier | 7–19% | 4–5% |
| Standard turns (100–250) on the other side's half | 0% | 22–41% |

- **Until turn 150 our Miners out-mine theirs** (e.g. 4.4k vs 3.4k). The economy breaks after that: our workers die (most deaths turn 130–270) and Miner output falls to a few hundred per 50 turns, while theirs stays at 1.3–2k.
- **bots uses Standards as mining fighters.** A Standard mines half as fast as a Miner (10 vs 20 per turn) but costs 100 vs 115 and fights at full strength. bots has 5–11 of them by turn 100, mining ~1k per 50 turns, so it has a full army by turn 125 at little cost to its economy. Our Standards mine almost nothing (0% of their turns after 100).
- **We never got to attack.** Our "attack from 140" army spent all its turns on our own half: bots came over with about twice our Standards from turn ~125, and our army died there in pieces (34, 5, 15, 27 Standards lost). At our workers' deaths there were 3–14 bots Standards within 4 tiles and 0–3 of ours within 5.
- **Their workers were never touched** (0–2 lost per game), so their economy just kept going.

### Round 4 prelims (seeds 668135115–668135118) and fixes (2026-12-06)

**Our record 11–21 (32 games)**, played by `bb4fcda` on unseen seeds `668135115–668135118` (`Aatakavala/round4/`). Four concrete issues stood out from the replays:

1. **Outnumbered Standards trapped in dead-ends (`Aatakavala_vs_Random_Bot_seed668135115`, turn 105–114):** `Combat.should_flee` returned `False` unconditionally for `FIGHTER`, while `rally_field` used coarse `manhattan(i, home_i) // 4` scoring—sending Standard `#1` (`hp=80`) into a rock dead-end at `(14, 10)` where two enemy Standards (`#13`, `#21`) trapped and killed it `1v2`.
2. **Spawn starvation from weapon matching:** Across all 32 Round 4 games, `Aatakavala` had only `1–3` Standards at turn 100 (`bots` had `7–15`, `Spiders` `5–6`, `TechonAI` `5–8`, `Random_Bot` `4`). `AGG_MATCH_WEAPONS` tried to save 300+ ore for level-2 enemy upgrades when we only had 2 Standards (freezing spawns until turn 111 vs `Random_Bot`).
3. **Late central ore contesting & lagging early `WEAPON 1`:** Mid-map ore remained unmined until after enemy raids (~turn 120), while `WEAPON 1` waited behind 14 Standards until turn ~122–130.
4. **Raider penetration from turn 140+:** `187/199` worker combat deaths in Round 4 (`6.2/game`, `111/199` within 3 tiles of a friendly Standard) happened from turn 140 onward (`avg vault dist 15.3`), once `march_field()` pulled all idle Standards forward toward the enemy vault and left outer Miner fields unscreened.

**Changes implemented (ablated individually against `bb4fcda`):**

- **Outnumbered Standard retreat & safe rally ([mybot/combat.py](mybot/combat.py)):** `Combat.should_flee` lets non-attacking, non-engaging `FIGHTER` rovers step back when enemies within `FLEE_RADIUS` out-power friendly `FIGHTER`s within `TRUST_RADIUS`; `Combat.rally_field` weights exact home distance `w.manhattan(i, w.home_i)` with a `+4` penalty on `<= 2`-exit dead-ends.
- **Level-gated `AGG_MATCH_WEAPONS` & early `WEAPON 1` ([mybot/strategy.py](mybot/strategy.py)):** `spend_aggressive` caps weapon/armor matching to level `1` until `6+` Standards (`2` until `10+`), and buys `WEAPON 1` (`150` ore) once `n["STANDARD"] >= 4` and `w.turn >= EARLY_ARMOR1_TURN` (`105`).
- **Central ore mining by idle Standards ([mybot/strategy.py](mybot/strategy.py)):** `Strategy.center_ore_field` sends idle, non-attacking Standards (`w.turn >= 95`, `not self.ffa`) to contested/central fields outside enemy turret range instead of leaving fragile Miners on mid-map early.
- **Outer defensive picket ([mybot/strategy.py](mybot/strategy.py)):** From `w.turn >= 120` with `>= 10` Standards (`not self.ffa`), up to `min(3, len(our_f) // 6)` non-engaging empty Standards closest to `self.station()` hold `self.station_field()` ahead of our busiest Miner field (still joining nearby `plan_hunt` fights) while the remaining army marches.

**Ablations tested and rejected:**

| Experiment | Result | Outcome |
|---|---|---|
| Bundled `r4_v1` (`CONTESTED_EARLY_FACTOR = 0.80`, early `ARMY_PLAN` `(80,5),(95,10)`, `counter_raiders`, worker-march) | 3–5 vs `bb4fcda` on R4 seeds; 24–32 (43%) on 28 prelim maps (`mine hits` `5.0/g`); 5–5 vs `clone_bots2` | ❌ Miners walked into unguarded mid-map mines and worker/Carrier buildup stalled |
| Scaling `ARMY_PLAN` via `enemy_army_seen()` (t85 / t120) or `(128,19),(155,23)` | `spiders_r3` `8–2 → 7–3`; 27–29 vs `abl2` on 28 prelim maps | ❌ `enemy_army_seen` counts dead enemy Standards within `40`t and over-spends |
| `counter_raiders` (2–3 Standards sent to enemy fields at t115+), `march_field` seen-worker priority, 16-worker cap at t120 | `spiders_r3` `8–2 → 7–3` (`counter_raiders`); 4–4 neutral (`march_field`); 3–5 vs `abl2` on R4 seeds (worker cap) | ❌ Weakened home/center defense or cut late income |
| Standards stay in center ore until full cargo (`cap`), tighter worker `should_flee` guard (`1.5x`), `ARMOR 2` at turn 135 | 23–33 (41%) vs `abl2` (full-cargo); 28–28 / `51–9` (`should_flee` 1.5x); 28–28 / `spiders_r3` `7–3` (`ARMOR 2` t135) | ❌ Delayed banking, paused mining next to guards, or thinned Standard count vs `spiders_r3` |
| `EXPLORE_SCOUT_ON_UNKNOWN = True` (one 70-ore Scout after 6 Miners) | 51–9 vs 54–6 (`clone_suite_r3`); 27–29 (48%) vs `Exp 2C` on 28 prelim maps; 4–4 (`-451` avg bank) on R4 seeds | ❌ `70`-ore Scout still slows the t50–80 ramp (`mine hits` `2.7 → 2.4`); kept `False` |

**Round 4 replicas (`tools/bots/clones/clone.py`, `tools/clone_suite_r4.sh`):** added six profiles modeled from `Aatakavala/round4/` replays (`bots_r4`, `techonai_r4`, `spiders_r4`, `fuckall_r4`, `thetasigma_r4`, `rookies_r4`) run across seeds `668135115–668135118` × both seats (48 games):

| Round 4 replica | `bb4fcda` | **Current bot** |
|---|---|---|
| `bots_r4` (5–6 Miners, 13–15 Standards by t100, WEAPON/ARMOR 3 by ~147) | 6–2 (+4,272) | **7–1 (+5,627)** |
| `techonai_r4` (relay, 6–8 Standards by t100, early CARGO/DRILL 2 & WEAPON/ARMOR 2) | 7–1 (+2,441) | **8–0 (+3,687)** |
| `spiders_r4` (walking Miners, 18–20 Standards by t140, WEAPON/ARMOR 3) | 5–3 (+784) | 3–5 (+624) |
| `fuckall_r4` (12 Miners + 4 Carriers, SENSOR/ARMOR 1 early) | 8–0 (+3,076) | **8–0 (+2,529)** |
| `thetasigma_r4` (full relay, Scout, 14 Standards by t140) | 6–2 (+4,654) | **7–1 (+4,712)** |
| `rookies_r4` (relay, Scout, early ARMOR/WEAPON 1–3) | 7–1 (+2,253) | **6–2 (+3,026)** |
| **Total (48 games)** | 39–9 | **39–9** |

## Decisions and strategy (and why)

Each entry: the decision, the reason, and the evidence behind it. Newest decisions are at the bottom of each group.

### Overall game plan
| Decision | Why | Evidence |
|---|---|---|
| **Economy first; aggression later and only when conditions are right** | The bank is both score and money, and every turn rovers spend away from mining is lost income | Rules analysis |
| **No early rush** with the starting rovers | Vaults are 32–48 steps apart (avg 39), so a rush arrives around turns 35–50 against a turret, with defenders already home and no economy behind it | Walking distances computed for all 20 maps |
| **Starting bot = mine close to home + convoy to contested fields** (your ideas 1 and 3 in [implementations.md](implementations.md)) | A Miner handing ore to Carriers makes about 16 ore per turn; a Standard walking its ore home makes about 1.3 | Cargo/mining-rate maths |
| **Siege later as a phase that switches on** (your idea 4): camp on the enemy vault **and raid**, not just camp | Blocking spawns doesn't lower their bank (they deposit from adjacent tiles and stop spending); raiding takes up to 25 per turn, a 50-point swing | Engine rules ([game.hpp](Engine/engine/game.hpp)) |
| Siege details: rotate campers without a gap, never let one die on the vault, pass loot along a chain of rovers to a Carrier at distance 3, ARMOR first | Turret fires before spawns, so a death on the vault lets them spawn that turn; transfers resolve in giver-id order, so chains work in one turn | Engine source |
| **End-of-game raid** is the clearest win for raiding | Ore taken from their bank in the last turns counts even if the raider never gets home | Ranking rules |
| **Luring enemies onto mines: dropped** (your idea 2) | Unreliable (we don't control their moves), only 60 damage, no bounty; the passive form is free | n/a |
| **4-player finals:** handle `players = 4`; be careful with raids | Attacking one opponent lets the other two grow | Rules |

### Map knowledge
| Decision | Why | Evidence |
|---|---|---|
| **Precompute all 20 tournament maps** with the engine's own generator and recognise the map at game start | The maps are public and deterministic | All 20 match `maps.json` exactly; 120/120 seats identified by turn 1 |
| **Use terrain, oil, portals and starting ore** from the stored maps | Arguably public information; pathing plans around oil and through portals from turn 1 | n/a |
| **Hidden mine positions from the stored maps: off** | Hidden by design; the conduct rules allow disqualification for exploits. Ask the organisers first | n/a |
| **Don't precompute whole-game move plans**, only the opening (later) | The opponent, fog of war and simultaneous moves make a fixed plan wrong by mid-game; a full path table per map would exceed the 2 MB limit; live BFS takes a few ms | Size and timing checks |
| **New maps exist that aren't in the public 20 (2026-12-05): the bot must not depend on map knowledge** | The stored maps then don't match; recognition already drops them on any contradiction | 10 unknown maps (seeds 1001–1010): vs Python 20–0 (bank 11,256 vs 2,490), vs raider 10–10 (−308); no crashes or warnings. Map knowledge is worth ~1,470 lead vs Python (public maps with it off: 10,210 → 8,738) and nothing vs the raider |
| **Scout as the very first purchase** (your call: everyone after it walks on cleared ground) ([mybot/scout.py](mybot/scout.py)): clears mines on the routes to the best fields, explores unseen tiles of our half, learns portals, then stands lookout on the enemy's route in. Never fights; replaced once if it dies before turn 150 | Our first Miner was hit by a hidden mine before SENSOR was affordable; on unknown maps the bot only learns where ore is by seeing it | Mine hits 1.6 → 0.2 per game. Unknown maps vs Python lead 8,766 → 8,113; public maps vs Python 10,210 → ~8,200; vs raider −2,970 → −2,635. Buying it after the first Miner instead: 9,132 / 8,007 / −2,913 and 0.8 mine hits |
| **Mines: SENSOR level 1 instead of a Scout**, and mirror every mine we find | SENSOR protects every rover everywhere for 150; a Scout only covers where it walks and costs about 400–600 of lead | Benchmark: mine hits 9 → 2 per game with the same lead (see "Finding mines") |

### Engineering
| Decision | Why |
|---|---|
| **Python bot**, structured as `core/` (shared) + `strategy.py` + `combat.py` | Fastest to iterate; the 250 ms turn limit is no problem (slowest turn is 28 ms) |
| **Shared core first, then the offline tools and the strategy on top** | The opening optimiser needs the same movement/mining code as the bot, so nothing is written twice |
| **Every command is checked against the engine's rules before sending** | An engine warning means a wasted action; warnings went from 84 to about 19 per 80 games |
| **Every change is benchmarked** on all 20 maps × both seats against both starters, and kept only if the results support it | Avoids guessing; e.g. the Scout idea was measured and rejected |
| **Engine and tests run in WSL** | Windows Application Control blocks newly compiled `.exe` files; the engine needs Linux anyway |
| **Submit early, keep improving** | The active submission can be switched at any time; prelims run Dec 4–10 |

### Movement and teamwork
| Decision | Why | Evidence |
|---|---|---|
| **Plan all moves together** (repeated passes, loaded rovers first, idle teammates nudged aside, sidesteps when blocked) | Planning one rover at a time gridlocked about 25 rovers in a corridor | m01 deposits 6,425 → 13,008 |
| **Tiles our rovers stand on cost extra in pathing** | Rovers route around a pack instead of queuing behind it | Fixed the portal-pocket jam |
| **Detect bounced moves and avoid that tile next turn** | The engine bounces silently; we were stuck in an endless bounce with an enemy for 9+ turns | m04 portal-exit cases |
| **Cargo handoff in head-on deadlocks** | The engine never lets two rovers swap places; handing over the cargo swaps their roles instead | m02: 1,554 mined / lost → 7,944 mined / won 2,321–116 |
| **Next: real teamwork** (roles, assigned fields, Miner–Carrier relay, escorts tied to Miners, group hunting) | Today rovers coordinate only within a turn; everyone takes the nearest ore and Standards arrive one at a time | Teamwork assessment below |
| **Always send exact transfer amounts** | Without one the engine gives "all that fits" in giver-id order, so one giver could fill a Carrier and starve another we'd planned | "target is full" warnings 29 → 0 |

### Economy
| Decision | Why | Evidence |
|---|---|---|
| **Relay first, convoy as a separate next step** | Measure each change on its own; the convoy needs field groups to exist first. Watched losses specifically in case stationary Miners get picked off | Rovers lost per game 2.2 → 2.3 (no real change) |
| **Fields built around ore peaks**, not connected ore regions | Low-ore tiles connect across the whole map, which produced one giant field; the generator places ore as round clusters around centres | m06: one 40,884-ore "field" → separate clusters |
| **Rank fields by ore per turn per rover**, not total ore | Rovers are capped at 40; ranking by total sent 7 Miners to a big field 15 steps away, tying down 27–30 Carriers while near fields stayed empty | Per-rover maths: relay at 3 steps 8.5, at 15 steps 4.0 |
| **Relay from about 3 steps out**, not 7 | A Miner handing over (1 turn) plus Carriers beats a Miner walking home from ~3 steps | Same maths |
| **Spawn to keep the Miner/Carrier mix right from the start**; send Miners to a far field only if it has the Carriers | Carriers spawned late meant 29 Miners and 9 of 58 Carriers once the 40-rover cap was hit | m06 debug |
| **Miners wait for a Carrier only if one is within 8 tiles**, at most 6 turns | Waiting for Carriers that never came left up to 24 of 40 rovers idle | m06 debug |
| **Size Carriers on the ore Miners really dig** (measured every turn, running average), not on the drill rate; only Miners able to dig are measured | Miners mine only 20–37% of their turns (stepping to the next tile, handing over, fleeing), so drill-rate planning bought ~3× too many Carriers (m14: 4 Miners, 13 Carriers). Measuring Miners sitting full created a loop (fewer Carriers → more waiting → even fewer) | vs Python on unknown maps lead 8,113 → **10,315**, public 8,223 → 8,788; m14 seat 1 1,664 → 5,804 |
| **Miner and Carrier work in parallel** (your idea): a Miner digs until the next dig would overflow, then hands over the whole load (not at half full); each Carrier is matched to one Miner (soonest to fill first) and stays beside it, following it tile to tile | A hand-over is the Miner's only action that turn, so handing over at half full stopped it twice as often; Carriers used to arrive after the Miner was already full | Miners digging 23% → 29% of turns (m04). Lead vs raider −2,609 → **−1,269**, vs Python (public) 8,788 → 9,122, unknown maps unchanged (10,300) |
| **Release surplus Miners and Carriers** when fields shrink | Fields drift as they're mined; groups ended up with 9 Miners for 4 slots | m06 debug |
| **Economy floor:** fewer than 2 Miners (4 from turn 75) → buy a Miner before anything else, saving up if needed | m02 seat 1 had zero Miners from turn 125 (Carriers can't mine) and earned nothing for 175 turns | m02 death spiral |
| **Defence capped by the economy:** Standards ≤ max(3, Miners) | m02: 15 Standards vs 7 Miners bought; Miners never above 2 | m02 spending timeline |
| **Contested = the enemy's real path (portals, oil) is about as short as ours**, not straight-line distance | The m02 centre field sits on the raid path but counted as "ours" | m02 |
| **Fields lose rank for each recent death there** (×0.7 per death, 50 turns) | Stop feeding Miners into the raid path; on m02 Miners moved to the top-right corner via the portal | m02 debug: fields re-ranked after 2 deaths |
| **Buy DRILL when it pays back within 30 turns; CARGO once we run 6 / 12 / 20 Carriers** | DRILL gives Miners +10/turn per level (20 → 30, +50%); CARGO gives Carriers +90 (a third fewer needed). We bought neither before | m10: mined 8,000–9,600 → 11,400–12,500 |
| **Carriers also serve the guards' ore** | Guards mine too; their ore needs hauling | Design |
| **Outer ring** (your design): from turn 50 with 6+ Miners, 2 Standards per post on the enemy's path to our fields (up to 3 posts), attacking and looting within 6 tiles; defence cap 1.5× Miners. Kept, but it isn't doing much yet | Stop raiders before they reach Miners. First version started on raids alone and starved m10 of Miners (2–4 all game), so it now waits for the economy | 200 games each: avg lead 3,748 → 3,754 (neutral); +7 wins vs raiders; Miner deaths unchanged, probably because it rarely switches on when we're raided |
| **Bodyguards from the start for every Miner** (not only after a threat), and a guard never waits at a rally point away from its Miner | Threat-only pairing came too late (raiders arrived before the guards), and the rally order pulled guards away | Your m02 screenshot, t54–62 |
| **Guards also fight enemies next to themselves; nobody walks away from a fighting teammate within 3 tiles; pairs are redone when the Miner moves far; a guard whose Miner dies hunts for 10 turns** | A guard walked through a portal to its far-away Miner while its teammate lost a duel 2 tiles away | Your m02 screenshot, t151–153 |
| **Ring grows with the economy (1 post per 3 Miners) and picks its Standards first** | At "6+ Miners" it never switched on in raided games (m02 peaked at 4); then its post stayed empty because bodyguards took every Standard | m02 heavy: ring staffed from turn 100 at the portal entrance; 784–3,418 → 2,160–2,313 |
| **Healthy Miners step in beside their fighting guard; a worker one hit from death flees** | Guard lost a 1-on-1 while its Miner mined 3 tiles away (that Miner had 20 HP, so it was right to leave) | Your m02 screenshot, t59–63 |
| **Group fixes from your m02 replay:** (1) one group per enemy cluster, so Standards facing the same raiders fight together; (2) "arrived" also counts teammates within 3 tiles of the leader; (3) raiders hitting one of our workers → engage at 0.6× strength instead of waiting; (4) a Standard with a teammate fighting within 3 tiles takes that teammate's target | m02: two Standards 2 tiles apart each faced the same 2 raiders "alone" and both waited 6 turns while a Carrier and a Miner died; another walked off through a portal while its neighbour lost a duel | 16 games vs raider: lead −1,269 → **−804** (7 of 8 games better); vs Python unchanged |
| **Once raids start: at least 1 ring post (however many Miners), and ARMOR level 1 before more Standards** | The ring post vanished when Miners died; raiders had 140–180 HP vs our 100 | Same test as above |
| **Before raids start, the starting Standards are NOT bodyguards** (your m02 t57 question: Miners alone). Tested pairing them from the start: worse in 7 of 8 games vs both opponents | They are the opening's income: early on there are no Carriers, so they mine and walk ore home. As guards they stood full beside their Miner | 16 games: vs Python 9,229 → 7,354, vs raider −804 → −1,689 (still −1,689 / 7,354 with guards walking ore home); reverted |
| **A full guard with no Carrier and no enemy within 8 of its Miner walks its ore home and comes back** | Guards stood idle when full | vs Python 9,229 → 10,176 on the 16-game set |
| **Early warning** (your call): 2+ empty enemy Standards seen moving towards our vault (past their own quarter) within 5 turns. It only pairs the Standards we already have with Miners; buying Standards, the ring and ARMOR still wait for raiders on our half | Retreats at m02 t76: 2 of ours vs 3 raiders because defence started late. Groups + "empty and approaching" tell raiders from Python's wandering Standards | Fires 10–47 turns earlier vs the raider. Switching the full defence on at the warning: vs raider −742 → −2,140 (earlier Standards, smaller economy). Warning-only: −793 vs raider, 10,176 → 10,543 vs Python |
| **Focus fire by joint kill speed** (your m02 t82 screenshot): each turn, attack the enemy the free attackers next to it kill fastest together (HP ÷ their total damage), re-picked after each assignment; an engaging group moves to the tiles around ONE raider | Lowest-HP-first sent a Standard touching two raiders to the weaker one, while the shared one was hit by a single Standard | 16 games: vs raider −793 → −711. vs Python on all 40 games: 11,375 → 11,078 (even, 21/40 better) |
| **Offence module built ([mybot/offense.py](mybot/offense.py)) but switched OFF** (`USE_OFFENSE = False`): a 3-Standard strike group that gathers, then hunts enemy Miners/Carriers outside their turret range (or searches the mirror of our best field), loots the coins; plus an end-of-game vault raid by a Carrier | Its home economy compounding untouched is how the raider beats us | 16 games, strike from turn 80: vs raider −711 → −1,417, vs Python 9,428 → 7,833 (our mining −1,000 to −1,400). Strike only when rich (near the rover cap or bank ≥ 800): −606 / 9,010 (about neutral). vs v1 (a farming bot that defends its half): +352 → −156. Vault raid: 1 of 16 games took ore (192); a lone Carrier can't get onto a defended vault (tile occupied by fresh spawns, turret and defenders shoot it) |
| **m02/m14 investigation fixes:** (1) the Scout no longer extends our defence zone (on lookout it turned every enemy it saw into a "threat"); (2) Scout deaths don't count as attacks; (3) raided with 0 Standards → buy a Standard before more Miners; (4) "save for ARMOR" only once we have 3+ Standards (it starved m14 of defenders for 175 turns); (5) bucket brigade: a blocked loaded rover hands its cargo to a teammate closer to the vault, which then delivers (m02 corridor jam: 7 rovers stuck 70 turns, bank +1/turn); (6) transfer room respects giver-id order ("target is full" 73 → 0) | Found by following the m02/m14 collapses turn by turn | vs raider (40 games, no Scout): +1,551, 29–11. "Doorstep" rule (fields within 12 of an enemy vault = contested) tested and removed: hurt vs Python on m14 and vs the raider |
| **The Scout costs ~1,000–1,300 lead per game** whenever it's bought (first, after 1 or after 2 Miners), and saves ~1 mine hit (60 damage) | Measured on 40 unknown-map games vs Python and 40 public-map games vs the raider; m02 was the extreme (vs Python 11,355 → 2,123 with it) | No Scout: vs Python 11,083, vs raider +1,551. Scout first: 9,812 / +421. **Your decision (2026-12-05): Scout removed** (`SCOUT_OPENER = False`; mines handled by SENSOR + mirroring) |
| **Carriers never fight, they only haul** (your call) | Carriers pulled into fights stop hauling | Decision |
| **Trade-off measured (16 games):** always-on guards + ring: vs raider avg lead −3,265 → −2,306; vs Python 9,747 → 6,605 (mined −3,500) | Guards and ring take money from Miners/Carriers when nobody raids | Open decision: adaptive switch (lean until the first enemy Standard is seen on our half) |
| **Adaptive defence** (your call): lean economy (guards only on threatened fields, no ring) until the first enemy Standard is seen on our half, then every Miner gets a bodyguard and the ring is up for the rest of the game | Always-on guards + ring cost ~3,100 vs Python and gained ~960 vs the raider | 16 games: vs Python lead **10,210** (morning 9,747, always-on 6,605); vs raider −2,970 (morning −3,265, always-on −2,306) |
| **Trigger stays "on our half"** | Tried firing earlier (4 tiles before the middle line, or within 8 of our Miners): only 1–2 turns earlier vs raiders, because we can't see them sooner, but much earlier vs Python's wandering Standards | vs Python 10,210 → 8,107 with the earlier trigger. m02 vs raider is still lost badly: the switch fires at turn 59–77, when raiders are already on our centre field |
| **End of game: crowd-aware head-home margin, clear the deposit tiles, hand cargo in to a teammate on a deposit tile** | Deposits only happen within 1 tile of the vault; 1,200–1,600 ore per game was still carried at turn 300 | Leftover 1,186 → 712 (raider), 1,630 → 715 (Python); margins of 5 or 8 cost more mining than they saved |

### Combat
| Decision | Why | Evidence |
|---|---|---|
| **Fight back**: focus fire, finishing blows, Miners join only when the group wins, idle rovers next to an enemy attack, outnumbered Miners step away | We out-mined the C++ starter but lost on combat; on m04 all 82 losses were in our own half, 55 of them standing still | C++: 65% → 100%; m04: lost 82 rovers → killed 58, won 10,176–4 |
| **Standards defend our zone** (our half or near our workers) but never chase into an enemy turret's range | Enemies come for our ore once theirs runs out (around turn 100–150) | C++ bot source + replays |
| **Spawn Standards while enemy fighters are around** (seen + 2), otherwise Miners; **ARMOR up to level 2 once fighting starts** | Replacing dead Miners drained our bank (82 spawned on m04); ARMOR heals every rover by 40 per level | m04 analysis |
| **Avoid ore next to enemy Standards, and where ours died recently** unless guarded; collect dropped coins | Stop feeding Miners into a field where they keep dying | m04 analysis |
| **Escorts react to enemies** instead of always travelling with Miners | Saves ore early; most of the game has no enemy nearby | Plan |
| **Test against a raider, not just the starters** ([tools/bots/raider](tools/bots/raider), plus `raider_light` 3 from turn 60 and `raider_heavy` 8 from turn 30) | The starter bots never raid, so they can't show whether defence works. The raider is our own v1 bot plus Standards that hunt our workers anywhere | v1 vs raider only 21–19; both sides lose ~2,500 of bank to the war |
| **Per-field escorts (first version): dropped** | Escorts stood next to "the most exposed Miner", not the one attacked, and were taken away from the hunters | Escorts only: 8–32 vs raider, lead −1,989 |
| **Group hunting:** go in only when the hunters arriving together out-fight the enemies at the target (attack × HP, Lanchester), otherwise wait at a rally ring 3 tiles out; rovers already fighting count | Standards used to arrive one at a time | Kill ratio on Standards 1.33 → 1.45 (not a big change on its own) |
| **Rovers that are attacking count as walls in pathing** | A Standard bounced for 4 turns next to a 1-on-1 duel because its path ran through the teammate fighting there | m01 replay, t80–84 |
| **Only real fighters count when a worker decides to flee** (Standards, plus workers already attacking) | Counting Carriers and the Miner itself made Miners keep mining next to raiders until they died | m02: Miner mined beside a raider 4 turns and died; m02 seat 0 then went from 309–5,280 lost to 3,124–1,048 won |
| **Bodyguard pairs: one Standard per Miner on threatened fields** (your design). The guard mines next to its Miner, the Miner hits back when its guard is fighting, nearby guards join a fight within 6 tiles and return. Threatened = enemy seen or death in the last 40 turns, or contested | One Standard + one Miner beat a single raider even with ARMOR 2 (5,400 vs 3,600). A guard that mines keeps the pair at ~30 ore/turn | m02 replays: every Miner death was 1 raider vs 1 Miner |
| **Workers trust only guards within 2 tiles** | Guards 3–4 tiles away arrived after the Miner died | m10 worker deaths |

---

## ✅ Done

| Area | What | Where |
|---|---|---|
| Rules | Full rules extracted from the JS-only site | [RULES.md](RULES.md) |
| Maps | All 20 tournament maps, 2- and 4-player layouts, generated by the engine's own code and checked against `maps.json` (ore, mines, oil) | [mapdata/](mapdata/), [tools/mapgen/](tools/mapgen/) |
| Map recognition | 120/120 seats identified by turn 1 (90 already at INIT); switches off on non-default config or a contradiction | [mybot/core/known_maps.py](mybot/core/known_maps.py) |
| Core: world model | Remembers what it has seen; fills unseen tiles from symmetry; loads the stored map (rock, oil, portals, starting ore) | [mybot/core/world.py](mybot/core/world.py) |
| Core: pathing | Distance fields: oil costs 2, portals jump, rock and known mines blocked, enemy turrets avoided, own rovers cost extra (route around packs) | [mybot/core/pathing.py](mybot/core/pathing.py) |
| Core: orders | Every command checked against the engine rules before sending; vault kept free for spawns | [mybot/core/orders.py](mybot/core/orders.py) |
| Core: movement | `plan_moves`: repeated passes, priority (loaded rovers first), nudging idle teammates, sidesteps after being blocked | [mybot/core/orders.py](mybot/core/orders.py) |
| Core: cargo handoff | A loaded rover blocked head-on by one of ours gives it the cargo, so the two swap roles instead of trying to pass (the engine never lets rovers swap places) | [mybot/core/orders.py](mybot/core/orders.py) |
| Core: bounce detection | Detects moves the engine silently bounced (e.g. livelock with an enemy on the same tile) and avoids that tile next turn | [mybot/core/world.py](mybot/core/world.py) |
| Tools | `bench.py` (matches + warnings/crashes), `package.py` (upload zip + limit checks), idle opponent, `.log_commands` debug flag | [tools/](tools/) |
| 4-player check | Runs, recognises the map, few warnings; with the combat layer it finished 1st in all three test games | n/a |
| Combat layer | Focus fire, finishing blows, winning gang-ups, free attacks, stepping away, defence of our zone | [mybot/combat.py](mybot/combat.py) |
| Mines | SENSOR level 1 + mirroring found mines; mine hits 9 → 2 per game | [mybot/strategy.py](mybot/strategy.py), [mybot/core/world.py](mybot/core/world.py) |
| Economy: fields + relay | Ore fields per map (peaks, per-rover efficiency, walk or relay), Miner/Carrier assignment and spawn mix, Miner → Carrier hand-overs | [mybot/economy.py](mybot/economy.py) |

### Bugs found and fixed while testing
- **Corridor gridlock:** about 25 rovers stuck for the last 100 turns. Deposits on m01 went from 6,425 to 13,008 after the movement planner fixes.
- **Livelock with an enemy:** both sides tried to enter the same tile every turn. Fixed by detecting bounces.
- **Head-on deadlock (m02):** loaded rovers going home and empty rovers going out met in the 2-wide corridor below the vault; 5 rovers stuck from turn ~100 to 300. Fixed by cargo handoff: m02 seat 0 vs C++ went from 1,554 mined / lost to 7,944 mined / won 2,321–116. m08 and m17 also turned into wins.
- **Engine warnings:** down from 84 to about 19 per 80 games. The remainder are mostly enemies standing on portal exits we can't see (not predictable).

---

## ⏳ Next: economy strategy (replaces the placeholder)

| # | Item | Status | Details |
|---|---|---|---|
| 0 | **Per-map ore-field analysis** | 🔨 | Done: fields around ore peaks, total ore, path cost from our vault (oil, portals, turrets), distance to the enemy, ranked by ore per turn per rover; recomputed every turn from ore memory (stored starting ore, overwritten by what we see). Left: route chokepoints; estimate what the enemy has mined (stored ore minus their deposits). |
| 1 | **Combat layer** | ✅ | [mybot/combat.py](mybot/combat.py): all six rules below. |
| 2 | **Defence** | 🔨 | Done: Standards go to enemies in our zone (our half, or within 6 of our workers; never into enemy turret range); Standards spawned while enemy fighters are around (enemy fighters seen + 2); ARMOR up to level 2 once fighting starts. Left: be ready before turn ~100 (watch the enemy bank), keep one guard near the vault. |
| 3 | **Mining logistics** | ✅ | Miners assigned to fields (spread by free slots), hand cargo to adjacent Carriers; Carriers assigned by need (rate × round trip ÷ cargo); spawn keeps the mix right; surplus released as fields shrink. vs Python: lead 5,515 → 7,856, mined 12,793 → 14,191, better in 35/40 games. vs C++: lead 5,592 → 7,536. |
| 4 | **Mining order / protected mining** | 🔨 | Done: bodyguard pairs on threatened fields; contested by real path; fields lose rank where we die; Carriers serve guards. Being measured (see change log). Left: Carriers dying on the way through the raid zone (m02 portal entrance). |
| 5 | **Avoiding danger** | ✅ | Workers don't head for ore within 2 of enemy Standards, or within 3 of where ours died in the last 25 turns unless a Standard is guarding it. Dropped coins are now targets too. |
| 6 | **Spending** | 🔨 | Done: Standards vs Miners by threat, ARMOR once fighting starts, SENSOR level 1 against mines, no spawns in the last 60 turns. Left: Carriers and Scouts in the mix, DRILL early, stop spawning when a rover can't pay back before turn 300, don't keep replacing rovers that keep dying, buy SENSOR earlier. |
| 7 | **End of game** | ✅ | Cargo banks only within 1 tile of the vault (4 tiles), so crowds queue. Done: head-home margin 3 + 1 per 4 loaded rovers; empty rovers step off deposit tiles when loaded ones are near; hand-in (a blocked loaded rover gives its cargo to a teammate on a deposit tile, banked the same turn, since transfers resolve before deposits). Leftover cargo 1,186 → 712 (raider), 1,630 → 715 (Python); bank +450–630 per game. Bigger margins tested and worse (they cost mining time). |
| 8 | **Testing** | 🔨 | Done: bench vs both starters + three raider strengths on all 20 maps, `--seeds` for unknown maps, 16-game quick set. Left: 4-player games with the current version. |
| 9 | **Group hunting** | 🔨 Done: gather-then-engage (attack × HP), rally ring, fighting rovers count, pathing around attackers, flee towards Standards, workers hit back next to a Standard. | Standards gather and attack together instead of arriving one at a time (two arriving together kill a Standard in 3 turns; one at a time, the first can lose). Engage only when the gathered group out-hits the enemies near the target. Stepping-away Miners head towards the nearest Standard, not just out of reach. |
| 10 | **Working as a team** | ⏳ | Turn independent rovers into a team: assigned roles (miner, carrier, escort, guard) and assigned fields instead of everyone taking the nearest ore; escorts tied to the Miners they protect; Carriers matched to Miners. Covered by items 0, 3, 4 and 9; this row tracks the overall goal. |

### Order of work
1. ✅ Per-map ore-field analysis (item 0) + Miner–Carrier relay (item 3) + field assignment
2. ✅ Protected mining (bodyguards, ring, adaptive defence), group hunting with focus fire, spending fixes, mining upgrades, Miner/Carrier balance, end of game, jam breaker.
3. ✅ Offence built and tested (off: costs more than it gains so far). Scout built and tested (off).
4. ⏳ **Next (testing plan):**
   - ✅ **Home-guard reserve from `ATTACK_FROM = 140`:** `HOME_GUARD_RESERVE = 2` (when `>= 10` Standards) holds back 2 Standards leashed (`HOME_GUARD_LEASH = 10`) near our main field/vault to defend workers and mine nearby instead of marching 100% away (`49–11 → 53–7` on R3 clones, `bots` `4–6 → 7–3`).
   - ❌ **Fighting retreat to our vault (tested & reverted):** rallying outnumbered Standards on our half all the way to the vault turret edge improved `bots` (`4–6 → 6–4`) but hurt overall (`47–13` on R3 clones, `16–40` vs `bb4fcda`): pulling back on mid-field raids abandoned workers.
   - **Unblock spawns during `AGG_MATCH_WEAPONS`:** test higher `MATCH_MIN_MINERS` (`6–8`) or a minimum Standard floor / threat check before halting spawns to save for `WEAPON`/`ARMOR` (addresses `2` Standards at turn 100 and `4–7` Miners all game in Round 3).
   - **Idle Standards mine on `ARMY_PLAN`:** keep the turn-0–80 Miner/Carrier opening (unlike `MINING_ARMY` at turn 30), and let Standards mine near our fields during turns `80–139` or while waiting for targets, handing off to Carriers.
   - **Lightweight endgame vault raid** (last ~10–15 turns if unguarded).
   - **Previous-commit regression & A/B testing:** run `bash tools/vs_commit.sh <commit>` head-to-head against prior behavioral milestones (`bb4fcda`, `bacfb53`, `6faa9b5`, `fdb68df`, `ef16614`) alongside `clone_suite_r2.sh` / `clone_suite_r3.sh` and `tools/ffa.py`.
   - **Opponent tracker, full 200-game run, and 4-player check** once finals map size is known.

Each step is benchmarked on its own.

### Teamwork today (honest assessment)

| | Working together now | Not yet |
|---|---|---|
| **Attacking** | ✅ Focus fire, fewest rovers for a finishing blow, group-wins check for joining; idle rovers next to an enemy help. | ❌ Standards hunt independently and arrive one at a time. ❌ Stepping away is individual (not towards a Standard). |
| **Mining** | ✅ No collisions, loaded rovers have right of way, cargo handoff in deadlocks; never two on the same ore tile. ✅ Miners spread across assigned fields. ✅ Miner → Carrier relay with Carriers matched to fields. | ❌ Escorts aren't tied to Miners. ❌ Standards still mine the nearest ore on their own. |

### Public map knowledge

| Use | Status |
|---|---|
| Rock, oil, portal exits for the whole map from turn 1 (pathing plans around oil and through portals into unseen areas) | ✅ |
| Starting ore on every tile: rovers head for ore they haven't seen; the live value replaces it once seen | ✅ |
| Ranked ore fields per map | ✅ item 0 (economy.py) |
| Splitting Miners and Carriers across fields from the start | ✅ item 3 |
| Corridors and chokepoints between the vaults (where to station guards) | ⏳ item 2 |
| Best routes and portal shortcuts to the centre and to the enemy vault | ⏳ item 4, later raids |
| Estimating what the enemy has already mined | ⏳ item 0 |
| Opening plan per map | 💤 opening optimiser |
| Hidden mine positions (stored) | ⏸ off until the organisers confirm it's allowed |
| Hidden mines found during the game | ✅ SENSOR level 1 (every rover senses adjacent tiles, so pathing never steps on a mine) + every mine found is mirrored to the symmetric spot. See "Finding mines" below. |

### Finding mines without the stored data (tested 2026-12-04)
Before: our rovers hit **~9 mines per game** (60 HP each, never healed; 38 rovers killed in 40 games).

| Plan | vs C++: our lead | vs Python: our lead | Mines hit per game |
|---|---|---|---|
| None | 5,436 | 5,535 | 8.8–9.2 |
| One Scout exploring our half | 4,856 | 5,128 | 1.3–1.4 |
| **SENSOR level 1 (chosen)** | **5,592** | 5,515 | 2.2–2.3 |

- SENSOR keeps the lead about the same while cutting mine hits by ~75%. The saved HP matters more against opponents that fight harder than the starters.
- The Scout finds more mines but costs ~400–600 of lead: its 70 ore, a spawn slot early, and very little mining.
- The remaining ~2 hits happen before SENSOR is bought. Buying it earlier is a possible tweak.
- Switch in [mybot/strategy.py](mybot/strategy.py): `MINE_PLAN = "sensor" | "scout" | "none"`.

### Combat rules (item 1, ✅ implemented)
1. **Rovers that would idle anyway attack** an adjacent enemy (on m04, 55 of 82 Miners died standing still).
2. **Finishing blows:** if our adjacent rovers can kill a target this turn, they all hit it (bounty 60–69). A single Miner hits any enemy with ≤ 10 HP.
3. **Gang up only when it pays:** Miners stop mining to fight only if the group kills the target before it kills one of ours (4 Miners beat a Standard with no losses; 2 lose one).
4. **Focus fire:** everyone hits the same, weakest reachable enemy.
5. **Otherwise move away:** a Miner alone or in a pair next to an enemy Standard steps away, towards a friendly Standard if one is close.
6. **Carriers fight too:** 10 damage, 120 HP, good at soaking hits.

---

## 💤 Later

| Item | Status | Details |
|---|---|---|
| Opening optimiser | 💤 | Plan turns 1–15 per map offline against the idle opponent in the real engine; follow it while the game matches. |
| Per-map analysis | ⏳ | Moved up to Next, item 0. |
| End-of-game raid | 💤 | A Carrier sits on the enemy vault for the last ~7 turns: takes ore from their bank even if it never gets home. |
| Ambushing enemy carriers | 💤 | Intercept loaded enemy rovers just outside their turret range: cargo drops as coins, plus bounty. |
| Mid-game siege | 💤 | Rotate campers on the enemy vault (never let one die there, or they spawn that turn); pass loot along a chain of rovers to a Carrier at distance 3; ARMOR first. |
| Scouting | ✅ | Scout opener built 2026-12-05 (first purchase): clears mines on routes, explores unknown maps, learns portals, lookout. See decisions. |
| 4-player tuning | 💤 | Raiding one opponent helps the other two; decide who to fight and when. |
| ✅ Investigate m17, m02, m08 | ✅ | Same cause: head-on deadlock in a corridor. Fixed by cargo handoff; all three now win both seats vs the C++ starter. |
| ❌ Luring enemies onto mines | ❌ | Not worth building. The passive form is free: pathfinding avoids known mines, so we never clear them for the enemy. |

---

## Observations that shaped the plan

| Observation | Source | Used in |
|---|---|---|
| We out-mine the C++ starter in almost every game; we lose on combat | Benchmark | Next 1, 2 |
| m04: all 82 losses in our own half, 80 of them Miners; the first on turn 122 | Replay analysis | Next 1, 2, 5 |
| The C++ bot doesn't hunt: it walks to the nearest ore (our side, once its own runs out) and hits anything adjacent | Its source + replays | Next 2 |
| Bounties (69 per Miner) and dropped cargo feed the killer; replacing dead Miners drained our bank (82 spawned on m04) | Replays | Next 6 |
| Neither starter buys upgrades (Python buys DRILL) | Their source | Next 6 |
| Blocking enemy spawns raises their bank; raiding is what lowers it | Engine rules | Later: siege |
| Turret fires before spawns, so a rover dying on the enemy vault lets them spawn that turn | Engine source | Later: siege |
| Vaults are 32–48 steps apart, so an early rush arrives around turns 35–50 | Map analysis | Rejected early rush |
| Enemy bank and upgrade levels are visible every turn | Protocol | Next 2, later raids |

---

## Open decisions (yours)

- [ ] **Ask the organisers** whether precomputed map data is allowed, especially hidden mine positions (`USE_PRECOMPUTED_MINES = False` in [mybot/core/world.py](mybot/core/world.py)).
- [x] **Upload the current bot now:** done (Dec 4, 5:59 pm). Replace it with the current `dist/mybot.zip` (handoff + combat + SENSOR) and press **Make active**.

---

## How to test and submit

```
# in WSL, from this folder
python3 tools/bench.py --vs python        # also: --vs cpp, --vs idle, --maps m04,m17
bash tools/clone_suite_r2.sh cur          # vs round-2 replicas (13 maps x 2 seats)
bash tools/clone_suite_r3.sh cur          # round-3 clones on r688-r692 (60 games)
bash tools/clone_suite_r4.sh cur          # round-4 clones on seeds 668135115-668135118 (48 games)
bash tools/vs_commit.sh 6faa9b5           # head-to-head: current mybot vs an older commit (default: HEAD~1)
python3 tools/mapgen/test_known_maps.py

# packaging (Windows or WSL)
python tools/package.py                   # -> dist/mybot.zip, checked against the limits
```

## Change log
- **2026-12-06 (Round 4 analysis, fixes & replicas):**
  - Diagnosed the `11–21` Round 4 replays (`Aatakavala/round4/`) and `Random_Bot` turn-105 corner death: added outnumbered non-engaging `FIGHTER` retreat in `Combat.should_flee` and home/open-exit scoring in `Combat.rally_field` ([mybot/combat.py](mybot/combat.py)), capped `AGG_MATCH_WEAPONS` by Standard count + bought early `WEAPON 1` at `n["STANDARD"] >= 4` from turn 105, added `center_ore_field` from turn 95 for idle Standards, and stationed a `min(3, n // 6)` outer picket at `station_field()` from turn 120 ([mybot/strategy.py](mybot/strategy.py)) — superseding `cadefcd`'s `HOME_GUARD_RESERVE = 2` (`29–27`, `3,877 vs 3,697` head-to-head across 28 prelim maps, `7–3` on R3 maps).
  - Re-tested `EXPLORE_SCOUT_ON_UNKNOWN = True` and other ablations (early/reactive `ARMY_PLAN`, `CONTESTED_EARLY_FACTOR`, `counter_raiders`, seen-worker `march_field`, full-cargo center hold, `16`-worker cap, tighter worker flee guard, `ARMOR 2` at turn 135); all hurt on 56-game prelims or `clone_suite_r3.sh` and were left off.
  - Added six Round 4 opponent replicas (`bots_r4`, `techonai_r4`, `spiders_r4`, `fuckall_r4`, `thetasigma_r4`, `rookies_r4`) in [tools/bots/clones/clone.py](tools/bots/clones/clone.py) and [tools/clone_suite_r4.sh](tools/clone_suite_r4.sh).
  - **Benchmarks (post-final edit):** Round-3 clones **54–6 (90.0%)** (`bots` `7–3 (+1,116)`, `spiders_r3` `10–0 (+2,566)`, `fuckall` `10–0 (+4,888)`, `ganga` `10–0 (+7,412)`, `sayash` `9–1 (+6,060)`, `randombot_r3` `8–2 (+3,410)`); `clone_bots2` **10–0 (100%, avg bank `6,443 vs 1,516`)**; Round-4 clones **39–9 (81.3%)**; Round-2 clones **221–13 (94.4%)**; Python **40–0** (`8,307 vs 69`), C++ **40–0** (`6,371 vs 59`); head-to-head vs `cadefcd` **29–27 (52%, `+180` avg bank)**, vs `bb4fcda`: **29–27 (52%, `+384` avg bank)** across all 28 prelim maps and **5–3 (62%)** on Round-4 seeds (`668135115–668135118`); `dist/mybot.zip` rebuilt (18 files, 98 KB zipped).
- **2026-12-06 (home-guard reserve & fighting-retreat test):**
  - **Tested & reverted `USE_FIGHTING_RETREAT`:** pulling outnumbered Standards on our half back to the vault turret edge improved `bots` (`4–6 → 6–4`) but lost overall (`47–13` on R3 clones; `16–40`, `2,803 vs 4,753` head-to-head vs `bb4fcda`) because it pulled Standards off mid-field raids too early.
  - **Tested & kept `HOME_GUARD_RESERVE = 2`** (`HOME_GUARD_MIN_ARMY = 10`, `HOME_GUARD_LEASH = 10`): during `attack_mode` in 1v1, keeps the 2 closest Standards leashed near our busiest field/vault instead of marching 100% away (`HOME_GUARD_RESERVE = 3` was `51–9` R3 / `29–27` vs `bb4fcda`; `2` was `53–7` R3 / `28–28` vs `bb4fcda`).
  - **Benchmarks (post-final edit):** Round-3 clones **49–11 → 53–7 (88.3%)** (`bots` `4–6 → 7–3 (+922)`, `randombot_r3` `9–1`, `sayash` `9–1`, `fuckall` `9–1`, `spiders_r3` `9–1`, `ganga` `10–0`); Round-2 replicas **217–17 (92.7%)**; Round-1 clones (all 28 prelim maps) **262–18 (93.6%)**; vs Python starter **40–0** (`7,807 vs 57`); vs raider **32–8** (`7,179 vs 2,068`); head-to-head vs `bacfb53` **35–21 (62%, +1,193 avg lead)** (`9–1` on Round-3 maps) and vs `bb4fcda` **28–28 (50%, 3,916 vs 3,956)**; 0 crashes, 0 timeouts; `dist/mybot.zip` rebuilt (98 KB).
- **2026-12-06 (post-round-3 replay fixes):**
  - Analysed Round 3 replays (`Aatakavala/round3/`) and fixed seven issues:
    - **Unknown portal discovery & safety:** `Orders.move(..., allow_unknown_portal=True)` + `portal_explorer` (`w.turn >= 80`, using idle Standards without hurting early Miners) unlocks corner shortcuts on unseen maps; added `portal_cooldown` (5t on blocked exit) and `_track_portal_deaths` (`portal_ban_until`: 15t on 1 quick warp death, 120t on 2 deaths, permanent on 3+, directional so stranded rovers can still return home).
    - **Dynamic Carrier forward relay (`carrier_chain`):** loaded Carriers pass cargo forward to strictly closer Carriers (consolidating returning loads or swapping roles with empty Carriers) and Standards hand loot to adjacent Carriers; fixed `late_in` giver-id ordering and stale coin checks in `Orders`.
    - **Loot collection & surgical Carrier combat:** Carriers take finishing blows (`total >= left`) and idle `free_attacks` without stalling hauling for non-lethal trades; cleared `killed_cells` from `enemy_cells` after `plan_attacks` and added `loot_field_safe` / `loot_field_all` pickup (`LOOT_MIN_COINS = 15`, `LOOT_GRAB_RADIUS = 4`).
    - **War-loot discipline & HP upgrades:** raised `LOADED_FIGHT_RADIUS = 8` and `STANDARD_LOOT_FRAC = 0.80` so Standards stay in active fights instead of returning early with partial loot; added `EARLY_ARMOR1_TURN = 105` (with 5+ Miners) and `EARLY_ARMOR2_TURN = 155` (`12+` Standards).
    - **Endgame delivery:** raised `END_MARGIN = 6`, `END_PER_LOADED = 3`, added global endgame retreat for loaded rovers (keeping Standards in close fights `< 40` cargo until clear), and cleared empty rovers away from the vault ring in the last 20 turns.
  - **Benchmarks (post-final edit):** Round-3 clone suite **45–15 → 49–11 (81.7%)** (`spiders_r3` `6–4 → 9–1`, `sayash` `9–1 (+6,277)`, `randombot_r3` `8–2 (+2,824)`, `fuckall` `9–1 (+4,682)`, `ganga` `10–0 (+6,777)`, `bots` `4–6 (+456)`); head-to-head vs `bacfb53` across all 28 prelim maps **34–22 (61%)**, avg bank **4,583 vs 3,446 (+1,137)** (**8–2** on Round-3 maps); `dist/mybot.zip` rebuilt.
- **2026-12-05 (round 3, later):**
  - Real bots games analysed (STATUS: 'Real games vs bots'). Mining army and shorter Carrier wait built and tested: worse / even, both off (`MINING_ARMY = False`, `MINER_MAX_WAIT = 6`). New bots2 replica.
  - Cap mode (bots-style big army + bank), front Carriers and rescue retest built and tested: all worse (147–162 wins of 216 vs 175), switched off.
  - Shield army (hybrid of ring/bodyguard and army) built and tested: worse in every variant (best 150–66 vs 175–41), switched off. Aggressive version stays.
  - Cargo rescue built and tested (worse, off). Bodyguards in 1v1 retested against raiding replicas (worse). Replicas now raid and engage recklessly but are still far weaker than the real teams.
- **2026-12-05 (round 3):**
  - Round 3 analysed (8–24, by the weapon-matching version); six replicas; current bot vs them 46–14 — replicas found to be too weak (raid late and little, mine less); clone march and real attack turns added, still not realistic enough. Tested and rejected: bigger economy/smaller army (40–20), no march (38–22). Open: the "bots" matchup (3–7, an even war decided by economy).
- **2026-12-05 (round 2):**
  - Idle jobs + loaded Standards fight nearby enemies: 209–25 → 214–20 vs the round-2 replicas; idle worker time 113 → 21 rover-turns per game.
  - Weapon matching in aggressive mode: vs round-2 replicas 191–43 → 209–25. "Attack when ready" and early SENSOR tested and left off.
  - Round 2 replays (7–24 with the defensive bot) analysed; nine replicas built; 13 new maps added. Final aggressive bot vs the replicas: 191–43.
- **2026-12-05:**
  - Farming bots (farmer, turtle) built; hybrid 4-player plan holds in farming lobbies too (28/40 firsts vs 29 for pure farming, 26 aggressive).
  - 4-player plan (hybrid: defend + farm, matched weapons, late strike on the leader): 29/40 firsts vs 23 for aggressive and 3 for defensive. On automatically in games with more than 2 players. `tools/ffa.py` added.
  - **Aggressive mode** (your call): 41–59 → **87–13** vs the five clones on the tournament maps. Bodyguards and ring off.
  - Prelim replays analysed (13–10 with the old bot). Tournament maps rebuilt exactly (`--prelim`). Five opponent clones built for testing.
  - m02/m14 investigated: Scout side effects (zone, deaths), defence starvation, a corridor gridlock (bucket brigade), transfer order bug. Scout removed (your decision): vs raider 40 games 29–11, +1,551.
  - Offence module built and tested; off by default (costs more than it gains against all test opponents). Also found: the current bot only edges v1 head-to-head on m02/m04/m10/m14 (5–3, lead +352).
  - Early warning built (warning-only version kept). Your t77 retreat question: retreating was correct (2 vs 3, strength 8,000 vs 18,000); proposed fix still open: fighting retreat to our vault turret.
  - Fight fixes from your m02 replay (grouping by enemy cluster, defend attacked workers, stick to nearby fights), minimum ring post and early ARMOR once raided: vs raider lead −1,269 → −804 on the 16-game set.
  - Open: m02 vs Python regressed (8,401 / 10,762 in the adaptive-switch version → ~1,600–3,800 now); the economy is stuck at 4 Miners with ~70 in the bank. To investigate.
  - Full 200-game run of the current version: avg lead 4,789 (v1: 3,472). Wins vs all three raiders now (75 of 120). dist/mybot.zip rebuilt with it.
  - Scout opener built (first purchase). Found a separate problem: the economy ends up Carrier-heavy (m14: 4 Miners, 13 Carriers from turn 150; elsewhere 5–7 Miners, 21–28 Carriers).
  - Miner and Carrier now work in parallel (full-load hand-overs, one Carrier per Miner). vs raider lead −1,269 (best so far).
  - Fixed the Miner/Carrier balance: Carriers are now sized on measured output. Unknown maps vs Python lead 10,315 (best so far). Still open: Miners spend 44–56% of turns moving and 13–20% full and waiting.
  - New, unknown maps announced. Added `--seeds` to the bench (maps generated from any seed at the public sizes). The bot runs fine without map knowledge; it loses ~1,500 lead vs Python without it, because it only learns where ore, rock and portals are by seeing them.
- **2026-12-04 (step 2, later):**
  - Your m02 replays exposed: guards missing until a threat (now always, then adaptive), guards pulled to rally points, a guard walking off to a far Miner while a teammate duelled, the ring never switching on (needed 6 Miners), the ring post empty (bodyguards took every Standard), a 20-HP Miner mining 2 tiles from a raider. All fixed (see Combat decisions).
  - Carriers never fight now (your call). Miners step in beside their fighting guard if they survive 2 hits.
  - Adaptive defence switch. 16-game check: vs Python lead 10,210, vs raider −2,970. dist/mybot.zip rebuilt.
- **2026-12-04 (step 2):**
  - Built a raider test opponent (v1 + raiding Standards, in three strengths). v1 only goes 21–19 against it.
  - First escorts (per field) made things worse (8–32); group hunting alone was neutral. Found and fixed: Standards bouncing beside a duel (attackers now count as walls), Miners staying next to raiders (only real fighters count for fleeing), the zero-Miner death spiral (economy floor).
  - Replaced escorts with bodyguard pairs (one Standard per threatened Miner, mining beside it). Added defence cap, contested-by-path, death penalty on fields, DRILL/CARGO upgrades, Carriers for guards' ore. First 4 games: m10 won both (mined 11,400–12,500), m02 still lost (raiders camp the portal entrance).
  - Opponent information: the server sends every player's bank and upgrade levels every turn; we don't use their bank yet.
  - **Benchmark, 200 games each (v1 → step-2 version):** vs Python lead 7,856 → **10,149** (mined 14,165 → 19,008), vs C++ 7,536 → **8,624** (mined 13,613 → 17,740), both still 40–0. vs raiders we mine 1,000–2,300 more and trade better (Standard kill ratio 1.34 → 1.68), but the lead dropped: raider +132 → −674, light −201 → −853, heavy +2,034 → +234.
  - Outer ring built ([mybot/ring.py](mybot/ring.py)); neutral over 200 games (avg lead 3,748 → 3,754). dist/mybot.zip rebuilt with everything above.
  - End-of-game fix: leftover cargo roughly halved; vs Python lead 10,149 → 10,637 (bank 13,253), vs raider −674 → −445.
  - Why the lead dropped despite more mining: (1) **~1,200–1,600 ore per game is still in cargo when the game ends** (Carriers ~850–1,050), and 560 is dropped by dead rovers; (2) upgrades cost ~1,700 more; (3) we kill fewer raiders (19 → 14), so the raider's own economy grows ~1,000 more. Next: end-of-game delivery (item 7).
- **2026-12-04:**
  - Rules extracted.
  - Maps precomputed and verified.
  - Shared core built.
  - Movement jams and enemy livelocks fixed.
  - Placeholder strategy benchmarked (88% vs Python, 65% vs C++).
  - m04 losses analysed.
  - Economy plan agreed.
  - m02 stagnation diagnosed as a head-on corridor deadlock; added cargo handoff to the core. vs Python 92% (avg bank 8,207), vs C++ 65% (avg bank 6,340); every remaining C++ loss is combat.
  - Combat layer built ([mybot/combat.py](mybot/combat.py)), plus Standards-on-alert spawning, ARMOR, danger-aware ore targets and coin pickup. vs Python 100%, vs C++ 100% (m04: from losing 82 rovers to killing ~60 and winning 10,176–4), 1st in all three 4-player games.
  - Added group hunting (item 9), the teamwork goal (item 10) and per-map ore-field analysis (item 0), plus an order of work, a teamwork assessment and a map-knowledge table.
  - Mines: measured ~9 hits per game. Compared Scout vs SENSOR vs nothing; chose SENSOR level 1 plus mirroring every mine we find. The bench now reports mine hits per game and takes `--out`.
  - Added the "Decisions and strategy" section (every decision so far, why, and the evidence) and refreshed stale rows.
  - Step 1 done: ore-field analysis + Miner → Carrier relay ([mybot/economy.py](mybot/economy.py)). First version made one giant field and over-invested in a far field; fixed with peak-based fields and per-rover ranking. Exact transfer amounts fix "target is full". vs Python lead 5,515 → 7,856, vs C++ 5,592 → 7,536, still 80/80 wins and 1st in all 4-player tests.
