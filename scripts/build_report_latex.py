#!/usr/bin/env python3
"""Build etap1_openmp_ru.pdf from LaTeX (tables from logs, figures from SVG)."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OTCHET = ROOT / "otchet"
SCRIPTS = ROOT / "scripts"


def find_pdflatex() -> str:
    exe = shutil.which("pdflatex")
    if exe:
        return exe
    local = Path.home() / "AppData/Local/Programs/MiKTeX/miktex/bin/x64/pdflatex.exe"
    if local.is_file():
        return str(local)
    raise SystemExit("pdflatex not found; install MiKTeX or TeX Live")


def svg_to_pdf(svg: Path, pdf: Path) -> None:
    inkscape = shutil.which("inkscape")
    if inkscape:
        subprocess.run(
            [inkscape, str(svg), "--export-type=pdf", f"--export-filename={pdf}"],
            check=True,
            cwd=OTCHET,
        )
        return
    # MiKTeX on Windows: try dvisvgm reverse path — use Python cairo if available
    try:
        import cairosvg  # type: ignore

        cairosvg.svg2pdf(url=str(svg), write_to=str(pdf))
        return
    except ImportError:
        pass
    raise SystemExit(
        f"Need inkscape or cairosvg to convert {svg.name} to PDF for LaTeX.\n"
        "Install Inkscape, or: pip install cairosvg"
    )


def main() -> int:
    subprocess.run([sys.executable, str(SCRIPTS / "generate_report_tables.py")], check=True, cwd=ROOT)
    subprocess.run([sys.executable, str(SCRIPTS / "plot_solution.py")], check=True, cwd=ROOT)
    subprocess.run([sys.executable, str(SCRIPTS / "plot_solution_pdf.py")], check=True, cwd=ROOT)
    subprocess.run([sys.executable, str(SCRIPTS / "plot_speedup_pdf.py")], cwd=ROOT, check=True)
    # SVG-рисунок для markdown-версии отчёта (speedup.pdf он не трогает).
    subprocess.run([sys.executable, str(SCRIPTS / "plot_speedup.py")], cwd=ROOT, check=False)

    pdflatex = find_pdflatex()
    tex = OTCHET / "etap1_openmp_ru.tex"
    for _ in range(2):
        subprocess.run(
            [pdflatex, "-interaction=nonstopmode", "-halt-on-error", tex.name],
            cwd=OTCHET,
            check=False,
        )

    pdf = OTCHET / "etap1_openmp_ru.pdf"
    if not pdf.is_file():
        raise SystemExit("LaTeX build failed; see etap1_openmp_ru.log")
    print(f"Wrote {pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
