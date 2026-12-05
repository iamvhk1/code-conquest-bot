"""known_maps.py: recognise a tournament map and expose its full precomputed layout.

Reads tournament_maps.json from this folder (written by tools/mapgen/gen_maps.py). World uses it;
direct usage:

    km = KnownMap.from_init(players, W, H, cfg, vaults)   # at INIT: cfg = CONFIG dict, vaults = {p: (x, y)}
    ...
    km.observe(cells)          # every turn (cheap once identified): cells = [(x, y, type, ore, coins), ...]
    if km.map is not None:     # identified (usually at INIT, at the latest on turn 1)
        km.is_rock(x, y); km.is_oil(x, y); km.portal_exit(x, y); km.initial_ore(x, y)
        km.mines               # set of (x, y): ask the organisers before relying on this

Safety: the maps are only used when the CONFIG values that drive map generation match the
defaults the data was generated with, and when everything the bot actually sees agrees with
the stored map. Any contradiction drops back to "unknown map" (km.map = None), so a bot built
on this must still work without it.
"""
import json
import os

_DATA = None


def _load(path=None):
    global _DATA
    if _DATA is None:
        path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "tournament_maps.json")
        with open(path) as f:
            _DATA = json.load(f)
    return _DATA


class _Map:
    __slots__ = ("id", "W", "H", "players", "rock", "oil", "mines", "portal_exit", "ore")

    def __init__(self, d):
        self.id, self.W, self.H, self.players = d["id"], d["width"], d["height"], d["players"]
        W = self.W
        xy = lambda i: (i % W, i // W)
        self.rock = d["rock"]                       # string of '0'/'1', index y*W + x
        self.oil = {xy(i) for i in d["oil"]}
        self.mines = {xy(i) for i in d["mines"]}
        self.portal_exit = {}
        for a, b in d["portals"]:
            self.portal_exit[xy(a)] = xy(b)
            self.portal_exit[xy(b)] = xy(a)
        self.ore = d["ore"]                         # initial ore, index y*W + x

    def tile(self, x, y):
        """Tile type as the engine would print it (without mines): '#', 'P', '~' or '.'."""
        i = y * self.W + x
        if self.rock[i] == "1":
            return "#"
        if (x, y) in self.portal_exit:
            return "P"
        if (x, y) in self.oil:
            return "~"
        return "."

    def agrees(self, cells, exact_ore):
        for x, y, t, ore, _coins in cells:
            if not (0 <= x < self.W and 0 <= y < self.H):
                return False
            want = self.tile(x, y)
            got = "." if t == "H" else t            # H = known mine, shown instead of '.'
            if got != want:
                return False
            stored = self.ore[y * self.W + x]
            if (ore != stored) if exact_ore else (ore > stored):   # ore only ever goes down
                return False
        return True


class KnownMap:
    def __init__(self, candidates):
        self.candidates = candidates
        self.map = candidates[0] if len(candidates) == 1 else None
        self._checked = False                       # unique-at-INIT maps still get one sanity check

    @classmethod
    def from_init(cls, players, W, H, cfg, vaults, data_path=None):
        try:
            data = _load(data_path)
        except (OSError, ValueError):
            return cls([])
        if any(cfg.get(k) != v for k, v in data["gen_config"].items()):
            return cls([])                          # non-default generation config: maps would differ
        want = [list(vaults[p]) for p in range(players)]
        cands = [_Map(d) for d in data["maps"]
                 if d["players"] == players and d["width"] == W and d["height"] == H and d["vaults"] == want]
        return cls(cands)

    @property
    def identified(self):
        return self.map is not None

    def observe(self, cells, first_turn=False):
        """Narrow down / verify with this turn's visible cells. On turn 1 ore is still untouched,
        so pass first_turn=True for an exact ore comparison."""
        if not self.candidates or (self.map is not None and self._checked):
            return
        self.candidates = [m for m in self.candidates if m.agrees(cells, exact_ore=first_turn)]
        self.map = self.candidates[0] if len(self.candidates) == 1 else None
        self._checked = self.map is not None

    # ---- convenience accessors (only valid when identified) ----
    @property
    def mines(self):
        return self.map.mines if self.map else set()

    def is_rock(self, x, y):
        return self.map.rock[y * self.map.W + x] == "1"

    def is_oil(self, x, y):
        return (x, y) in self.map.oil

    def portal_exit(self, x, y):
        return self.map.portal_exit.get((x, y))

    def initial_ore(self, x, y):
        return self.map.ore[y * self.map.W + x]
