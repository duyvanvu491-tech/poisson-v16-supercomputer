#!/usr/bin/env python3
"""Three-dimensional view of the stage-2 solution for the report (figure 2).

The solver stores the solution as a legacy ASCII VTK ``UNSTRUCTURED_GRID``
with one point per node of ``D = {(x, y) : x^2 + y^2 < 2, |y| < 1}``
(see ``src/io.c``).  Points are written in row-major order with the nodes
outside ``D`` skipped, so the field is rebuilt on the full ``(M+1)x(N+1)``
index grid and the holes are masked with ``NaN`` before the surface is drawn.

Usage (the solver is run on demand unless ``--vtk`` is given):

    python scripts/plot_solution3d.py --run 400 600
    python scripts/plot_solution3d.py --vtk tmp/solution400.vtk
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "otchet" / "solution3d.png"


def read_vtk(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (x, y, u) of every stored node of an ASCII legacy VTK file."""
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    npoints = 0
    points: list[str] = []
    values: list[str] = []
    i = 0
    while i < len(lines):
        tok = lines[i].split()
        if not tok:
            i += 1
            continue
        if tok[0] == "POINTS":
            npoints = int(tok[1])
            points = lines[i + 1:i + 1 + npoints]
            i += npoints + 1
        elif tok[0] == "SCALARS":
            # SCALARS <name> <type> <comp>, then LOOKUP_TABLE, then npoints values.
            values = lines[i + 2:i + 2 + npoints]
            i += npoints + 2
        else:
            i += 1
    if not points or not values:
        raise SystemExit(f"{path}: no POINTS/SCALARS block found")
    x = np.fromiter((float(v.split()[0]) for v in points), float, len(points))
    y = np.fromiter((float(v.split()[1]) for v in points), float, len(points))
    u = np.fromiter((float(v.split()[0]) for v in values), float, len(values))
    if x.size != u.size:
        raise SystemExit(f"{path}: {x.size} points but {u.size} values")
    return x, y, u


def to_grid(x: np.ndarray, y: np.ndarray, u: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Scatter the nodes back onto the index grid; nodes outside D stay NaN."""
    xu = np.unique(x)
    yu = np.unique(y)
    ii = np.searchsorted(xu, x)
    jj = np.searchsorted(yu, y)
    z = np.full((yu.size, xu.size), np.nan)
    z[jj, ii] = u
    return xu, yu, z


def draw(xu: np.ndarray, yu: np.ndarray, z: np.ndarray, out: Path, max_side: int = 260) -> None:
    skip = max(1, int(np.ceil(max(xu.size, yu.size) / max_side)))
    xs = xu[::skip]
    ys = yu[::skip]
    zs = z[::skip, ::skip]
    X, Y = np.meshgrid(xs, ys)
    zlo = float(np.nanmin(zs))
    zhi = float(np.nanmax(zs))
    zbase = zlo - 0.32                      # plane of the projected contours

    fig = plt.figure(figsize=(7.0, 5.2))
    ax = fig.add_subplot(111, projection="3d")
    surf = ax.plot_surface(X, Y, zs, cmap="viridis", linewidth=0,
                           antialiased=False, rstride=1, cstride=1)
    ax.contour(X, Y, zs, zdir="z", offset=zbase, levels=15,
               cmap="viridis", linewidths=0.7)
    # Outline of D = {x^2 + y^2 < 2, |y| < 1} on the same plane.
    t = np.linspace(0.0, 2.0 * np.pi, 721)
    xe = np.sqrt(2.0) * np.cos(t)
    ye = np.sqrt(2.0) * np.sin(t)
    keep = np.abs(ye) <= 1.0
    ax.plot(xe[keep], ye[keep], zbase, color="0.25", lw=1.0)
    for ycut in (-1.0, 1.0):
        xcut = np.linspace(-1.0, 1.0, 41)
        ax.plot(xcut, np.full_like(xcut, ycut), zbase, color="0.25", lw=1.0)
    ax.set_zlim(zbase - 0.06, zhi + 0.06)
    ax.set_xlim(-1.45, 1.45)
    ax.set_ylim(-1.05, 1.05)
    ticks = [-1.0, -0.5, 0.0, 0.5, 1.0]
    ax.set_xticks(ticks)
    ax.set_yticks(ticks)
    ax.set_xlabel("x", labelpad=2)
    ax.set_ylabel("y", labelpad=2)
    ax.set_zlabel("u", labelpad=6)
    ax.tick_params(pad=0)
    ax.view_init(elev=26, azim=-48)
    try:
        ax.set_box_aspect((1.41, 1.0, 0.78))
    except AttributeError:            # matplotlib < 3.3
        pass
    fig.colorbar(surf, shrink=0.75, aspect=25, pad=0.10, label="u")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=190, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}  ({out.stat().st_size / 1024:.0f} KB, grid {xs.size}x{ys.size})")


def run_solver(m: int, n: int, vtk: Path) -> None:
    suffix = ".exe" if os.name == "nt" else ""
    exe = ROOT / "bin" / f"poisson_mpi{suffix}"
    if not exe.exists():
        exe = ROOT / "bin" / f"poisson_seq{suffix}"
    if not exe.exists():
        raise SystemExit(f"{exe} not found: build the project first (make all)")
    cmd = [str(exe), str(m), str(n), "1e-8", str(vtk)]
    print("run:", " ".join(cmd))
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                          errors="replace")
    if proc.returncode != 0 or not vtk.exists():
        raise SystemExit(f"solver failed (rc={proc.returncode})\n{proc.stderr[-800:]}")
    for line in proc.stdout.splitlines():
        if "iterations=" in line or line.startswith("vtk="):
            print(" ", line.strip())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--vtk", type=Path, help="existing VTK file (the solver is not run)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help=f"PNG output (default: {DEFAULT_OUT})")
    ap.add_argument("--run", nargs=2, type=int, metavar=("M", "N"),
                    help="run the solver on an M x N grid and plot the result")
    ap.add_argument("--max-side", type=int, default=260,
                    help="downsample the surface to at most this many nodes per side")
    args = ap.parse_args(argv)

    vtk = args.vtk
    if not vtk:
        m, n = args.run if args.run else (400, 600)
        vtk = Path(tempfile.gettempdir()) / f"solution{m}x{n}.vtk"
        run_solver(m, n, vtk)

    x, y, u = read_vtk(vtk)
    xu, yu, z = to_grid(x, y, u)
    print(f"vtk: {vtk}  nodes={x.size}  grid={yu.size}x{xu.size}  "
          f"u=[{np.nanmin(z):.3f}, {np.nanmax(z):.3f}]")
    draw(xu, yu, z, args.out, args.max_side)
    return 0


if __name__ == "__main__":
    sys.exit(main())
