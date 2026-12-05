#!/bin/bash
# clone_suite_r3.sh LABEL [BOTDIR] : BOTDIR vs every round-3 clone on the 5 round-3 prelim maps x both seats.
KIT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KIT" || exit 1
LABEL=$1; BOT=${2:-mybot}
MAPS=$(python3 -c "import json; print(','.join(m['id'] for m in json.load(open('Engine/maps/prelim_maps.json'))['maps'] if m['seed'] > 600000000))")
CLONES=${CLONES:-"bots randombot_r3 sayash fuckall spiders_r3 ganga"}
for n in $CLONES; do
  python3 tools/bench.py --bot "$BOT" --prelim --maps "$MAPS" --vs tools/bots/clone_$n --out .cq/r3_${LABEL}_$n -j ${J:-14} > .cq/r3_${LABEL}_$n.txt 2>&1
done
tw=0; tl=0
for n in $CLONES; do
  python3 - .cq/r3_${LABEL}_$n $n <<'EOF'
import glob, json, sys
w = l = 0; lead = 0; n = 0; elim = 0; err = 0
for d in glob.glob(sys.argv[1] + "/*_seat*"):
    me = int(d[-1]); r = json.load(open(d + "/results.json"))["players"]
    u, t = r[me], r[1 - me]
    n += 1; lead += u["score"] - t["score"]; w += u["score"] > t["score"]; l += u["score"] < t["score"]
    elim += u["eliminated"]
print("%-14s %2d-%-2d  avg lead %6.0f  (eliminated %d)" % (sys.argv[2], w, l, lead / max(1, n), elim))
EOF
done
grep -h "crashes" .cq/r3_${LABEL}_*.txt | awk '{print}' | sort | uniq -c | head -3
