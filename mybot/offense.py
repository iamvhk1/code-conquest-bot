"""Offence: a strike group that raids the enemy's Miners, and an end-of-game raid on the enemy vault.

Why: against raiders our economy absorbed the whole war while the enemy's home economy grew untouched (m02: 13 -> 40
rovers). Killing their Miners cuts the income that compounds, pays a bounty (60% of 115 = 69 per Miner) and drops
their cargo as coins we can pick up.

Strike group (counter-raid):
  - from STRIKE_START, once we run STRIKE_MIN_MINERS Miners, STRIKE_SIZE Standards form a group (spawned on top of
    the defence cap, after the economy's needs);
  - targets: enemy Miners/Carriers we can see (or remember from the last SEEN_MEMORY turns), never within the
    enemy turret's range; with none known, the group walks to the mirror image of our best field (maps are
    symmetric, so that's where their Miners are likely to be) and looks;
  - the group gathers first (all within GATHER of its leader), then moves together; it only goes in when its
    strength (attack x HP) beats the enemies around the target by STRIKE_RATIO, otherwise it holds or falls back;
  - after a kill it picks up the dropped coins nearby; members with cargo hand it on later / take it home when full.
End-of-game vault raid:
  - one empty Carrier (big cargo) leaves so that it reaches the richest enemy vault VAULT_RAID_TURNS before the end
    and sits on it: a rover on an enemy vault takes up to raid_rate (25) ore per turn from their bank into its cargo.
    Ore taken off them counts even if it never gets home (ranking is by bank). The turret hits it for 10 per turn;
    a Carrier (120 HP + ARMOR) lasts about 12 turns.
"""
FIGHTER = "STANDARD"
STRIKE_START = 80
STRIKE_MIN_MINERS = 5
STRIKE_SIZE = 3
STRIKE_STOP = 25          # turns before the end: the group stops raiding (end-of-game delivery takes over)
# Attack only when the money has nothing better to do: near the rover cap, or the bank piling up. Starting at turn 80
# with 5 Miners cost more of our own mining than it took from them (16 games: vs raider -711 -> -1,417).
RICH_ROVERS = 2           # within this many of max_rovers
RICH_BANK = 800
STRIKE_RATIO = 1.0        # go in when our strength >= this x theirs around the target
GATHER = 3                # members within this many tiles of the leader count as gathered
SEEN_MEMORY = 15          # turns we remember where we saw enemy workers
TURRET_MARGIN = 1         # keep this far outside the enemy turret's range
LOOT_RADIUS = 5
VAULT_RAID = False        # tested: a lone Carrier rarely gets onto a defended vault (tile occupied by fresh
                          # spawns, turret + defenders shoot it on the way); 1 of 16 games raided anything
VAULT_RAID_TURNS = 10     # be on the enemy vault this many turns before the end
VAULT_RAID_SLACK = 4      # extra turns allowed for the walk


class Offense:
    def __init__(self, world, pather, econ, combat):
        self.w, self.p, self.econ, self.combat = world, pather, econ, combat
        self.strike = []          # Standard ids in the strike group
        self.raider = None        # Carrier id sent to the enemy vault at the end
        self.seen = {}            # enemy worker id -> (turn, cell)
        self.state = "-"          # debug

    # ------------------------------------------------------------------ helpers
    def enemy_vaults(self):
        w = self.w
        return [w.idx(*v) for q, v in w.vaults.items() if q != w.me]

    def in_turret(self, i):
        w = self.w
        rng = w.cfg["turret_range"] + TURRET_MARGIN
        return any(w.manhattan(i, v) <= rng for v in self.enemy_vaults())

    def active(self):
        w = self.w
        miners = sum(1 for r in w.my_rovers if r.cls == "MINER")
        rich = len(w.my_rovers) >= w.cfg["max_rovers"] - RICH_ROVERS or w.bank >= RICH_BANK
        if self.strike:                     # once formed, the group keeps going while it's worth it
            rich = rich or w.bank >= RICH_BANK // 4
        return (w.turn >= STRIKE_START and w.turns_left() > STRIKE_STOP and miners >= STRIKE_MIN_MINERS
                and rich)

    def wanted(self):
        """Standards the strike group still needs (strategy.spend buys them)."""
        return max(0, STRIKE_SIZE - len(self.strike)) if self.active() else 0

    # ------------------------------------------------------------------ per turn
    def update(self, taken):
        """`taken`: ids already busy as bodyguards / ring. Fill the strike group from the other Standards."""
        w = self.w
        for e in w.enemies:
            if e.cls in ("MINER", "CARRIER"):
                self.seen[e.id] = (w.turn, e.i)
        self.seen = {k: v for k, v in self.seen.items() if w.turn - v[0] <= SEEN_MEMORY}
        alive = {r.id: r for r in w.my_rovers}
        if not self.active():
            self.strike = []
        else:
            self.strike = [rid for rid in self.strike if rid in alive and rid not in taken]
            free = [r for r in w.my_rovers if r.cls == FIGHTER and r.id not in taken and r.id not in self.strike
                    and r.hp > 0]
            free.sort(key=lambda r: (-r.hp, r.id))
            while len(self.strike) < STRIKE_SIZE and free:
                self.strike.append(free.pop(0).id)
        # end-of-game vault raid
        if self.raider is not None and self.raider not in alive:
            self.raider = None
        if VAULT_RAID and self.raider is None and self.enemy_vaults():
            target = self.raid_target()
            if target is not None:
                cands = [r for r in w.my_rovers if r.cls == "CARRIER" and r.cargo == 0]
                for r in sorted(cands, key=lambda r: w.manhattan(r.i, target)):
                    d = self.p.distances_from(r.i, avoid_turrets=False, limit=200)[target]
                    if d < (1 << 29) and w.turns_left() <= d + VAULT_RAID_TURNS + VAULT_RAID_SLACK:
                        self.raider = r.id
                        break

    def raid_target(self):
        """The enemy vault with the most ore in its bank (4-player: the richest opponent)."""
        w = self.w
        best, bank = None, -1
        for q, v in w.vaults.items():
            if q == w.me:
                continue
            info = w.players.get(q, {})
            if not info.get("alive", True):
                continue
            b = info.get("bank", 0)
            if b > bank:
                best, bank = w.idx(*v), b
        return best

    def members(self):
        return set(self.strike) | ({self.raider} if self.raider is not None else set())

    # ------------------------------------------------------------------ orders
    def act_raider(self, r):
        """The vault raider: walk onto the richest enemy vault and stay there."""
        target = self.raid_target()
        if target is None or r.i == target:
            return None
        return self.p.field([target], avoid_turrets=False, key=("vault-raid", target)), {"avoid_turrets": False}

    def plan_strike(self, home_field):
        """{rover id: field} for the strike group this turn (None = stay)."""
        w, c = self.w, self.combat
        out = {}
        group = [w.rover_by_id[rid] for rid in self.strike if rid in w.rover_by_id]
        if not group:
            self.state = "-"
            return out
        # targets: visible or remembered enemy workers outside their turret's range
        visible = {e.id: e for e in w.enemies}
        targets = []
        for eid, (t, cell) in self.seen.items():
            if self.in_turret(cell):
                continue
            targets.append(visible[eid].i if eid in visible else cell)
        lead = min(group, key=lambda r: (r.id))
        # loot first: coins dropped near the group
        loot = [i for i in w.disc(lead.i, LOOT_RADIUS) if w.coins[i] > 0 and w.coins_seen[i] == w.turn
                and not self.in_turret(i) and i not in w.mines]
        if loot:
            f = self.p.field(sorted(loot), key=("strike-loot", lead.id))
            for r in group:
                out[r.id] = f if w.cap(r) > r.cargo else home_field
            self.state = "loot"
            return out
        # full members take their loot home
        for r in group:
            if r.cargo >= w.cap(r):
                out[r.id] = home_field
        group = [r for r in group if r.id not in out]
        if not group:
            return out
        # gather before going anywhere
        lead = min(group, key=lambda r: (home_field[r.i], r.id))     # the one furthest back leads the walk
        spread = max(w.manhattan(r.i, lead.i) for r in group)
        if spread > GATHER:
            f = self.p.field([lead.i], key=("strike-gather", lead.i))
            for r in group:
                out[r.id] = f if r.id != lead.id else None
            self.state = "gather"
            return out
        if targets:
            tgt = min(targets, key=lambda i: w.manhattan(i, lead.i))
            foes = [e for e in w.enemies if w.manhattan(e.i, tgt) <= 3 and c.threat_of(e) > 0]
            ours = c.power(group)
            theirs = c.threat_power(foes)
            if foes and ours < STRIKE_RATIO * theirs:
                f = self.p.field([i for i in w.disc(lead.i, 2) if w.manhattan(i, tgt) >= 5
                                  and w.terrain[i] != ord("#")] or [w.home_i], key=("strike-back", tgt))
                for r in group:
                    out[r.id] = f
                self.state = "fall back"
                return out
            goals = [n for _d, n in w.neighbors(tgt) if w.terrain[n] != ord("#") and n not in w.mines
                     and not self.in_turret(n)]
            if goals:
                f = self.p.field(sorted(goals), key=("strike-hit", tgt))
                for r in group:
                    out[r.id] = f
                self.state = "attack"
                return out
        # no target known: go where their Miners should be (mirror of our best field)
        spot = self.search_spot()
        if spot is not None:
            f = self.p.field([spot], key=("strike-search", spot))
            for r in group:
                out[r.id] = f
            self.state = "search"
        return out

    def search_spot(self):
        """Mirror image of our best fields, on an enemy's side, outside their turret's range."""
        w = self.w
        vaults = self.enemy_vaults()
        for f in self.econ.fields[:4]:
            for m in w.mirrors(f.anchor):
                if w.terrain[m] == ord("#") or self.in_turret(m):
                    continue
                if any(w.manhattan(m, v) < w.manhattan(m, w.home_i) for v in vaults):
                    return m
        return None
