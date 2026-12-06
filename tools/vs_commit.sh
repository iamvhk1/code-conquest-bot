#!/bin/bash
# vs_commit.sh [COMMIT] [bench.py args...] : test current mybot/ head-to-head against an older commit's mybot/.
# Default commit is HEAD~1; default bench args are --prelim -j 8.
# Examples:
#   bash tools/vs_commit.sh 6faa9b5
#   bash tools/vs_commit.sh ef16614 --maps m01,m06 -j 4
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KIT"

COMMIT="${1:-HEAD~1}"
if [ $# -gt 0 ]; then
  shift
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

git archive "$COMMIT" mybot | tar -x -C "$TMP"
if [ ! -f "$TMP/mybot/bot.cmd" ]; then
  echo "Commit $COMMIT does not contain mybot/bot.cmd" >&2
  exit 1
fi

echo "Testing current mybot/ vs $COMMIT ($(git rev-parse --short "$COMMIT"))..."
if [ $# -eq 0 ]; then
  python3 tools/bench.py --bot mybot --vs "$TMP/mybot" --prelim -j 8 --out ".cq/vs_$(git rev-parse --short "$COMMIT")"
else
  python3 tools/bench.py --bot mybot --vs "$TMP/mybot" "$@" --out ".cq/vs_$(git rev-parse --short "$COMMIT")"
fi
