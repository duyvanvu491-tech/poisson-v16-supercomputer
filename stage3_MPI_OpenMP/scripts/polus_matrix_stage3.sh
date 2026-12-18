#!/bin/bash
# ---------------------------------------------------------------------------
# The exact measurement matrix the Task-3 report quotes for IBM Polus.
#
# Why these grids and not 1024x1024: the Polus "short" queue rejects wall clock
# limits above ~00:30 (RUNLIMIT), and one collective costs tens of milliseconds
# there, so a large multi-rank run does not fit into a queue slot.  The set
# below therefore measures
#   * 512x512, p = 1,  t = 1, 2, 4  -- the pure OpenMP scaling on Linux,
#   * 256x256, p = 1,  t = 1, 2, 4  -- the same on a mid-size grid,
#   * 256x256, p = 2, 4, t = 1      -- the MPI scaling on a mid-size grid,
# plus the sequential reference of both grids.  64x64 with p = 2, 4 is measured
# separately by scripts/run_stage3_polus.sh (small-grid MPI cost).
#
# Usage:
#   bash scripts/polus_matrix_stage3.sh          # REPS=2 (median of two jobs)
#   REPS=3 bash scripts/polus_matrix_stage3.sh
#   bash scripts/polus_matrix_stage3.sh --keep   # keep the logs of earlier runs
#
# Afterwards:
#   bjobs -a                                    # wait for DONE
#   python3 scripts/parse_polus_log_stage3.py --check
#   python3 scripts/parse_polus_log_stage3.py
# ---------------------------------------------------------------------------
set -u

cd "$(dirname "$0")/.." || exit 1

REPS=${REPS:-2}
KEEP_ARGS=()
if [[ "${1:-}" == "--keep" ]]; then
    KEEP_ARGS=(--keep)
fi

echo "=== 512x512: p=1, t=1,2,4 (thread scaling) ==="
M=512 N=512 MATRIX_SMALL= MATRIX_MAIN="1x1 1x2 1x4" REPS="$REPS" WALL_MAIN=00:25 \
    bash scripts/run_stage3_polus.sh "${KEEP_ARGS[@]}"
rc1=$?

echo "=== 256x256: p=1,2,4 (thread and MPI scaling) ==="
M=256 N=256 MATRIX_SMALL= MATRIX_MAIN="1x1 1x2 1x4 2x1 4x1" REPS="$REPS" \
    WALL_MAIN=00:15 bash scripts/run_stage3_polus.sh --keep
rc2=$?

exit $(( rc1 != 0 || rc2 != 0 ? 1 : 0 ))
