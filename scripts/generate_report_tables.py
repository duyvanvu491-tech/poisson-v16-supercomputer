#!/usr/bin/env python3
"""Generate stage-2 (pure MPI) tables from LSF logs.

Tables:
  1. strong scaling on 400x600 (P = 1, 2, 4, 8, 16);
  2. strong scaling on 800x1200 (P = 1, 4, 8, 16, 32);
  3. fair comparison with the stage-1 OpenMP series B (-p N -t N);
  4. job list (Job ID, P, time, delta).

Speedup is calculated against the MPI P=1 run on the same grid:
    Sp = T(P=1) / T(P),   E = Sp / P.
The sequential run is kept as an independent reference in the report.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_polus_log import parse_polus_log  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OTCHET = ROOT / "otchet"
MD = OTCHET / "etap2_mpi_ru.md"
STAGE1_LOGS = Path(
    os.environ.get(
        "STAGE1_LOGS",
        str(ROOT.parent / "poisson_v16_etap1_OpenMP" / "logs"),
    )
)

SEQ_JOBS = [
    ("stage2_seq_80", 80, 80),
    ("stage2_seq_400", 400, 600),
    ("stage2_seq_800", 800, 1200),
]

MPI_JOBS = [
    ("stage2_mpi80_p1", 80, 80, 1),
    ("stage2_mpi80_p2", 80, 80, 2),
    ("stage2_mpi80_p4", 80, 80, 4),
    ("stage2_mpi400_p1", 400, 600, 1),
    ("stage2_mpi400_p2", 400, 600, 2),
    ("stage2_mpi400_p4", 400, 600, 4),
    ("stage2_mpi400_p8", 400, 600, 8),
    ("stage2_mpi400_p16", 400, 600, 16),
    ("stage2_mpi800_p1", 800, 1200, 1),
    ("stage2_mpi800_p4", 800, 1200, 4),
    ("stage2_mpi800_p8", 800, 1200, 8),
    ("stage2_mpi800_p16", 800, 1200, 16),
    ("stage2_mpi800_p32", 800, 1200, 32),
]

# P=32 needs four LSF nodes and may remain PEND; absence is a warning, not
# an error of the submitted set.
OPTIONAL = {"stage2_mpi800_p32"}

JOBS = [(tag, M, N, 1) for tag, M, N in SEQ_JOBS] + [
    (tag, M, N, P) for tag, M, N, P in MPI_JOBS
]


def fmt(x: float, nd: int = 4) -> str:
    return f"{x:.{nd}f}".replace(".", ",")


def fmt_delta_md(x: float) -> str:
    return f"{x:.2e}"


def fmt_delta_tex(x: float) -> str:
    mant, exp = f"{x:.1e}".split("e")
    return f"${mant.replace('.', ',')}\\cdot10^{{{int(exp)}}}$"


def get(tag: str):
    return parse_polus_log(LOGS / f"{tag}.out")


def table_400() -> tuple[list[str], list[str], bool]:
    base = get("stage2_mpi400_p1")
    if not base:
        return [], [], False
    md = [
        "| P | px×py | Итераций | Время, с | Sp | E | δ |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    tex = [
        "\\begin{tabular}{@{}rcccccc@{}}",
        "\\toprule",
        "P & $p_x\\times p_y$ & Итераций & Время, с & $S_p$ & $E$ & $\\delta$ \\\\",
        "\\midrule",
    ]
    for tag, M, N, P in MPI_JOBS:
        if (M, N) != (400, 600):
            continue
        p = get(tag)
        if not p:
            continue
        sp = base["time"] / p["time"]
        eff = sp / P
        md.append(
            f"| {P} | {p['px']}×{p['py']} | {p['iters']} | {fmt(p['time'])} | "
            f"{fmt(sp, 3)} | {fmt(eff, 3)} | {fmt_delta_md(p['delta'])} |"
        )
        tex.append(
            f"{P} & ${p['px']}\\times {p['py']}$ & {p['iters']} & "
            f"{fmt(p['time'])} & {fmt(sp, 3)} & {fmt(eff, 3)} & "
            f"{fmt_delta_tex(p['delta'])} \\\\"
        )
    tex += ["\\bottomrule", "\\end{tabular}"]
    return md, tex, True


def table_compare() -> tuple[list[str], list[str], bool]:
    pairs = [
        ("400×600", 4, "stage2_mpi400_p4", "stage1_core_400_t4"),
        ("400×600", 8, "stage2_mpi400_p8", "stage1_core_400_t8"),
        ("800×1200", 8, "stage2_mpi800_p8", "stage1_core_800_t8"),
    ]
    md = [
        "| Сетка | Ядер P | MPI, с | OpenMP B, с | T_omp / T_mpi |",
        "|-------|---:|---:|---:|---:|",
    ]
    tex = [
        "\\begin{tabular}{@{}lcccc@{}}",
        "\\toprule",
        "Сетка & $P$ & MPI, с & OpenMP B, с & $T_{\\mathrm{omp}}/T_{\\mathrm{mpi}}$ \\\\",
        "\\midrule",
    ]
    found = False
    for grid, P, mpi_tag, omp_tag in pairs:
        mpi = get(mpi_tag)
        omp = parse_polus_log(STAGE1_LOGS / f"{omp_tag}.out")
        if not mpi or not omp:
            continue
        found = True
        ratio = omp["time"] / mpi["time"]
        md.append(
            f"| {grid} | {P} | {fmt(mpi['time'])} | {fmt(omp['time'])} | "
            f"{fmt(ratio, 3)} |"
        )
        tex_grid = grid.replace("×", "\\times ")
        tex.append(
            f"${tex_grid}$ & {P} & {fmt(mpi['time'])} & {fmt(omp['time'])} & "
            f"{fmt(ratio, 3)} \\\\"
        )
    tex += ["\\bottomrule", "\\end{tabular}"]
    return md if found else [], tex if found else [], found


def table_jobs() -> tuple[list[str], list[str]]:
    md = [
        "| Файл | Job ID | P | Время, с | δ |",
        "|------|---:|---:|---:|---:|",
    ]
    tex = [
        "\\begin{tabular}{@{}lrccc@{}}",
        "\\toprule",
        "Файл & Job ID & $P$ & Время, с & $\\delta$ \\\\",
        "\\midrule",
    ]
    for tag, M, N, P in JOBS:
        p = get(tag)
        if not p:
            note = "PEND" if tag in OPTIONAL else "нет лога"
            md.append(f"| `{tag}` | — | {P} | {note} | — |")
            continue
        md.append(
            f"| `{tag}` | {p['job'] or '—'} | {P} | {fmt(p['time'])} | "
            f"{fmt_delta_md(p['delta'])} |"
        )
        tex_tag = tag.replace("_", "\\_")
        tex.append(
            f"\\texttt{{{tex_tag}}} & {p['job'] or '---'} & {P} & "
            f"{fmt(p['time'])} & {fmt_delta_tex(p['delta'])} \\\\"
        )
    tex += ["\\bottomrule", "\\end{tabular}"]
    return md, tex


def table_800() -> tuple[list[str], list[str], bool]:
    base = get("stage2_mpi800_p1")
    if not base:
        return [], [], False
    md = [
        "| P | px×py | Итераций | Время, с | Sp | E | δ |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    tex = [
        "\\begin{tabular}{@{}rcccccc@{}}",
        "\\toprule",
        "P & $p_x\\times p_y$ & Итераций & Время, с & $S_p$ & $E$ & $\\delta$ \\\\",
        "\\midrule",
    ]
    for tag, M, N, P in MPI_JOBS:
        if (M, N) != (800, 1200):
            continue
        p = get(tag)
        if not p:
            continue
        sp = base["time"] / p["time"]
        eff = sp / P
        md.append(
            f"| {P} | {p['px']}×{p['py']} | {p['iters']} | {fmt(p['time'])} | "
            f"{fmt(sp, 3)} | {fmt(eff, 3)} | {fmt_delta_md(p['delta'])} |"
        )
        tex.append(
            f"{P} & ${p['px']}\\times {p['py']}$ & {p['iters']} & "
            f"{fmt(p['time'])} & {fmt(sp, 3)} & {fmt(eff, 3)} & "
            f"{fmt_delta_tex(p['delta'])} \\\\"
        )
    tex += ["\\bottomrule", "\\end{tabular}"]
    return md, tex, True


def write_tex(name: str, header: str, rows: list[str], empty: str) -> None:
    body = header + "\n".join(rows if rows else [empty]) + "\n"
    if "\\end{tabular}" not in body:
        body += "\\bottomrule\n\\end{tabular}\n"
    (OTCHET / name).write_text(body, encoding="utf-8")


def replace_md_block(text: str, marker: str, body: str) -> tuple[str, bool]:
    start = f"<!-- {marker} -->"
    end = f"<!-- /{marker} -->"
    a = text.find(start)
    b = text.find(end, a + len(start)) if a >= 0 else -1
    if a < 0 or b < 0:
        return text, False
    return text[: a + len(start)] + "\n" + body + "\n" + text[b:], True


def md_rows_only(rows: list[str]) -> list[str]:
    """Drop the header/separator that the report template already contains."""
    return rows[2:] if len(rows) >= 2 else rows


def main() -> None:
    OTCHET.mkdir(exist_ok=True)
    md1, tex1, ok1 = table_400()
    md2, tex2, ok2 = table_800()
    md3, tex3, ok3 = table_compare()
    mdj, texj = table_jobs()

    write_tex("generated_table1.tex",
              "\\begin{tabular}{@{}rcccccc@{}}\n\\toprule\n"
              "P & $p_x\\times p_y$ & Итераций & Время, с & $S_p$ & $E$ & $\\delta$ \\\\\n"
              "\\midrule\n", tex1[4:-2] if tex1 else [],
              "\\multicolumn{7}{c}{\\textit{нет логов 400×600}} \\\\")
    write_tex("generated_table2.tex",
              "\\begin{tabular}{@{}rcccccc@{}}\n\\toprule\n"
              "P & $p_x\\times p_y$ & Итераций & Время, с & $S_p$ & $E$ & $\\delta$ \\\\\n"
              "\\midrule\n", tex2[4:-2] if tex2 else [],
              "\\multicolumn{7}{c}{\\textit{нет логов 800×1200}} \\\\")
    write_tex("generated_table3.tex",
              "\\begin{tabular}{@{}lcccc@{}}\n\\toprule\n"
              "Сетка & $P$ & MPI, с & OpenMP B, с & "
              "$T_{\\mathrm{omp}}/T_{\\mathrm{mpi}}$ \\\\\n\\midrule\n",
              tex3[4:-2] if tex3 else [],
              "\\multicolumn{5}{c}{\\textit{нет логов stage1\\_core для сравнения}} \\\\")
    write_tex("generated_table4.tex",
              "\\begin{tabular}{@{}lrccc@{}}\n\\toprule\n"
              "Файл & Job ID & $P$ & Время, с & $\\delta$ \\\\\n\\midrule\n",
              texj[4:-2], "\\multicolumn{5}{c}{\\textit{логов нет}} \\\\")

    (OTCHET / "table1.md").write_text("\n".join(md1) + "\n", encoding="utf-8")
    (OTCHET / "table2.md").write_text("\n".join(md2) + "\n", encoding="utf-8")
    (OTCHET / "table3.md").write_text("\n".join(md3) + "\n", encoding="utf-8")

    if not MD.is_file():
        print(f"{MD} not found; .tex fragments written", file=sys.stderr)
        return
    text = MD.read_text(encoding="utf-8")
    for marker, body, ok, note in (
        ("TABLE400_AUTO", md1, ok1, "400×600"),
        ("TABLE800_AUTO", md2, ok2, "800×1200"),
        ("TABLECOMPARE_AUTO", md3, ok3, "stage1_core"),
        ("TABLEJOBS_AUTO", mdj, True, "jobs"),
    ):
        inline = "\n".join(md_rows_only(body)) if ok else f"_нет данных ({note})_"
        text, found = replace_md_block(text, marker, inline)
        if not found:
            print(f"!! marker {marker} not found in {MD.name}", file=sys.stderr)
    MD.write_text(text, encoding="utf-8")

    print(f"Wrote table1.md ({len(md1)} lines), table2.md ({len(md2)} lines), "
          f"table3.md ({len(md3)} lines)")
    missing = [t for t, _, _, _ in MPI_JOBS
               if not (LOGS / f"{t}.out").is_file()]
    if missing:
        print("!! missing logs: " + ", ".join(missing))
    if not ok3:
        print(f"!! no comparison logs in {STAGE1_LOGS}")


if __name__ == "__main__":
    main()

