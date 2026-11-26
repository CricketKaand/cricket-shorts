#!/usr/bin/env bash
# Commit autopilot state back to main with [skip ci]. Only autopilot-owned paths are added.
set -u
MODE="${1:-run}"
git config user.name "CricketKaand"
git config user.email "CricketKaand@users.noreply.github.com"
git add autopilot/state data/fixtures.json data/morning_queue.json config/autoupload 2>/dev/null || true
if git diff --cached --quiet; then echo "no state change"; exit 0; fi
git commit -q -m "autopilot state: ${MODE} $(date -u +%FT%H:%MZ) [skip ci]"
for i in 1 2 3 4 5; do
  if git pull -q --rebase -X theirs origin main && git push -q origin HEAD:main; then echo "state pushed"; exit 0; fi
  sleep $((5 + RANDOM % 15))
done
echo "::warning::state push failed after 5 tries"
exit 0
