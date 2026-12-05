"""Bodyguards: one Standard per Miner on fields that are under threat (replaces the first per-field escorts).

A field is threatened when it has Miners and either
  - enemies were seen near its Miners in the last THREAT_MEMORY turns, or
  - one of our rovers died there in that time, or
  - it is contested (the enemy reaches it about as fast as we do; economy.Field.contested).
Every Miner on a threatened field gets its own Standard (a pair). The guard
  - stays within GUARD_DIST of its Miner and mines next to it (a Standard mines 10/turn), handing its ore to the
    field's Carriers like the Miner does, so a pair still makes ~30 ore/turn instead of 20;
  - fights with its Miner when an enemy comes (combat.plan_attacks lets the Miner hit back when its guard is there);
  - joins group hunts against enemies within LEASH of its Miner (combat.plan_hunt), which brings the neighbouring
    pairs over when a raid is too big for one pair, and goes back to its Miner once the fight is over.
Unpaired Standards keep hunting in our zone. When threatened Miners are missing guards, `short` asks
strategy.spend for more Standards (capped there by the number of Miners).
Why a guard per Miner: in the m02 replays every Miner death was one raider vs one Miner, while the per-field escorts
stood next to a different Miner. One Standard + one Miner beat a raider with ARMOR 2 (strength 5,400 vs 3,600).
"""
FIGHTER = "STANDARD"
THREAT_MEMORY = 40       # turns an enemy seen near a field keeps it guarded
THREAT_RADIUS = 6        # enemies this close to a field's Miners threaten it
LEASH = 6                # guards only hunt enemies this close to their Miner
GUARD_DIST = 1           # a guard this close to its Miner is in position
GIVE_FRACTION = 0.5      # guards hand ore to an adjacent Carrier once this full
QUIET_RADIUS = 8         # no enemy this close to its Miner: a full guard may walk its ore home
REPAIR_DIST = 10         # a pair this far apart (the Miner moved to a far field) is redone with a nearer Standard
ORPHAN_TURNS = 10        # a guard whose Miner was killed hunts the killers this long before taking a new Miner
ALWAYS_PAIR = True       # every Miner gets a guard from the start (threat-only pairing was too late: raiders
                         # arrived before the guard, m02 heavy raider t54-62)


class Escorts:
    def __init__(self, world, pather, econ, combat):
        self.w, self.p, self.econ, self.combat = world, pather, econ, combat
        self.threat = {}         # field anchor -> last turn it was threatened
        self.assign = {}         # guard (Standard) id -> Miner id
        self.needed = {}         # field anchor -> Miners there that want a guard (debug)
        self.short = 0           # Miners without a guard after assignment
        self.short_threat = 0    # ... of which on threatened fields (bought before anything else)
        self.orphans = {}        # guard id -> (turn its Miner died, where)
        self.always = ALWAYS_PAIR  # set by the strategy: True once raids have started (adaptive defence)

    # ------------------------------------------------------------------ per turn
    def update(self, exclude=()):
        w, econ = self.w, self.econ
        turn = w.turn
        for f in econ.fields:
            miners = econ.group[f.fid]["miners"]
            if not miners:
                continue
            near = any(w.manhattan(e.i, m.i) <= THREAT_RADIUS for e in w.enemies for m in miners)
            died = any(t == turn and any(w.manhattan(c, m.i) <= THREAT_RADIUS for m in miners)
                       for t, c in self.combat.deaths)
            if near or died:
                self.threat[f.anchor] = turn
        self.threat = {a: t for a, t in self.threat.items() if turn - t <= THREAT_MEMORY}

        # Miners that want a guard
        wanting = []
        self.needed = {}
        for f in econ.fields:
            miners = econ.group[f.fid]["miners"]
            # Tested pairing our free starting Standards with Miners from the start (lean mode too): lead vs
            # Python 9,229 -> 7,354 and vs raider -804 -> -1,689 on the 16-game set (they are the opening's
            # income). So before raids start, only threatened/contested fields get guards.
            if miners and (self.always or f.anchor in self.threat or getattr(f, "contested", False)):
                wanting.extend(miners)
                self.needed[f.anchor] = len(miners)
        want_ids = {m.id for m in wanting}
        threatened = {m.id for f in econ.fields if f.anchor in self.threat or getattr(f, "contested", False)
                      for m in econ.group[f.fid]["miners"]}
        guards = {r.id: r for r in w.my_rovers if r.cls == FIGHTER and r.id not in exclude}

        # guards whose Miner was killed hunt for a while (combat.plan_hunt treats them as urgent)
        alive_ids = {r.id for r in w.my_rovers}
        last_pos = self.combat.last_pos_prev
        for g, m in self.assign.items():
            if g in guards and m not in alive_ids:
                self.orphans[g] = (turn, last_pos.get(m, guards[g].i))
        self.orphans = {g: v for g, v in self.orphans.items() if g in guards and turn - v[0] <= ORPHAN_TURNS}
        # keep pairs that are still valid and close enough, then pair the nearest free Standards with unguarded Miners
        by_id = w.rover_by_id
        self.assign = {g: m for g, m in self.assign.items() if g in guards and m in want_ids
                       and w.manhattan(guards[g].i, by_id[m].i) <= REPAIR_DIST}
        guarded = set(self.assign.values())
        free = [r for r in guards.values() if r.id not in self.assign and r.id not in self.orphans]
        unguarded = [m for m in wanting if m.id not in guarded]
        unguarded.sort(key=lambda m: (m.id not in threatened,
                                      min((w.manhattan(m.i, e.i) for e in w.enemies), default=99)))
        missing = missing_threat = 0
        for m in unguarded:                          # threatened, most exposed Miners first
            if not free:
                missing += 1
                missing_threat += m.id in threatened
                continue
            g = min(free, key=lambda r: (w.manhattan(r.i, m.i), r.id))
            free.remove(g)
            self.assign[g.id] = m.id
        self.short = missing
        self.short_threat = missing_threat

    # ------------------------------------------------------------------ queries
    def ward(self, r):
        """The Miner this guard protects, or None."""
        mid = self.assign.get(r.id)
        return self.w.rover_by_id.get(mid) if mid is not None else None

    def guard_of(self, miner_id):
        for g, m in self.assign.items():
            if m == miner_id:
                return self.w.rover_by_id.get(g)
        return None

    def leash(self):
        """{guard id: (cell, radius)} for combat.plan_hunt."""
        out = {}
        for gid in self.assign:
            r = self.w.rover_by_id.get(gid)
            m = self.ward(r) if r is not None else None
            if m is not None:
                out[gid] = (m.i, LEASH)
        return out

    # ------------------------------------------------------------------ guard behaviour
    def act(self, o, r, home_field):
        """Returns the field to move along, or None (acted / staying)."""
        w = self.w
        if r.cargo > 0 and w.turns_left() <= home_field[r.i] + w.end_margin:
            return home_field
        m = self.ward(r)
        if m is None:
            return None
        if r.cargo > 0 and r.cargo >= w.cap(r) * GIVE_FRACTION:
            for c in self.econ.adjacent_carriers(o, r):
                if o.transfer(r, c):
                    return None
        # full, no Carrier to take it and no enemy in sight: walk the ore home and come back (early on there are
        # no Carriers; guards that just stood there full cost ~2,500 lead in the opening)
        if r.cargo >= w.cap(r) and not any(w.manhattan(e.i, m.i) <= QUIET_RADIUS for e in w.enemies):
            return home_field
        if w.manhattan(r.i, m.i) <= GUARD_DIST + 1:
            if r.cargo < w.cap(r) and o.mine(r):
                return None
            if w.manhattan(r.i, m.i) <= GUARD_DIST:
                return None                          # in position, nothing to mine here
        # move next to the Miner, preferring tiles with ore (the guard mines there) that the Miner isn't on
        rock = ord("#")
        goals = [n for _d, n in w.neighbors(m.i) if w.terrain[n] != rock and n not in w.mines]
        if not goals:
            return None
        seeds = {g: (0 if w.ore[g] > 0 and r.cargo < w.cap(r) else 1) for g in goals}
        return self.p.field(seeds, key=("guard", m.id, r.cargo < w.cap(r)))
