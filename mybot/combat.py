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
NON_COMBAT = ("SCOUT",)             # Carriers fight when light or finishing kills; Scout never attacks
CARRIER_FIGHT_MAX_CARGO = 60        # Carriers below this cargo help Standards fight and gang up
FLEE_RADIUS = 2          # enemies this close can be next to us after their move
ZONE_MARGIN = 4          # "our zone": cells up to this much closer to an enemy vault than to ours still count
GUARD_RADIUS = 6         # also defend wherever our non-fighters are, within this distance
HUNT_MAX_COST = 20       # Standards further than this (path cost) from a target keep doing their job
DEATH_MEMORY = 25        # turns we remember where our rovers died
DEATH_RADIUS = 3
SIGHTING_MEMORY = 10     # turns an enemy sighting in our zone keeps us on alert

# Group hunting: Standards go in together or not at all.
# Fight strength of a group = total attack * total hp (Lanchester's square law: damage dealt over the time the group
# survives), so 2 Standards are 4x one Standard, not 2x.
ENGAGE_RATIO = 1.2       # the hunters arriving together must out-strength the enemies around the target by this
URGENT_RATIO = 0.8       # ... or by this when the target is right next to one of our rovers
GATHER_SLACK = 3         # hunters within this much extra path cost of the nearest one count as arriving together
ENEMY_GROUP_RADIUS = 3   # enemies this close to the target fight alongside it
RALLY_DIST = 3           # while gathering, wait this far (Manhattan) from the enemies
# Workers trust guards: they keep mining near enemies when our Standards nearby clearly win the fight.
TRUST_RADIUS = 2         # Standards this close to a worker (or an enemy) count as its guards (further ones arrive too late)
TRUST_RATIO = 1.5        # guards further than FLEE_RADIUS must out-fight the threat by this much
SELF_LEASH = 4           # leashed Standards (guards, ring) also fight enemies this close to themselves
JOIN_DIST = 3            # a Standard this close never walks away from a teammate who is fighting
DEFEND_RATIO = 0.6       # enemies hitting one of our workers: engage even when somewhat weaker (m02: two of ours
                         # waited 6 turns 1-2 tiles away while a raider killed a Carrier and a Miner)
JOIN_REACH = 3           # a Miner this close to the enemy its guard fights steps in to help
JOIN_HITS = 2            # ... if it survives at least this many hits from the enemies there
FLEE_ALONE_COST = 3     # fleeing workers prefer safe cells next to a Standard (others cost this much extra)


class Combat:
    def __init__(self, world, pather):
        self.w, self.p = world, pather
        self.deaths = []             # (turn, cell) where our rovers were last seen before disappearing
        self.last_pos = {}
        self.last_pos_prev = {}
        self.last_cls = {}
        self.sightings = {}          # enemy id -> (turn, cell, cls) last seen inside our zone
        self.kills_seen = 0

    # ------------------------------------------------------------------ per-turn state
    def begin_turn(self):
        w = self.w
        for rid in w.lost_ids:
            # a Scout lost on lookout near the enemy isn't an attack on our economy: counting it set off
            # "fighting" (Standards, ARMOR, danger zones) vs the passive Python starter on m02 (11,355 -> 2,123)
            if rid in self.last_pos and self.last_cls.get(rid) != "SCOUT":
                self.deaths.append((w.turn, self.last_pos[rid]))
        self.last_pos_prev = self.last_pos
        self.last_pos = {r.id: r.i for r in w.my_rovers}
        self.last_cls = {r.id: r.cls for r in w.my_rovers}
        self.deaths = [d for d in self.deaths if w.turn - d[0] <= DEATH_MEMORY]

        rng = w.cfg["attack_range"]
        self.enemies = list(w.enemies)
        self.atk = {r.id: w.attack_of(r) for r in w.my_rovers + self.enemies}
        self.adjacent = {r.id: [e for e in self.enemies if w.manhattan(r.i, e.i) <= rng] for r in w.my_rovers}
        self.planned = {}            # enemy id -> damage we've committed this turn
        self.attacking = set()       # our rover ids attacking this turn
        self.target_of = {}          # our rover id -> enemy it attacks this turn
        self.killed_cells = set()    # enemy tiles guaranteed to be cleared by our attacks this turn
        self.killed_loot = {}        # cell -> cargo of enemy killed there this turn
        self.last_hunt_field = None
        self.engaging = set()        # our Standards that plan_hunt sends into a fight this turn (not to a rally point)
        if not hasattr(self, "ring_posts"):
            self.ring_posts, self.ring_radius = [], 0

        others = [w.idx(*v) for p, v in w.vaults.items() if p != w.me]
        self.enemy_vaults = others
        # the Scout doesn't extend our zone: on lookout near the enemy's side it made every enemy it saw a
        # "threat" (alert, Standards bought, hunts far away), which wrecked m02 vs Python (10,683 -> 2,750)
        workers = [r.i for r in w.my_rovers if r.cls not in (FIGHTER, "SCOUT")]
        owner = getattr(self, "attack_owner", None)          # 4-player strike: that player's rovers, anywhere
        self.zone_enemies = [e for e in self.enemies
                             if (owner is not None and e.owner == owner) or self._in_zone(e.i, others, workers)]
        for e in self.zone_enemies:
            self.sightings[e.id] = (w.turn, e.i, e.cls)
        self.sightings = {k: v for k, v in self.sightings.items() if w.turn - v[0] <= SIGHTING_MEMORY}

    def _in_zone(self, i, enemy_vaults, workers):
        if getattr(self, "attack_mode", False):
            return True                     # aggressive mode, attack phase: every enemy is a target, anywhere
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
            if self.planned.get(e.id, 0) >= e.hp:
                continue
            if e.cls == FIGHTER and not self.guards_win(e):
                bad.update(self._diamond(e.i, FLEE_RADIUS))
        guards = [r.i for r in w.my_rovers if r.cls == FIGHTER]
        for _t, c in self.deaths:
            if not any(w.manhattan(c, g) <= TRUST_RADIUS for g in guards):
                bad.update(self._diamond(c, DEATH_RADIUS))
        return bad

    def guards_win(self, e):
        """Do our Standards near enemy `e` out-fight it and its friends by TRUST_RATIO? Then workers can keep
        mining next to it: the guards take the fight."""
        w = self.w
        guards = [r for r in w.my_rovers if r.cls == FIGHTER and w.manhattan(r.i, e.i) <= TRUST_RADIUS]
        if not guards:
            return False
        foes = [x for x in self.enemies if w.manhattan(x.i, e.i) <= ENEMY_GROUP_RADIUS and self.threat_of(x) > 0]
        threat = sum(self.threat_of(x) for x in foes) * sum(x.hp for x in foes)
        return self.power(guards) >= TRUST_RATIO * threat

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
            if r.cls in NON_COMBAT:
                continue
            for e in self.adjacent[r.id]:
                attackers.setdefault(e.id, []).append(r)
        if not attackers:
            return
        by_id = {e.id: e for e in self.enemies}

        def key(eid):
            # focus fire: the enemy that the rovers still free to hit it kill fastest TOGETHER (turns to kill =
            # hp / their total damage), killable this turn first. Lowest-HP-first split our hits: on m02 two
            # Standards both touching raider S13 hit two different raiders.
            e = by_id[eid]
            free = [r for r in attackers[eid] if o.free(r)]
            total = sum(self.atk[r.id] for r in free)
            left = e.hp - self.planned.get(eid, 0)
            killable = total >= left
            value = w.stats.bounty(e.cls) + e.cargo
            return (not killable, left / float(max(1, total)), -len(free), e.hp, -value)

        todo = set(attackers)
        while todo:
            eid = min(todo, key=key)                # re-picked after every assignment
            todo.discard(eid)
            e = by_id[eid]
            avail = [r for r in attackers[eid] if o.free(r)]
            if not avail:
                continue
            left = e.hp - self.planned.get(eid, 0)
            if left <= 0:
                continue
            total = sum(self.atk[r.id] for r in avail)
            if total >= left:
                # finishing blow: the fewest hits that kill it, fighters first, then Miners, then light Carriers
                chosen, dmg = [], 0
                for r in sorted(avail, key=lambda r: (
                        r.cls != FIGHTER, r.cls == "CARRIER",
                        r.cls == "CARRIER" and r.cargo >= CARRIER_FIGHT_MAX_CARGO,
                        r.cargo, -self.atk[r.id])):
                    if dmg >= left:
                        break
                    chosen.append(r)
                    dmg += self.atk[r.id]
            else:
                # non-lethal trades: Carriers keep hauling/fleeing instead of trading hits
                chosen = [r for r in avail if r.cls == FIGHTER]
                miners = [r for r in avail if r.cls != "CARRIER"]
                if chosen:
                    chosen = miners         # one of our Standards is on it: Miners hit back too
                elif miners and self._gang_up_wins(e, miners):
                    chosen = miners
            for r in chosen:
                if r.cls != FIGHTER and self.one_hit(r) and not (total >= left and not self._other_one_hit(r, e)):
                    continue                # a worker one hit from death steps away unless killing e saves it
                if o.attack(r, e):
                    self.planned[eid] = self.planned.get(eid, 0) + self.atk[r.id]
                    self.attacking.add(r.id)
                    self.target_of[r.id] = e
            if self.planned.get(eid, 0) >= e.hp:
                self.killed_cells.add(e.i)
                if e.cargo > 0:
                    self.killed_loot[e.i] = self.killed_loot.get(e.i, 0) + e.cargo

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
            if not o.free(r) or not self.adjacent.get(r.id) or r.cls in NON_COMBAT:
                continue
            targets = sorted(self.adjacent[r.id], key=lambda e: (-(self.planned.get(e.id, 0)), e.hp))
            for e in targets:
                if o.attack(r, e):
                    self.planned[e.id] = self.planned.get(e.id, 0) + self.atk[r.id]
                    self.attacking.add(r.id)
                    self.target_of[r.id] = e
                    break

    # ------------------------------------------------------------------ stepping away
    def one_hit(self, r):
        """Could an enemy within reach next turn kill this rover with one hit?"""
        w = self.w
        return any(w.manhattan(r.i, e.i) <= FLEE_RADIUS and self.atk[e.id] >= r.hp for e in self.enemies)

    def _other_one_hit(self, r, target):
        """Could a surviving enemy other than `target` one-hit `r`?"""
        w = self.w
        return any(e.id != target.id and self.planned.get(e.id, 0) < e.hp
                   and w.manhattan(r.i, e.i) <= FLEE_RADIUS and self.atk[e.id] >= r.hp
                   for e in self.enemies)

    def join_field(self, r, guard):
        """A Miner steps in next to the enemy its guard is fighting, when it survives at least JOIN_HITS hits
        from the enemies there and guard + Miner out-fight them. Returns a field, or None."""
        w = self.w
        e = self.target_of.get(guard.id) if guard is not None else None
        if e is None or w.manhattan(r.i, e.i) > JOIN_REACH:
            return None
        foes = [x for x in self.enemies if w.manhattan(x.i, e.i) <= ENEMY_GROUP_RADIUS]
        if r.hp <= JOIN_HITS * max(self.atk[x.id] for x in foes):
            return None
        if self.power([guard, r]) < self.power(foes):
            return None
        rock = ord("#")
        goals = [n for _d, n in w.neighbors(e.i) if w.terrain[n] != rock and n not in w.mines and n != guard.i]
        return self.p.field(goals, key=("join", e.id)) if goals else None

    def should_flee(self, r):
        """Workers step away when the enemies around them out-hit our side; an outnumbered non-engaging Standard steps back."""
        w = self.w
        if r.cls == FIGHTER:
            if r.id in self.attacking or r.id in self.engaging:
                return False
            threats = [e for e in self.enemies if w.manhattan(r.i, e.i) <= FLEE_RADIUS and self.threat_of(e) > 0]
            if not threats:
                return False
            guards = [f for f in w.my_rovers if f.cls == FIGHTER and w.manhattan(r.i, f.i) <= TRUST_RADIUS]
            return self.power(guards) < self.threat_power(threats)
        threats = [e for e in self.enemies if w.manhattan(r.i, e.i) <= FLEE_RADIUS]
        if not threats:
            return False
        if self.one_hit(r):
            return True                     # one hit from death: never stay near a raider, guard or not
        threat_atk = sum(self.threat_of(e) for e in threats)
        if threat_atk <= 0:
            return False
        threat = threat_atk * sum(e.hp for e in threats)            # Lanchester strength, as in plan_hunt
        # Only rovers that will really fight count: our Standards (within TRUST_RADIUS: they come to the fight) and
        # workers already attacking this turn. Workers that mine, haul or hand over don't fight back, so counting
        # them made Miners keep mining next to raiders until they died.
        guards = [f for f in w.my_rovers if f.cls == FIGHTER and w.manhattan(r.i, f.i) <= TRUST_RADIUS]
        fighting = [f for f in w.my_rovers if f.cls != FIGHTER and f.id in self.attacking
                    and w.manhattan(r.i, f.i) <= FLEE_RADIUS]
        if (not any(e.cls == FIGHTER for e in threats)
                and (r.cls != "CARRIER" or r.cargo < CARRIER_FIGHT_MAX_CARGO)
                and r.cls not in NON_COMBAT):
            fighting.append(r)                                     # vs enemy workers we can stand and hit back
        strength = self.power(guards + fighting)
        close_guard = any(w.manhattan(r.i, f.i) <= FLEE_RADIUS for f in guards)
        if close_guard and strength >= threat:
            return False
        if guards and strength >= TRUST_RATIO * threat:
            return False
        if not guards and strength >= 2 * threat:
            return False
        return True

    def flee_field(self):
        """Cost to the nearest cell out of reach of enemy fighters, preferring cells next to one of our Standards."""
        w = self.w
        danger = set()
        for e in self.enemies:
            if self.threat_of(e) > 0:
                danger.update(self._diamond(e.i, FLEE_RADIUS))
        guarded = set()
        for r in w.my_rovers:
            if r.cls == FIGHTER:
                guarded.update(self._diamond(r.i, 1))
        rock = ord("#")
        goals = {i: (0 if i in guarded else FLEE_ALONE_COST) for i in range(w.N)
                 if i not in danger and w.terrain[i] != rock and i not in w.mines}
        return self.p.field(goals, key="flee")

    # ------------------------------------------------------------------ hunting
    def hunt_field(self):
        """Cost to a tile next to an enemy in our zone, or None when there's nothing worth fighting.
        Targets inside an enemy turret's range are left alone."""
        w = self.w
        tr = w.cfg["turret_range"]
        pool = {e.id: e for e in self.zone_enemies}
        for e in self.enemies:                       # the outer ring also fights anything near its posts
            if any(w.manhattan(e.i, q) <= self.ring_radius for q in self.ring_posts):
                pool[e.id] = e
        targets = [e for e in pool.values()
                   if all(w.manhattan(e.i, v) > tr + 1 for v in self.enemy_vaults)]
        self.hunt_targets = targets
        if not targets:
            return None
        goals = set()
        for e in targets:
            for _d, n in w.neighbors(e.i):
                if w.terrain[n] != ord("#"):
                    goals.add(n)
        if not goals:
            return None
        self.last_hunt_field = self.p.field(sorted(goals), key="hunt")
        return self.last_hunt_field

    def hunt_ok(self, field, r):
        return field is not None and field[r.i] <= HUNT_MAX_COST

    def threat_power(self, foes):
        """Lanchester strength of enemies, using threat_of (their workers count half)."""
        if not foes:
            return 0
        return sum(self.threat_of(e) for e in foes) * sum(e.hp for e in foes)

    def power(self, group):
        """Lanchester strength: total attack * total hp."""
        if not group:
            return 0
        return sum(self.atk[r.id] for r in group) * sum(r.hp for r in group)

    def plan_hunt(self, hunters, leash=None, urgent=()):
        """Group hunting. `hunters`: Standards free to fight; `leash`: {rover id: (cell, radius)} for escorts, who only
        chase targets within `radius` of `cell`. Returns {rover id: field to move along}: the hunt field when the
        hunters that arrive together out-fight the enemies around their target, otherwise a rally ring a few tiles
        from those enemies where they wait for each other (and for new Standards). Rovers left out do their own job."""
        w = self.w
        field = self.hunt_field()
        if field is None:
            return {}
        targets = self.hunt_targets
        leash = leash or {}
        groups = {}
        attacking = getattr(self, "attack_mode", False) or getattr(self, "attack_owner", None) is not None
        for r in hunters:
            if field[r.i] > HUNT_MAX_COST and not attacking:
                continue
            near = targets
            if r.id in leash:
                c, rad = leash[r.id]
                near = [e for e in targets if w.manhattan(e.i, c) <= rad or w.manhattan(e.i, r.i) <= SELF_LEASH]
            # stick to the fight next to you: a teammate fighting within JOIN_DIST decides the target
            # (m02: a Standard walked off through a portal to chase another raider while its neighbour lost a duel)
            busy = [self.target_of[f.id] for f in w.my_rovers if f.id in self.target_of and f.id != r.id
                    and f.cls == FIGHTER and w.manhattan(f.i, r.i) <= JOIN_DIST]
            busy = [x for x in busy if x.id in {t.id for t in targets}]
            if busy:
                e = min(busy, key=lambda x: (w.manhattan(r.i, x.i), x.hp, x.id))
            elif near:
                e = min(near, key=lambda e: (w.manhattan(r.i, e.i), e.id))
            else:
                continue
            groups.setdefault(e.id, (e, []))[1].append(r)
        # one group per enemy cluster: hunters aimed at different enemies of the same cluster fight together
        # (m02: two Standards 2 tiles apart each faced the same 2 raiders alone, and both waited)
        clusters = {}
        for _eid, (e, rs) in groups.items():
            foes = [x for x in self.enemies if w.manhattan(x.i, e.i) <= ENEMY_GROUP_RADIUS]
            key = min(x.id for x in foes)
            if key in clusters:
                old_e, old_rs, old_foes = clusters[key]
                seen = {x.id for x in old_foes}
                clusters[key] = (old_e, old_rs + rs, old_foes + [x for x in foes if x.id not in seen])
            else:
                clusters[key] = (e, list(rs), foes)
        out = {}
        for _key, (e, rs, foes) in clusters.items():
            theirs = self.power(foes)
            rs.sort(key=lambda r: field[r.i])
            d0 = field[rs[0].i]
            lead = rs[0]
            # arrived: close by path, or within GATHER_SLACK tiles of the leading hunter (a rock detour doesn't
            # stop it from joining in a turn or two)
            arrived = [r for r in rs if field[r.i] <= d0 + GATHER_SLACK or w.manhattan(r.i, lead.i) <= GATHER_SLACK]
            # ours already in the fight: anyone of ours next to one of these enemies (they're hitting it now)
            hunting = {r.id for r in rs}
            engaged = [f for f in w.my_rovers if f.id not in hunting
                       and (f.cls == FIGHTER or f.id in self.attacking)
                       and any(w.manhattan(f.i, x.i) <= 1 for x in foes)]
            ours = self.power(arrived + engaged)
            # urgent: a teammate is already fighting here, or a guard whose Miner was just killed is hunting;
            # defending: the enemies are hitting one of our workers
            ratio = URGENT_RATIO if engaged or any(r.id in urgent for r in rs) else ENGAGE_RATIO
            if any(f.cls != FIGHTER and any(w.manhattan(f.i, x.i) <= 1 for x in foes) for f in w.my_rovers):
                ratio = min(ratio, DEFEND_RATIO)
            if getattr(w, "debug", False):
                log("t%d hunt: target %d@%s foes %s | ours %s power %d vs %d x%.1f -> %s" % (
                    w.turn, e.id, w.xy(e.i), [x.id for x in foes], [r.id for r in arrived + engaged], ours, theirs,
                    ratio, "engage" if ours >= ratio * theirs else "wait"))
            if ours >= ratio * theirs:
                # everyone goes for the tiles around ONE raider (the one our first hunter reaches; hit together)
                focus = self.focus_field(e, rs, field)
                for r in rs:
                    out[r.id] = focus
                    self.engaging.add(r.id)
            else:
                rally = None
                for r in rs:
                    if engaged and field[r.i] <= JOIN_DIST:
                        out[r.id] = self.focus_field(e, [r], field)   # never walk away from a fighting teammate
                        self.engaging.add(r.id)
                    else:
                        rally = rally or self.rally_field(foes)
                        out[r.id] = rally
        return out

    def focus_field(self, e, rs, field):
        """Field to the free tiles next to enemy `e` (falls back to the shared hunt field)."""
        w = self.w
        rock = ord("#")
        goals = [n for _d, n in w.neighbors(e.i) if w.terrain[n] != rock and n not in w.mines]
        if not goals:
            return field
        f = self.p.field(sorted(goals), key=("focus", e.id))
        return f if all(f[r.i] < (1 << 29) for r in rs) else field

    def rally_field(self, foes):
        """Cells RALLY_DIST from the enemies (just out of their reach after a move), on our side if possible."""
        w = self.w
        rock = ord("#")
        key = ("rally",) + tuple(sorted(e.i for e in foes))
        cells = {}
        for e in foes:
            for i in self._diamond(e.i, RALLY_DIST):
                if w.manhattan(i, e.i) == RALLY_DIST and w.terrain[i] != rock and i not in w.mines:
                    exits = sum(1 for _d, n in w.neighbors(i) if w.terrain[n] != rock)
                    cells[i] = w.manhattan(i, w.home_i) + (4 if exits <= 2 else 0)
        for e in foes:                               # never wait inside anyone's reach
            for i in self._diamond(e.i, RALLY_DIST - 1):
                cells.pop(i, None)
        return self.p.field(cells, key=key) if cells else None
