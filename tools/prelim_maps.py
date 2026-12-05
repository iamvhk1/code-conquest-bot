#!/usr/bin/env python3
"""Prelim maps: rebuild the tournament maps from the prelim replays (seed + size + full config), and check that our
engine generates exactly the same map (rock, oil, mines, portals, starting ore).

    python3 tools/prelim_maps.py Aatakavala            # writes Engine/maps/prelim_maps.json and verifies every seed

The bench then plays them with: python3 tools/bench.py --prelim ...
"""
import glob, json, os, subprocess, sys, tempfile

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ENGINE = os.path.join(KIT, "Engine")
OUT = os.path.join(ENGINE, "maps", "prelim_maps.json")
SKIP = {"width", "height", "max_turns", "init_ms", "turn_ms"}


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(KIT, "Aatakavala")
    maps = {}
    for f in sorted(glob.glob(os.path.join(folder, "*.json"))):
        d = json.load(open(f))
        if d.get("format") != "code-conquest-replay":
            continue
        key = d["seed"]
        if key in maps:
            continue
        sets = ["%s=%s" % (k, v) for k, v in sorted(d["config"].items()) if k not in SKIP]
        mid = "p%02d" % key if key < 100 else "r%03d" % (key % 1000)    # round 2 seeds look like 481199056
        maps[key] = {"id": mid, "seed": key, "width": d["width"], "height": d["height"], "set": sets,
                     "check": {k: d[k] for k in ("rock", "oil", "hazards", "portals", "vaults", "ore")},
                     "source": os.path.basename(f)}
    ok = 0
    for key, m in sorted(maps.items()):
        tmp = tempfile.mkdtemp()
        idle = os.path.join(KIT, "tools", "bots", "idle")
        cmd = [os.path.join(ENGINE, "conquest"), "-q", "-s", str(m["seed"]), "--width", str(m["width"]),
               "--height", str(m["height"]), "--turns", "1", "--replay", os.path.join(tmp, "r.json"),
               "--results", os.path.join(tmp, "res.json"), "--logs", os.path.join(tmp, "logs")]
        for kv in m["set"]:
            cmd += ["--set", kv]
        subprocess.run(cmd + [idle, idle], check=True, cwd=tmp, stdout=subprocess.DEVNULL)
        r = json.load(open(os.path.join(tmp, "r.json")))
        diff = [k for k, v in m["check"].items() if r.get(k) != v]
        print("%s seed %d %dx%d: %s" % (m["id"], m["seed"], m["width"], m["height"], "identical" if not diff else "DIFFERS in " + ", ".join(diff)))
        ok += not diff
    # merge with maps already in the file (earlier rounds' replays may no longer be in the folder)
    old = json.load(open(OUT))["maps"] if os.path.exists(OUT) else []
    known = {m["seed"]: m for m in old}
    for k, m in maps.items():
        known[k] = {kk: v for kk, v in m.items() if kk != "check"}
    out = [known[k] for k in sorted(known)]
    json.dump({"note": "Prelim tournament maps rebuilt from replays (tools/prelim_maps.py)", "maps": out}, open(OUT, "w"), indent=1)
    print("%d/%d maps identical; %d maps in %s" % (ok, len(maps), len(out), OUT))


if __name__ == "__main__":
    main()
