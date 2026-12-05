#!/usr/bin/env python3
"""4-player free-for-all tests (finals format). Our bot plays every seat of every map against three opponents.

    python3 tools/ffa.py --bot mybot --opps clone_spiders,clone_victor,clone_algoriots --maps p01,p02 -j 8

Maps: the prelim tournament config (Engine/maps/prelim_maps.json) generated for 4 players; sizes can be changed with
--size WxH (the finals' size is unknown). Reports our finishing place (1st..4th), bank, and margin to the best
opponent. Opponent names are bot folders under tools/bots (or paths).
"""
import argparse, json, os, subprocess
from concurrent.futures import ThreadPoolExecutor

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ENGINE = os.path.join(KIT, "Engine")


def resolve(name):
    for cand in (name, os.path.join(KIT, "tools", "bots", name), os.path.join(KIT, name)):
        if os.path.isdir(cand):
            return os.path.abspath(cand)
    if name in ("python", "cpp"):
        return os.path.join(ENGINE, "starter_bots", name)
    raise SystemExit("no bot folder: " + name)


def play(m, seat, bot, opps, out, size):
    d = os.path.join(out, "%s_seat%d" % (m["id"], seat))
    os.makedirs(d, exist_ok=True)
    others = list(opps)
    bots = others[:seat] + [bot] + others[seat:]
    w, h = size or (m["width"], m["height"])
    cmd = [os.path.join(ENGINE, "conquest"), "-q", "-s", str(m["seed"]), "--width", str(w), "--height", str(h),
           "--replay", os.path.join(d, "replay.json"), "--results", os.path.join(d, "results.json"),
           "--logs", os.path.join(d, "logs")]
    for kv in m.get("set", []):
        cmd += ["--set", kv]
    subprocess.run(cmd + bots, check=True, cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    res = json.load(open(os.path.join(d, "results.json")))
    me = res["players"][seat]
    best_other = max(p["score"] for i, p in enumerate(res["players"]) if i != seat)
    log = os.path.join(d, "logs", "p%d_%s.stderr.log" % (seat, os.path.basename(bot)))
    errors = open(log, errors="replace").read().count("Traceback") if os.path.exists(log) else 0
    return {"map": m["id"], "seat": seat, "rank": me["rank"], "bank": me["score"], "margin": me["score"] - best_other,
            "elim": me["eliminated"], "errors": errors, "max_ms": me["max_ms"],
            "all": [(p["name"], p["score"]) for p in res["players"]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", default=os.path.join(KIT, "mybot"))
    ap.add_argument("--opps", required=True, help="three bot folders, comma-separated")
    ap.add_argument("--maps", default="all", help="prelim map ids (p01..p10) or all")
    ap.add_argument("--size", default=None, help="WxH override, e.g. 40x40")
    ap.add_argument("--out", default=os.path.join(KIT, ".cq", "ffa"))
    ap.add_argument("-j", type=int, default=8)
    a = ap.parse_args()
    subprocess.run(["make", "-s", "-C", ENGINE], check=True)
    opps = [resolve(x) for x in a.opps.split(",")]
    assert len(opps) == 3, "need three opponents"
    maps = json.load(open(os.path.join(ENGINE, "maps", "prelim_maps.json")))["maps"]
    if a.maps != "all":
        want = set(a.maps.split(","))
        maps = [m for m in maps if m["id"] in want]
    size = tuple(int(x) for x in a.size.lower().split("x")) if a.size else None
    bot = resolve(a.bot)
    jobs = [(m, s) for m in maps for s in range(4)]
    with ThreadPoolExecutor(max_workers=a.j) as ex:
        rows = list(ex.map(lambda js: play(js[0], js[1], bot, opps, os.path.abspath(a.out), size), jobs))
    ranks = [r["rank"] for r in rows]
    n = len(rows)
    print("%d games | places 1st %d, 2nd %d, 3rd %d, 4th %d | avg place %.2f | avg bank %.0f | avg margin to best "
          "opponent %.0f | eliminated %d | errors %d | slowest %d ms" % (
              n, ranks.count(1), ranks.count(2), ranks.count(3), ranks.count(4), sum(ranks) / float(n),
              sum(r["bank"] for r in rows) / float(n), sum(r["margin"] for r in rows) / float(n),
              sum(r["elim"] for r in rows), sum(r["errors"] for r in rows), max(r["max_ms"] for r in rows)))


if __name__ == "__main__":
    main()
