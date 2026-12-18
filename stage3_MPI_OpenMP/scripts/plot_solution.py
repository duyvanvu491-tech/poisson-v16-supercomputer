#!/usr/bin/env python3
"""Plot the computed field u(x,y) from a VTK file written by the solver.

The solver writes an UNSTRUCTURED_GRID that contains the inner nodes of D only
(the fictitious region is dropped), with one scalar named `u`.  This script
reads that file and draws a filled contour plot plus the boundary gamma.

Usage:
    python scripts/plot_solution.py results/u256.vtk docs/fig/solution_256.png
    python scripts/plot_solution.py results/u256.vtk docs/fig/solution_256.png --title 256x256
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

RADIUS = np.sqrt(2.0)
Y_MAX = 1.0


def read_vtk(path: Path):
    """Return (x, y, u) arrays from the ASCII VTK written by src/io.c."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    points = scalars = None
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("POINTS"):
            n = int(line.split()[1])
            values = " ".join(lines[i + 1:i + 1 + n]).split()
            points = np.asarray(values, dtype=float).reshape(n, 3)
            i += 1 + n
            continue
        if line.startswith("SCALARS"):
            n = int(lines[i - 1].split()[1])       # from the POINT_DATA line
            values = " ".join(lines[i + 2:i + 2 + n]).split()
            scalars = np.asarray(values, dtype=float)
            break
        i += 1
    if points is None or scalars is None:
        raise SystemExit(f"{path}: POINTS/SCALARS block not found")
    if points.shape[0] != scalars.shape[0]:
        raise SystemExit(f"{path}: {points.shape[0]} points but {scalars.shape[0]} values")
    return points[:, 0], points[:, 1], scalars


def boundary():
    """Return the polyline of gamma = dD for D = {x^2+y^2<2, |y|<1}.

    The circle contributes the two arcs with |x| >= 1 (where |y| <= 1); the
    strip contributes the segments y = +-1 with |x| <= 1.
    """
    a = np.arcsin(Y_MAX / RADIUS)                 # 45 degrees
    t_right = np.linspace(-a, a, 200)
    t_left = np.linspace(np.pi - a, np.pi + a, 200)
    xs = np.linspace(-1.0, 1.0, 100)
    return [
        (RADIUS * np.cos(t_right), RADIUS * np.sin(t_right)),
        (RADIUS * np.cos(t_left), RADIUS * np.sin(t_left)),
        (xs, np.full_like(xs, Y_MAX)),
        (xs, np.full_like(xs, -Y_MAX)),
    ]


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    vtk = Path(argv[1])
    out = Path(argv[2])
    title = argv[4] if len(argv) > 4 and argv[3] == "--title" else None
    x, y, u = read_vtk(vtk)

    out.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(6.0, 3.6))
    levels = np.linspace(u.min(), u.max(), 41)
    filled = ax.tricontourf(x, y, u, levels=levels, cmap="coolwarm")
    ax.tricontour(x, y, u, levels=np.linspace(u.min(), u.max(), 9),
                  colors="k", linewidths=0.4, alpha=0.5)
    for bx, by in boundary():
        ax.plot(bx, by, color="w", lw=1.8)
        ax.plot(bx, by, color="k", lw=0.7)
    cb = fig.colorbar(filled, ax=ax, pad=0.02)
    cb.set_label("$u(x,y)$")
    ax.set_aspect("equal")
    ax.set_xlim(-1.55, 1.55)
    ax.set_ylim(-1.15, 1.15)
    ax.set_xlabel("$x$")
    ax.set_ylabel("$y$")
    if title:
        ax.set_title(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    print(f"wrote {out} ({x.size} nodes, u in [{u.min():.4f}, {u.max():.4f}])")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
