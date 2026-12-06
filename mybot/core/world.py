"""World model: everything the bot knows, remembered across turns.

Cells are addressed by index  i = y * W + x  (use xy()/idx() to convert).
terrain[i] is one of  '?' unknown  '.' open  '#' rock  '~' oil  'P' portal.
Known mines are kept separately in `mines` (a set of cell indices), because a mine sits on open ground.

Sources of knowledge, strongest first:
  1. what we see this turn (CELLS block)
  2. the precomputed tournament map, once known_maps has identified it and turn 1 confirmed it
  3. symmetry: every map is symmetric, so static terrain seen at one cell holds for its mirror cells
"""
import time

from .protocol import log
from .stats import Stats, UPGRADES, in_radius
from . import known_maps

# Hidden mine positions from the precomputed maps. Off until the organisers confirm this is allowed.
USE_PRECOMPUTED_MINES = False

DIRS = (("N", 0, -1), ("E", 1, 0), ("S", 0, 1), ("W", -1, 0))


class Rover:
    __slots__ = ("id", "owner", "x", "y", "i", "hp", "cargo", "cls", "stuck")

    def __init__(self, rid, owner, x, y, i, hp, cargo, cls, stuck):
        self.id, self.owner, self.x, self.y, self.i = rid, owner, x, y, i
        self.hp, self.cargo, self.cls, self.stuck = hp, cargo, cls, stuck

    def __repr__(self):
        return "Rover(%d p%d %s @%d,%d hp%d cargo%d%s)" % (
            self.id, self.owner, self.cls, self.x, self.y, self.hp, self.cargo, " stuck" if self.stuck else "")


class World:
    def __init__(self, init_lines):
        it = iter(init_lines)
        _, me, players, w, h, max_turns = next(it).split()
        self.me, self.P, self.W, self.H, self.max_turns = int(me), int(players), int(w), int(h), int(max_turns)
        self.cfg = {}
        for _ in range(int(next(it).split()[1])):
            k, v = next(it).split()
            self.cfg[k] = int(v)
        self.vaults = {}
        for _ in range(int(next(it).split()[1])):
            p, x, y = map(int, next(it).split())
            self.vaults[p] = (x, y)
        self.stats = Stats(self.cfg)

        W, H = self.W, self.H
        self.N = N = W * H
        self.home = self.vaults[self.me]
        self.home_i = self.idx(*self.home)
        self.vault_cells = {self.idx(*v): p for p, v in self.vaults.items()}

        # ---- map memory
        self.terrain = bytearray(b"?" * N)
        self.ore = [0] * N
        self.ore_src = bytearray(N)        # 0 unknown, 1 estimated (symmetry / stored map), 2 observed
        self.ore_seen = [-1] * N           # turn the ore value was last observed
        self.coins = [0] * N
        self.coins_seen = [-1] * N
        self.mines = set()                 # known (sensed / scanned / mirrored / stored) mines
        self.sensed_ever = bytearray(N)    # cells any of our rovers has sensed for mines at some point
        self.portal_exit = {}              # cell -> partner cell, for portals whose pair we know
        self.visible = bytearray(N)
        self.map_version = 0               # bumped whenever terrain, mines or portals change (pathing cache key)
        self.map_known = False             # full precomputed map applied

        # ---- symmetry: static features repeat at these transforms of every cell
        if self.P == 4:
            self._sym = (lambda x, y: (W - 1 - x, y), lambda x, y: (W - 1 - x, H - 1 - y), lambda x, y: (x, H - 1 - y))
        else:
            self._sym = (lambda x, y: (W - 1 - x, H - 1 - y),)

        # vault tiles are open ground, known from INIT
        for v in self.vaults.values():
            self._set_terrain(self.idx(*v), ".")

        self.km = known_maps.KnownMap.from_init(self.P, W, H, self.cfg, self.vaults)
        if self.km.candidates:
            log("known_maps: %d candidate(s) at INIT: %s" % (len(self.km.candidates), [m.id for m in self.km.candidates]))
        else:
            log("known_maps: no stored map matches, exploring from scratch")

        # ---- per-turn state
        self.turn = 0
        self.players = {}
        self.my_rovers = []
        self.enemies = []
        self.rover_by_id = {}
        self.enemy_seen = {}               # id -> (turn, Rover) last sighting
        self.lost_ids = []                 # my rovers that disappeared since last turn
        self.blocked = {}                  # rover id -> turns in a row it wanted to move but couldn't (orders.plan_moves)
        self.expected = {}                 # rover id -> (start, planned end, entered cell) of last turn's moves
        self.bounce_cell = {}              # rover id -> cell it tried to enter last turn but the engine bounced it
        self.portal_cooldown = {}          # portal cell -> turn until which we avoid it after a blocked exit
        self.recent_warps = {}             # rover id -> (turn, portal_cell, exit_cell)
        self.portal_deaths = {}            # portal cell -> [turn, ...] of deaths soon after warping through it
        self.portal_ban_until = {}         # portal cell -> turn until which pathing/orders avoid entering it
        self.debug = False
        self.warnings = []
        self.turn_start = time.perf_counter()

    # ------------------------------------------------------------------ geometry
    def idx(self, x, y):
        return y * self.W + x

    def xy(self, i):
        return i % self.W, i // self.W

    def inb(self, x, y):
        return 0 <= x < self.W and 0 <= y < self.H

    def neighbors(self, i):
        """(dir, cell) for the in-bounds 4-neighbours of cell i."""
        x, y = i % self.W, i // self.W
        out = []
        for d, dx, dy in DIRS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < self.W and 0 <= ny < self.H:
                out.append((d, ny * self.W + nx))
        return out

    def manhattan(self, a, b):
        return abs(a % self.W - b % self.W) + abs(a // self.W - b // self.W)

    def mirrors(self, i):
        """Cells that share cell i's static features (not including i)."""
        x, y = i % self.W, i // self.W
        return [self.idx(*f(x, y)) for f in self._sym]

    def disc(self, i, r):
        """Cells within the engine's radius-r disc around cell i."""
        x0, y0 = i % self.W, i // self.W
        out = []
        for dy in range(-r, r + 1):
            y = y0 + dy
            if not 0 <= y < self.H:
                continue
            for dx in range(-r, r + 1):
                x = x0 + dx
                if 0 <= x < self.W and in_radius(dx, dy, r):
                    out.append(y * self.W + x)
        return out

    # ------------------------------------------------------------------ my team
    @property
    def bank(self):
        return self.players[self.me]["bank"]

    @property
    def levels(self):
        return self.players[self.me]["levels"]

    def cap(self, r):
        return self.stats.cargo_cap(r.cls, self.players[r.owner]["levels"])

    def room(self, r):
        return self.cap(r) - r.cargo

    def mine_rate(self, r):
        return self.stats.mine_rate(r.cls, self.players[r.owner]["levels"])

    def attack_of(self, r):
        return self.stats.attack(r.cls, self.players[r.owner]["levels"])

    def elapsed_ms(self):
        return (time.perf_counter() - self.turn_start) * 1000.0

    def turns_left(self):
        return self.max_turns - self.turn

    # ------------------------------------------------------------------ updates
    def _set_terrain(self, i, t):
        """Record static terrain at i and, by symmetry, at its mirrors. Returns True if anything changed."""
        changed = False
        if self.terrain[i] != ord(t):
            self.terrain[i] = ord(t)
            changed = True
        for j in self.mirrors(i):
            if self.terrain[j] == 63:      # '?': never overwrite something we've seen
                self.terrain[j] = ord(t)
                changed = True
        return changed

    def _add_portal_pair(self, a, b):
        if self.portal_exit.get(a) == b:
            return False
        ax, ay = self.xy(a)
        bx, by = self.xy(b)
        pairs = [(a, b)] + [(self.idx(*f(ax, ay)), self.idx(*f(bx, by))) for f in self._sym]
        for p, q in pairs:
            self.portal_exit[p] = q
            self.portal_exit[q] = p
            self.terrain[p] = self.terrain[q] = ord("P")
        return True

    def update(self, lines):
        self.turn_start = time.perf_counter()
        it = iter(lines)
        self.turn = int(next(it).split()[1])

        self.players = {}
        for _ in range(int(next(it).split()[1])):
            vals = list(map(int, next(it).split()))
            q, bank, alive, lv = vals[0], vals[1], vals[2], vals[3:]
            self.players[q] = {"bank": bank, "alive": alive == 1, "levels": dict(zip(UPGRADES, lv))}

        prev_mine = {r.id for r in self.my_rovers}
        self.my_rovers, self.enemies, self.rover_by_id = [], [], {}
        for _ in range(int(next(it).split()[1])):
            rid, owner, x, y, hp, cargo, cls, stuck = next(it).split()
            x, y = int(x), int(y)
            r = Rover(int(rid), int(owner), x, y, y * self.W + x, int(hp), int(cargo), cls, stuck == "1")
            self.rover_by_id[r.id] = r
            if r.owner == self.me:
                self.my_rovers.append(r)
            else:
                self.enemies.append(r)
                self.enemy_seen[r.id] = (self.turn, r)
        self.lost_ids = sorted(prev_mine - {r.id for r in self.my_rovers})

        # Moves the engine bounced (someone else claimed the same tile): we're still where we started.
        # Silent in WARNINGS, so detect them here; orders avoid that tile next turn.
        self.bounce_cell = {}
        bounced_ids = set()
        for r in self.my_rovers:
            e = self.expected.get(r.id)
            if e is not None and r.i == e[0] and e[1] != e[0]:
                self.bounce_cell[r.id] = e[2]
                bounced_ids.add(r.id)
                self.blocked[r.id] = self.blocked.get(r.id, 0) + 1
                if self.terrain[e[2]] == ord("P"):
                    self.portal_cooldown[e[2]] = self.turn + 5
        prev_expected = self.expected
        self.expected = {}

        changed = False
        self.visible = bytearray(self.N)
        self._h_this_turn = set()
        cells = []
        for _ in range(int(next(it).split()[1])):
            xs, ys, t, o, c = next(it).split()
            x, y, o, c = int(xs), int(ys), int(o), int(c)
            i = y * self.W + x
            cells.append((x, y, t, o, c))
            self.visible[i] = 1
            if t == "H":
                self._h_this_turn.add(i)
                if i not in self.mines:
                    self.mines.add(i)
                    # mines are placed symmetrically: the mirror cells had one too (unless it's gone off since;
                    # we find out when we sense the cell as plain ground)
                    self.mines.update(self.mirrors(i))
                    changed = True
                t = "."
            changed |= self._set_terrain(i, t)      # portals are mirrored like everything else
            self.ore[i], self.ore_src[i], self.ore_seen[i] = o, 2, self.turn
            self.coins[i], self.coins_seen[i] = c, self.turn
            for j in self.mirrors(i):          # estimate unseen ore from the mirror cell
                if self.ore_src[j] < 2:
                    self.ore[j], self.ore_src[j] = o, 1

        for _ in range(int(next(it).split()[1])):
            ax, ay, bx, by = map(int, next(it).split())
            changed |= self._add_portal_pair(self.idx(ax, ay), self.idx(bx, by))

        self.warnings = [next(it) for _ in range(int(next(it).split()[1]))]
        for w in self.warnings:
            log("WARN t%d: %s" % (self.turn, w))

        changed |= self._forget_cleared_mines()
        changed |= self._use_known_map(cells)
        changed |= self._track_portal_deaths(prev_expected, bounced_ids)
        if changed:
            self.map_version += 1

    def _track_portal_deaths(self, prev_expected, bounced_ids):
        """Record recent portal warps and ban a portal entrance if rovers keep dying shortly after using it."""
        changed = False
        # Record rovers that actually warped through a portal on the previous turn
        for r in self.my_rovers:
            if r.id in bounced_ids:
                continue
            e = prev_expected.get(r.id)
            if e is not None and self.terrain[e[2]] == ord("P") and r.i != e[0]:
                self.recent_warps[r.id] = (self.turn - 1, e[2], r.i)

        # Check rovers lost this turn: either died on the warp turn itself or within 8 turns of warping
        for rid in self.lost_ids:
            p_cell = None
            t_warp = self.turn - 1
            e = prev_expected.get(rid)
            if e is not None and self.terrain[e[2]] == ord("P"):
                p_cell = e[2]
            elif rid in self.recent_warps:
                t_warp, p_cell, _ex = self.recent_warps[rid]
            if p_cell is not None and self.turn - t_warp <= 8:
                hist = [t for t in self.portal_deaths.get(p_cell, []) if self.turn - t <= 60]
                hist.append(self.turn)
                self.portal_deaths[p_cell] = hist
                ban = 0
                if len(hist) >= 3:
                    ban = 99999
                elif len(hist) >= 2:
                    ban = self.turn + 120
                elif self.turn - t_warp <= 3:
                    ban = self.turn + 15
                if ban > 0 and ban > self.portal_ban_until.get(p_cell, -1):
                    self.portal_ban_until[p_cell] = ban
                    changed = True
                    log("t%d: portal %s unsafe (%d recent warp deaths, dt=%d), banning until t%d" % (
                        self.turn, self.xy(p_cell), len(hist), self.turn - t_warp, ban))
            self.recent_warps.pop(rid, None)

        # Prune expired warps and expired temporary bans (re-enabling the portal edge when cooldown ends)
        self.recent_warps = {k: v for k, v in self.recent_warps.items() if self.turn - v[0] <= 8}
        for p_cell in [k for k, until in self.portal_ban_until.items() if self.turn > until]:
            del self.portal_ban_until[p_cell]
            changed = True
        return changed

    def _forget_cleared_mines(self):
        """A known mine that is inside our sensing range but no longer shown as H has gone off.
        Also records every cell we've ever sensed (`sensed_ever`), for mine-hunting scouts."""
        sensed = set()
        lv = self.levels
        for r in self.my_rovers:
            s = self.stats.sense(r.cls, lv)
            sensed.update(self.disc(r.i, s))
        hs = self.stats.sense("STANDARD", lv)          # the vault senses like a Standard
        sensed.update(self.disc(self.home_i, hs))
        for i in sensed:
            self.sensed_ever[i] = 1
        if not self.mines:
            return False
        # a mine still there would have been listed as H this turn
        gone = {i for i in self.mines if i in sensed and self.visible[i] and i not in self._h_this_turn}
        if gone:
            self.mines -= gone
            return True
        return False

    def _use_known_map(self, cells):
        km = self.km
        if self.map_known or not km.candidates:
            return False
        km.observe(cells, first_turn=(self.turn == 1))
        if not km.identified:
            if not km.candidates:
                log("known_maps: observations contradict every candidate, ignoring stored maps")
            return False
        m = km.map
        for i in range(self.N):
            x, y = i % self.W, i // self.W
            if self.terrain[i] == 63:
                t = m.tile(x, y)
                self.terrain[i] = ord(t)
            if self.ore_src[i] < 2:
                self.ore[i], self.ore_src[i] = m.ore[i], 1
        for (ax, ay), (bx, by) in m.portal_exit.items():
            a, b = self.idx(ax, ay), self.idx(bx, by)
            self.portal_exit[a] = b
            self.terrain[a] = ord("P")
        if USE_PRECOMPUTED_MINES:
            self.mines.update(self.idx(x, y) for x, y in m.mines)
        self.map_known = True
        log("known_maps: identified %s on turn %d" % (m.id, self.turn))
        return True
