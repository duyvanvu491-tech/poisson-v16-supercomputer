#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Correctness check on Linux: the MPI + OpenMP solver must reproduce the
# sequential reference solution, and every process/thread configuration must
# stop after a comparable number of CG iterations.
#
#   bash scripts/smoke_test_linux.sh            # 64x64 grid
#   M=128 N=128 bash scripts/smoke_test_linux.sh
#
# Exit code 0 = all configurations agree, 1 = a check failed.
# Environment: MPIRUN (default mpirun), PY (default python3), VTK_TOL (1e-8),
#              ITER_TOL (0.10 = allowed relative deviation of the iteration
#              count from the sequential run).
# ---------------------------------------------------------------------------
set -u

cd "$(dirname "$0")/.." || exit 1

# Spectrum MPI provides mpirun on Polus; the login shell may not have it yet.
if command -v module >/dev/null 2>&1; then
    module load SpectrumMPI 2>/dev/null || true
fi

M=${M:-64}
N=${N:-64}
TOL=${TOL:-1e-8}
VTK_TOL=${VTK_TOL:-1e-8}
ITER_TOL=${ITER_TOL:-0.10}
MPIRUN=${MPIRUN:-mpirun}
PY=${PY:-python3}

[ -x bin/poisson_seq ] || {
    echo "error: bin/poisson_seq missing, run scripts/build_polus.sh first" >&2
    exit 1
}
[ -x bin/poisson_hybrid ] || {
    echo "error: bin/poisson_hybrid missing, run scripts/build_polus.sh first" >&2
    exit 1
}
command -v "$PY" >/dev/null 2>&1 || {
    echo "error: $PY not found (needed by scripts/compare_vtk.py)" >&2
    exit 1
}

mkdir -p results
REF=results/smoke_seq_${M}x${N}.vtk

echo "== grid $M x $N, tolerance $TOL"
echo "== sequential reference"
if ! bin/poisson_seq "$M" "$N" "$TOL" "$REF" >smoke_seq.log 2>&1; then
    echo "!! sequential run failed, see smoke_seq.log" >&2
    exit 1
fi
ref_it=$(sed -n 's/.*iterations=\([0-9]*\).*/\1/p' smoke_seq.log | head -n 1)
echo "   iterations = $ref_it"
echo "   vtk        = $REF"

fail=0

# PROCS THREADS pairs: MPI only, OpenMP only, and both at the same time.
for cfg in 1:1 2:1 4:1 1:4 2:2; do
    p=${cfg%%:*}
    t=${cfg##*:}
    tag="p${p}t${t}"
    vtk="results/smoke_hybrid_${M}x${N}_${tag}.vtk"
    log="smoke_${tag}.log"

    echo "== hybrid $tag"
    if ! OMP_NUM_THREADS=$t "$MPIRUN" -np "$p" bin/poisson_hybrid \
            "$M" "$N" "$TOL" "$t" "$vtk" >"$log" 2>&1; then
        echo "!! hybrid $tag failed, see $log" >&2
        tail -n 20 "$log" >&2
        fail=1
        continue
    fi

    it=$(sed -n 's/.*iterations=\([0-9]*\).*/\1/p' "$log" | head -n 1)
    solve=$(sed -n 's/.*solve_time=\([0-9.eE+-]*\).*/\1/p' "$log" | head -n 1)
    printf '   iterations = %s (reference %s), solve_time = %s s\n' \
        "${it:-?}" "$ref_it" "${solve:-?}"

    if [ -z "${it:-}" ]; then
        echo "!! $tag: no iteration count found in $log" >&2
        fail=1
    elif ! awk -v a="$it" -v b="$ref_it" -v tol="$ITER_TOL" \
            'BEGIN { d = a - b; if (d < 0) d = -d; exit (d <= tol * b + 1) ? 0 : 1 }'; then
        echo "!! $tag: iteration count $it deviates from the sequential run" \
             "($ref_it) by more than $ITER_TOL" >&2
        fail=1
    fi

    if "$PY" scripts/compare_vtk.py "$REF" "$vtk" --tol "$VTK_TOL" >"cmp_${tag}.log" 2>&1; then
        sed -n 's/^/   /p' "cmp_${tag}.log"
    else
        echo "!! $tag: the solution differs from the reference" >&2
        sed -n 's/^/   /p' "cmp_${tag}.log" >&2
        fail=1
    fi
done

if [ $fail -eq 0 ]; then
    echo "== SMOKE TEST PASSED"
else
    echo "== SMOKE TEST FAILED"
fi
exit $fail
