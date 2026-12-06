"""Path costs over the known map.

Movement rules from the engine that shape the graph:
  - rock and the map edge block; known mines are treated as blocked
  - entering oil costs the next turn's move, so an oil cell costs 2
  - stepping onto a portal lands you on its partner in the same move (cost 1); portals whose
    exit we don't know are avoided (you'd be thrown somewhere unknown)
  - unknown cells ('?') are assumed open, at `unknown_cost`

A *field* is a reverse search from a set of goal cells: field[i] = cost from i to the nearest goal.
One field serves every rover heading to the same goals, so a turn needs only a few of them.
Fields are cached until the map changes or the turn ends.
"""
import heapq

INF = 1 << 30
PIN_COST = 40        # extra cost of a tile held by one of our rovers that won't move this turn


class Pather:
    def __init__(self, world, unknown_cost=1, oil_cost=2, turret_penalty=8, crowd_cost=3):
        self.w = world
        self.unknown_cost = unknown_cost
        self.oil_cost = oil_cost
        self.turret_penalty = turret_penalty
        self.crowd_cost = crowd_cost         # extra cost of a tile one of our rovers stands on (routes around packs)
        self.crowd = []
        self._version = None
        self._turn = None
        self._cache = {}
        self.fwd = []        # fwd[u] = [(dir, entered_cell, landing_cell, cost)]
        self.rev = []        # rev[v] = [(u, cost)]
        self.danger = []     # extra cost for landing in an enemy turret's range

    # ------------------------------------------------------------------ graph
    def _rebuild(self):
        w = self.w
        N, W, H = w.N, w.W, w.H
        terrain, mines, pexit = w.terrain, w.mines, w.portal_exit
        ROCK, OIL, PORTAL, UNKNOWN = ord("#"), ord("~"), ord("P"), ord("?")
        fwd = [[] for _ in range(N)]
        rev = [[] for _ in range(N)]
        for u in range(N):
            if terrain[u] == ROCK:
                continue
            x, y = u % W, u // W
            for d, nx, ny in (("N", x, y - 1), ("E", x + 1, y), ("S", x, y + 1), ("W", x - 1, y)):
                if not (0 <= nx < W and 0 <= ny < H):
                    continue
                n = ny * W + nx
                t = terrain[n]
                if t == ROCK or n in mines:
                    continue
                if t == PORTAL:
                    if w.turn <= w.portal_ban_until.get(n, -1):
                        continue
                    land = pexit.get(n)
                    if land is None:
                        continue
                    cost = 1
                elif t == OIL:
                    land, cost = n, self.oil_cost
                elif t == UNKNOWN:
                    land, cost = n, self.unknown_cost
                else:
                    land, cost = n, 1
                fwd[u].append((d, n, land, cost))
                rev[land].append((u, cost))
        self.fwd, self.rev = fwd, rev

        danger = [0] * N
        rng = w.cfg["turret_range"]
        for p, (vx, vy) in w.vaults.items():
            if p == w.me:
                continue
            for dy in range(-rng, rng + 1):
                for dx in range(-(rng - abs(dy)), rng - abs(dy) + 1):
                    x, y = vx + dx, vy + dy
                    if 0 <= x < W and 0 <= y < H:
                        danger[y * W + x] = self.turret_penalty
        self.danger = danger
        self._version = w.map_version

    def _sync(self):
        if self._version != self.w.map_version:
            self._rebuild()
            self._cache.clear()
        if self._turn != self.w.turn:
            self._cache.clear()
            self._turn = self.w.turn
            crowd = [0] * self.w.N
            for r in self.w.my_rovers:
                crowd[r.i] = self.crowd_cost
            self.crowd = crowd

    def pin(self, cells, cost=PIN_COST):
        """Our rovers on these cells won't move this turn (e.g. they're attacking): route around them like walls.
        Affects fields computed from now on (the cache is cleared)."""
        self._sync()
        changed = False
        for c in cells:
            if self.crowd[c] < cost:
                self.crowd[c] = cost
                changed = True
        if changed:
            self._cache.clear()

    def _extra(self, avoid_turrets, use_crowd):
        """Per-cell cost of landing there: turret danger and/or crowding."""
        if avoid_turrets and use_crowd:
            return [a + b for a, b in zip(self.danger, self.crowd)]
        if avoid_turrets:
            return self.danger
        if use_crowd:
            return self.crowd
        return [0] * self.w.N

    # ------------------------------------------------------------------ searches
    def field(self, goals, avoid_turrets=True, key=None, use_crowd=True):
        """Cost from every cell to the nearest goal cell. Cached per turn by `key` (or by the goal set).
        `goals` is a list of cells, or a dict {cell: starting cost} to make some goals less attractive."""
        self._sync()
        ck = (key if key is not None else tuple(sorted(goals)), avoid_turrets, use_crowd)
        f = self._cache.get(ck)
        if f is not None:
            return f
        dist = [INF] * self.w.N
        heap = []
        seeds = goals.items() if isinstance(goals, dict) else ((g, 0) for g in goals)
        for g, c0 in seeds:
            if c0 < dist[g]:
                dist[g] = c0
                heap.append((c0, g))
        heapq.heapify(heap)
        rev, extras = self.rev, self._extra(avoid_turrets, use_crowd)
        while heap:
            d, v = heapq.heappop(heap)
            if d > dist[v]:
                continue
            extra = extras[v]
            for u, cost in rev[v]:
                nd = d + cost + extra
                if nd < dist[u]:
                    dist[u] = nd
                    heapq.heappush(heap, (nd, u))
        self._cache[ck] = dist
        return dist

    def distances_from(self, start, avoid_turrets=True, limit=INF):
        """Forward search: cost from `start` to every cell (for analysis and target choice)."""
        self._sync()
        dist = [INF] * self.w.N
        dist[start] = 0
        heap = [(0, start)]
        fwd, danger = self.fwd, self.danger
        while heap:
            d, u = heapq.heappop(heap)
            if d > dist[u] or d > limit:
                continue
            for _d, _n, land, cost in fwd[u]:
                nd = d + cost + (danger[land] if avoid_turrets else 0)
                if nd < dist[land]:
                    dist[land] = nd
                    heapq.heappush(heap, (nd, land))
        return dist

    def steps(self, i, field, avoid_turrets=True):
        """Moves out of cell i, best first: [(total_cost, dir, entered_cell, landing_cell)]."""
        self._sync()
        danger, crowd = self.danger, self.crowd
        out = []
        for d, n, land, cost in self.fwd[i]:
            if field[land] >= INF:
                continue
            out.append((cost + (danger[land] if avoid_turrets else 0) + crowd[n] + field[land], d, n, land))
        out.sort()
        return out
