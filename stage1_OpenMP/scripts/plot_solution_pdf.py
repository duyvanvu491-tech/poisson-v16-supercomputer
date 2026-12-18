#!/usr/bin/env python3
"""3D surface figure for LaTeX (report-style Fig. 2)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vtk_read import parse_vtk

ROOT = Path(__file__).resolve().parent.parent
VTK = ROOT / "otchet" / "solution_seq_80.vtk"
OUT = ROOT / "otchet" / "solution_plot.pdf"


def main() -> None:
    import matplotlib.pyplot as plt
    import numpy as np
    from mpl_toolkits.mplot3d import Axes3D  # noqa: F401

    pts, vals = parse_vtk(VTK)
    xs = np.array([p[0] for p in pts])
    ys = np.array([p[1] for p in pts])
    us = np.array(vals)

    # subsample for lighter mesh (report-style smooth surface)
    step = max(1, len(xs) // 2500)
    xs, ys, us = xs[::step], ys[::step], us[::step]

    fig = plt.figure(figsize=(6.2, 4.8))
    ax = fig.add_subplot(111, projection="3d")
    surf = ax.plot_trisurf(
        xs,
        ys,
        us,
        cmap="coolwarm",
        linewidth=0.08,
        antialiased=True,
        alpha=0.95,
    )
    fig.colorbar(surf, ax=ax, shrink=0.55, pad=0.08, label="$u$")
    ax.set_xlabel("$x$")
    ax.set_ylabel("$y$")
    ax.set_zlabel("$u$")
    ax.set_title("3D визуализация результатов", fontsize=11, pad=12)
    ax.view_init(elev=28, azim=-135)
    ax.set_box_aspect((1.6, 1.0, 0.55))
    fig.tight_layout()
    fig.savefig(OUT, format="pdf")
    plt.close(fig)
    print(f"Wrote {OUT} ({len(pts)} points, subsample step={step})")


if __name__ == "__main__":
    main()
