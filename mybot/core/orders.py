"""One turn's commands, checked against the engine's rules before they are sent.

Every method returns True if the command was added, False if the engine would have refused it
(or it would waste the rover's action). Nothing invalid ever reaches the engine, so a non-empty
WARNINGS block from the engine means a rule here is out of step with game.hpp.

Turn order in the engine (Engine/engine/game.hpp, Game::step), which the checks follow:
  1 upgrades  2 attacks (start positions)  3 moves, portals, oil  4 mines go off  5 coin pickup
  6 mining, scans  7 transfers (by giver id)  8 turrets  9 deposits, raids  10 spawns
"""
from .world import DIRS

_DIR_DELTA = {d: (dx, dy) for d, dx, dy in DIRS}
JAM_TURNS = 2        # turns a rover must be blocked before it may step sideways or back to clear a jam


class Orders:
    def __init__(self, world, pather):
        w = world
        self.w, self.p = w, pather
        self.acts = {}                       # rover id -> command text
        self.kind = {}                       # rover id -> 'M' 'X' 'A' 'T' 'R'
        self.spawn_cls = None
        self.upgrade_name = None
        self.budget = w.bank                 # ore not yet committed this turn
        self.final = {r.id: r.i for r in w.my_rovers}      # where each of my rovers ends the turn
        self.given = {}                                    # rover id -> cargo it hands over this turn
        self.occ = {r.i: r.id for r in w.my_rovers}        # end-of-turn cell -> my rover
        self.start_occ = dict(self.occ)                    # start cell -> my rover
        self.entered = {}                    # mover id -> cell it steps into (collisions are judged there)
        self.entered_cells = set()
        self.enemy_cells = {e.i for e in w.enemies}
        self.delta = {}                      # rover id -> planned cargo change from mining / transfers
        self.late_in = {}                    # rover id -> incoming cargo from a giver with higher id (resolves later)
        self.receiving = set()               # rovers getting cargo this turn: they must not move away

    # ------------------------------------------------------------------ queries
    def free(self, r):
        """Rover has no action yet."""
        return r.id not in self.acts

    def cargo_after_pickup(self, r):
        """Cargo once coins on its end-of-turn cell are picked up (step 5)."""
        pos = self.final[r.id]
        c = self.w.coins[pos] if self.w.coins_seen[pos] == self.w.turn else 0
        return r.cargo + min(c, max(0, self.w.cap(r) - r.cargo))

    def expected_cargo(self, r):
        """Cargo after pickup, mining and planned transfers (before deposits)."""
        return self.cargo_after_pickup(r) + self.delta.get(r.id, 0)

    def vault_free(self):
        return self.w.home_i not in self.occ and self.w.home_i not in self.enemy_cells

    # ------------------------------------------------------------------ team commands
    def upgrade(self, name):
        w = self.w
        if self.upgrade_name is not None:
            return False
        lv = w.levels[name]
        if lv >= w.cfg["max_level"]:
            return False
        cost = w.stats.upgrade_cost(lv + 1)
        if self.budget < cost:
            return False
        self.budget -= cost
        self.upgrade_name = name
        return True

    def spawn(self, cls="STANDARD"):
        w = self.w
        if self.spawn_cls is not None:
            return False
        cost = w.stats.cost(cls)
        if self.budget < cost or len(w.my_rovers) >= w.cfg["max_rovers"] or not self.vault_free():
            return False
        self.budget -= cost
        self.spawn_cls = cls
        return True

    # ------------------------------------------------------------------ rover commands
    def move(self, r, d, allow_vault=False, allow_mines=False, allow_unknown_portal=False):
        """Move one tile. Refuses moves the engine would bounce or that would block our own spawns."""
        w = self.w
        if r.id in self.acts or r.stuck or r.id in self.receiving:
            return False
        dx, dy = _DIR_DELTA[d]
        nx, ny = r.x + dx, r.y + dy
        if not w.inb(nx, ny):
            return False
        n = w.idx(nx, ny)
        t = w.terrain[n]
        if t == ord("#") or (n in w.mines and not allow_mines):
            return False
        if w.bounce_cell.get(r.id) == n:
            return False                     # bounced off this tile last turn: don't repeat a livelock
        land = n
        if t == ord("P"):
            if w.turn <= w.portal_cooldown.get(n, -1) or w.turn <= w.portal_ban_until.get(n, -1):
                return False                 # exit was camped/blocked or lethal recently: avoid livelock
            land = w.portal_exit.get(n)
            if land is None:
                if not allow_unknown_portal:
                    return False             # unknown destination
                land = n
        if n in self.enemy_cells or n in self.entered_cells:
            return False                     # enemy may stay put / two of ours entering the same tile
        if n in self.w.portal_exit and self.w.portal_exit[n] in self.entered_cells:
            return False                     # one of ours is stepping onto this portal's exit
        other = self.occ.get(n)
        if other is not None and other != r.id:
            return False                     # one of ours ends its turn there
        mover = self.start_occ.get(n)        # head-on swap with one of ours
        if mover is not None and self.entered.get(mover) == r.i:
            return False
        if land != n and (land in self.occ or land in self.enemy_cells or land in self.entered_cells):
            return False                     # portal exit blocked (also by one of ours stepping onto it): we'd stay on the entrance
        if land == w.home_i and (not allow_vault or self.spawn_cls is not None):
            return False                     # keep the vault tile free for spawns
        if self.occ.get(r.i) == r.id:
            del self.occ[r.i]
        self.occ[land] = r.id
        self.final[r.id] = land
        self.entered[r.id] = n
        self.entered_cells.add(n)
        self.acts[r.id] = "M %d %s" % (r.id, d)
        self.kind[r.id] = "M"
        return True

    def step_toward(self, r, field, allow_vault=False, avoid_turrets=True):
        """Take the best move that gets strictly closer on `field`. False if none is possible."""
        here = field[r.i]
        for _total, d, _n, land in self.p.steps(r.i, field, avoid_turrets):
            if field[land] >= here:
                break
            if self.move(r, d, allow_vault=allow_vault):
                return True
        return False

    def go_to(self, r, goals, allow_vault=False, avoid_turrets=True, key=None):
        return self.step_toward(r, self.p.field(goals, avoid_turrets, key), allow_vault, avoid_turrets)

    def plan_moves(self, wants):
        """Move many rovers at once without jamming. `wants` = [(rover, field)] or [(rover, field, opts)].
        opts: allow_vault, avoid_turrets, priority (higher wins when two of ours are in each other's way),
              handoff (a loaded rover blocked by one of ours gives it the cargo instead of waiting).

        1. Repeated passes: a rover blocked by one of ours gets another try once that one has moved.
        2. A blocked rover pushes aside one of ours that is idle or has lower priority.
        2b. A loaded rover still blocked by one of ours hands it the cargo (opts handoff).
        3. A rover blocked for JAM_TURNS turns may take a step that doesn't get closer (sideways or
           back, further the longer it lasts), which untangles two streams meeting in a corridor.
        Remembers how long each rover has been blocked (world.blocked) across turns.
        """
        blocked = self.w.blocked
        pending = []
        for item in wants:
            r, field = item[0], item[1]
            opts = item[2] if len(item) > 2 else {}
            if self.free(r) and not r.stuck and field[r.i] > 0:
                pending.append((r, field, opts))
        moved = set()

        def passes(pending):
            progress = True
            while pending and progress:
                progress = False
                rest = []
                for r, field, opts in pending:
                    if self.step_toward(r, field, opts.get("allow_vault", False), opts.get("avoid_turrets", True)):
                        moved.add(r.id)
                        progress = True
                    else:
                        rest.append((r, field, opts))
                pending = rest
            return pending

        pending = passes(pending)
        if pending:
            # a blocked rover may push aside one of ours that is idle or has lower priority
            prio = {r.id: o.get("priority", 0) for r, _f, o in pending}
            pending.sort(key=lambda it: -prio[it[0].id])
            if sum(self._nudge_blocker(r, field, prio) for r, field, _o in pending):
                pending = passes([it for it in pending if self.free(it[0])])
        handed = set()
        for r, field, opts in pending:              # loaded and blocked by one of ours: hand the cargo over
            if opts.get("handoff") and self._handoff(r, field):
                handed.add(r.id)
        pending = [it for it in pending if it[0].id not in handed]
        for r, field, opts in pending:              # still blocked: step aside, further the longer it lasts
            n = blocked.get(r.id, 0)
            if n >= JAM_TURNS and self._sidestep(r, field, opts, slack=min(4, n // JAM_TURNS)):
                moved.add(r.id)
        for item in wants:
            r = item[0]
            if r.id in handed:
                blocked.pop(r.id, None)             # it did something useful; the receiver carries on
            elif r.id in moved:
                if r.id not in self.w.bounce_cell:   # keep counting while the engine keeps bouncing us
                    blocked.pop(r.id, None)
            elif self.free(r) and not r.stuck:
                blocked[r.id] = blocked.get(r.id, 0) + 1

    def _handoff(self, r, field):
        """r carries cargo along `field` (e.g. home) but one of ours stands on its next tile.
        That rover is closer to the goal, so give it the cargo instead of trying to pass it:
        the two swap roles, which also breaks head-on deadlocks (the engine never lets rovers swap)."""
        if r.cargo <= 0:
            return False
        here = field[r.i]
        for _total, _d, n, land in self.p.steps(r.i, field):
            if field[land] >= here:
                break
            bid = self.occ.get(n)
            b = self.w.rover_by_id.get(bid) if bid is not None else None
            if b is None or b.id == r.id or self.kind.get(b.id) == "T":
                continue
            if self.w.cap(b) - self.expected_cargo(b) <= 0:
                continue
            if self.transfer(r, b):
                return True
        return False

    def _nudge_blocker(self, r, field, prio):
        """r's best step is blocked by one of ours that is idle, or waiting with lower priority: move it aside."""
        if not self.free(r):
            return False
        here = field[r.i]
        mine = prio.get(r.id, 0)
        for _total, _d, n, land in self.p.steps(r.i, field):
            if field[land] >= here:
                break
            bid = self.occ.get(n)
            b = self.w.rover_by_id.get(bid) if bid is not None else None
            if b is None or b.id == r.id or not self.free(b) or b.stuck:
                continue
            if b.id in prio and prio[b.id] >= mine:
                continue                            # it's waiting too, and isn't less important
            for d in "NESW":
                dx, dy = _DIR_DELTA[d]
                if (b.x + dx, b.y + dy) == (r.x, r.y):
                    continue                        # not into the rover we're making room for
                if self.move(b, d):
                    return True
        return False

    def _sidestep(self, r, field, opts, slack=1):
        here = field[r.i]
        options = [s for s in self.p.steps(r.i, field, opts.get("avoid_turrets", True)) if field[s[3]] <= here + slack]
        # spread rovers out: rotate the order of equally good steps by id and turn
        k = (r.id + self.w.turn) % max(1, len(options))
        options = options[k:] + options[:k]
        options.sort(key=lambda s: field[s[3]])
        for _total, d, _n, _land in options:
            if self.move(r, d, allow_vault=opts.get("allow_vault", False)):
                return True
        return False

    def mine(self, r):
        w = self.w
        if r.id in self.acts:
            return False
        rate = w.mine_rate(r)
        room = w.cap(r) - self.cargo_after_pickup(r)
        g = min(rate, w.ore[r.i], room)
        if g <= 0:
            return False
        self.acts[r.id] = "X %d" % r.id
        self.kind[r.id] = "X"
        self.delta[r.id] = self.delta.get(r.id, 0) + g
        return True

    def attack(self, r, target):
        w = self.w
        if r.id in self.acts or target.owner == w.me:
            return False
        if w.manhattan(r.i, target.i) > w.cfg["attack_range"]:    # start-of-turn positions
            return False
        self.acts[r.id] = "A %d %d" % (r.id, target.id)
        self.kind[r.id] = "A"
        return True

    def transfer(self, r, target, amount=None):
        """Give cargo to one of our rovers within range of where both END the turn."""
        w = self.w
        if r.id in self.acts or target.owner != w.me or target.id == r.id:
            return False
        if w.manhattan(self.final[r.id], self.final[target.id]) > w.cfg["transfer_range"]:
            return False
        have = self.cargo_after_pickup(r) + self.delta.get(r.id, 0) - self.late_in.get(r.id, 0)
        # transfers resolve in giver-id order: cargo the target gives away itself only frees room before ours if
        # the target's id is lower than ours (otherwise "target is full": 73 warnings per game from the brigade)
        later_out = self.given.get(target.id, 0) if target.id > r.id else 0
        room = w.cap(target) - self.expected_cargo(target) - later_out
        give = min(have if amount is None else min(amount, have), room)
        if give <= 0:
            return False
        # always send the exact amount: without one the engine gives "all that fits", and since it resolves
        # transfers in giver-id order, an earlier giver could fill the target and starve another one we planned
        self.acts[r.id] = "T %d %d %d" % (r.id, target.id, give)
        self.kind[r.id] = "T"
        self.delta[r.id] = self.delta.get(r.id, 0) - give
        self.delta[target.id] = self.delta.get(target.id, 0) + give
        if r.id > target.id:
            self.late_in[target.id] = self.late_in.get(target.id, 0) + give
        self.given[r.id] = self.given.get(r.id, 0) + give
        self.receiving.add(target.id)
        return True

    def scan(self, r):
        w = self.w
        if r.id in self.acts or self.budget < w.cfg["scan_cost"]:
            return False
        self.budget -= w.cfg["scan_cost"]
        self.acts[r.id] = "R %d" % r.id
        self.kind[r.id] = "R"
        return True

    # ------------------------------------------------------------------ output
    def commands(self):
        """The answer line's commands. Also records planned moves so the next turn can spot bounces."""
        self.w.expected = {rid: (self.w.rover_by_id[rid].i, self.final[rid], n) for rid, n in self.entered.items()}
        out = []
        if self.upgrade_name is not None:
            out.append("U " + self.upgrade_name)
        if self.spawn_cls is not None:
            out.append("S " + self.spawn_cls)
        out.extend(self.acts.values())
        return out
