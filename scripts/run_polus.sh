#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Run one configuration of the hybrid solver and append the measured times to
# timings_linux.csv.
#
#   bash scripts/run_polus.sh 512 512 4 4              # 4 MPI procs x 4 threads
#   bash scripts/run_polus.sh 256 256 1 1 --seq        # sequential reference
#   bash scripts/run_polus.sh 512 512 2 8 --vtk results/h.vtk
#   MPIRUN_EXTRA="--bind-to none" bash scripts/run_polus.sh 512 512 2 8
#
# Arguments: M N PROCS THREADS [--seq] [--tol T] [--vtk FILE]
#
# Environment:
#   MPIRUN       launcher, default mpirun (use srun/mpiexec if required)
#   MPIRUN_EXTRA extra launcher flags, e.g. "--bind-to none" or "-map-by ppr:2:node"
#   TIMEOUT      hard time limit of one run in seconds, default 3600
#   OMP_PROC_BIND, OMP_PLACES  are passed through to the runtime unchanged
#
# The console output of the run is stored in run_<M>x<N>_p<P>t<T>.log.
# The sequential reference (--seq) is appended to the CSV as procs=0,threads=0,
# so that scripts/make_tables.py never confuses it with the hybrid 1x1 run.
# ---------------------------------------------------------------------------
set -u

cd "$(dirname "$0")/.." || exit 1

# Spectrum MPI provides mpirun on Polus; the login shell may not have it yet.
if command -v module >/dev/null 2>&1; then
    module load SpectrumMPI 2>/dev/null || true
fi

usage() {
    sed -n '2,22p' "$0"
}

if [ $# -lt 4 ]; then
    usage
    exit 2
fi

M=$1
N=$2
PROCS=$3
THR=$4
shift 4

TOL=1e-8
SEQ=0
VTK=""
while [ $# -gt 0 ]; do
    case "$1" in
        --seq)  SEQ=1 ;;
        --tol)  shift; TOL=${1:-1e-8} ;;
        --vtk)  shift; VTK=${1:-} ;;
        -h|--help) usage; exit 0 ;;
        *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
    shift
done

MPIRUN=${MPIRUN:-mpirun}
MPIRUN_EXTRA=${MPIRUN_EXTRA:-}
TIMEOUT=${TIMEOUT:-3600}
LOG="run_${M}x${N}_p${PROCS}t${THR}.log"
CSV=timings_linux.csv

mkdir -p results

if [ "$SEQ" -eq 1 ]; then
    [ -x bin/poisson_seq ] || {
        echo "error: bin/poisson_seq missing, run scripts/build_polus.sh" >&2
        exit 1
    }
    [ -n "$VTK" ] || VTK=results/seq_${M}x${N}.vtk
    cmd=(bin/poisson_seq "$M" "$N" "$TOL" "$VTK")
    echo "== sequential: ${cmd[*]}"
else
    [ -x bin/poisson_hybrid ] || {
        echo "error: bin/poisson_hybrid missing, run scripts/build_polus.sh" >&2
        exit 1
    }
    [ -n "$VTK" ] || VTK=/dev/null
    export OMP_NUM_THREADS=$THR
    # shellcheck disable=SC2086
    cmd=("$MPIRUN" $MPIRUN_EXTRA -np "$PROCS" bin/poisson_hybrid "$M" "$N" \
         "$TOL" "$THR" "$VTK")
    echo "== hybrid: ${cmd[*]}  (OMP_NUM_THREADS=$THR)"
fi

t_start=$(date +%s.%N 2>/dev/null || date +%s)
if command -v timeout >/dev/null 2>&1; then
    timeout "$TIMEOUT" "${cmd[@]}" >"$LOG" 2>&1
else
    "${cmd[@]}" >"$LOG" 2>&1
fi
rc=$?
t_end=$(date +%s.%N 2>/dev/null || date +%s)
wall=$(awk -v a="$t_start" -v b="$t_end" 'BEGIN { printf "%.3f", b - a }')

if [ $rc -ne 0 ]; then
    echo "!! run failed with exit code $rc, see $LOG" >&2
    tail -n 20 "$LOG" >&2
    exit $rc
fi

solve=$(sed -n 's/.*solve_time=\([0-9.eE+-]*\).*/\1/p' "$LOG" | head -n 1)
iters=$(sed -n 's/.*iterations=\([0-9]*\).*/\1/p' "$LOG" | head -n 1)
resid=$(sed -n 's/.*residual=\([0-9.eE+-]*\).*/\1/p' "$LOG" | head -n 1)
delta=$(sed -n 's/.*delta=\([0-9.eE+-]*\).*/\1/p' "$LOG" | head -n 1)

if [ ! -f "$CSV" ]; then
    echo "M,N,procs,threads,iterations,solve_s,wall_s,residual,delta" >"$CSV"
fi
# The sequential reference is stored as procs=0,threads=0: it is then never
# mistaken for the hybrid 1x1 configuration, which is the speedup baseline of
# scripts/make_tables.py.
if [ "$SEQ" -eq 1 ]; then
    PROCS=0
    THR=0
fi
echo "$M,$N,$PROCS,$THR,${iters:-0},${solve:-0},$wall,${resid:-0},${delta:-0}" >>"$CSV"

echo "   iterations = ${iters:-?}"
echo "   solve_time = ${solve:-?} s   (wall of the whole run: $wall s)"
echo "   residual   = ${resid:-?}   delta = ${delta:-?}"
echo "   log        = $LOG"
echo "   csv        = $CSV"
