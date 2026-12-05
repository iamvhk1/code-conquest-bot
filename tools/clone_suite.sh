#!/bin/bash
# clone_suite.sh LABEL [BOTDIR] : BOTDIR vs every clone on all 10 prelim maps x both seats; summary per clone.
KIT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KIT" || exit 1
LABEL=$1; BOT=${2:-mybot}
for n in victor spiders mechanicode algoriots devdynasty; do
  python3 tools/bench.py --bot "$BOT" --prelim --vs tools/bots/clone_$n --out .cq/cs_${LABEL}_$n -j ${J:-14} > .cq/cs_${LABEL}_$n.txt 2>&1
done
for n in victor spiders mechanicode algoriots devdynasty; do
  python3 - .cq/cs_${LABEL}_$n $n <<'EOF'
import glob, json, os, sys
w = l = 0; lead = 0; n = 0; elim = 0
for d in glob.glob(sys.argv[1] + "/*_seat*"):
    me = int(d[-1]); r = json.load(open(d + "/results.json"))["players"]
    u, t = r[me], r[1 - me]
    n += 1; lead += u["score"] - t["score"]; w += u["score"] > t["score"]; l += u["score"] < t["score"]
    elim += u["eliminated"]
print("%-12s %2d-%-2d  avg lead %6.0f  (we were eliminated %d times)" % (sys.argv[2], w, l, lead / max(1, n), elim))
EOF
done
