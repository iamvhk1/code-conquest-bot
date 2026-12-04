"""Combat layer: who attacks, which target, who steps away, where Standards go to fight.

Engine facts this relies on (Engine/engine/game.hpp):
  - attacks land before movement, from start-of-turn positions; Manhattan range 1
  - damage from several attackers adds up; a kill pays bounty_pct of the victim's cost to the team(s) that hit it
  - a destroyed rover drops its cargo as coins
  - Standard 20 dmg / 100 hp; Miner, Carrier, Scout 10 dmg (half the Weapon upgrade); Miner 80 hp, Carrier 120 hp

Use per turn:
    combat.begin_turn()
    combat.plan_attacks(orders)          # before economy decisions: fighters, finishing blows, winning gang-ups
    combat.should_flee(r) / flee_field() # outnumbered non-fighters step away
    combat.hunt_field()                  # Standards go to enemies in our zone (None if nothing to fight)
    ...plan_moves...
    combat.free_attacks(orders)          # anyone still idle next to an enemy hits it
"""
from core.protocol import log

FIGHTER = "STANDARD"
FLEE_RADIUS = 2          # enemies this close can be next to us after their move
ZONE_MARGIN = 4          # "our zone": cells up to this much closer to an enemy vault than to ours still count
GUARD_RADIUS = 6         # also defend wherever our non-fighters are, within this distance
HUNT_MAX_COST = 20       # Standards further than this (path cost) from a target keep doing their job
DEATH_MEMORY = 25        # turns we remember where our rovers died
DEATH_RADIUS = 3
SIGHTING_MEMORY = 10     # turns an enemy sighting in our zone keeps us on alert


class Combat:
    def __init__(self, world, pather):
        self.w, self.p = world, pather
        self.deaths = []             # (turn, cell) where our rovers were last seen before disappearing
        self.last_pos = {}
        self.sightings = {}          # enemy id -> (turn, cell, cls) last seen inside our zone
        self.kills_seen = 0

    # ------------------------------------------------------------------ per-turn state
    def begin_turn(self):
        w = self.w
        for rid in w.lost_ids:
            if rid in self.last_pos:
                self.deaths.append((w.turn, self.last_pos[rid]))
        self.last_pos = {r.id: r.i for r in w.my_rovers}
        self.deaths = [d for d in self.deaths if w.turn - d[0] <= DEATH_MEMORY]

        rng = w.cfg["attack_range"]
        self.enemies = list(w.enemies)
        self.atk = {r.id: w.attack_of(r) for r in w.my_rovers + self.enemies}
        self.adjacent = {r.id: [e for e in self.enemies if w.manhattan(r.i, e.i) <= rng] for r in w.my_rovers}
        self.planned = {}            # enemy id -> damage we've committed this turn

        others = [w.idx(*v) for p, v in w.vaults.items() if p != w.me]
        self.enemy_vaults = others
        workers = [r.i for r in w.my_rovers if r.cls != FIGHTER]
        self.zone_enemies = [e for e in self.enemies if self._in_zone(e.i, others, workers)]
        for e in self.zone_enemies:
            self.sightings[e.id] = (w.turn, e.i, e.cls)
        self.sightings = {k: v for k, v in self.sightings.items() if w.turn - v[0] <= SIGHTING_MEMORY}

    def _in_zone(self, i, enemy_vaults, workers):
        w = self.w
        d_home = w.manhattan(i, w.home_i)
        if all(d_home <= w.manhattan(i, v) + ZONE_MARGIN for v in enemy_vaults):
            return True
        return any(w.manhattan(i, c) <= GUARD_RADIUS for c in workers)

    def threat_of(self, e):
        """How dangerous an enemy is to us: Standards fully, others (weak hitters) half."""
        return self.atk[e.id] if e.cls == FIGHTER else self.atk[e.id] // 2

    # ------------------------------------------------------------------ queries for the strategy
    def alert(self):
        """Enemy fighters seen in our zone recently (for spawning and upgrades)."""
        return sum(1 for (_t, _c, cls) in self.sightings.values() if cls == FIGHTER)

    def recent_deaths(self, turns=10):
        return sum(1 for t, _c in self.deaths if self.w.turn - t <= turns)

    def unsafe_cells(self):
        """Cells a worker shouldn't head for: next to enemy fighters, or where ours died recently unguarded."""
        w = self.w
        bad = set()
        for e in self.enemies:
            if e.cls == FIGHTER:
                bad.update(self._diamond(e.i, FLEE_RADIUS))
        guards = [r.i for r in w.my_rovers if r.cls == FIGHTER]
        for _t, c in self.deaths:
            if not any(w.manhattan(c, g) <= DEATH_RADIUS for g in guards):
                bad.update(self._diamond(c, DEATH_RADIUS))
        return bad

    def _diamond(self, i, r):
        w = self.w
        x0, y0 = w.xy(i)
        out = []
        for dy in range(-r, r + 1):
            k = r - abs(dy)
            for dx in range(-k, k + 1):
                x, y = x0 + dx, y0 + dy
                if 0 <= x < w.W and 0 <= y < w.H:
                    out.append(y * w.W + x)
        return out

    # ------------------------------------------------------------------ attacks
    def plan_attacks(self, o):
        """Fighters always hit; everyone helps finish a target off; workers gang up only when the group wins."""
        w = self.w
        attackers = {}
        for r in w.my_rovers:
            for e in self.adjacent[r.id]:
                attackers.setdefault(e.id, []).append(r)
        if not attackers:
            return
        by_id = {e.id: e for e in self.enemies}

        def key(eid):
            e = by_id[eid]
            total = sum(self.atk[r.id] for r in attackers[eid])
            killable = total >= e.hp
            value = w.stats.bounty(e.cls) + e.cargo
            return (not killable, e.hp, -value)

        for eid in sorted(attackers, key=key):
            e = by_id[eid]
            avail = [r for r in attackers[eid] if o.free(r)]
            if not avail:
                continue
            left = e.hp - self.planned.get(eid, 0)
            if left <= 0:
                continue
            total = sum(self.atk[r.id] for r in avail)
            if total >= left:
                # finishing blow: the fewest hits that kill it, fighters first (they hit harder)
                chosen, dmg = [], 0
                for r in sorted(avail, key=lambda r: (r.cls != FIGHTER, -self.atk[r.id])):
                    if dmg >= left:
                        break
                    chosen.append(r)
                    dmg += self.atk[r.id]
            else:
                chosen = [r for r in avail if r.cls == FIGHTER]
                if len(chosen) < len(avail) and self._gang_up_wins(e, avail):
                    chosen = avail
            for r in chosen:
                if o.attack(r, e):
                    self.planned[eid] = self.planned.get(eid, 0) + self.atk[r.id]

    def _gang_up_wins(self, target, group):
        """Does the group kill the target before the enemies next to it kill one of ours?"""
        w = self.w
        dmg = sum(self.atk[r.id] for r in group)
        turns_to_kill = -(-target.hp // max(1, dmg))
        near = {e.id: e for r in group for e in self.adjacent[r.id]}
        enemy_dmg = sum(self.atk[e.id] for e in near.values())
        weakest = min(r.hp for r in group)
        turns_to_lose = -(-weakest // max(1, enemy_dmg))
        return turns_to_kill < turns_to_lose

    def free_attacks(self, o):
        """After movement is planned: anyone still idle next to an enemy attacks (focus on the most-hit target)."""
        for r in self.w.my_rovers:
            if not o.free(r) or not self.adjacent.get(r.id):
                continue
            targets = sorted(self.adjacent[r.id], key=lambda e: (-(self.planned.get(e.id, 0)), e.hp))
            for e in targets:
                if o.attack(r, e):
                    self.planned[e.id] = self.planned.get(e.id, 0) + self.atk[r.id]
                    break

    # ------------------------------------------------------------------ stepping away
    def should_flee(self, r):
        """Workers step away when the enemies around them out-hit our side."""
        if r.cls == FIGHTER:
            return False
        w = self.w
        threats = [e for e in self.enemies if w.manhattan(r.i, e.i) <= FLEE_RADIUS]
        if not threats:
            return False
        threat = sum(self.threat_of(e) for e in threats)
        if threat <= 0:
            return False
        friends = [f for f in w.my_rovers if w.manhattan(r.i, f.i) <= FLEE_RADIUS]
        strength = sum(self.atk[f.id] for f in friends)
        has_guard = any(f.cls == FIGHTER for f in friends)
        if strength >= 2 * threat or (has_guard and strength >= threat):
            return False
        return True

    def flee_field(self):
        """Cost to the nearest cell out of reach of enemy fighters."""
        w = self.w
        danger = set()
        for e in self.enemies:
            if self.threat_of(e) > 0:
                danger.update(self._diamond(e.i, FLEE_RADIUS))
        rock = ord("#")
        goals = [i for i in range(w.N) if i not in danger and w.terrain[i] != rock and i not in w.mines]
        return self.p.field(goals, key="flee")

    # ------------------------------------------------------------------ hunting
    def hunt_field(self):
        """Cost to a tile next to an enemy in our zone, or None when there's nothing worth fighting.
        Targets inside an enemy turret's range are left alone."""
        w = self.w
        tr = w.cfg["turret_range"]
        targets = [e for e in self.zone_enemies
                   if all(w.manhattan(e.i, v) > tr + 1 for v in self.enemy_vaults)]
        if not targets:
            return None
        goals = set()
        for e in targets:
            for _d, n in w.neighbors(e.i):
                if w.terrain[n] != ord("#"):
                    goals.add(n)
        if not goals:
            return None
        return self.p.field(sorted(goals), key="hunt")

    def hunt_ok(self, field, r):
        return field is not None and field[r.i] <= HUNT_MAX_COST
