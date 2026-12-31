#!/usr/bin/env bash
# Every check of the combined pack, after its mods and atccompat are in $1/mods.
# Usage: tools/full_check.sh <game folder> <results folder> <version> [smoke.py options]
# CI runs this in a container without credentials, because it runs the code under test.
set -uo pipefail
cd "$(dirname "$0")/.."
game=$1 results=$2 version=$3
shift 3
failed=0
# The inventory takes 10 to 20 seconds and tests nothing, so CI makes it on main only.
dump=(--dump)
[ "${INVENTORY:-true}" = true ] || dump=()
step() {
  echo "== $*"
  "$@" || { echo "FAILED: $*"; failed=1; }
}
mkdir -p "$results/packs" "$results/logs"

step python tools/export.py --mods "$game/mods" --sources "$game/curseforge-sources.json" \
  --compat "$(ls "$game"/mods/atccompat-*.jar)" --version "$version" --output "$results/packs/AllTheCreate-$version.mrpack"
step python tools/smoke.py --work "$game" --accept-eula --overrides "${dump[@]}" \
  --checks tests/ingame/base.json tests/ingame/combined.json "$@"
if [ -f "$game/smoke-initial.log" ]; then
  step python tools/logcheck.py "$game/smoke-initial.log" --baseline tests/baseline/server.txt
fi
step python tools/caretaker.py "$game"
if [ -d "$game/dumps" ]; then
  step python tools/inventory.py "$game" --output "$results/inventory"
fi
cp "$game"/*.log "$game"/logs/*.log "$game"/crash-reports/*.txt "$results/logs/" 2>/dev/null
exit "$failed"
