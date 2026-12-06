# Aatakavala bot: final strategy

How the bot plays as of 2026-12-05 (updated after the round-2 replays), and the test results behind each decision. The full history, every decision with
its reasons and evidence, and the change log are in [STATUS.md](STATUS.md).

## 1v1 (prelims): aggressive mode

The bot plays in three phases.

| Phase | Turns | What the bot does |
|---|---|---|
| Economy | 0 to ~90 | Relay economy: Miners hand ore to Carriers. Carriers are sized on how much ore Miners really dig. Miners hand over full loads, and each Miner has its own Carrier. |
| Army | from 80 | Builds up to 2 → 8 → 14 → 18 → 21 Standards. **Matches the opponent's WEAPON and ARMOR as soon as they buy** (once we have 4 Miners), before more Standards. From turn 115, also buys WEAPON and ARMOR alternately up to level 3. |
| Attack | from 140 | Attacks anywhere on the map, enemy Miners and Carriers first (holding back `HOME_GUARD_RESERVE = 2` Standards near home once at `>= 10` Standards). Uses group fighting with focus fire. With no enemy in sight, the main army marches on their base area. |

**Evidence:** against the nine round-2 opponent replicas (13 maps × 2 seats) **214–20 (91%)**; against the five
round-1 clones on all 23 tournament maps 210–20 (91%), where the earlier defensive bot went 41–59. Also 20–0 against
the Python starter, 15–5 against our raider, and 39–1 against the farming bots. Weapon matching took the round-2 record
from 191–43 to 209–25; attacking only "when ready" and an early SENSOR were tested and left off (both did worse).

## 4-player (finals): the 4-player plan

This plan switches on automatically when a game has more than 2 players.

- Relay economy, protected by bodyguards and the outer ring.
- Buys WEAPON and ARMOR up to the strongest opponent's levels once enemy Standards come near.
- From turn 220, strikes the leader only, meaning the richest opponent.

**Evidence:**

| Plan | 1st places vs aggressive lobbies | 1st places vs farming lobbies |
|---|---|---|
| **4-player plan (current)** | 29 / 40 | 28 / 40 |
| Aggressive mode | 23 / 40 | 26 / 40 |
| Defensive (bodyguards + ring only) | 3 / 40 | not tested |

The 4-player plan never finished last in these 80 games.

## Switched off

Each of these is still in the code and can be turned back on with one setting.

| Off | Why |
|---|---|
| Scout | Cost 1,000–1,300 per game whenever it was bought, and saved about one mine hit per game |
| Bodyguards and ring in 1v1 | 87–13 without them, 82–18 with them: the army does the defending |
| Offence module (strike group, end-of-game vault raid) | Cost more than it gained; the vault raid worked in 1 of 16 games. Aggressive mode replaced it |
| "Doorstep" rule (fields near an enemy vault count as contested) | Made results worse on m14 and against the raider |

## Always on

- **Mines:** buys SENSOR level 1, and every mine found is mirrored to its symmetric spot.
- **No idle rovers:** a rover that does nothing for 3 turns without a reason gets a job (Standards bring loot home or
  search the enemy's mining spots, Miners go to ore, Carriers deliver or go to the most loaded Miner). Standards
  carrying loot still fight enemies within 4 tiles. vs the round-2 replicas: 209–25 → 214–20.
- **Movement:** all rovers' moves are planned together. Blocked loaded rovers swap cargo in corridors, and a bucket brigade passes cargo through jams. Rovers next to the vault hand cargo in.
- **End of game:** rovers leave for home with a margin that grows with the crowd, and keep the deposit tiles clear.
- **Fighting:** the bot attacks the enemy it can kill fastest with everyone in reach (focus fire), and each enemy cluster is fought by one group. Standards defend workers under attack. Miners step in beside their bodyguard. Carriers never fight.
- **Spending:** never fewer than 2 Miners early or 4 Miners later. Buys DRILL and CARGO when they pay back. Never saves up for ARMOR while it has no defenders.

## How it's tested

| Test | Detail |
|---|---|
| Maps | The tournament maps (32×32, 45% rock, seeds 1–10), rebuilt from our prelim replays. Run with `python3 tools/bench.py --prelim` |
| Opponent clones | victor, spiders, mechanicode, algoriots and devdynasty, built from the prelim replays. Run all five with `bash tools/clone_suite.sh <label> <botdir>` |
| Farming bots | `clone_farmer` and `clone_turtle` |
| 4-player games | `python3 tools/ffa.py --opps a,b,c` |
| Other opponents | The raider in three strengths, the Python and C++ starter bots, and unknown maps (`--seeds`) |
| Previous commits | `bash tools/vs_commit.sh <commit>` runs `mybot/` head-to-head against a prior commit's `mybot/` (use behavioral milestones like `bacfb53`, `6faa9b5`, `fdb68df`, `ef16614`) |
| Rule | A change is kept only when a larger test confirms it. 8-game results were often noise |

## Still open

1. Upload `dist/mybot.zip` (rebuilt 2026-12-06 with `bb4fcda`) on the Submit page and press **Make active**.
2. Suggested changes to test next (targeting the remaining Round-3 / `bots` `4–6` gaps):
   - **Unblock spawns during `AGG_MATCH_WEAPONS`:** test raising `MATCH_MIN_MINERS` (e.g. `6–8`) or gating upgrade-saving behind a minimum Standard floor / spotted enemy threat so we don't stall at 2 Standards by turn 100 and 4–7 Miners;
   - **Idle Standards mine (without early turn-30 spawns):** keep the turn-0–80 Miner/Carrier opening, and let already-built Standards (turns 80–139 or waiting for targets) mine near our fields and hand off to Carriers;
   - **Home-guard reserve on `ATTACK_FROM = 140`:** ✅ tested & kept (`HOME_GUARD_RESERVE = 2`: `53–7` R3 clones, `bots` `7–3`, `217–17` R2 replicas);
   - **Fighting retreat to our vault:** ❌ tested & reverted (`47–13` R3 clones, `16–40` vs `bb4fcda` — pulling back on mid-field raids abandoned workers);
   - **Lightweight end-of-game vault raid** (last ~10–15 turns when the enemy vault is unguarded);
   - **Previous-commit regression check** (`bash tools/vs_commit.sh <commit>`) alongside `clone_suite_r2.sh` / `clone_suite_r3.sh` (A/B suite + head-to-head);
   - **4-player check** once the finals' map size is known.
