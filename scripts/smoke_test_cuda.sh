#!/usr/bin/env bash
# Correctness check: MPI+CUDA against the sequential reference on 80x80.
set -u
cd "$(dirname "$0")/.." || exit 1

M=${M:-80}
N=${N:-80}
TOL=${TOL:-1e-8}
VTK_TOL=${VTK_TOL:-1e-7}
PY=${PY:-python3}
MPIRUN=${MPIRUN:-mpirun}

mkdir -p results
bin/poisson_seq "$M" "$N" "$TOL" results/smoke_seq.vtk >/dev/null
./bin/poisson_cuda "$M" "$N" "$TOL" results/smoke_cuda_p1.vtk >/dev/null
"$PY" scripts/compare_vtk.py results/smoke_seq.vtk results/smoke_cuda_p1.vtk --tol "$VTK_TOL"
if command -v "$MPIRUN" >/dev/null 2>&1; then
    "$MPIRUN" -np 2 ./bin/poisson_cuda "$M" "$N" "$TOL" results/smoke_cuda_p2.vtk >/dev/null
    "$PY" scripts/compare_vtk.py results/smoke_seq.vtk results/smoke_cuda_p2.vtk --tol "$VTK_TOL"
fi
