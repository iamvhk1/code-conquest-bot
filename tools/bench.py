#!/usr/bin/env python3
"""Play a bot on the tournament maps, from both seats, and summarise.

Run on Linux / WSL from the kit folder:
    python3 tools/bench.py                       # mybot vs the Python starter, all 20 maps
    python3 tools/bench.py --vs cpp --maps m01,m06 -j 4
    python3 tools/bench.py --vs idle --turns 60  # opponent that does nothing (single-player tests)

Per game: result, banks, timeouts, slowest turn, and from our stderr log the number of engine
WARNINGS (commands the engine refused: should be 0, the core checks every command) and crashes.
Output goes to .cq/bench/.
"""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ENGINE = os.path.join(KIT, "Engine")
OUT = os.path.join(KIT, ".cq", "bench")      # --out overrides (e.g. to compare variants side by side)
OPPONENTS = {
    "python": os.path.join(ENGINE, "starter_bots", "python"),
    "cpp": os.path.join(ENGINE, "starter_bots", "cpp"),
    "idle": os.path.join(KIT, "tools", "bots", "idle"),
}


def build():
    subprocess.run(["make", "-s", "-C", ENGINE], check=True)
    subprocess.run(["make", "-s", "-C", OPPONENTS["cpp"]], check=True)


def play(m, seat, bot, opp, turns, extra):
    tag = "%s_seat%d" % (m["id"], seat)
    d = os.path.join(OUT, tag)
    os.makedirs(d, exist_ok=True)
    bots = [bot, opp] if seat == 0 else [opp, bot]
    cmd = [os.path.join(ENGINE, "conquest"), "-q", "-s", str(m["seed"]), "--width", str(m["width"]),
           "--height", str(m["height"]), "--replay", os.path.join(d, "replay.json"),
           "--results", os.path.join(d, "results.json"), "--logs", os.path.join(d, "logs")]
    for kv in m.get("set", []):                 # map-specific config (prelim maps)
        cmd += ["--set", kv]
    if turns:
        cmd += ["--turns", str(turns)]
    for kv in extra:
        cmd += ["--set", kv]
    subprocess.run(cmd + bots, check=True, cwd=d)
    res = json.load(open(os.path.join(d, "results.json")))
    me, them = res["players"][seat], res["players"][1 - seat]
    log = os.path.join(d, "logs", "p%d_%s.stderr.log" % (seat, os.path.basename(bot)))
    text = open(log, errors="replace").read() if os.path.exists(log) else ""
    owner, mine_hits = {}, 0
    for t in json.load(open(os.path.join(d, "replay.json")))["turns"]:
        for r in t["rovers"]:
            owner[r[0]] = r[1]
        mine_hits += sum(1 for e in t["events"] if e[0] == "haz" and owner.get(e[1]) == seat)
    return {
        "map": m["id"], "seat": seat, "rank": me["rank"], "winner": res["winner"],
        "bank": me["score"], "opp_bank": them["score"], "deposited": me["deposited"],
        "rovers": me["rovers"], "lost": me["lost"], "kills": me["kills"],
        "timeouts": me["timeouts"], "max_ms": me["max_ms"], "avg_ms": me["avg_ms"],
        "elim": me["reason"] if me["eliminated"] else "",
        "warnings": text.count("WARN t"), "errors": text.count("Traceback"),
        "slow": text.count("slow turn"), "turns": res["turns_played"],
        "identified": "identified" in text, "mine_hits": mine_hits,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", default=os.path.join(KIT, "mybot"))
    ap.add_argument("--vs", default="python", help="python, cpp, idle or a bot folder")
    ap.add_argument("--maps", default="all", help="comma-separated ids, or all")
    ap.add_argument("--prelim", action="store_true",
                    help="play the prelim tournament maps (Engine/maps/prelim_maps.json, from tools/prelim_maps.py); "
                         "--maps then takes ids like p01,p05")
    ap.add_argument("--seeds", default=None,
                    help="unknown maps instead: comma-separated seeds (sizes cycle through the public map sizes), "
                         "or a range like 1001-1010")
    ap.add_argument("--seats", default="0,1")
    ap.add_argument("--turns", type=int, default=0)
    ap.add_argument("--set", action="append", default=[], help="engine config override key=value")
    ap.add_argument("-j", type=int, default=4, help="games in parallel (timing is noisier when high)")
    ap.add_argument("--out", default=None, help="folder for replays and logs (default .cq/bench)")
    a = ap.parse_args()
    global OUT
    if a.out:
        OUT = os.path.abspath(a.out)

    build()
    bot = os.path.abspath(a.bot)
    opp = os.path.abspath(OPPONENTS.get(a.vs, a.vs))
    maps = json.load(open(os.path.join(ENGINE, "maps", "maps.json")))["maps"]
    if a.prelim:
        maps = json.load(open(os.path.join(ENGINE, "maps", "prelim_maps.json")))["maps"]
        if a.maps != "all":
            want = set(a.maps.split(","))
            maps = [m for m in maps if m["id"] in want]
    elif a.seeds:
        sizes = sorted({(m["width"], m["height"]) for m in maps})
        if "-" in a.seeds:
            lo, hi = map(int, a.seeds.split("-"))
            seeds = list(range(lo, hi + 1))
        else:
            seeds = [int(x) for x in a.seeds.split(",")]
        maps = [{"id": "s%d" % sd, "seed": sd, "width": sizes[k % len(sizes)][0], "height": sizes[k % len(sizes)][1]}
                for k, sd in enumerate(seeds)]
    elif a.maps != "all":
        want = set(a.maps.split(","))
        maps = [m for m in maps if m["id"] in want]
    jobs = [(m, int(s)) for m in maps for s in a.seats.split(",")]

    with ThreadPoolExecutor(max_workers=a.j) as ex:
        rows = list(ex.map(lambda js: play(js[0], js[1], bot, opp, a.turns, a.set), jobs))

    print("%-4s %-4s %-6s %7s %7s %7s %4s %4s %4s %4s %4s %5s %4s %4s %s" % (
        "map", "seat", "result", "bank", "opp", "depos", "rov", "lost", "kill", "mine", "tout", "maxms", "warn", "err", "notes"))
    wins = losses = 0
    for r in rows:
        res = "WIN" if r["rank"] == 1 and r["winner"] != -1 else "draw" if r["winner"] == -1 else "loss"
        wins += res == "WIN"
        losses += res == "loss"
        notes = []
        if r["elim"]:
            notes.append("ELIMINATED: " + r["elim"])
        if not r["identified"]:
            notes.append("map not identified")
        if r["slow"]:
            notes.append("%d slow turns" % r["slow"])
        print("%-4s %-4d %-6s %7d %7d %7d %4d %4d %4d %4d %4d %5d %4d %4d %s" % (
            r["map"], r["seat"], res, r["bank"], r["opp_bank"], r["deposited"], r["rovers"], r["lost"], r["kills"],
            r["mine_hits"], r["timeouts"], r["max_ms"], r["warnings"], r["errors"], "; ".join(notes)))
    n = len(rows)
    print("\n%d games vs %s: %d wins, %d losses, %d draws (%.0f%% win rate)" % (
        n, a.vs, wins, losses, n - wins - losses, 100.0 * wins / max(1, n)))
    print("avg bank %.0f vs %.0f | mine hits %.1f/game | timeouts %d | engine warnings %d | crashes %d | slowest turn %d ms" % (
        sum(r["bank"] for r in rows) / max(1, n), sum(r["opp_bank"] for r in rows) / max(1, n),
        sum(r["mine_hits"] for r in rows) / max(1, n),
        sum(r["timeouts"] for r in rows), sum(r["warnings"] for r in rows), sum(r["errors"] for r in rows),
        max((r["max_ms"] for r in rows), default=0)))
    print("replays and logs: %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
