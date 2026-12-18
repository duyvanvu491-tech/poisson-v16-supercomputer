#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")/.."

module load SpectrumMPI 2>/dev/null || true

make clean
make all

echo "Build complete (stage 1: seq + omp only):"
ls -la bin/
