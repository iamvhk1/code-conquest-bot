"""Clones of the prelim opponents, for testing. Built on our frozen Dec 5 bot (tools/bots/base_dec5) with each
opponent's purchases, upgrade order, army timing and attack behaviour taken from its prelim replays
(Aatakavala/*.json; see STATUS.md "Opponent clones").

Each clone folder has bot.py: `run("<profile>")`. A profile:
  relay       Miners hand ore to Carriers (True) or walk it home (False)
  econ        "relay": buy the Miner/Carrier mix the relay needs; "miners": only Miners
  max_miners  stop buying Miners at this many
  upgrades    ordered [(name, level, earliest turn)]; the next one is bought once affordable (+reserve)
  army        [(from turn, Standards wanted)]: bought before the economy while short
  attack      turn from which Standards hunt anywhere on the map (our workers first) instead of defending
  scout       buy one Scout early
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "..", "base_dec5")

PROFILES = {
    # 0-3 vs us. Relay economy (~14 Miners, ~22 Carriers, Carrier chains), DRILL/CARGO to 3 by ~165, a few
    # Standards from ~135 that hunt our Miners on our half (80-97 hits on Miners per game).
    "victor": dict(relay=True, econ="relay", max_miners=15, scout=False,
                   upgrades=[("DRILL", 1, 80), ("CARGO", 1, 85), ("DRILL", 2, 102), ("CARGO", 2, 105),
                             ("ARMOR", 1, 116), ("DRILL", 3, 123), ("CARGO", 3, 139), ("WEAPON", 1, 160),
                             ("ARMOR", 2, 190), ("WEAPON", 2, 192)],
                   army=[(130, 4), (180, 8)], attack=130),
    # 0-2, wiped us out. Miners only (walking) until ~100, then ~16 Standards in 40 turns, WEAPON/ARMOR to 3,
    # attack wave on our half from ~143.
    "spiders": dict(relay=False, econ="miners", max_miners=12, scout=False,
                    upgrades=[("DRILL", 1, 44), ("CARGO", 1, 60), ("DRILL", 2, 88), ("WEAPON", 1, 116),
                              ("ARMOR", 1, 119), ("WEAPON", 2, 141), ("ARMOR", 2, 156), ("CARGO", 2, 162),
                              ("WEAPON", 3, 172), ("ARMOR", 3, 182), ("DRILL", 3, 189), ("CARGO", 3, 195)],
                    army=[(80, 2), (100, 8), (115, 14), (130, 18), (175, 21)], attack=140),
    # 0-2, lost by ~150-400. Miners only (up to 23), walking their ore home, no fighting; CARGO 1-3 first.
    "mechanicode": dict(relay=False, econ="miners", max_miners=23, scout=False,
                        upgrades=[("CARGO", 1, 34), ("CARGO", 2, 72), ("CARGO", 3, 110), ("SENSOR", 1, 116),
                                  ("DRILL", 1, 124), ("DRILL", 2, 132)],
                        army=[], attack=None),
    # 1-3, mostly close. ~25 Miners, 3 Carriers, a Scout, 6-12 Standards growing slowly; late raids on our Miners.
    "algoriots": dict(relay=True, econ="miners", max_miners=27, max_carriers=3, scout=True,
                      upgrades=[("DRILL", 1, 55), ("CARGO", 1, 76), ("WEAPON", 1, 95), ("ARMOR", 1, 102),
                                ("DRILL", 2, 134), ("WEAPON", 2, 177), ("CARGO", 2, 183)],
                      army=[(60, 3), (110, 5), (145, 7), (200, 9), (230, 12)], attack=230),
    # 2-0 for us, but early harassment: WEAPON first, ~8-12 Standards, attacks on our half from ~92.
    "devdynasty": dict(relay=True, econ="relay", max_miners=21, scout=True,
                       upgrades=[("WEAPON", 1, 89), ("WEAPON", 2, 102), ("DRILL", 1, 110), ("DRILL", 2, 194),
                                 ("CARGO", 1, 204), ("ARMOR", 1, 218)],
                       army=[(60, 4), (90, 8), (150, 12)], attack=92),
    # Farming bots (not real teams; to test whether our plans also hold in a peaceful lobby).
    # Pure farmer: relay economy, DRILL/CARGO to 3, never buys Standards, never attacks.
    "farmer": dict(relay=True, econ="relay", max_miners=18, scout=False,
                   upgrades=[("DRILL", 1, 60), ("CARGO", 1, 70), ("DRILL", 2, 100), ("CARGO", 2, 110),
                             ("DRILL", 3, 140), ("CARGO", 3, 150), ("SENSOR", 1, 160)],
                   army=[], attack=None),
    # Turtle: the same economy plus a small defensive army with WEAPON/ARMOR 2; defends, never attacks.
    "turtle": dict(relay=True, econ="relay", max_miners=16, scout=False,
                   upgrades=[("DRILL", 1, 60), ("CARGO", 1, 70), ("ARMOR", 1, 90), ("WEAPON", 1, 95),
                             ("DRILL", 2, 100), ("CARGO", 2, 110), ("WEAPON", 2, 130), ("ARMOR", 2, 135),
                             ("DRILL", 3, 150), ("CARGO", 3, 160)],
                   army=[(80, 4), (150, 6)], attack=None),
}

UPGRADE_RESERVE = 20


def run(name):
    prof = PROFILES[name]
    sys.path.insert(0, BASE)
    import combat
    import strategy
    import bot

    # plain bots: none of our extra defence layers
    strategy.USE_ESCORTS = False
    strategy.USE_RING = False
    strategy.USE_OFFENSE = False
    strategy.SCOUT_OPENER = False
    strategy.ADAPTIVE_DEFENCE = False
    strategy.EARLY_WARNING = False
    strategy.USE_RELAY = prof["relay"]

    # --- attack phase: every enemy counts as a target, anywhere; with none in sight, go near the enemy vault
    _orig_zone = combat.Combat._in_zone

    def in_zone(self, i, enemy_vaults, workers):
        if prof["attack"] is not None and self.w.turn >= prof["attack"]:
            return True
        return _orig_zone(self, i, enemy_vaults, workers)
    combat.Combat._in_zone = in_zone

    _orig_hunt = combat.Combat.hunt_field

    def hunt_field(self):
        f = _orig_hunt(self)
        if f is not None or prof["attack"] is None or self.w.turn < prof["attack"]:
            return f
        w = self.w
        tr = w.cfg["turret_range"]
        goals = [i for v in self.enemy_vaults for i in w.disc(v, tr + 6)
                 if tr + 3 <= w.manhattan(i, v) <= tr + 6 and w.terrain[i] != ord("#")]
        self.hunt_targets = []
        return self.p.field(goals, key="clone-raid") if goals else None
    combat.Combat.hunt_field = hunt_field

    _orig_hunt_ok = combat.Combat.hunt_ok

    def hunt_ok(self, field, r):
        if prof["attack"] is not None and self.w.turn >= prof["attack"]:
            return field is not None
        return _orig_hunt_ok(self, field, r)
    combat.Combat.hunt_ok = hunt_ok
    combat.HUNT_MAX_COST = 10 ** 6 if prof["attack"] is not None else combat.HUNT_MAX_COST

    # --- spending from the profile
    def spend(self, o):
        w = self.w
        if w.turns_left() <= strategy.SPAWN_STOP_TURNS:
            return
        if not hasattr(self, "_scouted"):
            self._scouted = False
        n = {c: sum(1 for r in w.my_rovers if r.cls == c) for c in ("STANDARD", "MINER", "CARRIER", "SCOUT")}
        if n["MINER"] < 1:                                   # never stay without income
            o.spawn("MINER")
            return
        # upgrades in the profile's order
        for up, lv, t0 in prof["upgrades"]:
            if w.levels[up] >= lv:
                continue
            if w.turn >= t0:
                cost = w.stats.upgrade_cost(lv)
                if o.budget >= cost + UPGRADE_RESERVE:
                    o.upgrade(up)
                elif o.budget < cost:
                    return                                   # save up for it (they bought upgrades on schedule)
            break
        if prof["scout"] and not self._scouted and w.turn >= 30:
            if o.spawn("SCOUT"):
                self._scouted = True
                return
        want_std = 0
        for t0, k in prof["army"]:
            if w.turn >= t0:
                want_std = k
        if n["STANDARD"] < want_std:
            o.spawn("STANDARD")
            return
        if prof["econ"] == "relay" and prof["relay"]:
            choice = self.econ.spawn_choice()
            if choice == "MINER" and n["MINER"] >= prof["max_miners"]:
                choice = "CARRIER"
            o.spawn(choice)
        else:
            if n["MINER"] < prof["max_miners"]:
                o.spawn("MINER")
            elif prof["relay"] and n["CARRIER"] < prof.get("max_carriers", 0):
                o.spawn("CARRIER")
    strategy.Strategy.spend = spend

    bot.main()
