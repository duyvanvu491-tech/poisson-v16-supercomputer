#!/usr/bin/env python3
"""2D scatter of solution u from VTK (report-style figure)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vtk_read import parse_vtk

ROOT = Path(__file__).resolve().parent.parent
VTK = ROOT / "otchet" / "solution_seq_80.vtk"
OUT = ROOT / "otchet" / "solution_plot.svg"


def main() -> None:
    pts, vals = parse_vtk(VTK)
    umin, umax = min(vals), max(vals)
    W, H = 520, 360
    ML, MR, MT, MB = 50, 20, 30, 45
    PW, PH = W - ML - MR, H - MT - MB

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)

    def px(x):
        return ML + (x - xmin) / (xmax - xmin) * PW

    def py(y):
        return MT + PH - (y - ymin) / (ymax - ymin) * PH

    circles = []
    step = max(1, len(pts) // 900)
    for k in range(0, len(pts), step):
        x, y = pts[k][0], pts[k][1]
        u = vals[k]
        t = (u - umin) / (umax - umin + 1e-30)
        r = int(40 + 180 * t)
        g = int(80 + 80 * t)
        b = int(200 - 120 * t)
        circles.append(
            f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="1.6" '
            f'fill="rgb({r},{g},{b})" fill-opacity="0.85"/>'
        )

    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">
  <rect width="100%" height="100%" fill="white"/>
  <rect x="{ML}" y="{MT}" width="{PW}" height="{PH}" fill="#fafafa" stroke="#333"/>
  {chr(10).join(circles)}
  <text x="{W/2:.0f}" y="16" text-anchor="middle" font-size="12" font-family="Times New Roman">
    Распределение u (poisson_seq, 80×80, вариант 16)
  </text>
  <text x="{W/2:.0f}" y="{H - 8}" text-anchor="middle" font-size="11" font-family="Times New Roman">x</text>
  <text x="12" y="{MT + PH/2:.0f}" text-anchor="middle" font-size="11" font-family="Times New Roman"
        transform="rotate(-90 12 {MT + PH/2:.0f})">y</text>
  <text x="{W - MR}" y="{MT + 12}" text-anchor="end" font-size="9" font-family="Times New Roman">
    min u={umin:.3f}, max u={umax:.3f}
  </text>
</svg>
"""
    OUT.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUT}")
    try:
        import cairosvg

        cairosvg.svg2pdf(bytestring=svg.encode("utf-8"), write_to=str(OUT.with_suffix(".pdf")))
        print(f"Wrote {OUT.with_suffix('.pdf')}")
    except (ImportError, OSError):
        pass


if __name__ == "__main__":
    main()
