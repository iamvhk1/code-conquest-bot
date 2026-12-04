"""Rover stats, computed exactly like Engine/engine/game.hpp (integer maths, class percentages)."""

CLASSES = ("STANDARD", "MINER", "CARRIER", "SCOUT")
UPGRADES = ("CARGO", "DRILL", "ARMOR", "WEAPON", "SENSOR")


class Stats:
    def __init__(self, cfg):
        self.cfg = cfg

    # class modifiers: hp/cargo/mine/attack are % of a Standard, vision/sense are added
    def _pct(self, cls, key):
        return 100 if cls == "STANDARD" else self.cfg[cls.lower() + "_" + key]

    def _add(self, cls, key):
        return 0 if cls == "STANDARD" else self.cfg[cls.lower() + "_" + key]

    def cost(self, cls):
        return self.cfg["spawn_cost"] if cls == "STANDARD" else self.cfg[cls.lower() + "_cost"]

    def min_spawn_cost(self):
        return min(self.cost(c) for c in CLASSES)

    def max_hp(self, cls, lv):
        c = self.cfg
        return max(1, (c["base_hp"] + c["up_hp"] * lv["ARMOR"]) * self._pct(cls, "hp") // 100)

    def cargo_cap(self, cls, lv):
        c = self.cfg
        return (c["base_cargo"] + c["up_cargo"] * lv["CARGO"]) * self._pct(cls, "cargo") // 100

    def mine_rate(self, cls, lv):
        c = self.cfg
        return (c["base_mine"] + c["up_mine"] * lv["DRILL"]) * self._pct(cls, "mine") // 100

    def attack(self, cls, lv):
        c = self.cfg
        return (c["base_attack"] + c["up_attack"] * lv["WEAPON"]) * self._pct(cls, "attack") // 100

    def vision(self, cls, lv):
        c = self.cfg
        return c["base_vision"] + c["up_vision"] * lv["SENSOR"] + self._add(cls, "vision")

    def sense(self, cls, lv):
        c = self.cfg
        return c["base_sense"] + c["up_sense"] * lv["SENSOR"] + self._add(cls, "sense")

    def upgrade_cost(self, next_level):
        c = self.cfg
        if next_level <= 3:
            return c["up_cost_%d" % next_level]
        return c["up_cost_3"] * (1 << (next_level - 3))

    def bounty(self, cls):
        return self.cost(cls) * self.cfg["bounty_pct"] // 100


def in_radius(dx, dy, r):
    """The engine's disc test for vision, sensing and scans."""
    return dx * dx + dy * dy <= r * r + r
