#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Variant 16, task 4 (MPI + CUDA): build on Polus.
#   bash scripts/build_polus.sh
# Variables used by the CUDA makefile:
#   ARCH=sm_60 (Tesla P100)   HOST_COMP=mpicc
# ---------------------------------------------------------------------------
set -u

cd "$(dirname "$0")/.." || exit 1

if command -v module >/dev/null 2>&1; then
    module load SpectrumMPI 2>/dev/null || true
fi

MPICC=${MPICC:-mpicc}
SEQ_CC=${SEQ_CC:-gcc}
ARCH=${ARCH:-sm_60}
HOST_COMP=${HOST_COMP:-$MPICC}

command -v make >/dev/null 2>&1 || { echo "error: make not found" >&2; exit 1; }
command -v "$SEQ_CC" >/dev/null 2>&1 || { echo "error: $SEQ_CC not found" >&2; exit 1; }
command -v "$MPICC" >/dev/null 2>&1 || { echo "error: $MPICC not found" >&2; exit 1; }
command -v nvcc >/dev/null 2>&1 || { echo "error: nvcc not found" >&2; exit 1; }

echo "== variant 16: task 4 build"
echo "   MPICC=$MPICC SEQ_CC=$SEQ_CC ARCH=$ARCH HOST_COMP=$HOST_COMP"
echo "   nvcc=$(command -v nvcc) host=$(hostname 2>/dev/null)"

make clean >/dev/null 2>&1
if ! make -j2 all MPICC="$MPICC" SEQ_CC="$SEQ_CC" ARCH="$ARCH" HOST_COMP="$HOST_COMP" >build_linux.log 2>&1; then
    echo "!! build failed, last lines of build_linux.log:" >&2
    tail -n 60 build_linux.log >&2
    exit 1
fi

cat build_linux.log
ls -l bin
for exe in bin/poisson_seq bin/poisson_hybrid bin/poisson_cuda; do
    [ -x "$exe" ] || { echo "error: $exe not built" >&2; exit 2; }
done
echo "== build finished"
