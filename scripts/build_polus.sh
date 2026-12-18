#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Variant 16 (Poisson equation, MPI + OpenMP): build on a Linux cluster node.
#
#   bash scripts/build_polus.sh              # release build (-O3)
#   bash scripts/build_polus.sh --debug      # -O0 -g, extra checks
#   MPICC=mpiicc SEQ_CC=icc bash scripts/build_polus.sh
#
# Nothing is downloaded and no root privileges are needed: the script only
# calls make with the MPI wrapper found in PATH, so load the MPI module first,
# e.g.
#       module load openmpi/4.1.5        # or  module load mpi/mpich-3.4
# The whole compiler output is kept in build_linux.log.
# ---------------------------------------------------------------------------
set -u

cd "$(dirname "$0")/.." || exit 1

# Spectrum MPI provides mpicc on Polus; the login shell may not have it yet.
if command -v module >/dev/null 2>&1; then
    module load SpectrumMPI 2>/dev/null || true
fi

MODE=release
case "${1:-}" in
    --debug) MODE=debug ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    "") ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
esac

MPICC=${MPICC:-mpicc}
SEQ_CC=${SEQ_CC:-gcc}

command -v make >/dev/null 2>&1 || { echo "error: make not found" >&2; exit 1; }
command -v "$SEQ_CC" >/dev/null 2>&1 || {
    echo "error: $SEQ_CC not found; set SEQ_CC (e.g. SEQ_CC=gcc)" >&2
    exit 1
}
command -v "$MPICC" >/dev/null 2>&1 || {
    echo "error: $MPICC not found" >&2
    echo "       load the MPI module first, e.g.  module load openmpi/4.1.5" >&2
    exit 1
}

target=all
[ "$MODE" = debug ] && target=dbg

echo "== variant 16: $MODE build"
echo "   MPICC  = $MPICC"
echo "   SEQ_CC = $SEQ_CC"
echo "   host   = $(hostname 2>/dev/null) (cores: $(nproc 2>/dev/null || echo '?'))"

make clean >/dev/null 2>&1

if ! make -j2 "$target" MPICC="$MPICC" SEQ_CC="$SEQ_CC" >build_linux.log 2>&1; then
    echo "!! build failed, last lines of build_linux.log:" >&2
    tail -n 40 build_linux.log >&2
    exit 1
fi

cat build_linux.log
ls -l bin
echo "== build finished: run  bash scripts/smoke_test_linux.sh  to check correctness"
