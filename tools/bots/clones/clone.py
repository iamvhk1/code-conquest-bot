"""Clones of the prelim opponents, for testing. Built on our frozen Dec 5 bot (tools/bots/base_dec5) with each
opponent's purchases, upgrade order, army timing and attack behaviour taken from its prelim replays
(Aatakavala/*.json; see STATUS.md "Opponent clones").

Each clone folder has bot.py: `run("<profile>")`. A profile:
  relay       Miners hand ore to Carriers (True) or walk it home (False)
  econ        "relay": buy the Miner/Carrier mix the relay needs; "miners": only Miners
  max_miners  stop buying Miners at this many
  upgrades    ordered [(name, level, earliest turn)]; the next one is bought once affordable (+reserve)
  army        [(from turn, Standards wanted)]: bought before the economy while short
  attack      turn from which Standards hunt anywhere on the map (our workers first) and march on the enemy
  raiders     at most this many Standards march (the rest stay home); default: all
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
    # ---- Round 2 (prelim replays with seeds 4811990xx; our bot then was the defensive Dec 5 version, 7-24) ----
    # 2-1 vs us. Relay economy with huge Carrier chains (70-96k ore passed per game), DRILL/CARGO 3 by ~180, then
    # WEAPON/ARMOR 2; attacks on our half from ~189.
    "zenith": dict(relay=True, econ="relay", max_miners=14, scout=False,
                   upgrades=[("DRILL", 1, 94), ("CARGO", 1, 97), ("DRILL", 2, 122), ("CARGO", 2, 153),
                             ("ARMOR", 1, 175), ("WEAPON", 1, 176), ("DRILL", 3, 177), ("CARGO", 3, 180),
                             ("ARMOR", 2, 192), ("WEAPON", 2, 193)],
                   army=[(106, 2), (120, 4), (145, 6), (200, 9)], attack=189),
    # 3-0 vs us. Balanced from turn 1 (Standard, Miner, Carrier in turn), ARMOR first, everything 3 by ~200,
    # attacks from ~167 on both halves.
    "codex1": dict(relay=True, econ="relay", max_miners=15, scout=False,
                   upgrades=[("ARMOR", 1, 77), ("DRILL", 1, 80), ("WEAPON", 1, 91), ("DRILL", 2, 106),
                             ("CARGO", 1, 107), ("ARMOR", 2, 130), ("DRILL", 3, 136), ("WEAPON", 2, 139),
                             ("CARGO", 2, 149), ("ARMOR", 3, 152), ("WEAPON", 3, 194), ("CARGO", 3, 199)],
                   army=[(1, 3), (40, 4), (58, 5), (80, 6), (94, 7), (118, 9), (129, 10), (139, 11), (145, 12)],
                   attack=167),
    # 2-0 vs us. SENSOR at 21, WEAPON/ARMOR 2 by ~77, ~16 Miners / 8 Carriers / 9-12 Standards, attacks from ~108.
    "randombot": dict(relay=True, econ="relay", max_miners=16, scout=False,
                      upgrades=[("SENSOR", 1, 21), ("CARGO", 1, 44), ("DRILL", 1, 54), ("WEAPON", 1, 62),
                                ("WEAPON", 2, 66), ("ARMOR", 1, 69), ("ARMOR", 2, 77), ("CARGO", 2, 78),
                                ("DRILL", 2, 86), ("CARGO", 3, 139)],
                      army=[(49, 3), (61, 4), (70, 5), (87, 6), (93, 8), (103, 9), (109, 10), (150, 12)],
                      attack=108),
    # 3-1 vs us. Scout first, slow economy, Standard-heavy later (13+), fights mostly on its own half.
    "aegis": dict(relay=True, econ="relay", max_miners=17, scout=True,
                  upgrades=[("DRILL", 1, 57), ("SENSOR", 1, 86), ("CARGO", 1, 116), ("WEAPON", 1, 131),
                            ("DRILL", 2, 177), ("CARGO", 2, 179), ("WEAPON", 2, 183), ("ARMOR", 1, 214)],
                  army=[(81, 3), (110, 4), (135, 6), (148, 9), (170, 13)], attack=None),
    # 3-0 vs us (round 2). Now WEAPON/ARMOR first (from ~90, level 3 by ~200), Standards from ~89, attacks on our
    # half from ~117; raided our vault (up to 331 ore).
    "victor_r2": dict(relay=True, econ="relay", max_miners=16, scout=False, vault_raid=True,
                      upgrades=[("WEAPON", 1, 90), ("ARMOR", 1, 100), ("DRILL", 1, 126), ("CARGO", 1, 136),
                                ("WEAPON", 2, 155), ("ARMOR", 2, 160), ("DRILL", 2, 163), ("CARGO", 2, 165),
                                ("WEAPON", 3, 184), ("ARMOR", 3, 202)],
                      army=[(89, 3), (103, 6), (115, 8), (140, 9)], attack=117),
    # 3-1 vs us (round 2), wiped us once. WEAPON first (3 by ~156), ~13-14 Standards from ~100, attacks from ~87.
    "devdynasty_r2": dict(relay=True, econ="relay", max_miners=17, scout=False,
                          upgrades=[("DRILL", 1, 47), ("WEAPON", 1, 75), ("WEAPON", 2, 90), ("WEAPON", 3, 156),
                                    ("DRILL", 2, 162), ("CARGO", 1, 178), ("CARGO", 2, 196), ("ARMOR", 1, 198)],
                          army=[(56, 2), (74, 3), (97, 8), (111, 13), (150, 14)], attack=87),
    # 5-2 vs us (round 2). ~24 Miners, 3 Carriers, a Scout, 7-12 Standards; mostly fights on its own half.
    "algoriots_r2": dict(relay=True, econ="miners", max_miners=24, max_carriers=3, scout=True,
                         upgrades=[("DRILL", 1, 40), ("CARGO", 1, 46), ("WEAPON", 1, 61), ("DRILL", 2, 93),
                                   ("ARMOR", 1, 101), ("WEAPON", 2, 121), ("ARMOR", 2, 138), ("CARGO", 2, 143)],
                         army=[(60, 3), (84, 4), (108, 5), (130, 7), (159, 10), (168, 12)], attack=200),
    # 1-2 vs us (round 2). Walking Miners, ~13 Standards from ~93, WEAPON/ARMOR 1-3; fights mostly on its own half.
    "spiders_r2": dict(relay=False, econ="miners", max_miners=13, scout=False,
                       upgrades=[("DRILL", 1, 38), ("CARGO", 1, 50), ("WEAPON", 1, 115), ("ARMOR", 1, 116),
                                 ("WEAPON", 2, 134)],
                       army=[(93, 2), (101, 5), (110, 8), (120, 11), (141, 13)], attack=176),
    # 1-0 vs us (round 2). Scout, slow relay economy, DRILL/SENSOR early, Standards and WEAPON/ARMOR 3 late (~200).
    "mystery": dict(relay=True, econ="relay", max_miners=12, scout=True,
                    upgrades=[("DRILL", 1, 36), ("SENSOR", 1, 53), ("CARGO", 1, 106), ("DRILL", 2, 121),
                              ("ARMOR", 1, 129), ("CARGO", 2, 157), ("WEAPON", 1, 205), ("ARMOR", 2, 208),
                              ("DRILL", 3, 210), ("WEAPON", 2, 219), ("WEAPON", 3, 235), ("ARMOR", 3, 244)],
                    army=[(200, 5), (214, 9)], attack=200),
    # ---- Round 3 (seeds 6383056xx; our weapon-matching aggressive bot went 8-24). Most teams turned military;
    # several fight mostly on their own half, but ALL of them came onto our half: attack = the median turn their
    # first Standard crossed (first version had attack=None for the home-fighters: replicas reached our half only
    # at ~234 vs ~127 for the real teams, and we beat them 46-14). ----
    # 4-0 vs us, wiped us twice. Standard at turn 1, small economy (4-5 Miners, 6 Carriers), 28 Standards by 200,
    # WEAPON/ARMOR 3 by ~160, attacks our half from ~111.
    "bots": dict(relay=True, econ="relay", max_miners=6, scout=False,
                 upgrades=[("CARGO", 1, 62), ("DRILL", 1, 76), ("CARGO", 2, 91), ("ARMOR", 1, 93),
                           ("WEAPON", 1, 108), ("ARMOR", 2, 111), ("WEAPON", 2, 122), ("WEAPON", 3, 147),
                           ("ARMOR", 3, 162)],
                 army=[(1, 3), (66, 4), (85, 6), (96, 7), (108, 10), (118, 14), (130, 18), (139, 22), (200, 28)],
                 attack=111),
    # bots, closer to the real games (2026-12-05 night): only half its Standards raid, the rest stay home (their real
    # Standards spent 22-41% of turns 100-250 on our half, and their workers were almost never touched: 0-2 lost)
    "bots2": dict(relay=True, econ="relay", max_miners=6, scout=False,
                  upgrades=[("CARGO", 1, 62), ("DRILL", 1, 76), ("CARGO", 2, 91), ("ARMOR", 1, 93),
                            ("WEAPON", 1, 108), ("ARMOR", 2, 111), ("WEAPON", 2, 122), ("WEAPON", 3, 147),
                            ("ARMOR", 3, 162)],
                  army=[(1, 3), (66, 4), (85, 6), (96, 7), (108, 10), (118, 14), (130, 18), (139, 22), (200, 28)],
                  attack=111, raid_share=0.5),
    # 4-0 vs us. Balanced (10-12 Miners, 7 Carriers), WEAPON/ARMOR from ~77, 45-56 Standards bought per game
    # (replacing losses); fights mostly on its own half.
    "randombot_r3": dict(relay=True, econ="relay", max_miners=12, scout=False,
                         upgrades=[("CARGO", 1, 55), ("DRILL", 1, 66), ("SENSOR", 1, 74), ("WEAPON", 1, 77),
                                   ("ARMOR", 1, 81), ("WEAPON", 2, 88), ("ARMOR", 2, 133), ("CARGO", 2, 143),
                                   ("DRILL", 2, 157), ("CARGO", 3, 182), ("ARMOR", 3, 186), ("WEAPON", 3, 199)],
                         army=[(45, 3), (64, 4), (76, 5), (92, 6), (103, 7), (115, 8), (122, 9), (131, 11),
                               (200, 15), (250, 21)], attack=96, raiders=2),
    # 3-2 vs us. Slow relay economy, Standards from ~87 growing to ~18, WEAPON/ARMOR 2; fights on its own half.
    "sayash": dict(relay=True, econ="relay", max_miners=11, scout=False,
                   upgrades=[("CARGO", 1, 110), ("ARMOR", 1, 120), ("WEAPON", 1, 140), ("CARGO", 2, 156),
                             ("ARMOR", 2, 170), ("WEAPON", 2, 179), ("WEAPON", 3, 230), ("ARMOR", 3, 240)],
                   army=[(87, 3), (113, 4), (141, 6), (162, 9), (185, 14), (200, 18)], attack=146, raiders=2),
    # 2-0 vs us. Big early Miner economy (16-18 Miners by 100, 4 Carriers), CARGO/DRILL early, WEAPON/ARMOR 3 by
    # ~164, ~17 Standards; fights on its own half.
    "fuckall": dict(relay=True, econ="miners", max_miners=18, max_carriers=4, scout=False,
                    upgrades=[("CARGO", 1, 31), ("DRILL", 1, 47), ("SENSOR", 1, 68), ("ARMOR", 1, 69),
                              ("WEAPON", 1, 104), ("CARGO", 2, 118), ("WEAPON", 2, 119), ("CARGO", 3, 128),
                              ("DRILL", 2, 130), ("ARMOR", 2, 140), ("WEAPON", 3, 161), ("ARMOR", 3, 164)],
                    army=[(64, 3), (101, 5), (109, 7), (141, 13), (180, 17)], attack=82, raiders=3),
    # 3-3 vs us. Walking Miners (~15), then a big army (up to 52 bought) with WEAPON/ARMOR 3; fights on its own half.
    "spiders_r3": dict(relay=False, econ="miners", max_miners=15, scout=False,
                       upgrades=[("DRILL", 1, 46), ("CARGO", 1, 49), ("WEAPON", 1, 115), ("ARMOR", 1, 120),
                                 ("WEAPON", 2, 143), ("ARMOR", 2, 145), ("WEAPON", 3, 175), ("ARMOR", 3, 192)],
                       army=[(100, 5), (115, 10), (133, 16), (150, 20)], attack=150),
    # 1-0 vs us. Pure economy: ~12 Miners, 24+ Carriers, CARGO/DRILL 3 by ~160, a few Standards late; never attacks.
    "ganga": dict(relay=True, econ="relay", max_miners=12, scout=True,
                  upgrades=[("CARGO", 1, 82), ("CARGO", 2, 119), ("DRILL", 1, 144), ("DRILL", 2, 145),
                            ("CARGO", 3, 154), ("DRILL", 3, 160), ("ARMOR", 1, 161), ("ARMOR", 2, 163),
                            ("ARMOR", 3, 176), ("SENSOR", 1, 177), ("WEAPON", 1, 178), ("WEAPON", 2, 179),
                            ("WEAPON", 3, 182)],
                  army=[(180, 5), (200, 8)], attack=131, raiders=1),
    # ---- Round 4 (unseen seeds 668135115-668135118; Aatakavala/round4/*.json) ----
    # 3-0 vs us. 5-6 Miners, 5-7 Carriers, massive early Standard ramp (13-15 by t100, 21+ by t140),
    # CARGO 2 & DRILL 2 before WEAPON/ARMOR 3 (~146), pushes mid & raids steadily (~111).
    "bots_r4": dict(relay=True, econ="relay", max_miners=6, scout=False,
                    upgrades=[("DRILL", 1, 45), ("CARGO", 1, 55), ("CARGO", 2, 74), ("ARMOR", 1, 88),
                              ("DRILL", 2, 92), ("WEAPON", 1, 97), ("WEAPON", 2, 120), ("WEAPON", 3, 136),
                              ("ARMOR", 2, 140), ("ARMOR", 3, 147)],
                    army=[(1, 3), (60, 5), (80, 8), (95, 13), (110, 17), (130, 21), (160, 25)],
                    attack=111, raid_share=0.5),
    # 2-4 vs us (new in R4). Relay (10-14 Miners, 6-10 Carriers), 6-8 Standards at t100, 14-16 by t140,
    # early CARGO/DRILL 2 (~71-85) and WEAPON/ARMOR 2 by ~114-126, WEAPON/ARMOR 3 by ~160.
    "techonai_r4": dict(relay=True, econ="relay", max_miners=14, scout=False,
                        upgrades=[("CARGO", 1, 55), ("DRILL", 1, 70), ("CARGO", 2, 85), ("DRILL", 2, 95),
                                  ("WEAPON", 1, 105), ("ARMOR", 1, 113), ("WEAPON", 2, 116), ("ARMOR", 2, 125),
                                  ("ARMOR", 3, 158), ("WEAPON", 3, 162), ("CARGO", 3, 168)],
                        army=[(55, 3), (80, 5), (95, 8), (115, 12), (135, 16), (170, 20)],
                        attack=144, raid_share=0.5),
    # 3-0 vs us. Walking Miners (~16), DRILL/CARGO 2 by ~100, 5-6 Standards by t100 -> 18-20 by t140,
    # WEAPON/ARMOR 1-3 cleanly (~115 -> 136 -> 158).
    "spiders_r4": dict(relay=False, econ="miners", max_miners=16, scout=False,
                       upgrades=[("DRILL", 1, 44), ("CARGO", 1, 49), ("DRILL", 2, 87), ("CARGO", 2, 100),
                                 ("WEAPON", 1, 115), ("ARMOR", 1, 117), ("WEAPON", 2, 136), ("ARMOR", 2, 148),
                                 ("WEAPON", 3, 155), ("ARMOR", 3, 161)],
                       army=[(85, 3), (98, 6), (112, 11), (130, 17), (150, 21)], attack=148),
    # 4-2 vs us. Miner-heavy + 4 Carriers (9-12 Miners), CARGO/DRILL/SENSOR/ARMOR 1 by ~75, WEAPON/ARMOR 3 by ~160,
    # 10-16 Standards pushing mid from ~125.
    "fuckall_r4": dict(relay=True, econ="miners", max_miners=12, max_carriers=4, scout=False,
                       upgrades=[("CARGO", 1, 35), ("DRILL", 1, 54), ("SENSOR", 1, 75), ("ARMOR", 1, 77),
                                 ("WEAPON", 1, 106), ("CARGO", 2, 125), ("WEAPON", 2, 133), ("DRILL", 2, 136),
                                 ("ARMOR", 2, 148), ("CARGO", 3, 151), ("WEAPON", 3, 157), ("ARMOR", 3, 168)],
                       army=[(70, 3), (98, 5), (115, 9), (135, 13), (165, 17)], attack=125, raid_share=0.4),
    # 2-1 vs us (and identical R4 profile). Full relay (16 Miners, 11 Carriers, 1 Scout), DRILL/CARGO 2 by ~92,
    # WEAPON/ARMOR 1 at ~107, level 2 by ~140, level 3 by ~175, crosses ~133.
    "thetasigma_r4": dict(relay=True, econ="relay", max_miners=16, scout=True,
                          upgrades=[("DRILL", 1, 53), ("CARGO", 1, 61), ("DRILL", 2, 82), ("CARGO", 2, 93),
                                    ("ARMOR", 1, 106), ("WEAPON", 1, 108), ("WEAPON", 2, 137), ("ARMOR", 2, 142),
                                    ("CARGO", 3, 153), ("WEAPON", 3, 168), ("ARMOR", 3, 178), ("SENSOR", 1, 179)],
                          army=[(85, 3), (105, 5), (125, 10), (140, 14), (170, 18)],
                          attack=133, raid_share=0.4),
    # 2-0 vs us (new in R4). Relay (9-12 Miners, 6-7 Carriers, 1 Scout), upgrades ARMOR/WEAPON 1-3 early (~104->178),
    # crosses ~128.
    "rookies_r4": dict(relay=True, econ="relay", max_miners=11, scout=True,
                       upgrades=[("CARGO", 1, 71), ("DRILL", 1, 91), ("ARMOR", 1, 106), ("WEAPON", 1, 112),
                                 ("ARMOR", 2, 128), ("WEAPON", 2, 139), ("ARMOR", 3, 161), ("WEAPON", 3, 177),
                                 ("DRILL", 2, 180), ("CARGO", 2, 190)],
                       army=[(85, 3), (110, 6), (130, 10), (160, 14)], attack=128, raid_share=0.5),
}

UPGRADE_RESERVE = 20
RECKLESS_ENGAGE = 0.5       # replicas engage when at least half as strong (our bot waits for 1.2x)
SAVE_MIN_MINERS = 6       # ... but only once it has this many Miners (the real teams could afford it)
SAVE_AFTER = 15           # an upgrade this many turns overdue makes the clone save up for it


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
    # aggressive mode exists in newer bases; clones use their own spending and attack timing
    strategy.AGGRESSIVE = False
    strategy.FFA_MODE = False
    if prof.get("vault_raid"):          # a Carrier sits on the enemy vault in the last turns (offense.py)
        import offense
        strategy.USE_OFFENSE = True
        offense.VAULT_RAID = True
        offense.STRIKE_MIN_MINERS = 10 ** 6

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

    # march: in the attack phase, Standards with nothing to hunt walk towards the enemy's side (the first replicas only
    # reacted to enemies in sight, so they reached our half at turn ~229 vs ~127 for the real teams)
    _orig_plan = combat.Combat.plan_hunt

    def plan_hunt(self, hunters, *args, **kw):
        out = _orig_plan(self, hunters, *args, **kw)
        w = self.w
        if prof["attack"] is None or w.turn < prof["attack"]:
            return out
        # every Standard raids in the attack phase, loot or not (a Standard more than half full used to stay out,
        # and replica Standards mine, so most never marched)
        stds = [r for r in w.my_rovers if r.cls == "STANDARD"]
        free = sorted((r for r in stds if r.id not in out), key=lambda r: r.id)
        k = prof.get("raiders")
        if prof.get("raid_share") is not None:
            k = int(len(stds) * prof["raid_share"])
        if k is not None:
            free = free[:max(0, k - sum(1 for r in stds if r.id in out))]
        if not free:
            return out
        # raid where the enemy's workers are: last seen, else their fields around their vault (the real teams went
        # for our Miners), not just the edge of the turret
        tr = w.cfg["turret_range"]
        goals = [r.i for t, r in w.enemy_seen.values() if r.cls in ("MINER", "CARRIER") and w.turn - t <= 20
                 and all(w.manhattan(r.i, v) > tr + 1 for v in self.enemy_vaults)]
        if not goals:
            goals = [i for v in self.enemy_vaults for i in w.disc(v, tr + 10)
                     if tr + 3 <= w.manhattan(i, v) <= tr + 10 and w.terrain[i] != ord("#") and w.ore[i] > 0]
        if not goals:
            goals = [i for v in self.enemy_vaults for i in w.disc(v, tr + 6)
                     if tr + 3 <= w.manhattan(i, v) <= tr + 6 and w.terrain[i] != ord("#")]
        if goals:
            f = self.p.field(sorted(set(goals)), key=("clone-march", len(goals)))
            for r in free:
                out[r.id] = f
        return out
    combat.Combat.plan_hunt = plan_hunt
    combat.HUNT_MAX_COST = 10 ** 6 if prof["attack"] is not None else combat.HUNT_MAX_COST
    # real teams don't wait for a strength advantage: they came onto our half at ~127 with 4-10 Standards and killed
    # ~6 of our workers per game. Our group code (which the replicas run on) held them back at rally points.
    combat.ENGAGE_RATIO = prof.get("engage", RECKLESS_ENGAGE)
    combat.URGENT_RATIO = min(combat.URGENT_RATIO, combat.ENGAGE_RATIO)
    if hasattr(combat, "DEFEND_RATIO"):
        combat.DEFEND_RATIO = min(combat.DEFEND_RATIO, combat.ENGAGE_RATIO)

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
        # upgrades in the profile's order, once the economy for this stage of the game exists (2 Miners + 1 per 20
        # turns, up to 6): Random_Bot's clone otherwise spent every early coin on its long upgrade list
        econ_ok = n["MINER"] >= min(SAVE_MIN_MINERS, 2 + w.turn // 20)
        for up, lv, t0 in (prof["upgrades"] if econ_ok else []):
            if w.levels[up] >= lv:
                continue
            if w.turn >= t0:
                cost = w.stats.upgrade_cost(lv)
                if o.budget >= cost + UPGRADE_RESERVE:
                    o.upgrade(up)
                elif o.budget < cost and w.turn >= t0 + SAVE_AFTER and n["MINER"] >= SAVE_MIN_MINERS:
                    return                                   # overdue: save up for it (otherwise keep growing;
                                                             # always saving starved Random_Bot's clone of Miners)
            break
        if prof["scout"] and not self._scouted and w.turn >= 30:
            if o.spawn("SCOUT"):
                self._scouted = True
                return
        want_std = 0
        for t0, k in prof["army"]:
            if w.turn >= t0:
                want_std = k
        # army short: a Standard every other purchase, economy in between (the real teams interleave; buying the
        # whole army first starved Random_Bot's clone: 2 Miners at turn 100 vs 11 in the replays)
        if n["STANDARD"] < want_std and not getattr(self, "_last_std", False):
            if o.spawn("STANDARD"):
                self._last_std = True
            return
        self._last_std = False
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
