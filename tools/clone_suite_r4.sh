#!/bin/bash
# clone_suite_r4.sh LABEL [BOTDIR] : BOTDIR vs every round-4 clone on the 4 round-4 unseen seeds x both seats (plus optionally r688-r692 prelim).
KIT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KIT" || exit 1
LABEL=$1; BOT=${2:-mybot}
SEEDS=${SEEDS:-"668135115-668135118"}
CLONES=${CLONES:-"bots_r4 techonai_r4 spiders_r4 fuckall_r4 thetasigma_r4 rookies_r4"}
for n in $CLONES; do
  python3 tools/bench.py --bot "$BOT" --seeds "$SEEDS" --vs tools/bots/clone_$n --out .cq/r4_${LABEL}_$n -j ${J:-8} > .cq/r4_${LABEL}_$n.txt 2>&1
done
for n in $CLONES; do
  python3 - .cq/r4_${LABEL}_$n $n <<'EOF'
import glob, json, sys
w = l = 0; lead = 0; n = 0; elim = 0
for d in glob.glob(sys.argv[1] + "/*_seat*"):
    me = int(d[-1]); r = json.load(open(d + "/results.json"))["players"]
    u, t = r[me], r[1 - me]
    n += 1; lead += u["score"] - t["score"]; w += u["score"] > t["score"]; l += u["score"] < t["score"]
    elim += u["eliminated"]
print("%-14s %2d-%-2d  avg lead %6.0f  (eliminated %d)" % (sys.argv[2], w, l, lead / max(1, n), elim))
EOF
done
grep -h "crashes" .cq/r4_${LABEL}_*.txt | awk '{print}' | sort | uniq -c | head -3
