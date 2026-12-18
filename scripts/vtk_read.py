#!/usr/bin/env python3
"""Read poisson VTK (UNSTRUCTURED_GRID)."""
from pathlib import Path


def parse_vtk(path: Path):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    i = 0
    n_pts = 0
    while i < len(lines):
        if lines[i].startswith("POINTS"):
            n_pts = int(lines[i].split()[1])
            i += 1
            break
        i += 1
    pts = []
    for _ in range(n_pts):
        parts = lines[i].split()
        pts.append((float(parts[0]), float(parts[1]), float(parts[2])))
        i += 1
    while i < len(lines):
        if lines[i].startswith("SCALARS"):
            i += 2  # skip LOOKUP_TABLE line
            break
        i += 1
    vals = []
    for _ in range(n_pts):
        vals.append(float(lines[i].strip()))
        i += 1
    return pts, vals
