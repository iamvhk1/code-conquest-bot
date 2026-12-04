#!/usr/bin/env python3
"""Test opponent: the v1 bot (tools/bots/v1) plus raiding, to test our escorts and group hunting.

Changes from v1:
  - every enemy it sees counts as a target, anywhere on the map (not just in its own zone)
  - when nothing is in sight, its Standards walk to the edge of the enemy's turret range and look for workers
  - after turn RAID_FROM it keeps RAIDERS Standards alive (spawned before economy rovers)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "v1"))

import combat      # noqa: E402
import strategy    # noqa: E402
import bot         # noqa: E402

RAID_FROM = 40
RAIDERS = 5

combat.ZONE_MARGIN = 10 ** 6
combat.HUNT_MAX_COST = 10 ** 6

_orig_hunt = combat.Combat.hunt_field


def hunt_field(self):
    f = _orig_hunt(self)
    if f is not None:
        return f
    w = self.w
    tr = w.cfg["turret_range"]
    goals = [i for v in self.enemy_vaults for i in w.disc(v, tr + 4)
             if tr + 2 <= w.manhattan(i, v) <= tr + 3 and w.terrain[i] != ord("#")]
    return self.p.field(goals, key="raid") if goals else None


combat.Combat.hunt_field = hunt_field

_orig_begin = combat.Combat.begin_turn


def begin_turn(self):
    _orig_begin(self)
    if not hasattr(self, "starters"):
        self.starters = {r.id for r in self.w.my_rovers}     # the starting rovers keep mining


combat.Combat.begin_turn = begin_turn


def hunt_ok(self, field, r):
    return field is not None and self.w.turn >= RAID_FROM and r.id not in self.starters


combat.Combat.hunt_ok = hunt_ok

_orig_spend = strategy.Strategy.spend


def spend(self, o):
    w = self.w
    standards = sum(1 for r in w.my_rovers if r.cls == "STANDARD")
    if w.turn >= RAID_FROM and standards < RAIDERS and w.turns_left() > strategy.SPAWN_STOP_TURNS:
        if o.spawn("STANDARD"):
            return
    _orig_spend(self, o)


strategy.Strategy.spend = spend

if __name__ == "__main__":
    bot.main()
