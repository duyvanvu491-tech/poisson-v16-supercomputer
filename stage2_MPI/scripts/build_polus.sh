#!/bin/bash
# Stage 2 (pure MPI): build the sequential reference and the MPI solver on
# IBM Polus.  Spectrum MPI provides mpicc; load the module when the login
# shell has the `module` function.
set -euo pipefail

cd "$(dirname "$0")/.."

if command -v module >/dev/null 2>&1; then
    module load SpectrumMPI 2>/dev/null || true
fi

if ! command -v mpicc >/dev/null 2>&1; then
    echo "ERROR: mpicc not found.  Run this script on Polus (module SpectrumMPI)" >&2
    exit 2
fi

make clean
make all

for exe in bin/poisson_seq bin/poisson_mpi; do
    if [[ ! -x "$exe" ]]; then
        echo "ERROR: $exe was not built" >&2
        exit 3
    fi
done

echo "Build complete (stage 2: seq + pure MPI):"
ls -la bin/
