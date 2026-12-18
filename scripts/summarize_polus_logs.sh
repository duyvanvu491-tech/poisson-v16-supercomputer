#!/bin/bash
# Parse logs/*.out and print markdown table rows + job ids
set -euo pipefail
cd "$(dirname "$0")/.."

parse() {
  local f="$1"
  if [[ ! -f "$f" ]]; then
    echo "MISSING $f"
    return
  fi
  local job
  job=$(grep -oE 'Job <[0-9]+>' "$f" | tail -1 | tr -d '<>' | awk '{print $2}')
  local line
  line=$(grep -E '^variant=' "$f" | tail -1)
  echo "$f job=${job:-?} $line"
}

echo "# Polus log summary ($(date -Iseconds 2>/dev/null || date))"

for f in logs/stage1_*.out; do
  [[ -e "$f" ]] || continue
  parse "$f"
done
