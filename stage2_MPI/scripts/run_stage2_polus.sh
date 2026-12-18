#!/bin/bash
# Stage 2 (pure MPI): submit the complete measurement set on IBM Polus.
#
# IMPORTANT: the course only counts jobs submitted through mpisubmit.pl.
# Every run below is therefore submitted with `mpisubmit.pl -p P -t 1 ...`.
# `-p P` requests P MPI ranks / cores, `-t 1` requests exactly one OpenMP
# thread per rank (our program reports threads=1 unconditionally).
#
# Main matrix:
#   80x80:    P = 1, 2, 4                    (supplementary correctness)
#   400x600:  P = 1, 2, 4, 8, 16             (strong scaling)
#   800x1200: P = 1, 4, 8, 16, 32            (strong scaling)
# Plus sequential baselines on 80x80, 400x600 and 800x1200.
#
# P=32 requests 32 slots and may stay in PEND if they are not free; do NOT
# bkill it.  In this run job 1623828 was placed on three nodes.
# Check later with: bjobs -a
#
# Usage:
#   bash scripts/run_stage2_polus.sh
#   bash scripts/run_stage2_polus.sh --keep   # keep existing logs (not moved)
set -euo pipefail

cd "$(dirname "$0")/.."

if command -v module >/dev/null 2>&1; then
    module load SpectrumMPI 2>/dev/null || true
fi

mkdir -p logs
STAMP="$(date +%Y%m%d_%H%M%S)"
SUBMIT_LOG="logs/submit_stage2_${STAMP}.log"
submitted=0
failed=0

if [[ "${1:-}" != "--keep" ]]; then
    existing=()
    # The glob is left unchanged when nothing matches; collect real files.
    for f in logs/stage2_*.out logs/stage2_*.err; do
        if [[ -f "$f" ]]; then
            existing+=("$f")
        fi
    done
    if (( ${#existing[@]} )); then
        prev="logs/prev_stage2_${STAMP}"
        mkdir -p "$prev"
        mv "${existing[@]}" "$prev"/
        echo "old stage-2 logs moved to ${prev}/"
    fi
fi

# submit <tag> <exec> <-p> <-t> <wall> [program arguments...]
submit() {
    local tag="$1" exe="$2" p="$3" t="$4" wall="$5"
    shift 5
    local out="logs/${tag}.out" err="logs/${tag}.err"
    echo "--- ${tag}: mpisubmit.pl -p ${p} -t ${t} -w ${wall} ${exe} $*" \
        | tee -a "$SUBMIT_LOG"
    local resp
    # Program arguments must follow `--`, otherwise mpisubmit.pl treats them
    # as its own options.
    if ! resp=$(mpisubmit.pl -p "$p" -t "$t" -w "$wall" \
                    --stdout "$out" --stderr "$err" "$exe" -- "$@" 2>&1); then
        echo "FAIL  mpisubmit.pl rejected ${tag}:" | tee -a "$SUBMIT_LOG"
        echo "$resp" | tee -a "$SUBMIT_LOG"
        return 1
    fi
    echo "$resp" | tee -a "$SUBMIT_LOG"
    submitted=$((submitted + 1))
}

submit_seq() { # submit_seq <tag> <M> <N> [vtk] [wall]
    local tag="$1" M="$2" N="$3" vtk="${4:-/dev/null}" wall="${5:-00:15}"
    submit "$tag" ./bin/poisson_seq 1 1 "$wall" "$M" "$N" 1e-8 "$vtk"
}

submit_mpi() { # submit_mpi <tag> <M> <N> <P> [vtk] [wall]
    local tag="$1" M="$2" N="$3" P="$4" vtk="${5:-/dev/null}" wall="${6:-00:30}"
    submit "$tag" ./bin/poisson_mpi "$P" 1 "$wall" "$M" "$N" 1e-8 "$vtk"
}

submit_run() {
    if ! "$@"; then
        failed=$((failed + 1))
    fi
}

echo "=== sequential baselines ==="
submit_run submit_seq stage2_seq_80  80 80 solution_seq_80.vtk 00:15
submit_run submit_seq stage2_seq_400 400 600 /dev/null 00:30
submit_run submit_seq stage2_seq_800 800 1200 /dev/null 00:30

echo "=== 80x80: P = 1, 2, 4 ==="
submit_run submit_mpi stage2_mpi80_p1 80 80 1 /dev/null 00:15
submit_run submit_mpi stage2_mpi80_p2 80 80 2 /dev/null 00:15
submit_run submit_mpi stage2_mpi80_p4 80 80 4 solution_mpi_80_p4.vtk 00:15

echo "=== 400x600: P = 1, 2, 4, 8, 16 ==="
submit_run submit_mpi stage2_mpi400_p1  400 600 1  /dev/null 00:30
submit_run submit_mpi stage2_mpi400_p2  400 600 2  /dev/null 00:30
submit_run submit_mpi stage2_mpi400_p4  400 600 4  /dev/null 00:30
submit_run submit_mpi stage2_mpi400_p8  400 600 8  /dev/null 00:30
submit_run submit_mpi stage2_mpi400_p16 400 600 16 /dev/null 00:30

echo "=== 800x1200: P = 1, 4, 8, 16, 32 ==="
submit_run submit_mpi stage2_mpi800_p1  800 1200 1  /dev/null 00:30
submit_run submit_mpi stage2_mpi800_p4  800 1200 4  /dev/null 00:30
submit_run submit_mpi stage2_mpi800_p8  800 1200 8  /dev/null 00:30
submit_run submit_mpi stage2_mpi800_p16 800 1200 16 /dev/null 00:30
submit_run submit_mpi stage2_mpi800_p32 800 1200 32 /dev/null 00:30

echo
echo "Submitted through mpisubmit.pl: ${submitted} (expected 16: 3 seq + 13 MPI)"
if (( failed > 0 )); then
    echo "Rejected by mpisubmit.pl: ${failed} (see ${SUBMIT_LOG})" >&2
fi
echo "Submit log: ${SUBMIT_LOG}"
echo "Queue: bjobs -a"
echo "P=32 requests 32 slots; if it is PEND, do NOT bkill it - it starts"
echo "automatically when the slots become available (job 1623828 used three nodes)."
echo "After DONE: python3 scripts/check_logs_stage2.py   (on Windows: python scripts/check_logs_stage2.py)"
echo "Then download: powershell -File scripts/fetch_polus_logs_stage2.ps1"

exit $(( failed > 0 ? 1 : 0 ))
