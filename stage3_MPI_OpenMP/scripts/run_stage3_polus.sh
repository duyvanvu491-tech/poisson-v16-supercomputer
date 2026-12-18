#!/bin/bash
# ---------------------------------------------------------------------------
# Stage 3 (MPI + OpenMP): submit the whole measurement set on IBM Polus.
#
# Only jobs submitted through mpisubmit.pl are counted by the course, so every
# run below is submitted as
#     mpisubmit.pl -p P -t T -w WALL --stdout ... --stderr ... ./bin/poisson_hybrid -- ARGS
# where `-p P` requests P MPI ranks and `-t T` requests T cores (= OpenMP
# threads) per rank.  The hybrid program takes the thread count as its 4th
# argument and calls omp_set_num_threads(), so T appears twice on purpose:
# once as the LSF reservation, once as the program argument, and the two must
# agree, otherwise the block either oversubscribes or idles its cores.
#
# Matrix (p x t = ranks x threads per rank):
#   64x64    p=1,2,4   t=1,2      correctness + the small-block regime
#   512x512  p=1..8    t=1,2,4    strong scaling and thread scaling
# plus the sequential references on the same grids.
#
# Usage:
#   bash scripts/run_stage3_polus.sh
#   M=256 N=256 bash scripts/run_stage3_polus.sh
#   MATRIX_MAIN="1x1 2x1 4x1" REPS=3 bash scripts/run_stage3_polus.sh
#   bash scripts/run_stage3_polus.sh --keep     # keep the previous logs
#
# Environment:
#   M N            main grid, default 512 512
#   MATRIX_MAIN    "p x t" pairs of the main grid, default "1x1 1x2 1x4 2x1 2x2 4x1 4x2 8x1"
#   MATRIX_SMALL   same for the 64x64 grid, default "1x1 2x1 2x2 4x1" ("" disables it)
#   REPS           jobs per configuration (median is taken later), default 1
#   TOL            tolerance, default 1e-8
#   WALL_MAIN      wall clock of a main-grid job, default 00:25
#   WALL_SEQ       wall clock of the sequential reference, default 00:25
#                  (the Polus "short" queue rejects anything above ~00:30)
#   NO_SEQ=1       skip the sequential references
#
# Each job writes logs/stage3_<tag>.out / .err.  A p*t larger than the cores of
# a node spreads over several nodes, which is allowed but slower; if such a job
# stays in PEND it simply waits for free slots - do not bkill it.
# ---------------------------------------------------------------------------
set -euo pipefail

cd "$(dirname "$0")/.."

if command -v module >/dev/null 2>&1; then
    module load SpectrumMPI 2>/dev/null || true
fi

M=${M:-512}
N=${N:-512}
TOL=${TOL:-1e-8}
REPS=${REPS:-1}
WALL_MAIN=${WALL_MAIN:-00:25}
WALL_SMALL=${WALL_SMALL:-00:15}
# The sequential reference is the slowest job of the set.  The Polus "short"
# queue rejects anything above ~00:30 (RUNLIMIT), so 00:45 is NOT usable here.
WALL_SEQ=${WALL_SEQ:-00:25}
# `-` instead of `:-` on purpose: an explicitly empty value must disable a grid.
MATRIX_MAIN=${MATRIX_MAIN-"1x1 1x2 1x4 2x1 2x2 4x1 4x2 8x1"}
MATRIX_SMALL=${MATRIX_SMALL-"1x1 2x1 2x2 4x1"}
SMALL_M=64
SMALL_N=64

mkdir -p logs
STAMP="$(date +%Y%m%d_%H%M%S)"
SUBMIT_LOG="logs/submit_stage3_${STAMP}.log"
submitted=0
failed=0

if [[ "${1:-}" != "--keep" ]]; then
    existing=()
    # The glob is left unchanged when nothing matches; collect real files only.
    for f in logs/stage3_*.out logs/stage3_*.err; do
        if [[ -f "$f" ]]; then
            existing+=("$f")
        fi
    done
    if (( ${#existing[@]} )); then
        prev="logs/prev_stage3_${STAMP}"
        mkdir -p "$prev"
        mv "${existing[@]}" "$prev"/
        echo "old stage-3 logs moved to ${prev}/"
    fi
fi

# submit <tag> <exe> <procs> <threads> <wall> [program arguments...]
submit() {
    local tag="$1" exe="$2" p="$3" t="$4" wall="$5"
    shift 5
    local out="logs/${tag}.out" err="logs/${tag}.err"
    echo "--- ${tag}: mpisubmit.pl -p ${p} -t ${t} -w ${wall} ${exe} $*" \
        | tee -a "$SUBMIT_LOG"
    local resp
    # Program arguments must follow `--`, otherwise mpisubmit.pl reads them as
    # its own options.
    if ! resp=$(mpisubmit.pl -p "$p" -t "$t" -w "$wall" \
                    --stdout "$out" --stderr "$err" "$exe" -- "$@" 2>&1); then
        echo "FAIL  mpisubmit.pl rejected ${tag}:" | tee -a "$SUBMIT_LOG"
        echo "$resp" | tee -a "$SUBMIT_LOG"
        return 1
    fi
    echo "$resp" | tee -a "$SUBMIT_LOG"
    submitted=$((submitted + 1))
}

run_or_count() {
    if ! "$@"; then
        failed=$((failed + 1))
    fi
}

# One sequential reference per grid: -p 1 -t 1, no MPI, no OpenMP.
submit_seq() { # submit_seq <m> <n> <wall>
    local m="$1" n="$2" wall="$3"
    if (( REPS > 1 )); then
        local k
        for ((k = 1; k <= REPS; k++)); do
            run_or_count submit "stage3_seq_${m}x${n}_r${k}" ./bin/poisson_seq \
                1 1 "$wall" "$m" "$n" "$TOL" /dev/null
        done
    else
        run_or_count submit "stage3_seq_${m}x${n}" ./bin/poisson_seq \
            1 1 "$wall" "$m" "$n" "$TOL" /dev/null
    fi
}

# submit_hybrid <m> <n> <p> <t> <wall>
# The 4th program argument is the OpenMP thread count:
#     poisson_hybrid M N tol threads vtk
submit_hybrid() {
    local m="$1" n="$2" p="$3" t="$4" wall="$5"
    local base="stage3_${m}x${n}_p${p}t${t}"
    if (( REPS > 1 )); then
        local k
        for ((k = 1; k <= REPS; k++)); do
            run_or_count submit "${base}_r${k}" ./bin/poisson_hybrid \
                "$p" "$t" "$wall" "$m" "$n" "$TOL" "$t" /dev/null
        done
    else
        run_or_count submit "$base" ./bin/poisson_hybrid \
            "$p" "$t" "$wall" "$m" "$n" "$TOL" "$t" /dev/null
    fi
}

if [[ "${NO_SEQ:-0}" != "1" ]]; then
    echo "=== sequential reference ${M}x${N} ==="
    submit_seq "$M" "$N" "$WALL_SEQ"
fi

if [[ -n "$MATRIX_SMALL" ]]; then
    echo "=== ${SMALL_M}x${SMALL_N}: ${MATRIX_SMALL} ==="
    for pair in $MATRIX_SMALL; do
        run_or_count submit_hybrid "$SMALL_M" "$SMALL_N" \
            "${pair%x*}" "${pair#*x}" "$WALL_SMALL"
    done
fi

echo "=== ${M}x${N}: ${MATRIX_MAIN} ==="
for pair in $MATRIX_MAIN; do
    run_or_count submit_hybrid "$M" "$N" "${pair%x*}" "${pair#*x}" "$WALL_MAIN"
done

echo
echo "Submitted through mpisubmit.pl: ${submitted} (reps = ${REPS})"
if (( failed > 0 )); then
    echo "Rejected by mpisubmit.pl: ${failed} (see ${SUBMIT_LOG})" >&2
fi
echo "Submit log: ${SUBMIT_LOG}"
echo "Queue:      bjobs -a"
echo "After DONE: python3 scripts/parse_polus_log_stage3.py --check"
echo "Then fetch: powershell -File scripts/fetch_polus_logs_stage3.ps1"

exit $(( failed > 0 ? 1 : 0 ))
