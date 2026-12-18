#!/bin/bash
# Quick self-check of the pure-MPI stage-2 program on a Linux/POSIX machine.
#
#   bash scripts/smoke_test_linux.sh
#
# It expects bin/poisson_seq and bin/poisson_mpi to be built already
# (scripts/build_polus.sh).  The check verifies:
#   * all runs exit with code 0 and delta < 1e-8;
#   * every MPI run reports procs=P, px*py=P and threads=1;
#   * the P=4 solution on 80x80 agrees with the sequential one (VTK diff).
#
# Deliberately no `set -e`: every case is reported separately.
set -uo pipefail

cd "$(dirname "$0")/.." || exit 1

# On Polus the MPI compiler and mpiexec are provided by the SpectrumMPI
# module.  build_polus.sh loads it in its own shell, so load it here as well:
# module changes are not inherited by a sibling shell.
if command -v module >/dev/null 2>&1; then
    module load SpectrumMPI 2>/dev/null || true
fi

case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) EXE=".exe"; NULL="NUL" ;;
    *)                    EXE="";     NULL="/dev/null" ;;
esac
SEQ="./bin/poisson_seq${EXE}"
MPI="./bin/poisson_mpi${EXE}"

# On Polus mpiexec is in PATH.  On Windows/MSYS MS-MPI is usually installed
# outside PATH, so allow MPIEXEC=... and fall back to the default location.
if [[ -n "${MPIEXEC:-}" ]]; then
    :
elif command -v mpiexec >/dev/null 2>&1; then
    MPIEXEC="mpiexec"
elif command -v mpiexec.exe >/dev/null 2>&1; then
    MPIEXEC="mpiexec.exe"
elif [[ -x "/c/Program Files/Microsoft MPI/Bin/mpiexec.exe" ]]; then
    MPIEXEC="/c/Program Files/Microsoft MPI/Bin/mpiexec.exe"
else
    echo "ERROR: mpiexec not found; set MPIEXEC=/path/to/mpiexec" >&2
    exit 2
fi

fail=0
ok()  { printf 'ok    %s\n' "$1"; }
bad() { printf 'FAIL  %s\n' "$1"; fail=1; }

if [[ ! -x "$SEQ" || ! -x "$MPI" ]]; then
    echo "ERROR: build first: bash scripts/build_polus.sh" >&2
    exit 2
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# run_case <tag> <expected_procs|0 for seq> <command...>
run_case() {
    local tag="$1" expected="$2"
    shift 2
    if ! "$@" > "$tmp/$tag.out" 2> "$tmp/$tag.err"; then
        bad "$tag (non-zero exit)"
        sed -n '1,8p' "$tmp/$tag.err"
        return
    fi
    ok "$tag (exit 0)"

    local delta
    delta=$(sed -n 's/.*delta=\([0-9eE.+-]*\).*/\1/p' "$tmp/$tag.out" | tail -n 1)
    if [[ -n "$delta" ]] && awk -v d="$delta" 'BEGIN{exit !(d < 1e-8)}'; then
        ok "$tag converged (delta=$delta < 1e-8)"
    else
        bad "$tag did not converge (delta='${delta:-?}')"
    fi

    if grep -q '^variant=16 ' "$tmp/$tag.out"; then
        ok "$tag reports variant=16"
    else
        bad "$tag does not report variant=16"
    fi

    if [[ "$expected" == "0" ]]; then
        if grep -q 'mode=seq' "$tmp/$tag.out"; then
            ok "$tag reports mode=seq"
        else
            bad "$tag does not report mode=seq"
        fi
        return
    fi

    if grep -q "mode=mpi .*procs=${expected} px=[0-9]* py=[0-9]*" "$tmp/$tag.out"; then
        ok "$tag reports mode=mpi procs=$expected"
    else
        bad "$tag does not report procs=$expected"
        sed -n '1,3p' "$tmp/$tag.out"
    fi
    if grep -q '^threads=1$' "$tmp/$tag.out"; then
        ok "$tag reports threads=1"
    else
        bad "$tag does not report threads=1"
    fi
    local px py
    px=$(sed -n 's/.* px=\([0-9]*\) .*/\1/p' "$tmp/$tag.out" | tail -n 1)
    py=$(sed -n 's/.* py=\([0-9]*\) .*/\1/p' "$tmp/$tag.out" | tail -n 1)
    if [[ -n "$px" && -n "$py" ]] && (( px * py == expected )); then
        ok "$tag decomposition ${px}x${py}=$expected"
    else
        bad "$tag decomposition '${px:-?}x${py:-?}' != $expected"
    fi
}

echo "=== runs (80x80) ==="
run_case seq80     0 "$SEQ" 80 80 1e-8 "$tmp/seq80.vtk"
run_case mpi80_p1  1 "$MPIEXEC" -n 1 "$MPI" 80 80 1e-8 "$NULL"
run_case mpi80_p2  2 "$MPIEXEC" -n 2 "$MPI" 80 80 1e-8 "$NULL"
run_case mpi80_p4  4 "$MPIEXEC" -n 4 "$MPI" 80 80 1e-8 "$tmp/mpi80_p4.vtk"

echo
echo "=== seq vs MPI P=4 solution (80x80) ==="
if [[ -s "$tmp/seq80.vtk" && -s "$tmp/mpi80_p4.vtk" ]]; then
    maxdiff=$(awk 'FNR==NR{a[FNR]=$1;next}{d=$1-a[FNR]; if(d<0)d=-d; if(d>m)m=d} END{printf "%.3e", m+0}' \
              "$tmp/seq80.vtk" "$tmp/mpi80_p4.vtk")
    if awk -v d="$maxdiff" 'BEGIN{exit !(d < 1e-5)}'; then
        ok "max |u_seq-u_mpi| = $maxdiff (< 1e-5)"
    else
        bad "max |u_seq-u_mpi| = $maxdiff (too large)"
    fi
else
    bad "VTK files were not written"
fi

echo
echo "=== output format / invalid input ==="
if grep -q '^build_time=.* solve_time=.* iterations=.* residual=.* delta=' "$tmp/mpi80_p4.out"; then
    ok "MPI output contains build/solve/iterations/residual/delta"
else
    bad "MPI output format is incomplete"
fi
"$SEQ" 1 1 1e-8 "$NULL" > /dev/null 2>&1
if [[ $? -eq 1 ]]; then ok "seq 1x1 rejected"; else bad "seq 1x1 not rejected"; fi
"$MPIEXEC" -n 2 "$MPI" 1 1 1e-8 "$NULL" > /dev/null 2>&1
if [[ $? -eq 1 ]]; then ok "mpi 1x1 rejected"; else bad "mpi 1x1 not rejected"; fi

echo
if [[ $fail -eq 0 ]]; then
    echo "smoke test PASSED"
else
    echo "smoke test FAILED"
fi
exit $fail
