"""Economy: ore-field analysis and the Miner -> Carrier relay.

Fields: ore cells (>= FIELD_MIN_ORE) grouped into clusters (8-neighbour). For each field we know its total ore,
its path cost from our deposit tiles (oil, portals, turret avoidance counted), how close it is to an enemy vault,
and a score used to rank fields. Recomputed every turn from the world's ore memory (which starts from the stored
map's starting ore and is overwritten by what we see), so emptied fields drop out.

Fields are ranked by ore per turn PER ROVER (efficiency()), because rovers are capped at max_rovers: a near field
beats a big far one, which would tie down many Carriers.

Relay: every Miner is assigned a field and stays there. Where the relay is more efficient than walking (from about
3 steps out) it hands its cargo to an adjacent Carrier instead of walking home; Carriers are assigned by need:
    carriers needed = miners * mine_rate * round_trip / carrier_cargo
Right next to home, Miners walk their own cargo home.
Standards keep the simple behaviour (nearest ore, fight) from strategy.py.
"""
from core.pathing import INF
from core.protocol import log

FIELD_MIN_ORE = 15           # a cell counts as part of a field from this much ore
FIELD_MIN_TOTAL = 120        # ignore fields smaller than this
PEAK_MIN_ORE = 50            # a field is built around a peak cell with at least this much ore
PEAK_SPACING = 5             # peaks closer than this (Manhattan) belong to the same field
FIELD_RADIUS = 5             # cells within this distance of a peak belong to its field
CARRIER_WAIT_RADIUS = 8      # a full Miner waits only if one of its field's Carriers is this close
CONTESTED_FACTOR = 0.5       # score multiplier for contested fields (the enemy gets there about as fast as we do)
CONTESTED_MARGIN = 2         # contested: enemy path cost <= ours + this (paths include portals)
DEATH_FACTOR = 0.7           # score multiplier per rover of ours that died in the field recently
DEATH_MEMORY = 50            # turns a death keeps counting against its field
MINER_GIVE_FRACTION = 0.5    # a Miner hands over once at least this full (or its tile is empty)
CARRIER_LEAVE_FRACTION = 0.85
MINER_MAX_WAIT = 6           # a full Miner waits at most this long for a Carrier, then walks home itself


class Field:
    __slots__ = ("fid", "cells", "cellset", "total", "dist", "enemy_d", "score", "relay", "anchor", "contested",
                 "deaths")

    def __init__(self, fid, cells):
        self.fid, self.cells, self.cellset = fid, cells, set(cells)


class Economy:
    def __init__(self, world, pather):
        self.w, self.p = world, pather
        self.assign = {}             # rover id -> anchor cell of its field (Miners and Carriers)
        self.waiting = {}            # miner id -> turns spent full, waiting for a Carrier
        self.fields = []
        self.cell_field = {}
        self.escorts = None          # set by the strategy: guards' ore also needs Carriers
        self.death_log = []          # (turn, cell) where our rovers died, kept DEATH_MEMORY turns

    # ------------------------------------------------------------------ field analysis
    def analyse(self, home_field, enemy_field=None, deaths=()):
        """Group ore cells into fields around ore peaks (the map generator places ore as round clusters
        around centres), then rank them."""
        w = self.w
        rock = ord("#")
        others = [w.idx(*v) for p, v in w.vaults.items() if p != w.me]
        tr = w.cfg["turret_range"]
        cand = [i for i in range(w.N)
                if w.ore[i] >= FIELD_MIN_ORE and w.terrain[i] != rock and i not in w.mines
                and i not in w.vault_cells and all(w.manhattan(i, v) > tr for v in others)]
        # peaks: richest cells first, skipping any within PEAK_SPACING of a chosen one
        peaks = []
        for i in sorted(cand, key=lambda c: -w.ore[c]):
            if w.ore[i] < PEAK_MIN_ORE:
                break
            if all(w.manhattan(i, p) >= PEAK_SPACING for p in peaks):
                peaks.append(i)
        members = {p: [] for p in peaks}
        for i in cand:                              # each cell joins its nearest peak within FIELD_RADIUS
            best, bd = None, FIELD_RADIUS + 1
            for p in peaks:
                d = w.manhattan(i, p)
                if d < bd:
                    best, bd = p, d
            if best is not None:
                members[best].append(i)
        fields, cell_field = [], {}
        recent = [c for t, c in deaths if w.turn - t <= DEATH_MEMORY]
        for peak in peaks:
            comp = members[peak]
            total = sum(w.ore[c] for c in comp)
            if total < FIELD_MIN_TOTAL:
                continue
            f = Field(len(fields), comp)
            f.total = total
            f.dist = min(home_field[c] for c in comp)
            if f.dist >= INF:
                continue
            f.enemy_d = min((w.manhattan(c, v) for c in comp for v in others), default=INF)
            walk, relay = self.efficiency(f.dist)
            f.relay = relay > walk
            # rank by ore per turn per rover (rovers are capped at max_rovers), bigger fields break ties
            f.score = max(walk, relay) + total / 1e6
            # contested: the enemy's real path (oil, portals) to the field is about as short as ours
            if enemy_field is not None:
                f.contested = min(enemy_field[c] for c in comp) <= f.dist + CONTESTED_MARGIN
            else:
                f.contested = f.enemy_d < f.dist
            if f.contested:
                f.score *= CONTESTED_FACTOR
            # fields where ours keep dying lose rank, so Miners move to safer ground
            f.deaths = sum(1 for c in recent if w.manhattan(c, peak) <= FIELD_RADIUS + 2)
            f.score *= DEATH_FACTOR ** min(f.deaths, 4)
            f.anchor = peak
            for c in comp:
                cell_field[c] = f
            fields.append(f)
        fields.sort(key=lambda f: -f.score)
        self.fields, self.cell_field = fields, cell_field

    def efficiency(self, dist):
        """Ore per turn per rover at a field `dist` away, (Miners walking their ore home, Miner + Carrier relay).
        A Miner fills its cargo, then either walks a round trip or spends one turn handing over;
        a relay needs rate * round_trip / carrier_cargo Carriers per Miner."""
        w = self.w
        rate = w.stats.mine_rate("MINER", w.levels)
        cap_m = w.stats.cargo_cap("MINER", w.levels)
        cap_c = w.stats.cargo_cap("CARRIER", w.levels)
        fill = cap_m / float(max(1, rate))
        walk = cap_m / (fill + 2 * dist + 2)
        eff_rate = cap_m / (fill + 1)
        carriers = eff_rate * (2 * dist + 4) / float(max(1, cap_c))
        return walk, eff_rate / (1 + carriers)

    def field_of(self, anchor):
        """The current field an assignment points to (fields are recomputed every turn)."""
        f = self.cell_field.get(anchor)
        if f is not None:
            return f
        best, bd = None, 5
        for g in self.fields:
            d = min(self.w.manhattan(anchor, c) for c in g.cells[:200])
            if d < bd:
                best, bd = g, d
        return best

    # ------------------------------------------------------------------ assignment
    def miner_slots(self, f):
        return max(1, min(len(f.cells) // 2, f.total // 150))

    def guards_of(self, f):
        """Standards guarding this field's Miners (they mine too, so their ore needs Carriers)."""
        if self.escorts is None or not self.escorts.assign:
            return []
        ids = {m.id for m in self.group[f.fid]["miners"]}
        by_id = self.w.rover_by_id
        return [by_id[g] for g, m in self.escorts.assign.items() if m in ids and g in by_id]

    def carriers_needed(self, f, miners):
        if not f.relay or not miners:
            return 0
        workers = list(miners) + self.guards_of(f)
        return self.carriers_needed_rate(f, sum(self.w.mine_rate(m) for m in workers), len(miners))

    def carriers_needed_rate(self, f, rate, n_miners):
        """Carriers to keep up with `rate` ore/turn at this field: rate * round trip / Carrier cargo."""
        if not f.relay or n_miners <= 0:
            return 0
        w = self.w
        cap = w.stats.cargo_cap("CARRIER", w.levels)
        need = -(-rate * (2 * f.dist + 4) // max(1, cap))
        return min(max(1, need), 4 * n_miners)

    def update_assignments(self):
        w = self.w
        alive = {r.id: r for r in w.my_rovers}
        self.assign = {k: v for k, v in self.assign.items() if k in alive}
        self.waiting = {k: v for k, v in self.waiting.items() if k in alive}
        self.group = {f.fid: {"miners": [], "carriers": []} for f in self.fields}
        for rid, anchor in list(self.assign.items()):
            f = self.field_of(anchor)
            if f is None:
                del self.assign[rid]
                continue
            self.assign[rid] = f.anchor
            role = "miners" if alive[rid].cls == "MINER" else "carriers"
            self.group[f.fid][role].append(alive[rid])
        for f in self.fields:                       # fields shrink as they're mined: release extra Miners
            g = self.group[f.fid]
            extra = len(g["miners"]) - self.miner_slots(f)
            if extra > 0:
                g["miners"].sort(key=lambda m: -self.w.manhattan(m.i, f.anchor))
                for m in g["miners"][:extra]:
                    del self.assign[m.id]
                g["miners"] = g["miners"][extra:]
        for f in self.fields:                       # and Carriers beyond what the field's Miners need (+1 spare)
            g = self.group[f.fid]
            keep = self.carriers_needed(f, g["miners"]) + 1 if g["miners"] else 0
            extra = len(g["carriers"]) - keep
            if extra > 0:
                g["carriers"].sort(key=lambda c: c.cargo)      # release the emptiest first
                for c in g["carriers"][:extra]:
                    del self.assign[c.id]
                g["carriers"] = g["carriers"][extra:]

        for r in w.my_rovers:                       # unassigned Carriers: field short of the most Carriers
            if r.cls != "CARRIER" or r.id in self.assign:
                continue
            best, gap = None, 0
            for f in self.fields:
                g = self.group[f.fid]
                d = self.carriers_needed(f, g["miners"]) - len(g["carriers"])
                if d > gap:
                    best, gap = f, d
            if best is None:                        # nobody short: wait at the relay field the next Miner will go to
                nf = self.next_field(ignore_carriers=True)
                best = nf if nf is not None and nf.relay else None
            if best is not None:
                self.assign[r.id] = best.anchor
                self.group[best.fid]["carriers"].append(r)
        for r in w.my_rovers:                       # unassigned Miners: best field that can take one more
            if r.cls != "MINER" or r.id in self.assign:
                continue
            f = self.next_field() or self.next_field(ignore_carriers=True)
            if f is not None:
                self.assign[r.id] = f.anchor
                self.group[f.fid]["miners"].append(r)

    def served(self, f, extra_miners=0):
        """Does the field have the Carriers for its Miners (plus `extra_miners` more)?"""
        if not f.relay:
            return True
        g = self.group[f.fid]
        miners = g["miners"] + [None] * extra_miners
        rate = self.w.stats.mine_rate("MINER", self.w.levels)
        need = self.carriers_needed_rate(f, rate * len(miners), len(miners))
        return len(g["carriers"]) >= need - 1      # one short is fine: Miners walk home after a short wait

    def next_field(self, ignore_carriers=False):
        """The best-ranked field with a free Miner slot that its Carriers can serve."""
        for f in self.fields:
            if len(self.group[f.fid]["miners"]) >= self.miner_slots(f):
                continue
            if ignore_carriers or self.served(f, extra_miners=1):
                return f
        return None

    def spawn_choice(self):
        """Keep the Miner/Carrier mix right: a Carrier while relay fields are short of them (or the next
        Miner would go to a field without enough), else a Miner."""
        for f in self.fields:
            g = self.group[f.fid]
            if self.carriers_needed(f, g["miners"]) > len(g["carriers"]):
                return "CARRIER"
        f = self.next_field(ignore_carriers=True)
        if f is not None and not self.served(f, extra_miners=1):
            return "CARRIER"
        return "MINER"

    # ------------------------------------------------------------------ per-rover decisions
    def field_goals(self, f, start_cells, unsafe):
        w = self.w
        return [c for c in f.cells if w.ore[c] > 0 and c not in start_cells and c not in unsafe]

    def miner(self, o, r, home_field, start_cells, unsafe):
        """Returns the field to move along, or None (acted / staying)."""
        w = self.w
        f = self.field_of(self.assign[r.id]) if r.id in self.assign else None
        cap = w.cap(r)
        if r.cargo > 0 and w.turns_left() <= home_field[r.i] + w.end_margin:
            return home_field
        # hand cargo to an adjacent Carrier
        if r.cargo > 0 and (r.cargo >= cap * MINER_GIVE_FRACTION or w.ore[r.i] == 0):
            for c in self.adjacent_carriers(o, r):
                if o.transfer(r, c):
                    self.waiting.pop(r.id, None)
                    return None
        if r.cargo >= cap:
            near = f is not None and f.relay and any(
                w.manhattan(c.i, r.i) <= CARRIER_WAIT_RADIUS and w.cap(c) > c.cargo
                for c in self.group[f.fid]["carriers"])
            waited = self.waiting.get(r.id, 0)
            if near and waited < MINER_MAX_WAIT:
                self.waiting[r.id] = waited + 1
                return None                         # a Carrier is coming
            self.waiting.pop(r.id, None)
            return home_field
        if f is not None and not f.relay and r.cargo > 0 and w.ore[r.i] == 0 and r.cargo >= cap * 0.6:
            return home_field                       # near field: walk it home
        if o.mine(r):
            return None
        if f is None:
            return "ore"                            # no field: the strategy's nearest-ore behaviour
        goals = self.field_goals(f, start_cells, unsafe)
        if not goals:
            return home_field if r.cargo > 0 else None
        return self.p.field(goals, key=("field", f.anchor))

    def adjacent_carriers(self, o, r):
        w = self.w
        rng = w.cfg["transfer_range"]
        out = [c for c in w.my_rovers if c.cls == "CARRIER" and c.id != r.id
               and w.manhattan(c.i, r.i) <= rng and w.cap(c) - o.expected_cargo(c) > 0
               and (o.free(c) or c.id in o.receiving)]
        out.sort(key=lambda c: -(w.cap(c) - o.expected_cargo(c)))
        return out

    def carrier(self, o, r, home_field):
        """Carriers sit next to their field's Miners, then haul home when full."""
        w = self.w
        cap = w.cap(r)
        f = self.field_of(self.assign[r.id]) if r.id in self.assign else None
        endgame = w.turns_left() <= home_field[r.i] + w.end_margin
        if r.cargo > 0 and (endgame or r.cargo >= cap * CARRIER_LEAVE_FRACTION):
            return home_field
        if endgame:
            return None
        miners = self.group[f.fid]["miners"] + self.guards_of(f) if f is not None else [
            m for m in w.my_rovers if m.cls == "MINER" and m.cargo > 0]
        if not miners:
            return home_field if r.cargo > 0 else None
        loaded = [m for m in miners if m.cargo > 0] or miners
        if any(w.manhattan(r.i, m.i) <= w.cfg["transfer_range"] for m in loaded):
            return None                             # in position: wait for the hand-over
        goals = set()
        for m in loaded:
            for _d, n in w.neighbors(m.i):
                if w.terrain[n] != ord("#") and n not in w.mines:
                    goals.add(n)
        quiet = [g for g in goals if w.ore[g] == 0]   # don't park on ore the Miners need
        goals = quiet or sorted(goals)
        return self.p.field(goals, key=("carrier", f.anchor if f else -1, tuple(sorted(m.id for m in loaded))))

    def summary(self):
        parts = []
        for f in self.fields[:6]:
            g = self.group[f.fid]
            parts.append("[%s ore %d d%d %s%s%s m%d/%d c%d/%d]" % (
                self.w.xy(f.anchor), f.total, f.dist, "relay" if f.relay else "walk",
                " contested" if f.contested else "", " deaths%d" % f.deaths if f.deaths else "",
                len(g["miners"]), self.miner_slots(f), len(g["carriers"]), self.carriers_needed(f, g["miners"])))
        return " ".join(parts)
