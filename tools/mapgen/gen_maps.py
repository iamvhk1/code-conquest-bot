#!/usr/bin/env python3
"""Precompute every tournament map with the engine's own generator.

Run on Linux / WSL from this folder:
    g++ -std=c++17 -O2 -o /tmp/dump_map dump_map.cpp
    python3 gen_maps.py /tmp/dump_map

Writes  ../../mapdata/tournament_maps.json  (the data, plus a copy in ../../mybot/core/ that the bot loads)
and     ../../mapdata/maps_ascii.txt        (human-readable view of every map)

Maps are generated for 2 players (prelims) and 4 players (finals free-for-all):
the generator lays out a different map for each player count.
"""
import json, os, subprocess, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(os.path.join(HERE, "..", ".."))
MAPS_JSON = os.path.join(KIT, "Engine", "maps", "maps.json")
OUT_DIR = os.path.join(KIT, "mapdata")
BOT_COPY = os.path.join(KIT, "mybot", "core", "tournament_maps.json")   # what the bot loads at runtime

# Defaults from config.hpp that drive map generation. The bot only trusts the
# precomputed maps when the CONFIG block it receives has these same values.
GEN_CONFIG = {"rock_pct": 45, "hazard_pct": 4, "ore_clusters": 7, "ore_peak": 140,
              "oil_pct": 3, "portal_pairs": 1}


def dump(exe, players, seed, w, h, ascii=False):
    args = [exe, str(players), str(seed), str(w), str(h)] + (["--ascii"] if ascii else [])
    out = subprocess.run(args, check=True, capture_output=True, text=True).stdout
    return out if ascii else json.loads(out)


def main():
    exe = sys.argv[1] if len(sys.argv) > 1 else "/tmp/dump_map"
    maps = json.load(open(MAPS_JSON))["maps"]
    os.makedirs(OUT_DIR, exist_ok=True)

    data = {"format": 1, "gen_config": GEN_CONFIG, "maps": []}
    ascii_parts = []
    problems = []
    for players in (2, 4):
        for m in maps:
            d = dump(exe, players, m["seed"], m["width"], m["height"])
            d["id"] = m["id"]
            data["maps"].append(d)
            ascii_parts.append(f"===== {m['id']}  {players} players  {m['width']}x{m['height']}  seed {m['seed']} =====\n"
                               + dump(exe, players, m["seed"], m["width"], m["height"], ascii=True))
            if players == 2:   # maps.json stats describe the 2-player layout
                ore, mines, oil = sum(d["ore"]), len(d["mines"]), len(d["oil"])
                if (ore, mines, oil) != (m["ore"], m["mines"], m["oil"]):
                    problems.append(f"{m['id']}: got ore/mines/oil {ore}/{mines}/{oil}, maps.json says "
                                    f"{m['ore']}/{m['mines']}/{m['oil']}")

    for path in (os.path.join(OUT_DIR, "tournament_maps.json"), BOT_COPY):
        with open(path, "w") as f:
            json.dump(data, f, separators=(",", ":"))
    with open(os.path.join(OUT_DIR, "maps_ascii.txt"), "w") as f:
        f.write("\n".join(ascii_parts))

    # How identifiable is each map from INIT alone (players, size, vault positions)?
    groups = defaultdict(list)
    for d in data["maps"]:
        groups[(d["players"], d["width"], d["height"], tuple(map(tuple, d["vaults"])))].append(d["id"])
    ambiguous = {k: v for k, v in groups.items() if len(v) > 1}

    print(f"wrote {len(data['maps'])} maps -> {OUT_DIR}")
    print("validation vs maps.json:", "all 20 match" if not problems else "\n  " + "\n  ".join(problems))
    print(f"identified from INIT alone: {sum(len(v) for v in groups.values() if len(v) == 1)} / {len(data['maps'])}")
    for (p, w, h, v), ids in ambiguous.items():
        print(f"  ambiguous at INIT ({p}p {w}x{h}, vault0 {v[0]}): {ids}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
