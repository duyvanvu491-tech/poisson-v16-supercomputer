#!/usr/bin/env python3
"""Turn the benchmark CSV files of the hybrid solver into report tables.

The two producers are supported:

* ``timings_linux.csv``   written by ``scripts/run_polus.sh`` (cluster runs)
* ``bench_local.csv``     written by ``scripts/bench_local.ps1`` (Windows)

Both have the columns M,N,procs,threads,iterations,solve_s; the local file also
carries us_per_iter and speedup columns, which are recomputed here anyway.

Usage
-----
    python3 scripts/make_tables.py timings_linux.csv
    python3 scripts/make_tables.py bench64.csv bench256.csv --tex tables.tex

The Markdown table is printed on stdout, the LaTeX table (booktabs, one table
per CSV file) goes to the file given by --tex.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from typing import Dict, List


def read_rows(path: str) -> List[Dict[str, str]]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = [dict(r) for r in csv.DictReader(fh)]
    if not rows:
        raise SystemExit(f"{path}: no data rows")
    for r in rows:
        for key in ("M", "N", "procs", "threads", "iterations"):
            r[key] = int(float(r[key]))
        for key in ("solve_s", "wall_s"):
            r[key] = float(r[key])
    return rows


def grid_label(rows: List[Dict[str, str]]) -> str:
    grids = sorted({(r["M"], r["N"]) for r in rows})
    if len(grids) == 1:
        return f"{grids[0][0]}x{grids[0][1]}"
    return ",".join(f"{m}x{n}" for m, n in grids)


def compute(rows: List[Dict[str, str]]) -> List[Dict[str, object]]:
    """Add tasks, us/iter, speedup and parallel efficiency to every row.

    The baseline for the speedup columns is the single process / single thread
    run (p=1, t=1) **of the same grid**, i.e. the conventional definition
    ``S_p = T(1,1)/T(p,t)``.  A file may hold several grids (the cluster CSV
    does), so the baseline is looked up per (M,N) — taking the first 1x1 row of
    the whole file would make every larger grid look infinitely fast.
    ``speedup_norm`` divides the times per CG iteration instead, which is the
    only fair measure when two configurations stop after a different number of
    iterations because the floating point reduction order differs.

    ``scripts/run_polus.sh`` stores the sequential reference as
    ``procs=0, threads=0``, so it can never be picked as the baseline; such a
    row has no task count and therefore no parallel efficiency (printed as
    ``-``), but its speedup against the hybrid 1x1 run is still meaningful.
    """
    bases: Dict[tuple, Dict[str, str]] = {}
    for r in rows:
        if r["procs"] == 1 and r["threads"] == 1:
            bases.setdefault((r["M"], r["N"]), r)
    if not bases:                          # no 1x1 run: fall back to the slowest
        bases[(rows[0]["M"], rows[0]["N"])] = max(rows, key=lambda x: x["solve_s"])
    fallback = next((r for r in rows if r["procs"] * r["threads"] >= 1),
                    max(rows, key=lambda x: x["solve_s"]))
    out = []
    for r in sorted(rows, key=lambda x: (x["M"], x["N"], x["procs"], x["threads"])):
        base = bases.get((r["M"], r["N"]), fallback)
        base_solve = base["solve_s"]
        # microseconds per CG iteration of the (1,1) baseline of this grid
        base_us = 1.0e6 * base_solve / base["iterations"] if base["iterations"] else 0.0
        it = r["iterations"] or 0
        us = 1.0e6 * r["solve_s"] / it if it else 0.0
        tasks = r["procs"] * r["threads"]
        eff = (base_us / us) / tasks if (us and tasks) else 0.0
        out.append(
            {
                "M": r["M"],
                "N": r["N"],
                "procs": r["procs"],
                "threads": r["threads"],
                # procs=threads=0 marks the sequential reference of the sweep
                "procs_lbl": "seq" if tasks == 0 else str(r["procs"]),
                "threads_lbl": "-" if tasks == 0 else str(r["threads"]),
                "tasks": tasks,
                "iterations": it,
                "solve_s": r["solve_s"],
                "us_per_iter": us,
                "speedup": base_solve / r["solve_s"] if r["solve_s"] else 0.0,
                "speedup_norm": base_us / us if us else 0.0,
                "efficiency": eff,
                "us_lbl": fmt_us(us),
                "speedup_lbl": fmt_g(base_solve / r["solve_s"]) if r["solve_s"] else "-",
                "speedup_norm_lbl": fmt_g(base_us / us) if us else "-",
                "efficiency_lbl": fmt_g(eff) if tasks else "-",
            }
        )
    return out


def fmt_g(x: float) -> str:
    """Three significant digits: 0.000709 / 0.0184 / 1.05 / 3.97."""
    return f"{x:.3g}"


def fmt_us(x: float) -> str:
    if x >= 1000.0:
        return f"{x:.0f}"
    if x >= 10.0:
        return f"{x:.1f}"
    return f"{x:.2f}"


def markdown(rows: List[Dict[str, object]], name: str) -> str:
    multi = len({(r["M"], r["N"]) for r in rows}) > 1
    head = f"### {name} ({grid_label(rows)})\n\n"
    if multi:
        head += "| grid | MPI procs | OMP threads | tasks | iterations | solve, s | us/iter | S_p | S_p (per iter) | efficiency |\n"
        head += "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n"
    else:
        head += ("| MPI procs | OMP threads | tasks | iterations | solve, s | us/iter | "
                 "S_p | S_p (per iter) | efficiency |\n")
        head += "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n"
    body = ""
    for r in rows:
        if multi:
            body += f"| {r['M']}x{r['N']} | "
        body += (
            "{procs_lbl} | {threads_lbl} | {tasks} | {iterations} | {solve_s:.4f} | "
            "{us_lbl} | {speedup_lbl} | {speedup_norm_lbl} | "
            "{efficiency_lbl} |\n".format(**r)
        )
    return head + body + "\n(baseline of `S_p` and efficiency: the `1x1` run of the same grid)\n"


def latex(rows: List[Dict[str, object]], caption: str, label: str) -> str:
    multi = len({(r["M"], r["N"]) for r in rows}) > 1
    spec = "lrrrrrrrr" if multi else "rrrrrrrr"
    head = (r"grid & " if multi else "") + (
        r"$p$ & $t$ & $p\cdot t$ & iterations & $T$, s & $\mu$s/iter & "
        r"$S_p$ & $S_p^{\mathrm{iter}}$ \\")
    lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{%s}" % caption,
        r"\label{%s}" % label,
        r"\begin{tabular}{%s}" % spec,
        r"\toprule",
        head,
        r"\midrule",
    ]
    for r in rows:
        prefix = "%dx%d & " % (r["M"], r["N"]) if multi else ""
        lines.append(
            prefix + "%s & %s & %d & %d & %.4f & %s & %s & %s \\\\"
            % (
                r["procs_lbl"],
                r["threads_lbl"],
                r["tasks"],
                r["iterations"],
                r["solve_s"],
                r["us_lbl"],
                r["speedup_lbl"],
                r["speedup_norm_lbl"],
            )
        )
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    return "\n".join(lines)


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", nargs="+", help="CSV files produced by the benchmarks")
    ap.add_argument("--tex", default="", help="write LaTeX tables to this file")
    args = ap.parse_args(argv)

    tex_blocks = []
    for path in args.csv:
        if not os.path.exists(path):
            print(f"warning: {path} not found, skipped", file=sys.stderr)
            continue
        rows = compute(read_rows(path))
        name = os.path.basename(path)
        print(markdown(rows, name))
        tex_blocks.append(
            latex(
                rows,
                caption=f"Variant 16, {grid_label(rows)}: solution time of the "
                f"MPI+OpenMP solver ({name}).",
                label="tab:" + os.path.splitext(name)[0].replace("_", "-"),
            )
        )

    if args.tex and tex_blocks:
        with open(args.tex, "w", encoding="utf-8") as fh:
            fh.write("\n".join(tex_blocks))
        print(f"LaTeX tables written to {args.tex}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
