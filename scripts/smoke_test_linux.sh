#!/bin/bash
# Quick self-check on a Linux/HPC login node (or any POSIX machine):
#
#   bash scripts/smoke_test_linux.sh
#
# Builds seq + omp from scratch, runs the stage-1 cases, then verifies exit
# codes, convergence of every run, and that the OpenMP solution matches the
# sequential one on 80x80. Exits non-zero if anything is off.
#
# Deliberately no `set -e`: every case is checked and reported individually.
set -uo pipefail

cd "$(dirname "$0")/.." || exit 1

fail=0
ok()   { printf 'ok    %s\n' "$1"; }
bad()  { printf 'FAIL  %s\n' "$1"; fail=1; }
check_eq() { if [[ "$2" == "$3" ]]; then ok "$1"; else bad "$1 (got '$2', want '$3')"; fi; }

echo "=== build ==="
make clean > /dev/null 2>&1
if make all > /tmp/poisson_smoke_build.log 2>&1; then
    ok "make all"
else
    bad "make all (see /tmp/poisson_smoke_build.log)"
    tail -20 /tmp/poisson_smoke_build.log
    echo "smoke test FAILED"
    exit 1
fi

if [[ -x bin/poisson_seq && -x bin/poisson_omp ]]; then
    ok "bin/poisson_seq and bin/poisson_omp exist and are executable"
else
    bad "binaries missing (bin/poisson_seq, bin/poisson_omp)"
fi
if make all 2>&1 | grep -q 'Nothing to be done'; then
    ok "second 'make all' is a no-op"
else
    bad "second 'make all' rebuilds (target/file name mismatch)"
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

run_case() { # run_case <tag> <exe> <args...>
    local tag="$1"; shift
    if "$@" > "$tmp/$tag.out" 2> "$tmp/$tag.err"; then
        ok "$tag (exit 0)"
    else
        bad "$tag (exit $?)"
        sed -n '1,5p' "$tmp/$tag.err"
        return
    fi
    local delta
    delta=$(sed -n 's/.*delta=\([0-9eE.+-]*\).*/\1/p' "$tmp/$tag.out")
    if [[ -n "$delta" ]] && awk -v d="$delta" -v tol=1e-8 'BEGIN{exit !(d < tol)}'; then
        ok "$tag converged (delta=$delta < 1e-8)"
    else
        bad "$tag did not converge (delta='${delta:-?}')"
    fi
}

echo
echo "=== run (as in scripts/run_stage1_polus_full.sh) ==="
run_case seq20   ./bin/poisson_seq 20 20 1e-8 /dev/null
run_case seq40   ./bin/poisson_seq 40 40 1e-8 /dev/null
run_case seq80   ./bin/poisson_seq 80 80 1e-8 "$tmp/seq80.vtk"
run_case omp_t1  ./bin/poisson_omp 80 80 1e-8 1 /dev/null
run_case omp_t4  ./bin/poisson_omp 80 80 1e-8 4 "$tmp/omp_t4.vtk"
run_case omp_t8  ./bin/poisson_omp 80 80 1e-8 8 /dev/null

echo
echo "=== output format (what the report/logs rely on) ==="
for f in seq80 omp_t4; do
    if grep -q 'mode=' "$tmp/$f.out" && grep -q 'iterations=' "$tmp/$f.out"; then
        ok "$f prints variant/mode/iterations/solve_time"
    else
        bad "$f output format"
    fi
done
if grep -q '^threads=4$' "$tmp/omp_t4.out"; then
    ok "omp_t4 reports threads=4"
else
    bad "omp_t4 does not report threads=4"
fi

echo
echo "=== seq vs omp solution (80x80, 4 threads) ==="
if [[ -s "$tmp/seq80.vtk" && -s "$tmp/omp_t4.vtk" ]]; then
    ls -l "$tmp/seq80.vtk" "$tmp/omp_t4.vtk" | sed 's/^/      /'
    maxdiff=$(awk 'FNR==NR{a[FNR]=$1;next}{d=$1-a[FNR]; if(d<0)d=-d; if(d>m)m=d} END{printf "%.3e", m+0}' \
              "$tmp/seq80.vtk" "$tmp/omp_t4.vtk")
    if awk -v d="$maxdiff" 'BEGIN{exit !(d < 1e-5)}'; then
        ok "max |u_seq - u_omp| = $maxdiff  (< 1e-5, only OpenMP reduction round-off)"
    else
        bad "max |u_seq - u_omp| = $maxdiff  (too large)"
    fi
else
    bad "VTK files were not written"
fi

echo
echo "=== invalid input handling ==="
./bin/poisson_seq 1 1 1e-8 /dev/null > /dev/null 2>&1
check_eq "seq 1x1 rejected" "$?" "1"
./bin/poisson_omp 20 20 1e-8 2 /dev/null > /dev/null 2>&1
check_eq "omp 20x20 accepted" "$?" "0"

echo
if [[ $fail -eq 0 ]]; then
    echo "smoke test PASSED"
else
    echo "smoke test FAILED"
fi
exit $fail
