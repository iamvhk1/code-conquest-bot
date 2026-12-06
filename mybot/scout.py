"""Scout: the first rover we buy. It never fights (it steps away from enemies, see combat.should_flee).

Jobs, in order (each turn it does the first one that still has something to do):
  1. clear mines on the routes Miners will walk: tiles within ROUTE_WIDTH of the path from our vault to the best
     fields that nobody has sensed yet (a Scout senses mines 2 tiles around itself; found mines are mirrored);
  2. explore: tiles of our half (plus MARGIN) we have never seen - on maps we don't know, this is where the ore
     is; with vision 7 the Scout maps it quickly, and symmetry mirrors everything it sees to the enemy half;
  3. portals on our half whose exit we don't know: step in once to learn where they lead;
  4. lookout: stand LOOKOUT_STEPS along the enemy's path towards our best field, so raiders are seen earlier
     (this also fires the adaptive defence switch sooner).
Why: our first Miners were hit by hidden mines before SENSOR was affordable; on unknown maps the bot only learns
where the ore is by seeing it (map knowledge was worth ~1,500 lead vs Python); and on m02 we saw raiders too late.
"""
ROUTE_WIDTH = 1          # clear mines this far either side of a route
ROUTE_FIELDS = 3         # routes to this many of the best fields
MARGIN = 4               # "our half" plus this many tiles past the middle line
LOOKOUT = True           # stand lookout once the other jobs are done (False: wait near our vault)
LOOKOUT_STEPS = 8        # lookout post: this many steps from our best field along the enemy's path home


class Scout:
    def __init__(self, world, pather, econ):
        self.w, self.p, self.econ = world, pather, econ
        self.phase = {}          # scout id -> last job (debug)

    def our_side(self, i, others):
        w = self.w
        return all(w.manhattan(i, w.home_i) < w.manhattan(i, v) + MARGIN for v in others)

    def route_cells(self, home_static):
        """Cells on the shortest paths from the best fields to our vault (following the home distance downhill)."""
        w, p = self.w, self.p
        cells = set()
        for f in self.econ.fields[:ROUTE_FIELDS]:
            i = f.anchor
            for _ in range(200):
                cells.add(i)
                if home_static[i] == 0:
                    break
                steps = p.steps(i, home_static, avoid_turrets=False)
                if not steps:
                    break
                nxt = min(steps, key=lambda s: home_static[s[3]])
                if home_static[nxt[3]] >= home_static[i]:
                    break
                if nxt[2] != nxt[3]:
                    cells.add(nxt[2])            # portal tile itself
                i = nxt[3]
        return cells

    def act(self, r, home_static, enemy_field):
        """Field to move along, or None to stay."""
        w, p = self.w, self.p
        rock = ord("#")
        others = [w.idx(*v) for q, v in w.vaults.items() if q != w.me]

        # 1. portals on our half we haven't been through: route to adjacent tiles (step onto portal in strategy)
        portal = ord("P")
        unk_portals = [i for i in range(w.N) if w.terrain[i] == portal and i not in w.portal_exit
                       and self.our_side(i, others)]
        if unk_portals:
            adj = [n for q in unk_portals for _d, n in w.neighbors(q)
                   if w.terrain[n] != rock and n not in w.mines]
            if adj:
                self.phase[r.id] = "portals"
                f = p.field(adj, key=("scout-portals", tuple(unk_portals)))
                if f[r.i] < (1 << 29):
                    return f

        # 2. unseen tiles on our half (corners/clusters): prefer cells whose mirrors are also unseen
        unknown = ord("?")
        unseen = [i for i in range(w.N) if w.terrain[i] == unknown and self.our_side(i, others)]
        if unseen:
            both = [i for i in unseen if all(w.terrain[m] == unknown for m in w.mirrors(i))]
            goals = both or unseen
            self.phase[r.id] = "explore"
            f = p.field(goals, key=("scout-explore", len(goals)))
            if f[r.i] < (1 << 29):
                return f

        # 3. mines on the Miners' routes (while SENSOR is not yet bought)
        if w.levels["SENSOR"] == 0:
            route = self.route_cells(home_static)
            goals = set()
            for c in route:
                for i in w.disc(c, ROUTE_WIDTH):
                    if (w.manhattan(i, c) <= ROUTE_WIDTH and not w.sensed_ever[i] and w.terrain[i] != rock
                            and i not in w.mines):
                        goals.add(i)
            if goals:
                self.phase[r.id] = "routes"
                return p.field(sorted(goals), key=("scout-routes", len(goals)))

        # 4. lookout on the enemy's route towards our best field
        if not LOOKOUT:
            self.phase[r.id] = "home"
            return p.field([w.home_i], key="scout-home") if w.manhattan(r.i, w.home_i) > 3 else None
        self.phase[r.id] = "lookout"
        if not self.econ.fields or enemy_field is None:
            return None
        post = self.econ.fields[0].anchor
        for _ in range(LOOKOUT_STEPS):
            steps = p.steps(post, enemy_field, avoid_turrets=False)
            if not steps:
                break
            nxt = min(steps, key=lambda s: enemy_field[s[3]])[3]
            if enemy_field[nxt] >= enemy_field[post]:
                break
            post = nxt
        if r.i == post:
            return None
        return p.field([post], key=("scout-lookout", post))
