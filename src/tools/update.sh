#!/usr/bin/env bash
# One-command daily update for the Musk Master-Plan app. Runs inside a clone of
# yct4792-cpu/musk-master-plan (the repo is the master copy; site = repo root, tools = src/).
# Usage: bash src/tools/update.sh <gmail_get_thread_result.json|email.html> <charts_dir|-> [push|-]
#   2nd: folder with the 7 PNGs (scoreboard.png ... ecosystem.png), or - to keep none
#   3rd: "push" (default) commits and pushes to main; "-" builds only
# Give new sentences Chinese first (src/zh_cache.json): see src/SKILL.md step 5.
set -euo pipefail
T="$(cd "$(dirname "$0")" && pwd)"; SRCD="$(dirname "$T")"; SITE="$(dirname "$SRCD")"
IN="$1"; CH="${2:--}"; PP="${3:-push}"
TMP=$(mktemp -d)
ID=$(python3 -I "$T/parse_email.py" "$IN" "$TMP/ed.json")
cp "$TMP/ed.json" "$SRCD/editions/$ID.json"
MISS=$(python3 -I "$T/zh.py" missing "$SRCD/editions/$ID.json")
[ "$MISS" = "0" ] || echo "WARNING: $MISS sentences of $ID have no Chinese yet; they will show in English"
python3 -I "$T/ingest.py" "$SITE" "$SRCD/editions/$ID.json" "$CH"
python3 -I "$T/build.py" "$SITE"
rm -rf "$TMP"; touch "$SITE/.nojekyll"
if [ "$PP" = "-" ]; then echo "built only, not pushed"; exit 0; fi
cd "$SITE"; git add -A
if git diff --cached --quiet; then echo "nothing changed"; exit 0; fi
git -c user.name="Musk plan updater" -c user.email="noreply@anthropic.com" commit -q -m "Add edition $ID"
git push -q origin HEAD:main && echo "pushed edition $ID to yct4792-cpu/musk-master-plan"
