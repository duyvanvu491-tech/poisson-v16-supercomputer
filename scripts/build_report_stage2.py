#!/usr/bin/env python3
"""Build otchet/etap2_mpi_ru.pdf from the LaTeX source.

The table fragments are regenerated from logs first.  This script is called
after check_logs_stage2.py, so missing P=32 does not block the PDF: the
generated table simply has no P=32 row yet.
"""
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


def main() -> int:
    subprocess.run(
        [sys.executable, str(SCRIPTS / "generate_report_tables.py")],
        check=True,
        cwd=ROOT,
    )
    subprocess.run(
        [sys.executable, str(SCRIPTS / "analyze_nodes.py")],
        check=True,
        cwd=ROOT,
    )
    subprocess.run(
        [sys.executable, str(SCRIPTS / "plot_speedup_stage2.py")],
        check=True,
        cwd=ROOT,
    )
    pdflatex = find_pdflatex()
    tex = OTCHET / "etap2_mpi_ru.tex"
    if not tex.is_file():
        raise SystemExit(f"{tex} not found")
    for _ in range(2):
        subprocess.run(
            [pdflatex, "-interaction=nonstopmode", "-halt-on-error", tex.name],
            cwd=OTCHET,
            check=False,
        )
    pdf = OTCHET / "etap2_mpi_ru.pdf"
    if not pdf.is_file():
        raise SystemExit("LaTeX build failed; see otchet/etap2_mpi_ru.log")
    print(f"Wrote {pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
