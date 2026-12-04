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

USE_RELAY = True             # Miners stay in assigned fields and hand ore to Carriers (economy.py)

TIME_LIMIT_MS = 170          # stop planning and send what we have (turn limit is 250 ms)
SPAWN_STOP_TURNS = 60        # no new rovers in the last N turns: they can't pay back their cost
RETURN_FRACTION = 0.6        # head home when the tile is empty and cargo is at least this full
MIN_ORE = 5
MIN_COINS = 5
EXTRA_FIGHTERS = 2           # Standards wanted beyond the enemy fighters we've seen in our zone
ARMOR_MAX = 2                # ARMOR levels to buy while fighting
ARMOR_RESERVE = 100          # keep at least this much after buying ARMOR

# How to find hidden mines (we don't use the stored mine positions):
#   "sensor": buy SENSOR level 1 -> every rover senses the tiles next to it, so pathing never steps on a mine
#   "scout":  one Scout walks our half sensing mines (radius 2)
#   "none":   only what we sense by accident
MINE_PLAN = "sensor"
SENSOR_RESERVE = 100         # buy SENSOR once the bank has its cost plus this
MAX_SCOUTS = 1


class Strategy:
    def __init__(self, world, pather):
        self.w, self.p = world, pather
        self.combat = Combat(world, pather)
        self.econ = Economy(world, pather)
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

    def deposit_cells(self):
        w = self.w
        r = w.cfg["deposit_range"]
        out = []
        for i in w.disc(w.home_i, r + 1):
            if i != w.home_i and w.manhattan(i, w.home_i) <= r and w.terrain[i] != ord("#"):
                out.append(i)
        return out

    # ------------------------------------------------------------------ spending
    def spend(self, o):
        w, c = self.w, self.combat
        if w.turns_left() <= SPAWN_STOP_TURNS:
            return
        alert, deaths = c.alert(), c.recent_deaths(10)
        fighting = alert > 0 or deaths >= 2
        lv = w.levels["ARMOR"]
        if fighting and lv < ARMOR_MAX and w.bank >= w.stats.upgrade_cost(lv + 1) + ARMOR_RESERVE:
            o.upgrade("ARMOR")
        if MINE_PLAN == "sensor" and w.levels["SENSOR"] == 0 and w.bank >= w.stats.upgrade_cost(1) + SENSOR_RESERVE:
            o.upgrade("SENSOR")
        if MINE_PLAN == "scout" and self.scouts_spawned < MAX_SCOUTS and not any(r.cls == "SCOUT" for r in w.my_rovers):
            if o.spawn("SCOUT"):
                self.scouts_spawned += 1
                return
        standards = sum(1 for r in w.my_rovers if r.cls == FIGHTER)
        if fighting and standards < alert + EXTRA_FIGHTERS:
            want = "STANDARD"
        else:
            want = self.econ.spawn_choice() if USE_RELAY else "MINER"
        o.spawn(want)

    # ------------------------------------------------------------------ turn
    def play(self, o):
        w, p, c = self.w, self.p, self.combat
        c.begin_turn()
        deposit = self.deposit_cells()
        home_field = p.field(deposit, key="home")
        if USE_RELAY:
            self.econ.analyse(p.field(deposit, key="home-static", use_crowd=False))
            self.econ.update_assignments()

        self.spend(o)
        c.plan_attacks(o)

        start_cells = {r.i for r in w.my_rovers}
        unsafe = c.unsafe_cells()
        rock = ord("#")

        def targets(avoid):
            out = [i for i in range(w.N)
                   if w.ore[i] >= MIN_ORE and w.terrain[i] != rock and i not in w.mines
                   and i not in start_cells and i not in avoid]
            out += [i for i in range(w.N)
                    if w.coins[i] >= MIN_COINS and w.coins_seen[i] == w.turn and i not in start_cells and i not in avoid]
            return out

        goals = targets(unsafe) or targets(set())
        ore_field = p.field(goals, key="ore")
        away_field = p.field([i for i in range(w.N) if i != w.home_i and w.terrain[i] != rock], key="off-vault")
        hunt = c.hunt_field()
        flee = None

        wants = []
        # Miners first (they hand cargo to Carriers that haven't moved yet), then Carriers, then the rest
        role_order = {"MINER": 0, "CARRIER": 1}
        for r in sorted(w.my_rovers, key=lambda r: (role_order.get(r.cls, 2), r.id)):
            if w.elapsed_ms() > TIME_LIMIT_MS:
                log("t%d: out of time, %d rovers idle" % (w.turn, sum(o.free(x) for x in w.my_rovers)))
                break
            if not o.free(r):
                continue                            # attacking this turn
            if c.should_flee(r):
                flee = flee or c.flee_field()
                wants.append((r, flee, {"priority": 2}))
                continue
            if r.cls == FIGHTER and c.hunt_ok(hunt, r) and r.cargo < w.cap(r) // 2:
                wants.append((r, hunt, {"priority": 1}))
                continue
            if r.cls == "SCOUT" and r.cargo == 0:
                sf = self.scout_field()
                if sf is not None and sf[r.i] < (1 << 29):
                    wants.append((r, sf, {"priority": 0}))
                    continue
            if USE_RELAY and r.cls == "MINER":
                field = self.econ.miner(o, r, home_field, start_cells, unsafe)
                if field == "ore":
                    field = self.decide(o, r, home_field, ore_field)
            elif USE_RELAY and r.cls == "CARRIER":
                if r.id in o.receiving:
                    continue                        # a Miner is handing it cargo: stay put
                field = self.econ.carrier(o, r, home_field)
            else:
                field = self.decide(o, r, home_field, ore_field)
            if r.i == w.home_i and (field is None or not o.free(r)):
                field = away_field                  # never sit on the vault: it blocks our spawns
            if field is not None and o.free(r):
                homeward = field is home_field and r.cargo > 0
                wants.append((r, field, {"priority": 1 if homeward else 0, "handoff": homeward}))
        o.plan_moves(wants)
        c.free_attacks(o)

        if getattr(w, "debug", False) and w.turn % 25 == 0:
            idle = [r for r in w.my_rovers if o.free(r)]
            log("t%d: %d/%d rovers idle, blocked counts %s | alert %d, deaths(10) %d, standards %d, armor %d" % (
                w.turn, len(idle), len(w.my_rovers), sorted(w.blocked.values(), reverse=True)[:10],
                c.alert(), c.recent_deaths(10), sum(1 for r in w.my_rovers if r.cls == FIGHTER), w.levels["ARMOR"]))
            if USE_RELAY:
                log("  fields: " + self.econ.summary())

    def decide(self, o, r, home_field, ore_field):
        """Mine now, or return the field this rover wants to move along (None = stay)."""
        w = self.w
        cap = w.cap(r)
        endgame = w.turns_left() <= home_field[r.i] + 3
        tile_empty = w.ore[r.i] == 0
        if r.cargo > 0 and (r.cargo >= cap or endgame or (tile_empty and r.cargo >= cap * RETURN_FRACTION)):
            return home_field
        if endgame:
            return None
        if o.mine(r):
            return None
        return ore_field
