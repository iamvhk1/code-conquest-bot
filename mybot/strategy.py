"""Strategy: the placeholder economy (mine the nearest ore, carry it home) plus the combat layer.

Per turn:
  1. spending: Standards while enemy fighters are around (or ours keep dying), otherwise Miners; ARMOR once fighting starts
  2. attacks (combat.plan_attacks): fighters always, finishing blows, gang-ups that win
  3. movement: outnumbered workers step away; Standards go to enemies in our zone; everyone else mines / goes home,
     avoiding ore next to enemy fighters and where ours died recently
  4. free attacks: anyone still idle next to an enemy hits it
The economy part (miner/carrier relays, convoys, opening script) replaces the placeholder next.
"""
from core.protocol import log
from combat import Combat, FIGHTER
from economy import Economy
from escort import Escorts
from ring import Ring, RING_LEASH
from scout import Scout
from offense import Offense, STRIKE_SIZE

USE_RELAY = True             # Miners stay in assigned fields and hand ore to Carriers (economy.py)
USE_ESCORTS = False          # bodyguards (escort.py): off in aggressive mode, the army defends (clone tests: 87-13 plain vs 82-18 with)
USE_GROUP_HUNT = True        # Standards gather and go in together (combat.plan_hunt)
USE_RING = False             # outer ring (ring.py): off in aggressive mode (same test)
# Aggressive mode (2026-12-05, from the prelim replays: the Spiders-style clone beat every other clone 89-11 and
# our defensive bot 19-1). Relay economy first, then a timed army with WEAPON/ARMOR to 3, then an attack wave.
AGGRESSIVE = True
ARMY_PLAN = [(80, 2), (100, 8), (115, 14), (130, 18), (175, 21)]   # (from turn, Standards wanted)
ARMY_UPGRADES_FROM = 115     # WEAPON and ARMOR, alternating, up to level 3, from this turn
ATTACK_FROM = 140            # Standards hunt anywhere from this turn; with nothing in sight they march on the enemy
# Fixes from the round-2 replica losses (2026-12-05): in lost games they had WEAPON 1 at turn ~116, we at ~153.
AGG_MATCH_WEAPONS = True     # match the opponent's WEAPON/ARMOR as soon as they buy (before more Standards)
MATCH_MIN_MINERS = 4         # ... once we have this many Miners
ATTACK_WHEN_READY = False    # tested: waiting until ready lost games once weapons are matched (127-29 vs 135-21)
ATTACK_LATEST = 190          # ... but attack from this turn regardless (never just turtle)
ENEMY_ARMY_MEMORY = 40       # turns an enemy Standard sighting counts towards their army size
EARLY_SENSOR_TURN = 0        # >0: buy SENSOR from this turn (once we have 3 Miners); 0 = as before
# Shield army (2026-12-05, after round 3: 5.8 of our workers died per game, mostly after turn 150 while the army was
# away; real teams mined ~45% more). The army is one compact group stationed on the enemy's approach to the field
# where most of our Miners work; it defends our half as one group, and (SHIELD_RAID) raids only after QUIET_TURNS
# without a threat at home and with at least as many Standards as we've seen of theirs, recalled when raiders appear.
SHIELD_MODE = False
SHIELD_RAID = True
QUIET_TURNS = 25
SHIELD_FROM = 100            # the shield only forms once the army exists (from turn 1 it kept our 2 starting
                             # Standards off mining: 5 Miners at turn 100 instead of 6.4)
STATION_RADIUS = 2           # army members within this of the station are in position
# Cap mode (bots-style, 2026-12-05): a big army that fills the 40-rover cap, holds the front in front of our Miners and
# mines there while it's quiet, attacks only when it clearly outnumbers what we've seen of theirs; once at the cap,
# money only replaces losses and the rest is banked (score)
CAP_MODE = False
CAP_ARMY_PLAN = [(80, 2), (100, 8), (115, 14), (130, 18), (150, 22), (165, 25), (180, 28)]
CAP_WORKERS = 14             # Miners + Carriers: no more economy spawns beyond this once the army plan starts
CAP_WORKERS_FROM = 100
CAP_UPGRADE_SHARE = 0.6      # WEAPON/ARMOR are bought alongside Standards once we have this share of the target
CAP_ATTACK_MIN = 16          # attack only with at least this many Standards ...
CAP_ATTACK_RATIO = 1.5       # ... and this many times the enemy Standards seen lately (and weapons matched)
CAP_KEEP_RATIO = 1.0         # once attacking, keep going while still at least this many times theirs
CAP_HOLD = True              # Standards with nothing to fight hold the front and mine there (no lone raids)
CAP_FRONT_STEPS = 4          # front point: this many steps from our busiest field along the enemy's path to it
CAP_FRONT_RADIUS = 5         # Standards mine ore within this of the front point
FRONT_CARRIERS = 0           # Carriers kept beside the army at the front to take its ore home (0 = Standards walk it)
FRONT_CARRIER_MIN = 3        # ... only while we have at least this many Carriers in all
FRONT_WAIT = 6               # a full Standard at the front waits this long for a front Carrier, then walks home
# Mining army (from the real bots games, 2026-12-05 night): Standards from early on that mine on our half near our
# Miners whenever there's nothing to fight (a Standard mines half as fast as a Miner but fights at full strength), so the
# army is already there when raiders come at ~125, and pays for itself; no lone search raids before the attack phase
MINING_ARMY = False
MINING_ARMY_PLAN = [(30, 2), (50, 4), (70, 6), (90, 8), (105, 11), (115, 14), (130, 18), (175, 21)]
ARMY_MINE_RADIUS = 6         # Standards mine ore within this of one of our Miners (on our half)
ARMY_GIVE_FRACTION = 0.5     # a mining Standard this full hands its ore to an adjacent Carrier
MARCH_RING = (3, 6)         # march goal: this many tiles past the enemy turret's range around their vault
# 4-player games (finals): a separate plan, switched on automatically when there are more than 2 players.
# Economy + bodyguards + ring (no all-in: attacking one opponent lets the other two grow), WEAPON/ARMOR matched to the
# strongest opponent once their Standards have come near us, and from FFA_STRIKE_FROM a strike on the LEADER only.
FFA_MODE = True
FFA_STRIKE_FROM = 220
FFA_MATCH_WEAPONS = True
USE_OFFENSE = False          # strike group + vault raid (offense.py): tested 2026-12-05, costs more than it gains (STATUS.md)
# Adaptive defence: lean economy (guards only on threatened fields, no ring) until the first enemy Standard is seen
# on our half; from then on every Miner gets a bodyguard and the ring is up, for the rest of the game.
# Why: always-on guards + ring cost ~3,100 lead vs a non-raiding opponent and gained ~960 vs a raider (16 games).
ADAPTIVE_DEFENCE = True
# Early warning (fires before the "on our half" trigger): at least EARLY_GROUP enemy Standards, empty (raiders carry
# no ore), seen moving towards our vault between sightings, within EARLY_WINDOW turns of each other, and already
# past their own quarter of the map. Usually seen by the Scout on lookout. Groups and "empty + approaching" tell
# raiders apart from the Python starter's Standards wandering over to mine (a plain distance trigger fired on those).
EARLY_WARNING = True
EARLY_GROUP = 2
EARLY_WINDOW = 5
EARLY_QUARTER = 0.25         # ignore enemies still within this fraction of the vault-to-vault distance from home
RAID_MARGIN = 0              # trigger: an enemy Standard on our side of the middle line. Tested a margin of 4 plus
RAID_NEAR_MINERS = 0         # "within 8 of our Miners": it fired only 1-2 turns earlier vs raiders (we can't see them
                             # sooner) but much earlier vs Python's wandering Standards (lead 10,210 -> 8,107)

BRIGADE_BLOCKED = 1          # a loaded rover blocked this many turns in a row passes its cargo forward
DELIVER_TURNS = 20           # a rover that received brigade cargo heads home with it for up to this many turns
CARRIER_CHAIN_MIN = 0.45     # a Carrier this full passes its load forward to an empty closer Carrier
STANDARD_LOOT_FRAC = 0.80    # a Standard only walks home from war when this full AND no fight is within LOADED_FIGHT_RADIUS
LOOT_MIN_COINS = 15          # minimum coin pile to actively detour and collect
LOOT_GRAB_RADIUS = 4         # max steps for Carriers / non-engaging Standards to detour for coins
EARLY_ARMOR1_TURN = 105      # buy ARMOR 1 from this turn once economy (5+ Miners) is up
EARLY_ARMOR2_TURN = 155      # buy ARMOR 2 from this turn once we have ARMOR2_MIN_STANDARDS
ARMOR2_MIN_STANDARDS = 12
EXPLORE_SCOUT_ON_UNKNOWN = False
EXPLORE_SCOUT_MINERS = 6     # disabled: never delay Miners 5-7 / CARGO 1 for a Scout
# Idle rovers get a job: a rover that did nothing for IDLE_TURNS turns without a reason (next to an enemy, a Carrier
# beside a loaded Miner, a Miner waiting for its Carrier, holding with its group, guarding) is put to work.
USE_IDLE_JOBS = True
IDLE_TURNS = 3
LOADED_FIGHT_RADIUS = 8      # a Standard carrying loot still fights enemies (or stays in battles) this close
                             # 46 turns in a dead end behind enemy Miners they never attacked)
SEARCH_SKIP = 3              # an idle Standard moves on to the next search spot once this close to one
# Cargo rescue: attacks resolve before transfers, so a rover killed this turn can't hand anything over. A loaded rover
# that survives this turn's hits but not another turn of them hands its cargo to an adjacent teammate now (its
# cargo would otherwise drop as coins for the enemy; Carriers hold 180-270).
USE_CARGO_RESCUE = False   # tested: saved 30-75 ore/game but lost fights (214-20 -> 201-33 vs round-2 replicas)
RESCUE_MIN_CARGO = 30        # only worth skipping an attack for at least this much cargo
SLOW_LOG_MS = 100            # log a per-section timing breakdown for turns slower than this
TIME_LIMIT_MS = 170          # stop planning and send what we have (turn limit is 250 ms)
SPAWN_STOP_TURNS = 60        # no new rovers in the last N turns: they can't pay back their cost
RETURN_FRACTION = 0.6        # head home when the tile is empty and cargo is at least this full
MIN_ORE = 5
# End of game: cargo only banks within deposit_range (1) of the vault, i.e. on ~4 tiles, so crowds queue there.
END_MARGIN = 6               # turns of slack when heading home at the end ...
END_PER_LOADED = 3           # ... plus one turn per this many loaded rovers (queue at the deposit tiles)
MIN_COINS = 5
EXTRA_FIGHTERS = 2           # Standards wanted beyond the enemy fighters we've seen in our zone
ARMOR_MAX = 2                # ARMOR levels to buy while fighting
ARMOR_RESERVE = 100          # keep at least this much after buying ARMOR
MIN_MINERS = 2               # below this many Miners, spawn a Miner before anything else
MIN_DEFENCE = 3              # Standards allowed even with few Miners (2 was out-numbered by raids on m02)
MIN_MINERS_LATE = 4          # ... and this many from turn FLOOR_RAISE_TURN
FLOOR_RAISE_TURN = 75
# Mining upgrades. DRILL: +5 ore/turn per level, Miners get 2x (+10, i.e. 20 -> 30 at level 1).
# CARGO: +30 cargo per level, Carriers get 3x (180 -> 270), so a relay needs about a third fewer Carriers.
UPGRADE_PAYBACK = 30         # buy DRILL when the extra ore pays its cost back within this many turns
UPGRADE_RESERVE = 50         # keep at least this much after a mining upgrade
CARGO_CARRIERS = (6, 12, 20) # buy CARGO level n+1 once we have this many Carriers

# How to find hidden mines (we don't use the stored mine positions):
#   "sensor": buy SENSOR level 1 -> every rover senses the tiles next to it, so pathing never steps on a mine
#   "scout":  one Scout walks our half sensing mines (radius 2)
#   "none":   only what we sense by accident
MINE_PLAN = "sensor"
SENSOR_RESERVE = 100         # buy SENSOR once the bank has its cost plus this
MAX_SCOUTS = 1
# Scout opener (scout.py): our first purchase. Clears mines on the Miners' routes, explores unknown maps, learns
# portals, then stands lookout on the enemy's route in. Replaced once if it dies early.
SCOUT_OPENER = False
SCOUT_AFTER_MINERS = 0       # 0 = the very first purchase (your call: everyone after it walks on cleared ground)
                             # first Miner too, but the 70 delayed the opening and cost ~2,000 lead vs Python)
SCOUT_BUYS = 2               # the opener plus one replacement
SCOUT_REPLACE_UNTIL = 150    # no replacement after this turn


class Strategy:
    def __init__(self, world, pather):
        self.w, self.p = world, pather
        self.ffa = FFA_MODE and world.P >= 3
        if self.ffa:                        # 4-player plan: defend and farm, strike the leader late
            global AGGRESSIVE, USE_ESCORTS, USE_RING
            AGGRESSIVE, USE_ESCORTS, USE_RING = False, True, True
        self.combat = Combat(world, pather)
        self.econ = Economy(world, pather)
        self.escorts = Escorts(world, pather, self.econ, self.combat)
        self.econ.escorts = self.escorts
        self.ring = Ring(world, pather, self.econ, self.combat, self.escorts)
        self.raided_at = None        # turn the first enemy Standard was seen on our half (adaptive defence)
        self.warned_at = None        # turn the early warning fired (raiders approaching, not yet on our half)
        self.enemy_track = {}        # enemy Standard id -> (turn, distance to our vault) at its last sighting
        self.approaching = {}        # enemy Standard id -> turn it was last seen approaching empty
        self.scout = Scout(world, pather, self.econ)
        self.deliver = {}            # rover id -> turn until which it carries brigade cargo straight home
        self.front_carriers = set()  # cap mode: Carriers serving the army at the front
        self.front_wait = {}         # Standard id -> turns spent full waiting for a front Carrier
        self.idle = {}               # rover id -> turns in a row it did nothing without a reason
        self.rescuers = set()        # teammates receiving a doomed rover's cargo this turn (they stay put)
        self.last_threat = -10 ** 6  # last turn an enemy Standard was on our half or near our workers (shield mode)
        self.offense = Offense(world, pather, self.econ, self.combat)
        self.scouts_spawned = 0

    def scout_field(self):
        """Cost to the nearest cell on our side that we've never sensed for mines (None when all done)."""
        w = self.w
        others = [w.idx(*v) for p, v in w.vaults.items() if p != w.me]
        rock = ord("#")
        goals = [i for i in range(w.N)
                 if not w.sensed_ever[i] and w.terrain[i] != rock and i not in w.mines
                 and all(w.manhattan(i, w.home_i) <= w.manhattan(i, v) + 2 for v in others)]
        return self.p.field(goals, key="scout") if goals else None

    def update_defence_mode(self):
        """Adaptive defence: switch to full bodyguards + ring the first time an enemy Standard is on our half."""
        w = self.w
        if self.raided_at is None and EARLY_WARNING:
            others = [w.idx(*v) for q, v in w.vaults.items() if q != w.me]
            span = min((w.manhattan(w.home_i, v) for v in others), default=0)
            for e in w.enemies:
                if e.cls != FIGHTER:
                    continue
                d = w.manhattan(e.i, w.home_i)
                prev = self.enemy_track.get(e.id)
                away = min(w.manhattan(e.i, v) for v in others) if others else 0
                if (prev is not None and w.turn - prev[0] <= 3 and d < prev[1] and e.cargo == 0
                        and away > EARLY_QUARTER * span):
                    self.approaching[e.id] = w.turn
                self.enemy_track[e.id] = (w.turn, d)
            self.approaching = {k: t for k, t in self.approaching.items() if w.turn - t <= EARLY_WINDOW}
            if len(self.approaching) >= EARLY_GROUP and self.warned_at is None:
                # warning only: pair the Standards we already have with Miners, buy nothing yet (switching on the
                # full defence here cost ~1,400 lead vs the raider: earlier Standards, smaller economy)
                self.warned_at = w.turn
                log("t%d: early warning, %d empty enemy Standards approaching %s: guards to their Miners" % (
                    w.turn, len(self.approaching), sorted(self.approaching)))
        if self.raided_at is None:
            others = [w.idx(*v) for q, v in w.vaults.items() if q != w.me]
            miners = [r.i for r in w.my_rovers if r.cls == "MINER"]
            for e in w.enemies:
                if e.cls != FIGHTER:
                    continue
                near_line = all(w.manhattan(e.i, w.home_i) < w.manhattan(e.i, v) + RAID_MARGIN for v in others)
                near_miner = RAID_NEAR_MINERS > 0 and any(w.manhattan(e.i, m) <= RAID_NEAR_MINERS for m in miners)
                if near_line or near_miner:
                    self.raided_at = w.turn
                    log("t%d: enemy Standard %d on our half at %s: full defence on" % (w.turn, e.id, w.xy(e.i)))
                    break
        full = self.raided_at is not None or not ADAPTIVE_DEFENCE
        self.escorts.always = full or self.warned_at is not None
        self.escorts.buy_calm = full                # buy Standards for quiet fields only in full defence
        self.ring.enabled = full

    def enemy_field(self):
        """Path cost from the enemy vaults' deposit tiles (their view: no turret avoidance, portals included)."""
        w = self.w
        r = w.cfg["deposit_range"]
        goals = []
        for q, (vx, vy) in w.vaults.items():
            if q == w.me:
                continue
            v = w.idx(vx, vy)
            goals += [i for i in w.disc(v, r + 1) if i != v and w.manhattan(i, v) <= r and w.terrain[i] != ord("#")]
        return self.p.field(goals, avoid_turrets=False, key="enemy-home", use_crowd=False) if goals else None

    def doorway_field(self):
        """Cells 2-3 tiles from the vault: where empty rovers wait instead of blocking the deposit tiles."""
        w = self.w
        goals = [i for i in w.disc(w.home_i, 4) if 2 <= w.manhattan(i, w.home_i) <= 3
                 and w.terrain[i] != ord("#") and i not in w.mines]
        return self.p.field(goals, key="doorway") if goals else None

    def hand_in(self, o, deposit_set):
        """Transfers resolve after movement and before deposits: a loaded rover that hasn't acted and ends next to
        a teammate ending on a deposit tile gives it the cargo, which is banked this same turn."""
        w = self.w
        receivers = [x for x in w.my_rovers if o.final[x.id] in deposit_set]
        if not receivers:
            return
        for r in w.my_rovers:
            if not o.free(r) or r.cargo <= 0 or o.final[r.id] in deposit_set:
                continue
            for x in sorted(receivers, key=lambda x: -(w.cap(x) - o.expected_cargo(x))):
                if x.id != r.id and o.transfer(r, x):
                    break

    def carrier_chain(self, o, home_static, deposit_set):
        """Dynamic Carrier chain/tree forward relay and Standard loot hand-off.
        - A Standard carrying loot next to a friendly Carrier with room hands its loot over so it stays light.
        - A loaded Carrier adjacent to a Carrier strictly closer to the vault either consolidates onto a returning
          Carrier or swaps roles with an empty closer Carrier, cutting round-trip times and banking ore sooner."""
        w = self.w
        rng = w.cfg["transfer_range"]
        carriers = [c for c in w.my_rovers if c.cls == "CARRIER" and o.final[c.id] not in deposit_set]
        # 1. Standards carrying cargo hand off to any adjacent closer Carrier with room (keep fighters empty)
        for r in w.my_rovers:
            if r.cls != FIGHTER or not o.free(r) or r.id in o.receiving or o.final[r.id] in deposit_set:
                continue
            have = o.cargo_after_pickup(r) + o.delta.get(r.id, 0)
            if have < LOOT_MIN_COINS:
                continue
            here = home_static[o.final[r.id]]
            cands = [c for c in carriers if c.id != r.id
                     and w.manhattan(o.final[r.id], o.final[c.id]) <= rng
                     and home_static[o.final[c.id]] < here
                     and w.cap(c) - o.expected_cargo(c) > 0]
            for c in sorted(cands, key=lambda c: (home_static[o.final[c.id]], -(w.cap(c) - o.expected_cargo(c)))):
                if o.transfer(r, c):
                    if o.expected_cargo(c) >= w.cap(c) * 0.65:
                        self.deliver[c.id] = w.turn + DELIVER_TURNS
                    break

        # 2. Carrier-to-Carrier forward relay along the tree toward the vault (outermost first)
        for r in sorted(carriers, key=lambda c: (-home_static[o.final[c.id]], c.id)):
            if not o.free(r) or r.id in o.receiving:
                continue
            have = o.cargo_after_pickup(r) + o.delta.get(r.id, 0)
            if have <= 0:
                continue
            here = home_static[o.final[r.id]]
            endgame = w.turns_left() <= here + w.end_margin + 2
            cands = [x for x in carriers if x.id != r.id
                     and w.manhattan(o.final[r.id], o.final[x.id]) <= rng
                     and home_static[o.final[x.id]] < here
                     and w.cap(x) - o.expected_cargo(x) > 0]
            for x in sorted(cands, key=lambda x: (home_static[o.final[x.id]], -(w.cap(x) - o.expected_cargo(x)))):
                hx = home_static[o.final[x.id]]
                x_exp = o.expected_cargo(x)
                x_room = w.cap(x) - x_exp
                x_returning = x.id in self.deliver or x_exp >= w.cap(x) * 0.35 or hx <= 4
                can_swap = x_room >= have and (have >= w.cap(r) * CARRIER_CHAIN_MIN or r.id in self.deliver or endgame)
                if (x_returning or can_swap) and o.transfer(r, x):
                    if o.expected_cargo(x) >= w.cap(x) * 0.65 or hx <= 8 or endgame:
                        self.deliver[x.id] = w.turn + DELIVER_TURNS
                    break

    def brigade(self, o, home_static):
        """Jam breaker (bucket brigade): a loaded rover that couldn't move hands its cargo to an adjacent teammate
        closer to the vault with room; that teammate is then sent home to deliver. Transfers resolve after movement,
        so cargo moves forward through a jam even when nobody can move (m02 seat 1: from turn ~105 to 175, Carriers
        with 180 ore sat behind empty teammates in the corridor and the bank grew ~1 ore per turn)."""
        w = self.w
        for r in sorted(w.my_rovers, key=lambda r: -home_static[o.final[r.id]]):    # back of the queue first
            if not o.free(r) or r.cargo <= 0 or w.blocked.get(r.id, 0) < BRIGADE_BLOCKED:
                continue
            here = home_static[o.final[r.id]]
            cands = [x for x in w.my_rovers if x.id != r.id and x.cls != "SCOUT"
                     and w.manhattan(o.final[r.id], o.final[x.id]) <= w.cfg["transfer_range"]
                     and home_static[o.final[x.id]] < here and w.cap(x) - o.expected_cargo(x) > 0]
            for x in sorted(cands, key=lambda x: (home_static[o.final[x.id]], -(w.cap(x) - o.expected_cargo(x)))):
                if o.transfer(r, x):
                    self.deliver[x.id] = w.turn + DELIVER_TURNS
                    break

    def rescue_cargo(self, o):
        """A loaded rover that will die next turn (survives the hits of the enemies next to it now, but not twice)
        gives its cargo to the adjacent teammate with the most room and the fewest enemies next to it."""
        w, c = self.w, self.combat
        rng = w.cfg["transfer_range"]
        self.rescuers = set()
        for r in w.my_rovers:
            if r.cargo < RESCUE_MIN_CARGO or not o.free(r):
                continue
            dmg = sum(c.atk[e.id] for e in c.adjacent.get(r.id, []))
            if dmg <= 0 or not (dmg < r.hp <= 2 * dmg):
                continue                            # safe for now, or already dying this turn (too late)
            friends = [x for x in w.my_rovers if x.id != r.id and w.manhattan(x.i, r.i) <= rng
                       and w.cap(x) - o.expected_cargo(x) > 0]
            friends.sort(key=lambda x: (sum(c.atk[e.id] for e in c.adjacent.get(x.id, [])) >= x.hp,
                                        len(c.adjacent.get(x.id, [])), -(w.cap(x) - o.expected_cargo(x))))
            for x in friends:
                if o.transfer(r, x):
                    self.rescuers.add(x.id)
                    break

    def count_idle(self, o, hunt_plan, escorting, ringing):
        """After this turn's orders: count turns each rover did nothing without a reason."""
        w = self.w
        rng = w.cfg["transfer_range"]
        alive = set()
        for r in w.my_rovers:
            alive.add(r.id)
            # holding at a rally point only counts while it's short: Standards waited 28-38 turns near the enemy
            reason = (not o.free(r) or r.id in self.combat.engaging or r.id in escorting or r.id in ringing
                      or r.id in self.front_carriers or r.id in self.front_wait
                      or r.id in self.econ.waiting
                      or any(w.manhattan(r.i, e.i) <= 1 for e in w.enemies)
                      or (r.cls == "CARRIER" and any(m.cls in ("MINER", FIGHTER) and m.cargo > 0
                                                     and w.manhattan(m.i, r.i) <= rng for m in w.my_rovers)))
            self.idle[r.id] = 0 if reason else self.idle.get(r.id, 0) + 1
        self.idle = {k: v for k, v in self.idle.items() if k in alive}

    def search_spots(self):
        """Where enemy Miners likely are: enemy workers seen in the last 30 turns, else the mirror images of our best
        fields on an enemy's side (maps are symmetric), outside their turret's range."""
        w = self.w
        tr = w.cfg["turret_range"] + 1
        vaults = [w.idx(*v) for q, v in w.vaults.items() if q != w.me]
        spots = [r.i for t, r in w.enemy_seen.values() if r.cls in ("MINER", "CARRIER") and w.turn - t <= 30
                 and all(w.manhattan(r.i, v) > tr for v in vaults)]
        if not spots:
            for f in self.econ.fields[:6]:
                for m in w.mirrors(f.anchor):
                    if (w.terrain[m] != ord("#") and all(w.manhattan(m, v) > tr for v in vaults)
                            and any(w.manhattan(m, v) < w.manhattan(m, w.home_i) for v in vaults)):
                        spots.append(m)
        return spots

    def idle_job(self, r, home_field, ore_field):
        """A useful job for a rover that has been idle without a reason (None: nothing better to do)."""
        w = self.w
        if r.cls == FIGHTER:
            if r.cargo >= w.cap(r) * STANDARD_LOOT_FRAC and not any(
                    w.manhattan(r.i, e.i) <= LOADED_FIGHT_RADIUS for e in w.enemies):
                return home_field                   # bring full loot home when the area is clear
            # Discover any seen portal on our half whose exit we still don't know
            others = [w.idx(*v) for q, v in w.vaults.items() if q != w.me]
            unk_portals = [i for i in range(w.N) if w.terrain[i] == ord("P") and i not in w.portal_exit
                           and all(w.manhattan(i, w.home_i) < w.manhattan(i, v) + 4 for v in others)]
            if unk_portals:
                pf = self.p.field(unk_portals, key=("unk-portal", len(unk_portals)))
                if pf[r.i] < (1 << 29):
                    return pf
            if CAP_MODE and CAP_HOLD and not self.combat.attack_mode and w.turn >= SHIELD_FROM:
                return None                         # cap mode: no lone raids, the front branch places it
            if MINING_ARMY and not self.combat.attack_mode:
                return None                         # mining army: no lone raids, it mines near our Miners
            spots = [q for q in self.search_spots() if w.manhattan(q, r.i) > SEARCH_SKIP]
            return self.p.field(spots, key=("search", tuple(sorted(spots)))) if spots else None
        if r.cls == "MINER":
            return ore_field if r.cargo < w.cap(r) else home_field
        if r.cls == "CARRIER":
            if r.cargo > 0:
                return home_field
            loaded = [m for m in w.my_rovers if m.cls == "MINER" and m.cargo > 0]
            if not loaded:
                return None
            m = max(loaded, key=lambda m: (m.cargo, -m.id))
            goals = [n for _d, n in w.neighbors(m.i) if w.terrain[n] != ord("#") and n not in w.mines]
            return self.p.field(goals, key=("idle-carrier", m.id)) if goals else None
        return None

    def deposit_cells(self):
        w = self.w
        r = w.cfg["deposit_range"]
        out = []
        for i in w.disc(w.home_i, r + 1):
            if i != w.home_i and w.manhattan(i, w.home_i) <= r and w.terrain[i] != ord("#"):
                out.append(i)
        return out

    # ------------------------------------------------------------------ spending
    def army_target(self):
        want = 0
        for t0, k in (CAP_ARMY_PLAN if CAP_MODE else MINING_ARMY_PLAN if MINING_ARMY else ARMY_PLAN):
            if self.w.turn >= t0:
                want = k
        if CAP_MODE:
            w = self.w
            workers = sum(1 for r in w.my_rovers if r.cls != FIGHTER)
            want = min(want, w.cfg["max_rovers"] - workers)
        return want

    def cap_attack_ok(self):
        """Cap mode: attack only with a clear numbers edge and matched weapons; keep going while still ahead."""
        w = self.w
        ours = sum(1 for r in w.my_rovers if r.cls == FIGHTER)
        theirs = self.enemy_army_seen()
        if any(w.levels[u] < self.enemy_level(u) for u in ("WEAPON", "ARMOR")):
            return False
        if self.combat.attack_mode:                 # already attacking: hysteresis
            return ours >= CAP_ATTACK_MIN * 0.6 and ours >= CAP_KEEP_RATIO * theirs
        return ours >= CAP_ATTACK_MIN and ours >= CAP_ATTACK_RATIO * theirs

    def front(self):
        """Cap mode: the point the army holds, a few steps from our busiest field towards the enemy (per turn)."""
        w = self.w
        if getattr(self, "_front_turn", None) == w.turn:
            return self._front
        self._front_turn, self._front = w.turn, None
        best = None
        for f in self.econ.fields:
            k = len(self.econ.group.get(f.fid, {}).get("miners", [])) if hasattr(self.econ, "group") else 0
            if k and (best is None or k > best[0]):
                best = (k, f.anchor)
        if best is None:
            return None
        ef = self.enemy_field()
        i = best[1]
        if ef is not None:
            for _ in range(CAP_FRONT_STEPS):
                steps = self.p.steps(i, ef, avoid_turrets=False)
                if not steps:
                    break
                nxt = min(steps, key=lambda s: ef[s[3]])[3]
                if ef[nxt] >= ef[i]:
                    break
                i = nxt
        self._front = i
        return i

    def center_ore_field(self, avoid):
        """Idle Standards mine contested / central fields from turn 95 so we contest and harvest mid-map ore early."""
        w = self.w
        if getattr(self, "_cof_turn", None) == w.turn:
            return self._cof
        self._cof_turn, self._cof = w.turn, None
        rock = ord("#")
        tr = w.cfg["turret_range"]
        others = [w.idx(*v) for q, v in w.vaults.items() if q != w.me]
        goals = []
        for f in self.econ.fields:
            if f.total <= 0 or not (f.contested or abs(f.dist - f.enemy_d) <= 4):
                continue
            for c in f.cells:
                if (w.ore[c] >= MIN_ORE and w.terrain[c] != rock and c not in w.mines
                        and c not in avoid and all(w.manhattan(c, v) > tr + 1 for v in others)):
                    goals.append(c)
        if goals:
            self._cof = self.p.field(goals, key=("center-ore", len(goals)))
        return self._cof

    def army_ore_field(self, avoid):
        """Mining army: ore on our half within ARMY_MINE_RADIUS of one of our Miners (else anywhere on our half)."""
        w = self.w
        if getattr(self, "_aof_turn", None) == w.turn:
            return self._aof
        self._aof_turn, self._aof = w.turn, None
        others = [w.idx(*v) for q, v in w.vaults.items() if q != w.me]
        miners = [m.i for m in w.my_rovers if m.cls == "MINER"]
        rock = ord("#")
        ours = [i for i in range(w.N) if w.ore[i] >= MIN_ORE and w.terrain[i] != rock and i not in w.mines
                and i not in avoid and all(w.manhattan(i, w.home_i) < w.manhattan(i, v) for v in others)]
        near = [i for i in ours if any(w.manhattan(i, m) <= ARMY_MINE_RADIUS for m in miners)]
        goals = near or ours
        if goals:
            self._aof = self.p.field(goals, key=("army-ore", len(goals), len(near) > 0))
        return self._aof

    def pick_front_carriers(self):
        """Cap mode: keep up to FRONT_CARRIERS Carriers at the front while the army holds it (emptiest, nearest)."""
        w = self.w
        alive = {r.id: r for r in w.my_rovers}
        holding = (CAP_MODE and CAP_HOLD and FRONT_CARRIERS > 0 and w.turn >= SHIELD_FROM
                   and not self.combat.attack_mode and self.front() is not None)
        if not holding:
            # release, but a loaded one finishes its trip home first
            self.front_carriers = {i for i in self.front_carriers if i in alive and alive[i].cargo > 0}
            return set(self.front_carriers)
        self.front_carriers = {i for i in self.front_carriers if i in alive}
        carriers = [r for r in w.my_rovers if r.cls == "CARRIER"]
        if len(carriers) >= FRONT_CARRIER_MIN:
            fr = self.front()
            free = sorted((r for r in carriers if r.id not in self.front_carriers),
                          key=lambda r: (r.cargo > 0, w.manhattan(r.i, fr), r.id))
            while len(self.front_carriers) < FRONT_CARRIERS and free:
                self.front_carriers.add(free.pop(0).id)
        return set(self.front_carriers)

    def front_carrier(self, o, r, home_field):
        """A front Carrier: beside the most loaded Standard near the front; home when (nearly) full."""
        w = self.w
        cap = w.cap(r)
        endgame = w.turns_left() <= home_field[r.i] + w.end_margin
        if r.cargo > 0 and (endgame or r.cargo >= cap * 0.85 or self.combat.attack_mode):
            return home_field
        fr = self.front()
        if fr is None and r.cargo > 0:
            return home_field
        if endgame or fr is None:
            return None
        rng = w.cfg["transfer_range"]
        army = [s for s in w.my_rovers if s.cls == FIGHTER and w.manhattan(s.i, fr) <= CAP_FRONT_RADIUS + 2]
        loaded = sorted((s for s in army if s.cargo > 0), key=lambda s: (-s.cargo, s.id))
        if loaded:
            s = loaded[0]
            if w.manhattan(r.i, s.i) <= rng:
                return None                         # beside it: wait for the hand-over
            goals = [n for _d, n in w.neighbors(s.i) if w.terrain[n] != ord("#") and n not in w.mines]
            quiet = [g for g in goals if w.ore[g] == 0]
            goals = quiet or goals
            return self.p.field(sorted(goals), key=("front-carrier", s.id)) if goals else None
        if w.manhattan(r.i, fr) <= 2:
            return None
        goals = [i for i in w.disc(fr, 2) if w.manhattan(i, fr) <= 2 and w.terrain[i] != ord("#")
                 and i not in w.mines and w.ore[i] == 0]
        return self.p.field(goals, key=("front-wait", fr)) if goals else None

    def front_field(self, taken):
        """Ore within CAP_FRONT_RADIUS of the front (not already someone's tile), else the front itself."""
        w = self.w
        fr = self.front()
        if fr is None:
            return None
        cells = [i for i in w.disc(fr, CAP_FRONT_RADIUS) if w.manhattan(i, fr) <= CAP_FRONT_RADIUS
                 and w.terrain[i] != ord("#") and i not in w.mines]
        ore = [i for i in cells if w.ore[i] >= MIN_ORE and i not in taken]
        goals = ore or [i for i in cells if w.manhattan(i, fr) <= 1]
        return self.p.field(goals, key=("front", fr, len(ore) > 0)) if goals else None

    def spend_aggressive(self, o):
        """Aggressive mode: economy first, early ARMOR & exploration Scout on unknown maps, then army & upgrades."""
        w = self.w
        if w.turns_left() <= SPAWN_STOP_TURNS:
            self.mining_upgrades(o)
            return
        n = {k: sum(1 for r in w.my_rovers if r.cls == k) for k in ("STANDARD", "MINER", "CARRIER")}
        if n["MINER"] < (MIN_MINERS if w.turn < FLOOR_RAISE_TURN else MIN_MINERS_LATE):
            o.spawn("MINER")
            return
        if (EXPLORE_SCOUT_ON_UNKNOWN and not w.map_known and self.scouts_spawned == 0
                and n["MINER"] >= EXPLORE_SCOUT_MINERS and w.turn < 100
                and not any(r.cls == "SCOUT" for r in w.my_rovers)):
            if o.spawn("SCOUT"):
                self.scouts_spawned += 1
            return                                  # 1 cheap Scout maps all corners & portals on unknown maps
        if EARLY_SENSOR_TURN and w.turn >= EARLY_SENSOR_TURN and w.levels["SENSOR"] == 0 and n["MINER"] >= 3:
            if not o.upgrade("SENSOR"):
                return                              # save for it: these maps have twice the mines
        if AGG_MATCH_WEAPONS and n["MINER"] >= MATCH_MIN_MINERS:
            max_match = 1 if n["STANDARD"] < 6 else (2 if n["STANDARD"] < 10 else w.cfg["max_level"])
            behind = [u for u in ("WEAPON", "ARMOR") if w.levels[u] < min(max_match, self.enemy_level(u))]
            if behind:
                if not o.upgrade(behind[0]):
                    return                          # save: matching their weapons comes before more Standards
        if (w.levels["ARMOR"] == 0 and n["MINER"] >= 5
                and w.turn >= EARLY_ARMOR1_TURN):
            if not o.upgrade("ARMOR"):
                return                              # +40% HP across all rovers once economy is up (150 ore)
        if w.levels["WEAPON"] == 0 and n["STANDARD"] >= 4 and w.turn >= EARLY_ARMOR1_TURN:
            if not o.upgrade("WEAPON"):
                return                              # +50% Standard attack once 4+ Standards are out (150 ore)
        if w.levels["ARMOR"] < 2 and w.turn >= EARLY_ARMOR2_TURN and n["STANDARD"] >= ARMOR2_MIN_STANDARDS:
            if not o.upgrade("ARMOR"):
                return                              # second HP upgrade (300 ore)
        target = self.army_target()
        if n["STANDARD"] < target:
            o.spawn("STANDARD")
            if not (CAP_MODE and w.turn >= ARMY_UPGRADES_FROM and n["STANDARD"] >= CAP_UPGRADE_SHARE * target):
                return
        if w.turn >= ARMY_UPGRADES_FROM:
            maxlv = w.cfg["max_level"]
            order = sorted(("WEAPON", "ARMOR"), key=lambda u: (w.levels[u], u != "WEAPON"))
            for up in order:
                lv = w.levels[up]
                if lv < maxlv:
                    if not o.upgrade(up) and o.budget < w.stats.upgrade_cost(lv + 1):
                        return                      # save up for it
                    break
        if MINE_PLAN == "sensor" and w.levels["SENSOR"] == 0 and o.budget >= w.stats.upgrade_cost(1) + SENSOR_RESERVE:
            o.upgrade("SENSOR")
        self.mining_upgrades(o)
        if CAP_MODE and w.turn >= CAP_WORKERS_FROM and n["MINER"] + n["CARRIER"] >= CAP_WORKERS + len(self.front_carriers):
            return                                  # workers are full: the rest is banked (or buys Standards)
        o.spawn(self.econ.spawn_choice() if USE_RELAY else "MINER")

    def enemy_level(self, up):
        w = self.w
        return max((info["levels"].get(up, 0) for q, info in w.players.items() if q != w.me), default=0)

    def enemy_army_seen(self):
        """Enemy Standards seen in the last ENEMY_ARMY_MEMORY turns (distinct ids; a rough size of their army)."""
        w = self.w
        return sum(1 for t, r in w.enemy_seen.values() if r.cls == FIGHTER and w.turn - t <= ENEMY_ARMY_MEMORY)

    def army_ready(self):
        """Attack only when our WEAPON/ARMOR match theirs and our Standards >= their army as last seen."""
        w = self.w
        if not ATTACK_WHEN_READY or w.turn >= ATTACK_LATEST:
            return True
        if any(w.levels[u] < self.enemy_level(u) for u in ("WEAPON", "ARMOR")):
            return False
        ours = sum(1 for r in w.my_rovers if r.cls == FIGHTER)
        return ours >= self.enemy_army_seen()

    def update_threat(self):
        """Shield mode: remember the last turn an enemy Standard was on our half or within 6 of our workers."""
        w = self.w
        others = [w.idx(*v) for q, v in w.vaults.items() if q != w.me]
        workers = [r.i for r in w.my_rovers if r.cls in ("MINER", "CARRIER")]
        for e in w.enemies:
            if e.cls != FIGHTER:
                continue
            if (all(w.manhattan(e.i, w.home_i) < w.manhattan(e.i, v) for v in others)
                    or any(w.manhattan(e.i, m) <= 6 for m in workers)):
                self.last_threat = w.turn
                return

    def shield_may_raid(self):
        """Raid only when it's been quiet at home and our army is at least what we've seen of theirs."""
        w = self.w
        ours = sum(1 for r in w.my_rovers if r.cls == FIGHTER)
        return SHIELD_RAID and w.turn - self.last_threat >= QUIET_TURNS and ours >= self.enemy_army_seen()

    def station(self):
        """Where the army waits: on the enemy's approach to the field with the most of our Miners (cached per turn)."""
        w = self.w
        if getattr(self, "_station_turn", None) == w.turn:
            return self._station
        self._station_turn, self._station = w.turn, None
        best = None
        for f in self.econ.fields:
            k = len(self.econ.group.get(f.fid, {}).get("miners", [])) if hasattr(self.econ, "group") else 0
            if k and (best is None or k > best[0]):
                best = (k, f.anchor)
        ef = self.enemy_field()
        if best is not None and ef is not None:
            self._station = self.ring.walk_out(best[1], ef)
        elif best is not None:
            self._station = best[1]
        return self._station

    def station_field(self):
        w = self.w
        st = self.station()
        if st is None:
            return None
        goals = [i for i in w.disc(st, STATION_RADIUS) if w.manhattan(i, st) <= STATION_RADIUS
                 and w.terrain[i] != ord("#") and i not in w.mines]
        return self.p.field(goals, key=("station", st)) if goals else None

    def leader(self):
        """The richest opponent still alive (4-player strike target)."""
        w = self.w
        best, bank = None, -1
        for q, info in w.players.items():
            if q != w.me and info.get("alive", True) and info.get("bank", 0) > bank:
                best, bank = q, info.get("bank", 0)
        return best

    def match_weapons(self, o):
        """Buy WEAPON/ARMOR up to the strongest opponent's levels (their levels come every turn)."""
        w = self.w
        for up in ("WEAPON", "ARMOR"):
            top = max((info["levels"].get(up, 0) for q, info in w.players.items() if q != w.me), default=0)
            if w.levels[up] < top and o.upgrade(up):
                return True
        return False

    def march_field(self):
        """Attack phase, nothing in sight: march on the enemy's base area, just outside their turret's range."""
        w = self.w
        tr = w.cfg["turret_range"]
        lo, hi = MARCH_RING
        target = getattr(self.combat, "attack_owner", None)
        goals = [i for q, v in w.vaults.items() if q != w.me and (target is None or q == target)
                 for i in w.disc(w.idx(*v), tr + hi)
                 if tr + lo <= w.manhattan(i, w.idx(*v)) <= tr + hi and w.terrain[i] != ord("#") and i not in w.mines]
        return self.p.field(goals, key="march") if goals else None

    def spend(self, o):
        w, c = self.w, self.combat
        if AGGRESSIVE:
            self.spend_aggressive(o)
            return
        if w.turns_left() <= SPAWN_STOP_TURNS:
            self.mining_upgrades(o)                 # payback check decides if it's still worth it
            return
        have_scout = any(r.cls == "SCOUT" for r in w.my_rovers)
        n_miners = sum(1 for r in w.my_rovers if r.cls == "MINER")
        if SCOUT_OPENER and self.scouts_spawned == 0 and not have_scout and n_miners >= SCOUT_AFTER_MINERS:
            if o.spawn("SCOUT"):                    # early purchase (70)
                self.scouts_spawned += 1
                return
        # economy floor: without Miners there is no income (Carriers can't mine), so Miners come before
        # Standards and upgrades; if we can't afford one yet, save up for it
        miners = sum(1 for r in w.my_rovers if r.cls == "MINER")
        standards_now = sum(1 for r in w.my_rovers if r.cls == FIGHTER)
        if self.raided_at is not None and standards_now == 0 and miners >= MIN_MINERS:
            o.spawn("STANDARD")                     # raided with no defender left: stop feeding Miners to raiders
            return                                  # (m14: every new Miner died, 0 Standards from turn 125 on)
        if miners < (MIN_MINERS if w.turn < FLOOR_RAISE_TURN else MIN_MINERS_LATE):
            o.spawn("MINER")
            return
        if (SCOUT_OPENER and not have_scout and 0 < self.scouts_spawned < SCOUT_BUYS
                and w.turn <= SCOUT_REPLACE_UNTIL):
            if o.spawn("SCOUT"):                    # our Scout died early: one replacement
                self.scouts_spawned += 1
                return
        # raids have started: ARMOR level 1 first (+40 HP for every rover; raiders had 140-180 HP vs our 100).
        # Save up for it before buying more Standards.
        if self.raided_at is not None and w.levels["ARMOR"] == 0 and standards_now >= MIN_DEFENCE:
            if not o.upgrade("ARMOR"):              # only once we have defenders: saving for it with none left
                return                              # starved m14 of Standards for 175 turns
        alert, deaths = c.alert(), c.recent_deaths(10)
        fighting = alert > 0 or deaths >= 2
        lv = w.levels["ARMOR"]
        if fighting and lv < ARMOR_MAX and w.bank >= w.stats.upgrade_cost(lv + 1) + ARMOR_RESERVE:
            o.upgrade("ARMOR")
        if FFA_MATCH_WEAPONS and (fighting or self.raided_at is not None):
            self.match_weapons(o)
        if MINE_PLAN == "sensor" and w.levels["SENSOR"] == 0 and w.bank >= w.stats.upgrade_cost(1) + SENSOR_RESERVE:
            o.upgrade("SENSOR")
        self.mining_upgrades(o)
        if MINE_PLAN == "scout" and self.scouts_spawned < MAX_SCOUTS and not any(r.cls == "SCOUT" for r in w.my_rovers):
            if o.spawn("SCOUT"):
                self.scouts_spawned += 1
                return
        standards = sum(1 for r in w.my_rovers if r.cls == FIGHTER)
        # defence is capped by the economy it protects: Standards <= Miners (x1.5 with the ring), at least MIN_DEFENCE
        defence_cap = max(MIN_DEFENCE, miners) + (2 * len(self.ring.posts) if USE_RING else 0)
        if fighting and standards < min(alert + EXTRA_FIGHTERS, defence_cap):
            want = "STANDARD"
        elif USE_ESCORTS and USE_RELAY and self.escorts.short_threat > 0 and standards < defence_cap:
            want = "STANDARD"                       # guard for a Miner on a threatened field: first
        elif (USE_OFFENSE and self.offense.wanted() > 0 and standards < defence_cap + STRIKE_SIZE
              and self.econ.spawn_choice() == "MINER"):
            want = "STANDARD"                       # strike group, on top of the defence cap, after the relay's needs
        elif (USE_RING and self.ring.short > 0 and standards < defence_cap
              and self.econ.spawn_choice() == "MINER"):
            want = "STANDARD"                       # ring: right after threatened guards, once the relay has its Carriers
        elif (USE_ESCORTS and USE_RELAY and getattr(self.escorts, "buy_calm", True) and self.escorts.short > 0
              and standards < defence_cap
              and self.econ.spawn_choice() == "MINER"):
            want = "STANDARD"                       # guards for quiet fields once the relay has its Carriers
        else:
            want = self.econ.spawn_choice() if USE_RELAY else "MINER"
        o.spawn(want)

    def mining_upgrades(self, o):
        """DRILL when its extra ore pays it back quickly; CARGO once we run enough Carriers."""
        w = self.w
        maxlv = w.cfg["max_level"]
        lv = w.levels["DRILL"]
        if lv < maxlv:
            cost = w.stats.upgrade_cost(lv + 1)
            nxt = dict(w.levels)
            nxt["DRILL"] = lv + 1
            gain = sum(w.stats.mine_rate(r.cls, nxt) - w.stats.mine_rate(r.cls, w.levels)
                       for r in w.my_rovers if r.cls == "MINER" or r.id in self.escorts.assign)
            if gain > 0:
                payback = cost / float(gain)
                if payback <= UPGRADE_PAYBACK and w.turns_left() >= 3 * payback and o.budget >= cost + UPGRADE_RESERVE:
                    if o.upgrade("DRILL"):
                        return
        lv = w.levels["CARGO"]
        carriers = sum(1 for r in w.my_rovers if r.cls == "CARRIER")
        if lv < min(maxlv, len(CARGO_CARRIERS)) and carriers >= CARGO_CARRIERS[lv] and w.turns_left() > 80:
            cost = w.stats.upgrade_cost(lv + 1)
            if o.budget >= cost + UPGRADE_RESERVE:
                o.upgrade("CARGO")

    # ------------------------------------------------------------------ turn
    def mark(self, name):
        """Debug timing: elapsed ms at named points of the turn (logged when a turn is slow)."""
        self.marks.append((name, self.w.elapsed_ms()))

    def play(self, o):
        w, p, c = self.w, self.p, self.combat
        self.marks = []
        by_id = w.rover_by_id
        self.front_wait = {k: v for k, v in self.front_wait.items() if k in by_id and by_id[k].cargo >= w.cap(by_id[k])}
        if SHIELD_MODE:
            self.update_threat()
        c.attack_mode = (AGGRESSIVE and w.turn >= ATTACK_FROM and w.turns_left() > SPAWN_STOP_TURNS // 2
                         and self.army_ready() and (not SHIELD_MODE or self.shield_may_raid())
                         and (not CAP_MODE or self.cap_attack_ok()))
        c.attack_owner = (self.leader() if self.ffa and w.turn >= FFA_STRIKE_FROM
                          and w.turns_left() > SPAWN_STOP_TURNS // 2 else None)
        c.begin_turn()
        self.update_defence_mode()
        self.mark('begin')
        loaded = sum(1 for r in w.my_rovers if r.cargo > 0)
        w.end_margin = END_MARGIN + loaded // END_PER_LOADED
        deposit = self.deposit_cells()
        deposit_set = set(deposit)
        home_field = p.field(deposit, key="home")
        if USE_RELAY:
            self.econ.death_log = [d for d in self.econ.death_log if w.turn - d[0] <= 60] + [
                d for d in c.deaths if d[0] == w.turn]
            self.econ.analyse(p.field(deposit, key="home-static", use_crowd=False),
                              self.enemy_field(), self.econ.death_log)
            self.econ.reserved = self.pick_front_carriers()
            self.econ.update_assignments()
            self.mark('econ')
            # the ring picks its Standards first (it stops raiders before they reach anyone), then the bodyguards
            if USE_RING:
                self.ring.update(self.enemy_field(), exclude=set(self.offense.strike) if USE_OFFENSE else ())
                self.mark('ring')
                c.ring_posts, c.ring_radius = self.ring.posts, RING_LEASH
            if USE_OFFENSE:
                self.offense.update(taken=set(self.ring.assign) if USE_RING else set())
            if USE_ESCORTS:
                self.escorts.update(exclude=(set(self.ring.assign) if USE_RING else set())
                                    | (self.offense.members() if USE_OFFENSE else set()))

        self.spend(o)
        self.mark('spend+escorts')
        if USE_CARGO_RESCUE:
            self.rescue_cargo(o)                    # before attacks: a doomed rover hands its loot over first
        c.plan_attacks(o)
        o.enemy_cells -= c.killed_cells             # killed enemies vacate their tiles in step 2 (coins drop)
        self.mark('attacks')
        p.pin([r.i for r in w.my_rovers if not o.free(r)])   # attackers hold their tiles: path around them

        start_cells = {r.i for r in w.my_rovers}
        unsafe = c.unsafe_cells()
        self.mark('unsafe')
        rock = ord("#")
        tr = w.cfg["turret_range"]
        others = [w.idx(*v) for q, v in w.vaults.items() if q != w.me]
        home_static = p.field(deposit, key="home-static", use_crowd=False)

        def targets(avoid):
            out = [i for i in range(w.N)
                   if w.ore[i] >= MIN_ORE and w.terrain[i] != rock and i not in w.mines
                   and i not in start_cells and i not in avoid]
            out += [i for i in range(w.N)
                    if w.coins[i] >= MIN_COINS and w.coins_seen[i] == w.turn and i not in start_cells and i not in avoid]
            return out

        goals = targets(unsafe) or targets(set())
        ore_field = p.field(goals, key="ore")
        loot_all_goals = sorted({
            i for i in range(w.N)
            if ((i in c.killed_loot and c.killed_loot[i] >= LOOT_MIN_COINS)
                or (w.coins[i] >= LOOT_MIN_COINS and w.coins_seen[i] == w.turn and i not in start_cells))
            and w.terrain[i] != rock and i not in w.mines
            and all(w.manhattan(i, v) > tr for v in c.enemy_vaults)
        })
        loot_safe_goals = [i for i in loot_all_goals if i not in unsafe]
        loot_field_safe = p.field(loot_safe_goals, key=("loot-safe", tuple(loot_safe_goals))) if loot_safe_goals else None
        loot_field_all = (loot_field_safe if len(loot_safe_goals) == len(loot_all_goals)
                          else (p.field(loot_all_goals, key=("loot-all", tuple(loot_all_goals))) if loot_all_goals else None))
        away_field = p.field([i for i in range(w.N) if i != w.home_i and w.terrain[i] != rock], key="off-vault")
        endgame_clearing = w.turns_left() <= 20 and any(x.cargo > 0 for x in w.my_rovers)
        away_vault_field = (p.field([i for i in range(w.N) if w.manhattan(i, w.home_i) >= 5
                                     and w.terrain[i] != rock and i not in w.mines], key="away-vault")
                            if endgame_clearing else None)
        unk_portal_goals = [i for i in range(w.N) if w.terrain[i] == ord("P") and i not in w.portal_exit
                            and w.turn > w.portal_ban_until.get(i, -1)
                            and all(w.manhattan(i, w.home_i) < w.manhattan(i, v) + 4 for v in others)]
        unk_portal_adj = [n for q in unk_portal_goals for _d, n in w.neighbors(q)
                          if w.terrain[n] != rock and n not in w.mines]
        unk_portal_field = (p.field(unk_portal_adj, key=("unk-portal", tuple(unk_portal_goals)))
                            if unk_portal_adj and w.turn >= 80 and not any(r.cls == "SCOUT" for r in w.my_rovers) else None)
        portal_explorer = None
        if unk_portal_field is not None:
            cands = [r for r in w.my_rovers if r.cls == FIGHTER and o.free(r) and r.cargo == 0
                     and unk_portal_field[r.i] < (1 << 29)]
            if cands:
                portal_explorer = min(cands, key=lambda r: (unk_portal_field[r.i], r.id)).id
        escorting = self.escorts.assign if USE_ESCORTS and USE_RELAY else {}
        ringing = self.ring.assign if USE_RING else {}
        picket = set()
        if not self.ffa and w.turn >= 120:
            our_f = [r for r in w.my_rovers if r.cls == FIGHTER]
            st = self.station() if len(our_f) >= 10 else None
            if st is not None:
                cands = [r for r in our_f if o.free(r) and r.id not in escorting and r.id not in ringing
                         and r.id != portal_explorer and r.cargo < w.cap(r) * STANDARD_LOOT_FRAC]
                cands.sort(key=lambda r: (w.manhattan(r.i, st), r.id))
                picket = {r.id for r in cands[:min(3, len(our_f) // 6)]}
        away_field = p.field([i for i in range(w.N) if i != w.home_i and w.terrain[i] != rock], key="off-vault")
        if USE_GROUP_HUNT:
            orphans = self.escorts.orphans if USE_ESCORTS else {}
            striking = self.offense.members() if USE_OFFENSE else set()
            hunters = [r for r in w.my_rovers if r.cls == FIGHTER and o.free(r) and r.id not in striking
                       and (r.id in escorting or r.id in ringing or r.id in orphans
                            or r.cargo < w.cap(r) * STANDARD_LOOT_FRAC
                            or any(w.manhattan(r.i, e.i) <= LOADED_FIGHT_RADIUS for e in w.enemies))]
            leash = dict(self.escorts.leash()) if escorting else {}
            leash.update(self.ring.leash() if ringing else {})
            leash.update({g: (cell, 8) for g, (_t, cell) in orphans.items()})   # hunt around where its Miner died
            hunt_plan = c.plan_hunt(hunters, leash, urgent=set(orphans))
            self.mark('fields+hunt')
        else:
            hunt = c.hunt_field()
            hunt_plan = {r.id: hunt for r in w.my_rovers
                         if r.cls == FIGHTER and r.id not in escorting and c.hunt_ok(hunt, r) and r.cargo < w.cap(r) // 2}
        flee = None
        strike_plan = self.offense.plan_strike(home_field) if USE_OFFENSE else {}

        wants = []
        why = {}                                    # debug: which branch each Standard took
        # Miners first (they hand cargo to Carriers that haven't moved yet), then Carriers, then the rest
        role_order = {"MINER": 0, "CARRIER": 1}
        for r in sorted(w.my_rovers, key=lambda r: (role_order.get(r.cls, 2), r.id)):
            if w.elapsed_ms() > TIME_LIMIT_MS:
                log("t%d: out of time, %d rovers idle" % (w.turn, sum(o.free(x) for x in w.my_rovers)))
                break
            if not o.free(r):
                continue                            # attacking this turn
            if r.id in o.receiving and r.id in self.rescuers:
                continue                            # receiving a doomed teammate's cargo: stay in range
            if USE_OFFENSE and r.id == self.offense.raider:
                res = self.offense.act_raider(r)
                if res is not None:
                    wants.append((r, res[0], dict(res[1], priority=1)))
                continue                            # vault raider: walk onto their vault and stay
            if c.should_flee(r):
                flee = flee or c.flee_field()
                wants.append((r, flee, {"priority": 2}))
                continue
            if (r.cargo > 0 and w.turns_left() <= home_field[r.i] + w.end_margin
                    and (r.cls != FIGHTER or r.cargo >= 40
                         or not any(w.manhattan(r.i, e.i) <= 6 for e in w.enemies))):
                wants.append((r, home_field, {"priority": 2, "handoff": True}))
                continue                            # endgame retreat: loaded rovers bank (fighters finish close fights)
            if (endgame_clearing and r.cargo == 0 and w.manhattan(r.i, w.home_i) <= 3
                    and r.id not in o.receiving and away_vault_field is not None
                    and away_vault_field[r.i] < (1 << 29)):
                wants.append((r, away_vault_field, {"priority": 0}))
                continue                            # keep vault deposit ring clear for incoming loaded rovers
            if r.id == portal_explorer and r.id not in c.engaging and r.id not in hunt_plan:
                stepped = False
                for d, n in w.neighbors(r.i):
                    if n in unk_portal_goals and o.move(r, d, allow_unknown_portal=True):
                        stepped = True
                        break
                if not stepped and unk_portal_field[r.i] > 0:
                    wants.append((r, unk_portal_field, {"priority": 1}))
                continue                            # discover unknown portal on our half
            if USE_IDLE_JOBS and self.idle.get(r.id, 0) >= IDLE_TURNS:
                jf = self.idle_job(r, home_field, ore_field) if r.id not in self.combat.engaging else None
                if jf is not None and jf[r.i] > 0 and jf[r.i] < (1 << 29):
                    wants.append((r, jf, {"priority": 0, "handoff": jf is home_field and r.cargo > 0}))
                    continue
            if r.id in self.deliver:
                if r.cargo > 0 and w.turn <= self.deliver[r.id]:
                    wants.append((r, home_field, {"priority": 1, "handoff": True}))
                    continue
                del self.deliver[r.id]              # delivered (or gave up): back to its normal job
            if r.id in strike_plan:
                sf = strike_plan[r.id]
                if sf is not None and sf[r.i] > 0 and sf[r.i] < (1 << 29):
                    wants.append((r, sf, {"priority": 1}))
                elif r.cargo < w.cap(r):
                    o.mine(r)
                continue
            engage = r.id in hunt_plan and hunt_plan[r.id] is not None and r.id in c.engaging
            if r.id in hunt_plan and r.id in escorting and not engage:
                pass                                # a guard never waits at a rally point: it goes to its Miner
            elif r.id in hunt_plan:
                hf = hunt_plan[r.id]
                why[r.id] = "hunt" if engage else "rally"
                if (not engage and r.cls == FIGHTER and w.room(r) >= LOOT_MIN_COINS
                        and loot_field_safe is not None and 0 < loot_field_safe[r.i] <= 2):
                    wants.append((r, loot_field_safe, {"priority": 1}))
                elif hf is not None and hf[r.i] > 0:
                    wants.append((r, hf, {"priority": 1}))
                elif r.cargo < w.cap(r):
                    o.mine(r)                       # waiting at the rally point: mine if there's ore
                continue
            in_enemy_half = any(w.manhattan(r.i, v) <= w.manhattan(r.i, w.home_i) for v in others)
            fight_nearby = any(w.manhattan(r.i, e.i) <= LOADED_FIGHT_RADIUS for e in w.enemies)
            if (r.cls == FIGHTER and (c.attack_mode or c.attack_owner is not None or in_enemy_half)
                    and r.cargo >= w.cap(r) * STANDARD_LOOT_FRAC and not fight_nearby
                    and r.id not in escorting and r.id not in ringing):
                wants.append((r, home_field, {"priority": 1, "handoff": True}))
                continue                            # bring full loot home when no fight is nearby
            if (r.cls == FIGHTER and w.room(r) >= LOOT_MIN_COINS and loot_field_all is not None
                    and 0 < loot_field_all[r.i] <= LOOT_GRAB_RADIUS
                    and (not c.one_hit(r) or (loot_field_safe is not None and loot_field_safe[r.i] <= LOOT_GRAB_RADIUS))):
                lf = loot_field_safe if (loot_field_safe is not None and loot_field_safe[r.i] <= LOOT_GRAB_RADIUS) else loot_field_all
                wants.append((r, lf, {"priority": 1}))
                continue                            # grab dropped loot before enemy picks it up
            if r.id in picket and r.cargo < w.cap(r) * STANDARD_LOOT_FRAC:
                sf = self.station_field()
                if sf is not None and sf[r.i] < (1 << 29):
                    if sf[r.i] > 0:
                        wants.append((r, sf, {"priority": 0}))
                    why[r.id] = "picket"
                    continue
            if ((c.attack_mode or c.attack_owner is not None) and r.cls == FIGHTER and r.id not in escorting
                    and r.id not in ringing
                    and (r.cargo < w.cap(r) * STANDARD_LOOT_FRAC or fight_nearby)):
                mf = self.march_field()             # attack phase and no target for it: march on the enemy
                if mf is not None and mf[r.i] > 0 and mf[r.i] < (1 << 29):
                    wants.append((r, mf, {"priority": 0}))
                    continue
            if (CAP_MODE and CAP_HOLD and AGGRESSIVE and not c.attack_mode and r.cls == FIGHTER
                    and r.id not in escorting and r.id not in ringing and w.turn >= SHIELD_FROM):
                endgame = r.cargo > 0 and w.turns_left() <= home_field[r.i] + w.end_margin
                if self.front_carriers and r.cargo > 0 and not endgame:
                    overflow = r.cargo + min(w.mine_rate(r), max(w.ore[r.i], 1)) > w.cap(r)
                    if overflow or (w.ore[r.i] == 0 and r.cargo >= w.cap(r) // 3):
                        given = False
                        for cr in self.econ.adjacent_carriers(o, r):
                            if cr.id in self.front_carriers and o.transfer(r, cr):
                                given = True
                                break
                        if given:
                            self.front_wait.pop(r.id, None)
                            continue
                    if r.cargo >= w.cap(r) and self.front_wait.get(r.id, 0) < FRONT_WAIT and any(
                            w.manhattan(w.rover_by_id[i].i, r.i) <= 8 and w.cap(w.rover_by_id[i]) > w.rover_by_id[i].cargo
                            for i in self.front_carriers if i in w.rover_by_id):
                        self.front_wait[r.id] = self.front_wait.get(r.id, 0) + 1
                        continue                    # a front Carrier is coming
                if r.cargo >= w.cap(r) or endgame:
                    self.front_wait.pop(r.id, None)
                    wants.append((r, home_field, {"priority": 0, "handoff": True}))
                    continue
                fr = self.front()
                if fr is not None:
                    if w.manhattan(r.i, fr) <= CAP_FRONT_RADIUS and w.ore[r.i] > 0 and o.mine(r):
                        continue                    # holding the front: mine while it's quiet
                    ff = self.front_field(start_cells)
                    if ff is not None and 0 < ff[r.i] < (1 << 29):
                        wants.append((r, ff, {"priority": 0}))
                        continue
                    if ff is not None and ff[r.i] == 0:
                        continue                    # at the front with nothing to mine: wait there
            if (SHIELD_MODE and AGGRESSIVE and not c.attack_mode and r.cls == FIGHTER and r.id not in escorting
                    and r.id not in ringing and w.turn >= SHIELD_FROM):
                if r.cargo >= w.cap(r):
                    wants.append((r, home_field, {"priority": 0, "handoff": True}))
                    continue
                st = self.station()
                if st is not None and w.manhattan(r.i, st) <= STATION_RADIUS:
                    if w.ore[r.i] > 0:
                        o.mine(r)                   # in position: mine while guarding
                    continue
                sf = self.station_field()
                if sf is not None and sf[r.i] < (1 << 29):
                    wants.append((r, sf, {"priority": 0}))
                    continue
            if r.cls == "SCOUT" and (SCOUT_OPENER or EXPLORE_SCOUT_ON_UNKNOWN):
                stepped = False
                for d, n in w.neighbors(r.i):
                    if n in unk_portal_goals and o.move(r, d, allow_unknown_portal=True):
                        stepped = True
                        break
                if stepped:
                    continue
                sf = self.scout.act(r, home_static, self.enemy_field())
                if sf is not None and sf[r.i] < (1 << 29) and sf[r.i] > 0:
                    wants.append((r, sf, {"priority": 0}))
                continue
            if r.cls == "SCOUT" and r.cargo == 0:
                sf = self.scout_field()
                if sf is not None and sf[r.i] < (1 << 29):
                    wants.append((r, sf, {"priority": 0}))
                    continue
            if r.cls == "MINER" and USE_ESCORTS:
                jf = c.join_field(r, self.escorts.guard_of(r.id))
                if jf is not None and jf[r.i] > 0:
                    wants.append((r, jf, {"priority": 1}))    # step in beside its guard (it attacks next turn)
                    continue
            if USE_RELAY and r.cls == "MINER":
                field = self.econ.miner(o, r, home_field, start_cells, unsafe)
                if field == "ore":
                    field = self.decide(o, r, home_field, ore_field)
            elif r.id in escorting:
                field = self.escorts.act(o, r, home_field)
                why[r.id] = "escort"
            elif r.id in ringing:
                field = self.ring.act(o, r, home_field)
                why[r.id] = "ring"
            elif r.id in self.front_carriers:
                if r.id in o.receiving:
                    continue
                field = self.front_carrier(o, r, home_field)
            elif USE_RELAY and r.cls == "CARRIER":
                if r.id in o.receiving:
                    continue                        # a Miner is handing it cargo: stay put
                if (loot_field_safe is not None and w.room(r) >= LOOT_MIN_COINS
                        and r.cargo < w.cap(r) * 0.70 and 0 < loot_field_safe[r.i] <= LOOT_GRAB_RADIUS):
                    field = loot_field_safe
                else:
                    field = self.econ.carrier(o, r, home_field)
            elif MINING_ARMY and r.cls == FIGHTER and not c.attack_mode:
                if r.cargo >= w.cap(r) * ARMY_GIVE_FRACTION:
                    handed = False
                    for cr in self.econ.adjacent_carriers(o, r):
                        if o.transfer(r, cr):
                            handed = True
                            break
                    if handed:
                        continue
                af = self.army_ore_field(start_cells | unsafe)
                field = self.decide(o, r, home_field, af if af is not None else ore_field)
            elif not self.ffa and r.cls == FIGHTER and w.turn >= 95 and not c.attack_mode and c.attack_owner is None:
                cf = self.center_ore_field(start_cells | unsafe)
                field = self.decide(o, r, home_field, cf if cf is not None else ore_field)
            else:
                field = self.decide(o, r, home_field, ore_field)
            if r.i == w.home_i and (field is None or not o.free(r)):
                field = away_field                  # never sit on the vault: it blocks our spawns
            elif (field is None and o.free(r) and r.cargo == 0 and r.i in deposit_set
                  and any(x.cargo > 0 and x.i not in deposit_set and w.manhattan(x.i, w.home_i) <= 6
                          for x in w.my_rovers)):
                field = self.doorway_field()        # empty: step off the deposit tile, loaded teammates are coming
            if field is not None and o.free(r):
                homeward = field is home_field and r.cargo > 0
                wants.append((r, field, {"priority": 1 if homeward else 0, "handoff": homeward}))
        o.plan_moves(wants)
        self.mark('rovers')
        self.mark("moves")
        self.hand_in(o, deposit_set)
        self.carrier_chain(o, home_static, deposit_set)
        self.brigade(o, home_static)
        if USE_RELAY:
            self.econ.observe(o, set(self.escorts.assign) if USE_ESCORTS else ())
        c.free_attacks(o)
        if USE_IDLE_JOBS:
            self.count_idle(o, hunt_plan, escorting, ringing)
        self.mark("end")
        if self.marks[-1][1] > SLOW_LOG_MS:
            prev, parts = 0.0, []
            for name, t in self.marks:
                parts.append("%s %.0f" % (name, t - prev))
                prev = t
            log("t%d timing (%d rovers, %d enemies): %s" % (w.turn, len(w.my_rovers), len(w.enemies), ", ".join(parts)))
        if getattr(w, "debug", False):
            log("t%d pairs: threat %s needed %s pairs %s short %d | miners %s" % (
                w.turn, {w.xy(k): v for k, v in self.escorts.threat.items()},
                {w.xy(k): v for k, v in self.escorts.needed.items()}, sorted(self.escorts.assign.items()),
                self.escorts.short,
                ["%d@%s" % (m.id, w.xy(m.i)) for m in w.my_rovers if m.cls == "MINER"]))
            log("t%d ring: posts %s members %s short %d | strike %s %s raider %s | scout %s" % (
                w.turn, [w.xy(q) for q in self.ring.posts], sorted(self.ring.assign), self.ring.short,
                ["%d@%s" % (x, w.xy(w.rover_by_id[x].i)) for x in self.offense.strike if x in w.rover_by_id],
                self.offense.state, self.offense.raider,
                ["%d@%s:%s" % (r.id, w.xy(r.i), self.scout.phase.get(r.id, "-")) for r in w.my_rovers if r.cls == "SCOUT"]))
            log("t%d standards: %s" % (w.turn, " ".join(
                "%d@%s:%s%s" % (r.id, w.xy(r.i), why.get(r.id, "other"), "" if o.free(r) else "+acted")
                for r in w.my_rovers if r.cls == FIGHTER)))

        if getattr(w, "debug", False) and w.turn % 25 == 0:
            idle = [r for r in w.my_rovers if o.free(r)]
            log("t%d: %d/%d rovers idle, blocked counts %s | alert %d, deaths(10) %d, standards %d, armor %d" % (
                w.turn, len(idle), len(w.my_rovers), sorted(w.blocked.values(), reverse=True)[:10],
                c.alert(), c.recent_deaths(10), sum(1 for r in w.my_rovers if r.cls == FIGHTER), w.levels["ARMOR"]))
            if ringing:
                log("  ring posts %s members %s short %d" % (
                    [w.xy(q) for q in self.ring.posts], sorted(ringing), self.ring.short))
            if escorting:
                log("  escorts %s needed %s short %d | hunt %s" % (
                    sorted(escorting.items()), self.escorts.needed, self.escorts.short, sorted(hunt_plan)))
            if USE_RELAY:
                log("  fields: " + self.econ.summary())

    def decide(self, o, r, home_field, ore_field):
        """Mine now, or return the field this rover wants to move along (None = stay)."""
        w = self.w
        cap = w.cap(r)
        endgame = w.turns_left() <= home_field[r.i] + w.end_margin
        tile_empty = w.ore[r.i] == 0
        if r.cargo > 0 and (r.cargo >= cap or endgame or (tile_empty and r.cargo >= cap * RETURN_FRACTION)):
            return home_field
        if endgame:
            return None
        if o.mine(r):
            return None
        return ore_field
