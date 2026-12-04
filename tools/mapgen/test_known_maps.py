#!/usr/bin/env python3
"""Check that known_maps.py identifies every tournament map, from every seat, by turn 1.

Simulates exactly what the engine sends on turn 1: the cells within vision radius 4 of the
vault and of the starting rovers (placed like Game::Game does), with untouched ore.
    python test_known_maps.py
"""
import json, os, sys

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(KIT, "mybot"))
from core.known_maps import KnownMap  # noqa: E402

CFG = {"rock_pct": 45, "hazard_pct": 4, "ore_clusters": 7, "ore_peak": 140, "oil_pct": 3, "portal_pairs": 1}
OFF = [(0, 0), (1, 0), (0, 1), (1, 1), (-1, 0), (0, -1)]
VISION, START_ROVERS = 4, 2


def orbit(x, y, W, H, P):
    if P == 4:
        return [(x, y), (W - 1 - x, y), (W - 1 - x, H - 1 - y), (x, H - 1 - y)]
    return [(x, y), (W - 1 - x, H - 1 - y)]


def turn1_cells(d, seat):
    W, H, P = d["width"], d["height"], d["players"]
    sx, sy = d["vaults"][0]
    eyes = [tuple(d["vaults"][seat])] + [orbit(sx + ox, sy + oy, W, H, P)[seat] for ox, oy in OFF[:START_ROVERS]]
    rock, oil = d["rock"], set(d["oil"])
    portals = {c for pair in d["portals"] for c in pair}
    seen = set()
    for ex, ey in eyes:
        for dy in range(-VISION, VISION + 1):
            for dx in range(-VISION, VISION + 1):
                x, y = ex + dx, ey + dy
                if dx * dx + dy * dy <= VISION * VISION + VISION and 0 <= x < W and 0 <= y < H:
                    seen.add((x, y))
    cells = []
    for x, y in seen:
        i = y * W + x
        t = "#" if rock[i] == "1" else "P" if i in portals else "~" if i in oil else "."
        cells.append((x, y, t, d["ore"][i], 0))
    return cells


def main():
    data = json.load(open(os.path.join(KIT, "mapdata", "tournament_maps.json")))
    fails, at_init = 0, 0
    for d in data["maps"]:
        P = d["players"]
        vaults = {p: tuple(v) for p, v in enumerate(d["vaults"])}
        for seat in range(P):
            km = KnownMap.from_init(P, d["width"], d["height"], CFG, vaults)
            at_init += km.identified
            km.observe(turn1_cells(d, seat), first_turn=True)
            if not km.identified or km.map.id != d["id"]:
                fails += 1
                print(f"FAIL {d['id']} {P}p seat {seat}: candidates {[m.id for m in km.candidates]}")
    seats = sum(d["players"] for d in data["maps"])
    print(f"identified by turn 1: {seats - fails}/{seats} seats  (already at INIT: {at_init})")

    d = data["maps"][0]
    off = KnownMap.from_init(2, d["width"], d["height"], dict(CFG, rock_pct=30), {p: tuple(v) for p, v in enumerate(d["vaults"])})
    print("non-default config disables the maps:", not off.candidates)
    bogus = KnownMap.from_init(2, d["width"], d["height"], CFG, {p: tuple(v) for p, v in enumerate(d["vaults"])})
    bogus.observe([(0, 0, "#" if d["rock"][0] == "0" else ".", 0, 0)])
    print("contradicting observation drops the map:", not bogus.identified)
    return 1 if fails or off.candidates or bogus.identified else 0


if __name__ == "__main__":
    sys.exit(main())
