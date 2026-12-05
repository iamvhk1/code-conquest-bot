"""Outer ring: groups of Standards posted on the enemy's approach routes to our mining fields.

Bodyguard pairs (escort.py) protect a Miner once an enemy is on it; the ring stops enemies before they get there, so
Miners keep mining. Layers: ring outside, pairs inside (for anything that leaks through, e.g. via portals).

Posts: for each field we mine, follow the enemy's own shortest path from the field towards their vault (portals and
oil included) POST_STEPS steps: that's the tile raiders come through. Posts closer than POST_MERGE merge; the most
important RING_POSTS posts (most Miners behind them, recent threats) get RING_GROUP Standards each (groups, not
singles: a lone ring Standard just loses a duel to a raid group).
Ring Standards stand at their post (mining if there's ore), attack anything that comes within RING_LEASH of the
post - raiders, Miners, Carriers - through the group hunt (combat.plan_hunt: go in together or wait), pick up the
coins dropped by kills near the post, and hand cargo to Carriers / walk it home when it's quiet.
Grows with the economy from RING_START: one post per MINERS_PER_POST Miners (up to RING_POSTS).
"""
FIGHTER = "STANDARD"
RING_START = 40
MINERS_PER_POST = 3       # the ring grows with the economy: 1 post from 3 Miners, 2 from 6, 3 from 9
                          # (an on/off switch at 6 Miners never fired on raided maps: m02 peaked at 4 Miners)
RAID_MEMORY = 60          # turns a raid keeps the ring up even with few Miners
POST_STEPS = 5            # post = this many steps from the field along the enemy's path home
POST_MERGE = 4            # posts closer than this (Manhattan) merge
RING_POSTS = 3
RING_GROUP = 2
RING_LEASH = 6            # ring Standards fight and loot within this distance of their post
AT_POST = 1               # within this distance of the post counts as in position
GIVE_FRACTION = 0.5


class Ring:
    def __init__(self, world, pather, econ, combat, escorts):
        self.w, self.p, self.econ, self.combat, self.escorts = world, pather, econ, combat, escorts
        self.posts = []           # cells
        self.assign = {}          # Standard id -> post cell
        self.short = 0
        self.last_raid = -10 ** 6
        self.enabled = True       # set by the strategy: the ring only exists once raids have started

    def posts_allowed(self):
        """How many posts the economy pays for (an early raid-triggered ring starved m10 of Miners)."""
        w = self.w
        if not self.enabled or w.turn < RING_START:
            return 0
        miners = sum(1 for r in w.my_rovers if r.cls == "MINER")
        # at least one post once raids have started (enabled), however many Miners we have: on m02 the post
        # vanished when Miners died, exactly when it was needed
        return min(RING_POSTS, max(1, miners // MINERS_PER_POST))

    def active(self):
        return self.posts_allowed() > 0

    def update(self, enemy_field, exclude=()):
        w, econ = self.w, self.econ
        if enemy_field is None or not self.active():
            self.posts, self.assign, self.short = [], {}, 0
            return
        # candidate posts, weighted by the Miners they shield (+ recent threat on that field)
        cands = []
        for f in econ.fields:
            miners = len(econ.group[f.fid]["miners"])
            if not miners:
                continue
            post = self.walk_out(f.anchor, enemy_field)
            if post is None:
                continue
            weight = miners + (3 if f.anchor in self.escorts.threat else 0)
            cands.append((weight, post))
        cands.sort(key=lambda c: -c[0])
        posts = []
        for _wt, c in cands:
            if all(w.manhattan(c, q) >= POST_MERGE for q in posts):
                posts.append(c)
            if len(posts) >= self.posts_allowed():
                break
        # keep posts stable: snap to an old post if one is close (so ring Standards don't wander every turn)
        stable = []
        for c in posts:
            old = [q for q in self.posts if w.manhattan(q, c) < POST_MERGE]
            stable.append(old[0] if old else c)
        self.posts = stable

        standards = {r.id: r for r in w.my_rovers if r.cls == FIGHTER and r.id not in exclude}   # before guards
        keep, count = {}, {}
        for rid, post in self.assign.items():
            if rid in standards and post in self.posts and count.get(post, 0) < RING_GROUP:
                keep[rid] = post
                count[post] = count.get(post, 0) + 1
        self.assign = keep
        free = [r for r in standards.values() if r.id not in self.assign]
        missing = 0
        for post in self.posts:
            while count.get(post, 0) < RING_GROUP:
                if not free:
                    missing += RING_GROUP - count.get(post, 0)
                    break
                r = min(free, key=lambda r: (w.manhattan(r.i, post), r.id))
                free.remove(r)
                self.assign[r.id] = post
                count[post] = count.get(post, 0) + 1
        self.short = missing

    def walk_out(self, start, enemy_field):
        """Follow the enemy's shortest path from `start` towards their vault for POST_STEPS steps."""
        i = start
        for _ in range(POST_STEPS):
            steps = self.p.steps(i, enemy_field, avoid_turrets=False)
            if not steps:
                break
            nxt = min(steps, key=lambda s: enemy_field[s[3]])[3]
            if enemy_field[nxt] >= enemy_field[i]:
                break
            i = nxt
        return i

    def leash(self):
        return {rid: (post, RING_LEASH) for rid, post in self.assign.items()}

    # ------------------------------------------------------------------ ring Standard behaviour
    def act(self, o, r, home_field):
        w = self.w
        post = self.assign.get(r.id)
        if post is None:
            return None
        if r.cargo > 0 and w.turns_left() <= home_field[r.i] + w.end_margin:
            return home_field
        if r.cargo > 0 and r.cargo >= w.cap(r) * GIVE_FRACTION:
            for c in self.econ.adjacent_carriers(o, r):
                if o.transfer(r, c):
                    return None
        if r.cargo >= w.cap(r):
            return home_field if self.combat.alert() == 0 else None
        # loot: coins dropped near the post
        loot = [i for i in w.disc(post, RING_LEASH) if w.coins[i] > 0 and w.coins_seen[i] == w.turn
                and w.manhattan(i, post) <= RING_LEASH and i not in w.mines]
        if loot:
            if r.i in loot:
                return None                          # picked up at the end of this turn
            return self.p.field(sorted(loot), key=("loot", post))
        if w.manhattan(r.i, post) <= AT_POST:
            if w.ore[r.i] > 0 and o.mine(r):
                return None
            return None
        rock = ord("#")
        goals = [i for i in w.disc(post, AT_POST) if w.manhattan(i, post) <= AT_POST
                 and w.terrain[i] != rock and i not in w.mines]
        return self.p.field(goals, key=("post", post)) if goals else None
